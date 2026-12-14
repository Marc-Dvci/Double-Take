import json
import subprocess
import threading
from http.client import HTTPConnection

import pytest

from doubletake import server
from doubletake.__main__ import ROOT, main
from doubletake.capture import validate
from doubletake.workbench import args, assess, execute, parse_native, validate_plan


def saved(name):
    return json.loads((ROOT / "evidence" / (name + ".json")).read_text())


plan = saved("interleaved")["plan"]


@pytest.mark.parametrize("name", ["interleaved", "labels"])
def test_real_process_recovery_matches_qnx(name):
    reference = saved(name)
    commands = reference["plan"]["commands"]
    local = execute(reference["plan"])
    for actual, recorded in zip(local["runs"], reference["runs"], strict=True):
        parsed = parse_native(commands, recorded["raw"])
        assert parsed == recorded["records"]
        assert {
            k: recorded[k] for k in ("effects", "issues", "confirmed", "records")
        } == assess(commands, parsed)
        for k in ("effects", "issues", "confirmed"):
            assert actual[k] == recorded[k]
        for x, y in zip(actual["records"], parsed, strict=True):
            assert (x["count"], x["status"].replace("NO REPLY", "ESRCH")) == (
                y["count"],
                y["status"],
            )
            assert (x["worker"] != x["next"]) == (x["status"] == "NO REPLY")
    assert not local["runs"][1]["issues"]
    assert local["runs"][0]["issues"][0]["kind"] == "Duplicate"


@pytest.mark.parametrize(
    "update",
    [
        {"fixture": "bad"},
        {"right": "last"},
        {"left": None},
        {"commands": []},
        {"commands": [[False, 1, "none"]]},
        {"commands": [[1, 0, "after"]]},
        {"commands": [[42, 3, "unknown"]]},
        {"commands": [["12", 1, "before"]]},
        {"commands": [[1, 2, "none"]] * 25},
        {"commands": [[1, 2]]},
        {"other": None},
    ],
)
def test_bad_stream(update):
    with pytest.raises(ValueError):
        validate_plan({**plan, **update})


def test_limits():
    full = {**plan, "commands": [[1, 999999, "none"]] * 24}
    assert args(full, "blind").count("1:999999:none") == 24
    with pytest.raises(ValueError):
        validate(("duck", "stop", "concurrent"))
    with pytest.raises(ValueError):
        execute(plan, "-bad")


def test_incomplete_or_reordered_evidence():
    text = saved("interleaved")["runs"][0]["raw"]
    lines = text.splitlines()
    for i in range(len(lines)):
        with pytest.raises(ValueError):
            parse_native(plan["commands"], "\n".join(lines[:i] + lines[i + 1 :]))
    i = next(i for i, s in enumerate(lines) if s.startswith("restart "))
    j = i + 1 if lines[i + 1].startswith("result ") else i - 1
    lines[i], lines[j] = lines[j], lines[i]
    assert parse_native(plan["commands"], "\n".join(lines)) == parse_native(
        plan["commands"], text
    )


@pytest.mark.parametrize(
    ("status", "count", "expected"),
    [
        ("OK", 0, ["False success", "Missing"]),
        ("ESRCH", 1, ["Unconfirmed"]),
        ("CONFLICT", 0, ["Unexpected rejection", "Missing"]),
    ],
)
def test_unresolved(status, count, expected):
    a = assess([[9, 1, "after"]], [{"before": 0, "count": count, "status": status}])
    assert [i["kind"] for i in a["issues"]] == expected


def test_transport_replays_two_native_streams(monkeypatch, tmp_path):
    native = saved("labels")

    def ssh(argv, **kwargs):
        mode = argv[-1].split(" print ")[1].split()[0]
        record = next(r for r in native["runs"] if r["policy"] == mode)
        return subprocess.CompletedProcess(
            argv,
            0,
            record["system"] + "\n" + record["build"] + "\n" + record["raw"],
            "",
        )

    monkeypatch.setattr(subprocess, "run", ssh)
    assert execute(native["plan"], "lab", "config") == native
    assert (
        main(
            [
                "compare",
                "--plan",
                str(ROOT / "examples/labels.json"),
                "--host",
                "lab",
                "--out",
                str(tmp_path),
            ]
        )
        == 0
    )
    assert json.loads((tmp_path / "comparison.json").read_text()) == native
    with pytest.raises(SystemExit):
        main(["compare"])


def test_loopback_api(monkeypatch):
    with pytest.raises(ValueError):
        server.make_server(0, "lab", container=True)
    with server.make_server(0) as s:
        task = threading.Thread(target=s.serve_forever, daemon=True)
        task.start()

        def request(path, p=None, origin=None):
            h = HTTPConnection(*s.server_address, timeout=10)
            hdr = {"Content-Type": "application/json"}
            if origin:
                hdr["Origin"] = origin
            h.request(
                "GET" if p is None else "POST",
                path,
                None if p is None else json.dumps(p),
                hdr,
            )
            r = h.getresponse()
            result = r.status, r.read()
            h.close()
            return result

        try:
            assert b"New experiment" in request("/")[1]
            assert request("/lab")[0] == 200
            assert request("/missing")[0] == 404
            assert request("/", origin="https://invalid.example")[0] == 403
            assert request("/compare", plan, "https://invalid.example")[0] == 403
            assert request("/compare", {})[0] == 422
            assert request("/compare", "x" * 5000)[0] == 422
            code, body = request("/compare", plan)
            assert code == 200 and json.loads(body)["runs"][0]["effects"] == 3

            def unavailable(*a):
                raise OSError()

            monkeypatch.setattr(server, "execute", unavailable)
            assert request("/compare", plan)[0] == 503
        finally:
            s.shutdown()
            task.join()


def test_codespace_forwarding_is_the_only_extra_host(monkeypatch):
    monkeypatch.setenv("CODESPACE_NAME", "judge")
    monkeypatch.setenv("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
    with server.make_server(0) as s:
        port = s.server_address[1]
        forwarded = f"judge-{port}.app.github.dev"
        assert server.codespace_address(port) == forwarded
        task = threading.Thread(target=s.serve_forever, daemon=True)
        task.start()

        def status(host, origin=None, body=None):
            h = HTTPConnection(*s.server_address, timeout=10)
            hdr = {"Host": host, "Content-Type": "application/json"}
            if origin:
                hdr["Origin"] = origin
            h.request(
                "GET" if body is None else "POST",
                "/" if body is None else "/compare",
                body,
                hdr,
            )
            code = h.getresponse().status
            h.close()
            return code

        try:
            assert status(forwarded) == 200
            assert status(forwarded, "https://" + forwarded) == 200
            assert status(f"localhost:{port}", "https://" + forwarded, "{}") == 422
            assert status("judge-1.app.github.dev") == 403
            assert status(forwarded, "https://invalid.example") == 403
        finally:
            s.shutdown()
            task.join()
    monkeypatch.delenv("CODESPACE_NAME")
    assert server.codespace_address(8000) is None


def test_server_entry(monkeypatch):
    def done(*a):
        raise KeyboardInterrupt

    monkeypatch.setattr(server.ThreadingHTTPServer, "serve_forever", done)
    assert main(["serve", "--port", "0"]) == 0

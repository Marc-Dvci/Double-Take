import json
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest

from doubletake import __main__ as app
from doubletake.capture import capture

RAW = app.RECORD.read_text()


def test_offline_exports(tmp_path):
    assert app.main(["demo", "--out", str(tmp_path)]) == 0
    assert app.main(["check", "--out", str(tmp_path)]) == 1
    root = ET.parse(tmp_path / "junit.xml").getroot()
    assert len(root.findall(".//failure")) == 57
    assert root.get("tests") == "150"
    assert (tmp_path / "session.txt").read_text() == RAW
    report = json.loads((tmp_path / "report.json").read_text())
    assert len(report["runs"]) == 150
    assert "/*DATA*/" not in (tmp_path / "index.html").read_text(encoding="utf-8")


def test_host_arguments(monkeypatch):
    def execute(argv, **opts):
        assert argv[-4:] == ["-F", "config", "lab", "sh"]
        assert b"/tmp/dt duck keyed after\n" in opts["input"]
        return subprocess.CompletedProcess(argv, 0, b"result", b"")

    monkeypatch.setattr(subprocess, "run", execute)
    assert capture([("main", ("duck", "keyed", "after"))], "lab", "config") == "result"
    with pytest.raises(ValueError):
        capture([], "-invalid")
    with pytest.raises(ValueError):
        capture([("bad name", ("duck", "keyed", "none"))], "lab")


def test_capture_failure(monkeypatch):
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess([], 1, b"", b"error"),
    )
    with pytest.raises(ValueError):
        capture([], "lab")


def test_cli_inconclusive(tmp_path, monkeypatch):
    monkeypatch.setattr(
        sys, "argv", ["dt", "check", "--session", str(tmp_path / "missing")]
    )
    assert app.cli() == 2


def test_cli_entrypoint(tmp_path, monkeypatch):
    import runpy

    monkeypatch.setattr(sys, "argv", ["dt", "demo", "--out", str(tmp_path)])
    monkeypatch.delitem(sys.modules, "doubletake.__main__", raising=False)
    with pytest.raises(SystemExit) as result:
        runpy.run_module("doubletake", run_name="__main__")
    assert result.value.code == 0


def test_replay_and_selection(tmp_path, monkeypatch):
    def recorded(cases, host, config):
        lines = RAW.split("CASE ")
        sections = [lines[0]]
        for g, case in cases:
            row = next(
                x for x in lines if x.startswith("main " + " ".join(case) + "\n")
            )
            sections.append("CASE " + g + " " + row[5:])
        return "".join(sections) + "COMPLETE\n"

    monkeypatch.setattr(app, "capture", recorded)
    args = ["--host", "lab", "--out", str(tmp_path)]
    assert app.main(["replay", "--trial", "4", *args]) == 1
    assert app.main(["explore", "--policy", "keyed", *args]) == 0
    assert app.main(["explore", "--cut", "after", *args]) == 1
    assert app.main(["record", *args]) == 0
    with pytest.raises(ValueError):
        app.main(["replay", "--trial", "0", *args])
    with pytest.raises(SystemExit):
        app.main(["explore"])
    monkeypatch.setattr(app, "capture", lambda *a: RAW)
    with pytest.raises(ValueError):
        app.main(["replay", "--trial", "4", *args])

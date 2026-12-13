"""Run with python -m doubletake --help."""

import argparse
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from .capture import benchmark, capture, catalogue, validate
from .evidence import analyze, logical, parse, require

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "evidence/qnx.txt"


def report(raw, out):
    data = analyze(parse(raw))
    out.mkdir(parents=True, exist_ok=True)
    (out / "session.txt").write_text(raw, encoding="ascii", newline="\n")
    runs = data["runs"]
    failures = sum(r["verdict"] != "pass" for r in runs)
    root = ET.Element(
        "testsuite", name="Double Take", tests=str(len(runs)), failures=str(failures)
    )
    for i, r in enumerate(runs):
        node = ET.SubElement(
            root,
            "testcase",
            classname=r["fixture"] + "." + r["policy"],
            name=f"{i + 1} {r['cut']}",
        )
        if r["verdict"] != "pass":
            ET.SubElement(
                node, "failure", message=r["verdict"]
            ).text = f"{r['effects']} effects. Replay trial {i + 1}"
    ET.ElementTree(root).write(
        out / "junit.xml", encoding="utf-8", xml_declaration=True
    )
    (out / "report.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    page = (ROOT / "web/index.html").read_text(encoding="utf-8")
    for marker, name in (("/*STYLE*/", "style.css"), ("/*SCRIPT*/", "console.js")):
        page = page.replace(marker, (ROOT / "web" / name).read_text(encoding="utf-8"))
    page = page.replace(
        "/*MACHINE*/", (ROOT / "web/machine.js").read_text(encoding="utf-8")
    )
    page = page.replace("/*DATA*/", json.dumps(data).replace("<", "\\u003c"))
    (out / "index.html").write_text(page, encoding="utf-8")
    print(
        f"{len(runs)} trials, {failures} violations, {len(data['pairs'])} ambiguous pairs. {out / 'index.html'}"
    )
    return int(bool(failures))


def main(args=None):
    p = argparse.ArgumentParser(description="Test recovery after QNX service loss")
    p.add_argument(
        "command",
        choices=[
            "demo",
            "check",
            "explore",
            "replay",
            "record",
            "serve",
            "compare",
            "matrix",
        ],
    )
    p.add_argument("--plan", type=Path)
    p.add_argument("--port", type=int, default=8000)
    p.add_argument(
        "--container",
        action="store_true",
        help="listen on all interfaces in a loopback-published container",
    )
    p.add_argument("--out", type=Path, default=Path("out"))
    p.add_argument("--session", type=Path, default=RECORD)
    p.add_argument("--host", help="SSH alias of the disposable QNX guest")
    p.add_argument("--config", type=Path, help="SSH config file")
    p.add_argument("--depth", type=int, default=2)
    p.add_argument("--trial", type=int)
    p.add_argument("--fixture", choices=["duck", "print"])
    p.add_argument("--policy", choices=["blind", "stop", "keyed"])
    p.add_argument("--cut", help="one schedule, e.g. after+before")
    a = p.parse_args(args)
    if a.command == "matrix":
        from .matrix import run_matrix

        return run_matrix(a.host, a.config, a.out)
    if a.command == "compare":
        from .workbench import batch

        if not a.plan:
            p.error("compare requires --plan")
        return batch(a.plan, a.out, a.host, a.config)
    if a.command == "serve":
        from .server import serve

        return serve(a.port, a.host, a.config, a.container)
    if a.command in ("demo", "check"):
        result = report(a.session.read_text(encoding="ascii"), a.out)
        return result if a.command == "check" else 0
    if not a.host:
        p.error("live commands require --host")
    if a.command == "replay":
        saved = parse(a.session.read_text(encoding="ascii"))
        require(
            a.trial and 1 <= a.trial <= len(saved["runs"]),
            "choose a valid --trial number",
        )
        original = saved["runs"][a.trial - 1]
        cases = [("replay", tuple(original[k] for k in ("fixture", "policy", "cut")))]
    elif a.command == "record":
        cases = [("main", x) for x in catalogue(3)] + list(benchmark(481, 20))
    elif a.cut:
        cases = [("main", validate((a.fixture or "duck", a.policy or "blind", a.cut)))]
    else:
        cases = [
            ("main", x)
            for x in catalogue(a.depth)
            if (not a.fixture or a.fixture == x[0])
            and (not a.policy or a.policy == x[1])
        ]
    raw = capture(cases, a.host, a.config)
    batch = parse(raw)
    require(
        [(r["group"], (r["fixture"], r["policy"], r["cut"])) for r in batch["runs"]]
        == cases,
        "schedule mismatch",
    )
    if a.command == "replay":
        require(logical(original) == logical(batch["runs"][0]), "replay diverged")
        print("Reproduced", original["verdict"], "on", batch["build"])
    result = report(raw, a.out)
    return result if a.command != "record" else 0


def cli():
    try:
        return main()
    except (OSError, EOFError, ValueError, subprocess.SubprocessError) as e:
        print("Inconclusive:", e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(cli())

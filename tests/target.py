"""Build the reference services and check a dedicated QNX 8.0 test guest."""

import argparse
import re
import subprocess
from pathlib import Path

from doubletake.__main__ import ROOT, report
from doubletake.capture import capture, catalogue
from doubletake.evidence import logical, parse, require
from doubletake.matrix import run_matrix, score


def check_waits(text, worker_tid):
    rows = [line.split() for line in text.splitlines() if line.strip()]
    (start,) = [r for r in rows if r[0] == "start"]
    director, client, first = start[1:4]
    (replacement,) = [r[1] for r in rows if r[0] == "restart"]
    require("stale step rejected" in text and first != replacement, "restart check")
    for service in (first, replacement):
        for caller, tid, peer in (
            (client, 1, service),
            (service, worker_tid, director),
        ):
            waits = [
                r
                for r in rows
                if r[:2] == [caller, str(tid)] and r[-2:] == ["REPLY", peer]
            ]
            require(len(waits) == 2, "wrong or missing REPLY edge")
    require(rows[-1] == ["end", "2"], "expected a duplicate")


def verify(args):
    require(
        re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.@-]*", args.host), "use an SSH alias"
    )
    require(ROOT == Path.cwd(), "start at the repository root")
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    options = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=20"]
    if args.config:
        options.extend(["-F", str(args.config)])

    def guest(command):
        return subprocess.check_output(
            ["ssh", *options, args.host, command], timeout=90, text=True
        )

    require(guest("uname -sr").startswith("QNX 8.0"), "wrong guest")
    build = ["make", "-B", "-C", "qnx", "../build/dt", "../build/dt-threaded"]
    if args.wsl:
        build = [
            "wsl.exe",
            "bash",
            "-c",
            "source ~/qnx800/qnxsdp-env.sh >/dev/null && " + " ".join(build),
        ]
    subprocess.run(build, check=True, timeout=120)
    subprocess.run(
        [
            "scp",
            "-O",
            *options,
            "build/dt",
            "build/dt-threaded",
            "qnx/manual.sh",
            "qnx/inspect-queue.sh",
            args.host + ":/tmp/",
        ],
        check=True,
        timeout=60,
    )
    guest("chmod +x /tmp/dt /tmp/dt-threaded")
    for mode, tid in (("default", 1), ("threaded", 2)):
        trace = guest("sh /tmp/manual.sh " + mode)
        (out / (mode + ".txt")).write_text(trace)
        check_waits(trace, tid)
    spool = guest("sh /tmp/inspect-queue.sh")
    (out / "spool.txt").write_text(spool)
    require(spool.count(".job") == 5 and spool.count("000001.job") == 1, "spool check")
    cases = [("main", c) for c in catalogue(4)]
    raw = capture(cases, args.host, args.config)
    report(raw, out / "depth4")
    expected = parse((ROOT / "evidence/depth4.txt").read_text())
    actual = parse(raw)
    require(
        [logical(t) for t in actual["runs"]] == [logical(t) for t in expected["runs"]],
        "changed recovery outcome",
    )
    require(run_matrix(args.host, args.config, out) == 0, "candidate failed")
    current = score((out / "matrix.txt").read_text())
    require(current["build"] == actual["build"], "target changed between suites")
    recorded = score((ROOT / "evidence/matrix.txt").read_text())
    for a, b in zip(current["trials"], recorded["trials"], strict=True):
        for x, y in zip(a["records"], b["records"], strict=True):
            require(
                all(x[k] == y[k] for k in ("before", "count", "status")),
                "changed matrix observation",
            )
    print(
        "Verified both worker layouts, spool files, 134 recovery trials and 96 matrix runs on",
        actual["system"],
        actual["build"],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--host",
        required=True,
        help="dedicated guest, replaces the Double Take binaries and scripts in /tmp",
    )
    parser.add_argument("--config", type=Path)
    parser.add_argument(
        "--wsl", action="store_true", help="build under WSL using ~/qnx800"
    )
    parser.add_argument(
        "--out", type=Path, default=Path("out/target"), help="new output directory"
    )
    verify(parser.parse_args())

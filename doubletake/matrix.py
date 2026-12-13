"""Explore the six legal interleavings of two requests and their retries."""

import itertools
import json
import re
import subprocess

from .evidence import require
from .workbench import args, assess, parse_native


def plans():
    for fixture, order, a, b in itertools.product(
        ("duck", "print"),
        sorted(set(itertools.permutations("AABB"))),
        ("before", "after"),
        ("before", "after"),
    ):
        commands = []
        for i, k in enumerate(order):
            key, payload, cut = (481, 1, a) if k == "A" else (482, 7, b)
            commands.append([key, payload, "none" if k in order[:i] else cut])
        yield {
            "fixture": fixture,
            "left": "last",
            "right": "keyed",
            "commands": commands,
        }


def score(raw):
    system, build, body = raw.split("\n", 2)
    require(
        system.startswith("QNX 8.0") and re.fullmatch(r"\d+ \d+ /tmp/dt", build),
        "invalid target",
    )
    require(body.endswith("COMPLETE\n"), "incomplete matrix")
    traces = body.removesuffix("COMPLETE\n").split("TRIAL ")
    require(len(traces) == 97 and traces[0] == "", "expected exactly 96 trials")
    results = []
    for i, plan in enumerate(plans()):
        for j, policy in enumerate(["last", "keyed"]):
            line, text = traces[1 + 2 * i + j].split("\n", 1)
            require(line == args(plan, policy), "matrix command mismatch")
            records = parse_native(plan["commands"], text)
            outcome = assess(plan["commands"], records)
            results.append({"plan": plan, "policy": policy, **outcome})
    return {"system": system, "build": build, "trials": results}


def run_matrix(host, config, out):
    require(
        host and re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.@-]*", host),
        "invalid SSH alias",
    )
    script = ["set -e", "uname -sr", "cksum /tmp/dt"]
    for p in plans():
        for policy in ("last", "keyed"):
            command = args(p, policy)
            script.extend(["echo TRIAL " + command, command])
    script.append("echo COMPLETE")
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20"]
    if config:
        cmd.extend(["-F", str(config)])
    run = subprocess.run(
        cmd + [host, "sh"],
        input=("\n".join(script) + "\n").encode(),
        timeout=300,
        capture_output=True,
        check=True,
    )
    require(not run.stderr.strip(), "target diagnostic received")
    raw = run.stdout.decode("ascii")
    results = score(raw)
    out.mkdir(parents=True, exist_ok=True)
    (out / "matrix.txt").write_text(raw, encoding="ascii", newline="\n")
    (out / "matrix.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    for mode in ("last", "keyed"):
        failures = sum(
            bool(t["issues"]) for t in results["trials"] if t["policy"] == mode
        )
        print(f"{mode}: {failures} violations in 48 trials")
    return int(bool(failures))

"""Run an ordered command stream against two isolated device instances."""

import json
import re
import subprocess
from collections import defaultdict, deque
from pathlib import Path

from .evidence import require
from .local import run_local

MODES = ("blind", "last", "keyed")


def validate_plan(plan):
    require(
        type(plan) is dict and set(plan) == {"fixture", "left", "right", "commands"},
        "expected fixture, left, right and commands",
    )
    require(plan["fixture"] in ("duck", "print"), "unknown device")
    require(
        plan["left"] in MODES
        and plan["right"] in MODES
        and plan["left"] != plan["right"],
        "choose two different policies",
    )
    commands = plan["commands"]
    require(type(commands) is list and 1 <= len(commands) <= 24, "use 1 to 24 commands")
    for row in commands:
        require(type(row) is list and len(row) == 3, "each command needs three fields")
        require(
            all(type(x) is int and 1 <= x <= 999999 for x in row[:2]),
            "IDs and payloads must be integers from 1 to 999999",
        )
        require(row[2] in ("none", "before", "after"), "unknown checkpoint")
    return plan


def args(plan, mode):
    validate_plan(plan)
    require(mode in MODES, "invalid policy")
    return " ".join(
        ["/tmp/dt", plan["fixture"], mode, "stream"]
        + [f"{i}:{p}:{k}" for i, p, k in plan["commands"]]
    )


def parse_native(commands, text):
    rows = deque(text.splitlines())

    def read(label, n):
        require(bool(rows), "incomplete trace")
        fields = rows.popleft().split()
        require(len(fields) == n + 1 and fields[0] == label, "expected " + label)
        return fields[1:]

    director, client, server, device, first = map(int, read("start", 5))
    ids = {director, client, server, device}
    require(
        first == commands[0][0] and len(ids) == 4 and min(ids) > 0,
        "bad target identities",
    )
    records = []
    observed = {}
    for seq, (key, payload, cut) in enumerate(commands, 1):
        require(
            read("command", 4) == [str(seq), str(key), str(payload), cut],
            "command drift",
        )
        initial = observed.get(key, 0)
        count = initial
        for gate in ("before", "after"):
            num, name, pid, value, stopped = read("gate", 5)
            require(
                (int(num), name, int(pid), int(stopped))
                == (seq, gate, server, int(cut == gate)),
                "gate drift",
            )
            require(
                count <= int(value) <= count + int(gate == "after"), "counter drift"
            )
            count = int(value)
            if cut == gate:
                break
        worker = server
        labels = ["result"]
        if cut != "none":
            labels.append("restart")
            if rows and rows[0].startswith("restart "):
                labels.reverse()
        for label in labels:
            if label == "restart":
                server = int(read(label, 1)[0])
                require(server > 0 and server not in ids, "invalid restart")
                ids.add(server)
            else:
                number, status, current = map(int, read(label, 3))
                require(number == seq and current == count, "result count mismatch")
                require(
                    status in ((0, 22) if cut == "none" else (3,)), "unexpected status"
                )
        records.append(
            dict(
                worker=worker,
                next=server,
                before=initial,
                count=count,
                status={0: "OK", 3: "ESRCH", 22: "CONFLICT"}[status],
            )
        )
        observed[key] = count
    for key, count in observed.items():
        require(
            list(map(int, read("observed", 2))) == [key, count], "final count mismatch"
        )
    require(
        read("end", 1) == [str(sum(observed.values()))] and not rows,
        "invalid end of stream",
    )
    return records


def assess(commands, records):
    """First submitted payload defines intent. Never infer a grant from a retry."""
    receipts = defaultdict(list)
    intent = {}
    confirmed = set()
    counts = defaultdict(int)
    issues = []
    for seq, ((key, payload, cut), row) in enumerate(
        zip(commands, records, strict=True), 1
    ):
        original = intent.setdefault(key, payload)
        require(
            row["before"] == counts[key]
            and counts[key] <= row["count"] <= counts[key] + int(cut != "before"),
            "inconsistent observer",
        )

        def flag(kind, seq=seq, key=key):
            issues.append({"id": key, "step": seq, "kind": kind})

        if row["count"] > counts[key]:
            if receipts[key]:
                flag("Duplicate")
            if original != payload:
                flag("Wrong payload")
            receipts[key].append(payload)
        counts[key] = row["count"]
        if row["status"] == "OK":
            if original != payload:
                flag("Conflict accepted")
            elif payload not in receipts[key]:
                flag("False success")
            else:
                confirmed.add(key)
        elif row["status"] == "CONFLICT" and original == payload:
            flag("Unexpected rejection")
    for key in intent:
        if not counts[key]:
            issues.append({"id": key, "step": None, "kind": "Missing"})
        elif key not in confirmed:
            issues.append({"id": key, "step": None, "kind": "Unconfirmed"})
    return {
        "records": records,
        "effects": sum(counts.values()),
        "confirmed": len(confirmed),
        "issues": issues,
    }


def execute(plan, host=None, config=None):
    validate_plan(plan)
    commands = plan["commands"]
    runs = []
    if host:
        require(
            re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.@-]*", host), "invalid SSH alias"
        )
    for mode in (plan["left"], plan["right"]):
        if host:
            ssh = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20"]
            if config:
                ssh += ["-F", str(config)]
            command = args(plan, mode)
            p = subprocess.run(
                ssh + [host, "set -e; uname -sr; cksum /tmp/dt; " + command],
                timeout=55,
                capture_output=True,
                text=True,
                check=True,
            )
            require(not p.stderr.strip(), "target diagnostic received")
            system, build, raw = p.stdout.split("\n", 2)
            require(
                system.startswith("QNX 8.0")
                and re.fullmatch(r"\d+ \d+ /tmp/dt", build),
                "invalid target",
            )
            records = parse_native(commands, raw)
        else:
            system, build = "Local processes", "Python host"
            records = run_local(commands, plan["fixture"], mode)
            raw = json.dumps(records, indent=2)
        runs.append(
            {
                "policy": mode,
                "system": system,
                "build": build,
                "raw": raw,
                **assess(commands, records),
            }
        )
    require(runs[0]["build"] == runs[1]["build"], "target changed between policies")
    return {"plan": plan, "runs": runs}


def batch(file, out, host=None, config=None):
    plan = json.loads(Path(file).read_text(encoding="utf-8"))
    data = execute(plan, host, config)
    out.mkdir(parents=True, exist_ok=True)
    (out / "comparison.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )
    for r in data["runs"]:
        print(
            r["system"],
            r["policy"],
            r["effects"],
            "effects,",
            len(r["issues"]),
            "issues",
        )
    return int(bool(data["runs"][1]["issues"]))

"""Parse the target's line protocol. Reject incomplete evidence before scoring."""

import itertools
import re
from collections import defaultdict, deque

from .capture import validate


def require(test, why):
    if not test:
        raise ValueError(why)


def verdict(effects, success):
    if effects > 1:
        return "duplicate"
    if effects == 0:
        return "false success" if success else "missing"
    return "pass" if success else "unconfirmed"


def trial(lines):
    header = lines.popleft().split()
    require(
        len(header) == 5
        and header[0] == "CASE"
        and re.fullmatch("[a-z0-9-]+", header[1]),
        "bad case",
    )
    group = header[1]
    fixture, policy, cut = validate(header[2:])
    events = []

    def take(name, n):
        row = lines.popleft().split()
        require(
            len(row) == n + 1
            and row[0] == name
            and all(x.isdecimal() or x in ("before", "after") for x in row[1:]),
            "expected " + name,
        )
        events.append(row)
        return row[1:]

    def ids(name, n):
        p = list(map(int, take(name, n)))
        require(min(p) > 0 and len(set(p)) == n, "invalid process ids")
        return p

    if cut == "concurrent":
        ids("queued", 3)
        count = int(take("end", 1)[0])
        require(0 <= count <= 2, "bad concurrent count")
        ok = True
    else:
        start = list(map(int, take("start", 5)))
        require(
            start[-1] == 481 and min(start) > 0 and len(set(start[:4])) == 4,
            "bad identities",
        )
        seen = set(start[:4])
        server = start[2]
        cuts = [] if cut == "none" else cut.split("+")
        if policy != "stop" or not cuts:
            cuts.append("none")
        count = 0
        for seq, target in enumerate(cuts, 1):
            for point in ("before", "after"):
                a, p, s, e, k = take("gate", 5)
                require(
                    (int(a), p, int(s), int(k))
                    == (seq, point, server, int(point == target)),
                    "gate drift",
                )
                require(count <= int(e) <= count + int(p == "after"), "device drift")
                count = int(e)
                if point == target:
                    break
            ok = target == "none"
            order = ["result"] if ok else ["result", "restart"]
            if lines[0].startswith("restart "):
                order.reverse()
            for item in order:
                if item == "result":
                    require(
                        list(map(int, take("result", 3)))
                        == [seq, 0 if ok else 3, count],
                        "inconsistent client result",
                    )
                else:
                    server = ids("restart", 1)[0]
                    require(server not in seen, "reused service id")
                    seen.add(server)
        if policy == "keyed":
            require(lines.popleft() == "conflict rejected", "no conflict check")
            events.append(["conflict", "rejected"])
        require(int(take("end", 1)[0]) == count, "inconsistent final count")
    return {
        "group": group,
        "fixture": fixture,
        "policy": policy,
        "cut": cut,
        "effects": count,
        "verdict": verdict(count, ok),
        "events": events,
    }


def parse(raw):
    lines = deque(raw.splitlines())
    try:
        system = lines.popleft()
        build = lines.popleft()
        require(re.fullmatch(r"QNX 8\.0[.0-9]* [a-zA-Z0-9_ ]+", system), "wrong target")
        require(
            re.fullmatch(r"[0-9]+ [0-9]+ /tmp/dt", build), "missing binary checksum"
        )
        runs = []
        while lines[0] != "COMPLETE":
            runs.append(trial(lines))
        require(len(lines) == 1 and runs, "invalid end of batch")
    except IndexError as e:
        raise ValueError("truncated evidence") from e
    return {"system": system, "build": build, "runs": runs}


def pairs(runs):
    """Match client-visible prefixes, independent of how each run ends."""
    groups = defaultdict(list)
    for i, r in enumerate(runs):
        if r["cut"] == "concurrent":
            continue
        history = []
        for event in r["events"]:
            if event[0] != "result":
                continue
            history.append(event[2])
            if event[2] != "0":
                key = (
                    r["group"],
                    r["fixture"],
                    r["policy"],
                    r["events"][0][-1],
                    tuple(history),
                )
                groups[key].append((i, int(event[3])))
    for key, entries in groups.items():
        for (i, a), (j, b) in itertools.combinations(entries, 2):
            if a != b:
                yield [i, j, len(key[-1])]


def minimize(runs):
    """Search measured subsequences, shortest first. Preserve the failure class."""
    index = defaultdict(dict)
    for i, r in enumerate(runs):
        index[(r["group"], r["fixture"], r["policy"], r["verdict"])].setdefault(
            r["cut"], i
        )
    for r in runs:
        best = None
        if r["verdict"] != "pass" and r["cut"] not in ("none", "concurrent"):
            table = index[(r["group"], r["fixture"], r["policy"], r["verdict"])]
            parts = r["cut"].split("+")
            for n in range(len(parts)):
                best = next(
                    (
                        table[x]
                        for seq in itertools.combinations(parts, n)
                        if (x := "+".join(seq) or "none") in table
                    ),
                    None,
                )
                if best is not None:
                    break
        yield best


def analyze(batch):
    runs = batch["runs"]
    return {**batch, "pairs": list(pairs(runs)), "shorter": list(minimize(runs))}


def logical(r):
    """Compare across launches, excluding process identities and notification order."""
    return (
        r["fixture"],
        r["policy"],
        r["cut"],
        r["verdict"],
        r["effects"],
        [(e[1], e[2], *e[4:]) for e in r["events"] if e[0] == "gate"],
        [e for e in r["events"] if e[0] == "result"],
    )

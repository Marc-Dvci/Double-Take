"""Run a bounded catalogue on an isolated guest over one SSH connection."""

import itertools
import random
import re
import subprocess

FIXTURES = ("duck", "print")
POLICIES = ("blind", "keyed", "stop")


def validate(case):
    fixture, policy, cut = case
    if fixture not in FIXTURES or policy not in POLICIES:
        raise ValueError("unknown fixture or policy")
    if policy == "stop" and cut == "concurrent":
        raise ValueError("the concurrent probe requires a retry policy")
    if cut not in ("concurrent", "none"):
        parts = cut.split("+")
        if len(parts) > (1 if policy == "stop" else 4) or any(
            x not in ("before", "after") for x in parts
        ):
            raise ValueError("invalid schedule")
    return case


def catalogue(depth=2):
    if not 1 <= depth <= 4:
        raise ValueError("depth must be 1..4")
    for fixture, policy in itertools.product(FIXTURES, POLICIES):
        yield fixture, policy, "none"
        if policy != "stop":
            yield fixture, policy, "concurrent"
        for n in range(1, 2 if policy == "stop" else depth + 1):
            for seq in itertools.product(("before", "after"), repeat=n):
                yield fixture, policy, "+".join(seq)


def benchmark(seed, rounds):
    rng = random.Random(seed)
    for i in range(rounds):
        for method in ("ordered", "random"):
            for cut in (
                ("after", "before")
                if method == "ordered"
                else rng.choices(["before", "after"], k=2)
            ):
                yield f"{method}-{i}", ("duck", "blind", cut)


def capture(cases, host, config=None):
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.@-]*", host):
        raise ValueError("use an SSH host alias")
    script = ["set -e", "uname -srmp", "cksum /tmp/dt"]
    for group, case in cases:
        args = " ".join(validate(case))
        if not re.fullmatch(r"[a-z0-9-]+", group):
            raise ValueError("invalid batch")
        script.extend([f"echo CASE {group} {args}", f"/tmp/dt {args}"])
    script.append("echo COMPLETE")
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20"]
    if config:
        cmd += ["-F", str(config)]
    cmd += [host, "sh"]
    data = subprocess.run(
        cmd,
        check=False,
        input=("\n".join(script) + "\n").encode(),
        capture_output=True,
        timeout=30 + 32 * len(cases),
    )
    if data.returncode or data.stderr.strip():
        raise ValueError(
            f"capture interrupted ({data.returncode}): "
            + (data.stdout[-500:] + data.stderr[-500:]).decode(errors="replace")
        )
    return data.stdout.decode("ascii")

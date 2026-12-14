"""Use a separate arithmetic oracle against the recorded QNX trials."""

import csv
import itertools
from collections import Counter, deque

import pytest
from hypothesis import given
from hypothesis import strategies as st

from doubletake.__main__ import RECORD, ROOT
from doubletake.capture import benchmark, catalogue, validate
from doubletake.evidence import analyze, logical, pairs, parse, trial, verdict
from tests.target import check_waits

raw = RECORD.read_text()
data = analyze(parse(raw))
runs = data["runs"]
deep = parse((ROOT / "evidence/depth4.txt").read_text())["runs"]
with (ROOT / "tests/contracts.csv").open() as f:
    contracts = list(csv.DictReader(f))


@pytest.mark.parametrize("fixture", ["duck", "print"])
@pytest.mark.parametrize(
    "case", contracts, ids=[c["policy"] + "-" + c["cut"] for c in contracts]
)
def test_predeclared_contract(fixture, case):
    [r] = [
        x
        for x in runs
        if x["group"] == "main"
        and x["fixture"] == fixture
        and x["policy"] == case["policy"]
        and x["cut"] == case["cut"]
    ]
    assert (r["effects"], r["verdict"]) == (int(case["effects"]), case["outcome"])


def test_deeper_session_matches_independent_effect_oracle():
    assert len(deep) == 134
    assert Counter((r["policy"], r["verdict"]) for r in deep) == {
        ("blind", "pass"): 10,
        ("blind", "duplicate"): 54,
        ("keyed", "pass"): 64,
        ("stop", "pass"): 2,
        ("stop", "missing"): 2,
        ("stop", "unconfirmed"): 2,
    }
    assert len({(r["fixture"], r["policy"], r["cut"]) for r in deep}) == 134
    for r in deep:
        if r["policy"] == "keyed":
            expected = 1
        elif r["policy"] == "stop":
            expected = int(r["cut"] != "before")
        elif r["cut"] == "concurrent":
            expected = 2
        else:
            expected = 1 + r["cut"].count("after")
        assert expected == r["effects"]
    assert sum(r["verdict"] == "pass" and r["policy"] == "keyed" for r in deep) == 64


def test_repeated_launches_match():
    assert {logical(r)[0:5] for r in runs} <= {logical(r)[0:5] for r in deep}
    for r in runs:
        assert any(logical(r) == logical(x) for x in deep)
    assert len({r["events"][0][1] for r in runs}) == len(runs)


def test_catalogue_and_seed():
    assert [(r["group"], (r["fixture"], r["policy"], r["cut"])) for r in runs] == [
        ("main", c) for c in catalogue(3)
    ] + list(benchmark(481, 20))
    assert Counter((r["policy"], r["verdict"]) for r in runs[:70]) == {
        ("blind", "pass"): 8,
        ("blind", "duplicate"): 24,
        ("keyed", "pass"): 32,
        ("stop", "pass"): 2,
        ("stop", "missing"): 2,
        ("stop", "unconfirmed"): 2,
    }
    assert (
        sum(
            r["verdict"] == "duplicate" for r in runs if r["group"].startswith("random")
        )
        == 9
    )


def test_ambiguous_pairs_by_brute_force():
    expected = []
    for i, j in itertools.combinations(range(len(runs)), 2):
        a, b = runs[i], runs[j]
        if any(a[k] != b[k] for k in ("fixture", "policy", "group")):
            continue

        def results(r):
            return [e for e in r["events"] if e[0] == "result"]

        for n, (x, y) in enumerate(zip(results(a), results(b), strict=False), 1):
            if x[2] != y[2] or x[2] == "0":
                break
            if x[3] != y[3]:
                expected.append([i, j, n])
    assert sorted(data["pairs"]) == expected
    assert len(expected) == 429
    assert [2, 3, 1] in expected
    assert not list(pairs([runs[2], runs[2]]))


def test_reductions_preserve_failure_and_are_shortest():
    assert sum(i is not None for i in data["shorter"]) == 20
    for i, j in enumerate(data["shorter"]):
        if j is not None:
            a, b = runs[i], runs[j]
            assert a["verdict"] == b["verdict"] == "duplicate"
            assert b["cut"] == "after" and "after" in a["cut"].split("+")
            assert (a["fixture"], a["policy"]) == (b["fixture"], b["policy"])


def test_kernel_markers():
    lines = (ROOT / "evidence/kernel.txt").read_text().splitlines()
    markers = [e for e in lines if "EVENT:481" in e]
    assert [int(e.split("d1:")[1], 16) for e in markers] == [2, 3, 2, 3]
    assert all("d0:0x000001e1" in e for e in markers)
    assert "PROCCREATE" in lines[4] and "ppid:299026" in lines[4]


def test_faulty_counter_and_inconsistent_observer():
    rows = (ROOT / "evidence/faulty.txt").read_text().splitlines()
    missing = deque(["CASE control duck blind none", *rows[:5]])
    assert trial(missing)["verdict"] == "false success"
    retract = deque(["CASE control print blind none", *rows[5:]])
    with pytest.raises(ValueError, match="inconsistent client result"):
        trial(retract)


def test_notification_order_is_independent_of_client_observation():
    lines = raw.splitlines()
    i = next(i for i, row in enumerate(lines) if row.startswith("restart "))
    j = i - 1 if lines[i - 1].startswith("result ") else i + 1
    lines[i], lines[j] = lines[j], lines[i]
    changed = parse("\n".join(lines))
    assert [logical(r) for r in changed["runs"]] == [logical(r) for r in runs]


@pytest.mark.parametrize(("name", "tid"), [("manual", 1), ("threaded", 2)])
def test_manual_blocking_chain(name, tid):
    text = (ROOT / f"evidence/{name}.txt").read_text()
    check_waits(text, tid)
    with pytest.raises(ValueError, match="REPLY"):
        check_waits(text, 3 - tid)


def test_observed_job_files():
    head, blind, keyed = (ROOT / "evidence/spool.txt").read_text().split("Policy ")
    assert head.startswith("QNX 8.0")
    for run, n in [(blind, 2), (keyed, 1)]:
        rows = run.splitlines()
        paths = []
        for i, line in enumerate(rows):
            if line.endswith(".job"):
                checksum, size, path = line.split()
                assert checksum == "2867692864" and size == "8"
                assert rows[i + 1].split() == ["481", "1"]
                paths.append(path)
        assert len(paths) == 1 + n and len(set(paths)) == n and paths[0] == paths[1]
        assert rows[-1] == f"end {n}"


@given(st.integers(0, len(raw) - len("COMPLETE") - 1))
def test_truncated_batch_is_inconclusive(n):
    with pytest.raises(ValueError):
        parse(raw[:n])


@given(st.integers(0, 20), st.booleans())
def test_pass_requires_exactly_one_and_ack(count, ok):
    assert (verdict(count, ok) == "pass") == (count == 1 and ok)


@pytest.mark.parametrize(
    "old,new",
    [
        ("gate 1 before", "gate 3 before"),
        ("end 1", "end 0"),
        ("result 1 3", "result 1 0"),
        ("conflict rejected", "conflict accepted"),
        ("CASE main duck blind", "CASE main goose blind"),
        ("gate 1 after", "gate 1 before"),
        ("restart ", "lost "),
        (" 481\n", " 480\n"),
        ("QNX 8.0", "QNX 7.1"),
        ("COMPLETE", "COMPLETE\nextra"),
        (" 0 0\n", " 1 0\n"),
        ("queued ", "queued 0 "),
        (" /tmp/dt", " /tmp/other"),
    ],
)
def test_corrupt_evidence(old, new):
    with pytest.raises(ValueError):
        parse(raw.replace(old, new, 1))


@pytest.mark.parametrize(
    "cut",
    [
        "",
        "after+",
        "after+before+before+after+after",
        "invalid",
        "manual",
        "none+after",
    ],
)
def test_invalid_cut(cut):
    with pytest.raises(ValueError):
        validate(("duck", "blind", cut))


def test_stop_has_no_retry():
    with pytest.raises(ValueError):
        validate(("duck", "stop", "before+after"))
    with pytest.raises(ValueError):
        list(catalogue(5))

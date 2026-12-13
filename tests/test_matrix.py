import subprocess
from itertools import groupby

import pytest

from doubletake.__main__ import ROOT, main
from doubletake.matrix import score

raw = (ROOT / "evidence/matrix.txt").read_text()


def test_full_interleaving_matrix():
    trials = score(raw)["trials"]
    assert len(trials) == 96
    for fixture, group in groupby(trials, lambda r: r["plan"]["fixture"]):
        rows = list(group)
        assert fixture in {"duck", "print"}
        assert len(rows) == 48
        assert sum(bool(t["issues"]) for t in rows[::2]) == 8
        assert all(not t["issues"] for t in rows[1::2])
        for t in rows:
            history = []
            for key, _, cut in t["plan"]["commands"]:
                if cut == "before":
                    continue
                known = history[-1:] if t["policy"] == "last" else history
                if key not in known:
                    history.append(key)
            assert t["effects"] == len(history)


def test_reject_incomplete_matrix():
    for altered in [
        raw[:-30],
        raw.replace("TRIAL ", "", 1),
        raw.replace("stream ", "stream 1:2:none ", 1),
    ]:
        with pytest.raises(ValueError):
            score(altered)


def test_matrix_script_matches_target(monkeypatch, tmp_path):
    def transport(argv, **opts):
        lines = opts["input"].decode().splitlines()
        assert lines[4:-1:2] == [
            x[6:] for x in raw.splitlines() if x.startswith("TRIAL ")
        ]
        return subprocess.CompletedProcess(argv, 0, raw.encode(), b"")

    monkeypatch.setattr(subprocess, "run", transport)
    assert (
        main(["matrix", "--host", "lab", "--config", "config", "--out", str(tmp_path)])
        == 0
    )
    assert (tmp_path / "matrix.txt").read_text() == raw

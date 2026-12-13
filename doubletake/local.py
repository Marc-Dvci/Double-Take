"""Local comparison backend. Spawn a real worker and read its files independently."""

import multiprocessing as mp
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from .evidence import require


def entries(root, fixture):
    if fixture == "print":
        return [
            tuple(map(int, f.read_text().split())) for f in sorted(root.glob("*.job"))
        ]
    with closing(sqlite3.connect(root / "chute.db")) as db:
        return db.execute("SELECT id, payload FROM chute ORDER BY rowid").fetchall()


def worker(link, root, fixture, policy):
    with link:
        while cmd := link.recv():
            key, payload, cut = cmd
            if cut == "before":
                os._exit(41)
            ledger = entries(root, fixture)
            cache = (
                ledger[-1:] if policy == "last" else ledger if policy == "keyed" else []
            )
            prior = dict(cache).get(key)
            if prior is None:
                if fixture == "print":
                    with (root / f"{len(ledger):02d}.job").open("x") as f:
                        f.write(f"{key} {payload}")
                else:
                    with closing(sqlite3.connect(root / "chute.db")) as db, db:
                        db.execute("INSERT INTO chute VALUES (?,?)", (key, payload))
            if cut == "after":
                os._exit(42)
            link.send("OK" if prior in (None, payload) else "CONFLICT")


def run_local(commands, fixture, policy):
    ctx = mp.get_context("spawn")
    with TemporaryDirectory() as folder:
        root = Path(folder)
        if fixture == "duck":
            db = sqlite3.connect(root / "chute.db")
            db.execute("CREATE TABLE chute(id INTEGER,payload INTEGER)")
            db.close()

        def launch():
            a, b = ctx.Pipe()
            p = ctx.Process(target=worker, args=(b, root, fixture, policy))
            p.start()
            b.close()
            return p, a

        def count(k):
            return sum(i == k for i, _ in entries(root, fixture))

        proc, link = launch()
        result = []
        try:
            for cmd in commands:
                key, _, cut = cmd
                pid = proc.pid
                before = count(key)
                link.send(cmd)
                if cut == "none":
                    require(link.poll(5), "worker stalled")
                    status = link.recv()
                else:
                    proc.join(5)
                    require(
                        proc.exitcode == (41 if cut == "before" else 42),
                        "unexpected worker exit",
                    )
                    status = "NO REPLY"
                    link.close()
                    proc, link = launch()
                result.append(
                    {
                        "worker": pid,
                        "next": proc.pid,
                        "before": before,
                        "count": count(key),
                        "status": status,
                    }
                )
            link.send(None)
            proc.join(5)
            require(proc.exitcode == 0, "worker shutdown failed")
            return result
        finally:
            link.close()
            if proc.is_alive():
                proc.terminate()
                proc.join(5)

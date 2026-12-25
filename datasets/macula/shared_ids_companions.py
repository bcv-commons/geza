"""The two tables of shared ids that rest on share-alike layers. In bcv-commons/shared-ids up to v0.4, in numbered-trees-layers from v0.4 on.

- greek_constituents: the group id of each clause part of referent-counts (its clause parts are argument-roles', which reads UBS senses and GLAUx)
- tanakh_added: ids for subjects and objects inside the verb (tanakh-clause-scheme's `added`)

The ids are made as build_shared_ids makes its own. No published id changes: the build stops if a row is not the last release's, or if an id
of our own here is also given to something else in shared-ids.
"""
from __future__ import annotations

import collections
import sqlite3
from pathlib import Path

import pyarrow.parquet as pq

from macula import build_shared_ids as ids

GREEK_CONS = ids.D / "referent-counts-v0.3/data/constituents.parquet"
WORDLESS = {"s": 6, "o": 7}


def greek_constituents(c: ids.Cuts) -> list[dict]:
    ids.greek_lines(c)                                      # the clause lines take their levels first
    q = pq.read_table(GREEK_CONS, columns=["clause_key", "ord", "role", "first", "last"]).to_pylist()
    claims = [(c.part(r["first"], r["last"], r["role"]), *c.between(r["first"], r["last"])) for r in q]
    return [{"line": r["clause_key"], "ord": r["ord"], "id": i, "id_basis": b} for r, (i, b) in zip(q, c.settle(claims))]


def tanakh_added(c: ids.Cuts) -> list[dict]:
    verb = {k for (k,) in sqlite3.connect(f"file:{ids.HERE / 'trees-macula.db'}?mode=ro", uri=True).execute(
        "select key from words where corpus='hbo' and class='verb'")}
    rows, seen = [], set()
    for r in pq.read_table(ids.SCHEME / "added.parquet", columns=["clause", "verb", "role"]).to_pylist():
        w = ids.bare(r["verb"])[:11]
        part = next((c.leaves[k]["start"] for k in c.word[w] if c.leaves[k]["start"] in verb), None)
        i = f"{c.t}{part}000{WORDLESS[r['role']]}" if part and r["role"] in WORDLESS else None
        why = "no role" if r["role"] not in WORDLESS else "no verb part" if not part else "same verb and role twice" if i in seen else ""
        seen.add(i)
        rows.append({"clause": r["clause"], "verb": "1" + w, "role": r["role"], "id": None if why else i, "no_id": why or None})
    return rows


def build(out: Path, before: Path, shared: Path) -> dict:
    """before: the folder that holds the two tables as published last. shared: the shared-ids release that goes with them"""
    made = {"greek_constituents": greek_constituents(ids.Cuts(ids.nodes("grc"))), "tanakh_added": tanakh_added(ids.Cuts(ids.nodes("hbo")))}
    for name, rows in made.items():
        ids.write(out / f"{name}.parquet", rows)
        if not pq.read_table(out / f"{name}.parquet").equals(pq.read_table(before / f"{name}.parquet")):
            raise SystemExit(f"{name}: not the rows of the last release")
    own = {r["id"] for r in made["greek_constituents"] if r["id_basis"] == "own"}
    for f in ("greek_lines", "greek_tree"):
        t = pq.read_table(shared / f"groups/{f}.parquet", columns=["id", "id_basis"]).to_pylist()
        if both := own & {r["id"] for r in t if r["id_basis"].startswith("own")}:
            raise SystemExit(f"{len(both)} ids stand here and in shared-ids {f}, e.g. {min(both)}")
    g, t = collections.Counter(r["id_basis"] for r in made["greek_constituents"]), collections.Counter(r["no_id"] or "id" for r in made["tanakh_added"])
    return {"greek_constituents": dict(g), "tanakh_added": dict(t)}

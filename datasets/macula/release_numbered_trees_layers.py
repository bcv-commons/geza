"""Package bcv-commons/numbered-trees-layers: our share-alike layers as numbers on the ids of the numbered trees. Nothing is uploaded.

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.release_numbered_trees_layers --version v0.1 --out DIR --trees TREES --shared-ids IDS [--allow-dirty]

TREES is a packaged numbered-trees release, IDS a packaged shared-ids release. v0.1 holds the clause parts (role, head, preposition, the clause
they belong to) and the clauses with their mood, for the Greek New Testament and the Tanakh, from the pinned releases below. Numbers only.
"""
from __future__ import annotations

import argparse
import bisect
import collections
import datetime
import hashlib
import json
import re
import subprocess
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from macula import release_guard
from macula import source_feature_pack as pack
from macula.numbered_tree import numbers as N
from macula.numbered_tree import registry

ROOT = Path(__file__).resolve().parents[2]
D = Path(__file__).resolve().parent / "data"
CARD = Path(__file__).with_name("numbered_trees_layers_card.md")
COUNTS = D / "referent-counts-v0.3/data"                    # the published clause parts of the Greek New Testament (clause_key, ord): a check
USED = ("tanakh-clause-scheme", "clause-extras", "argument-roles", "clause-columns", "greek-nt-clause-layout")
ROLE = {"v": 1, "s": 2, "o": 3, "o2": 4, "io": 5, "p": 6, "adv": 7, "pp": 7}
MOOD = {name: k for k, (name, _) in N.CLAUSE_MOOD.items()}
MOOD_HEBREW = {"הַגָּדָה": 1, "צִוּוּי": 2, "שְׁאֵלָה": 3, "תְּנַאי": 4, "אִי מְצִיאוּת": 5, None: 0}      # the clause scheme's names for clause-extras' values
PARTS, CLAUSES = ("id", "of clause", "ord", "role", "head", "first", "last", "prep", "class", "tree"), ("id", "first", "last", "clause mood", "tree")
PREFIX = (40, 50, 51, 52)                                   # article, preposition, joining word, particle: not what a Hebrew word stands on


class Tree:
    """A numbered tree: its words in order, and for a set of words the outermost group that has exactly them."""

    def __init__(self, folder: Path):
        w = pq.read_table(folder / "words.parquet", columns=["1", "3", "6", "7", "8", "9"]).to_pydict()
        g = pq.read_table(folder / "groups.parquet", columns=["1", "3", "9", "22"]).to_pydict()
        self.role = {**dict(zip(w["1"], w["9"])), **dict(zip(g["1"], g["9"]))}
        self.head = {**{i: i for i in w["1"]}, **dict(zip(g["1"], g["22"]))}
        up = dict(zip(g["1"], g["3"]))
        self.words = sorted(w["1"])
        self.cls, self.lex = dict(zip(w["1"], w["8"])), dict(zip(w["1"], zip(w["6"], w["7"])))
        self.groups = set(up)
        cover = collections.defaultdict(list)
        for i, p in zip(w["1"], w["3"]):
            while p:
                cover[p].append(i)
                p = up[p]
        self.by = {}
        for i, ws in list(cover.items()):
            k = frozenset(ws)
            if k not in self.by or frozenset(cover.get(up[i], ())) != k:        # of several groups on the same words, the one whose parent has more
                self.by[k] = i

    def at(self, words) -> int:
        words = list(words)
        return words[0] if len(words) == 1 else self.by.get(frozenset(words), 0)

    def against(self, fig: dict, t: int, role: int, head: int) -> None:
        """Counts how a clause part's role and head stand to the tree's on the same words."""
        if t:
            mine = self.role[t]
            fig["role"]["the same in the tree" if mine == role else "the tree has no role there" if not mine else "another role in the tree"] += 1
            fig["head"]["the same in the tree" if self.head[t] == head else "another head in the tree"] += 1

    def between(self, lo: int, hi: int) -> list:
        return self.words[bisect.bisect_left(self.words, lo):bisect.bisect_right(self.words, hi)]


def write(path: Path, fields: tuple, rows: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.table({str(registry.BY_NAME[f]): pa.array([r[i] for r in rows], pa.int64()) for i, f in enumerate(fields)}), path, compression="zstd")


def greek(out: Path, tree: Tree, ids: Path) -> dict:
    g = lambda name, tab: pq.read_table(pack.REL[name][2] / "data" / f"{tab}.parquet").to_pylist()      # noqa: E731
    w = lambda k: int("2" + k)                                                                          # noqa: E731
    cc, mood = {r["clause_key"]: r for r in g("clause-columns", "greek-nt")}, {r["clause_key"]: r["mood"] for r in g("clause-extras", "greek-nt")}
    by = collections.defaultdict(list)
    for r in g("argument-roles", "greek-nt"):
        by[r["clause_key"]].append(r)
    line = {r["line"]: int(r["id"]) for r in pq.read_table(ids / "groups/greek_lines.parquet").to_pylist()}
    part = {(r["line"], r["ord"]): int(r["id"]) for r in pq.read_table(ids / "groups/greek_constituents.parquet").to_pylist()}
    rows, said, fig, cmp = [], [], collections.Counter(), {"role": collections.Counter(), "head": collections.Counter()}
    for k in cc:                                            # the clause parts as source_feature_pack.greek_route lists them: the same `ord`
        items = [(r["head"] or min(r["words"].split()), r) for r in by.get(k, [])]
        if cc[k].get("verb"):
            items.append((cc[k]["verb"], None))
        for o, (h, r) in enumerate(sorted(items, key=lambda x: min(x[1]["words"].split()) if x[1] else x[0]), 1):
            ws = r["words"].split() if r else [h]
            role = r["relation"] if r else "v"
            said.append((k, o, role, h, min(ws), max(ws)))
            t = tree.at(w(x) for x in ws)
            fig["with a word or group of the tree" if t else "no word or group of the tree has exactly these words"] += 1
            rows.append((part[k, o], line[k], o, ROLE[role], w(h), w(min(ws)), w(max(ws)), w(r["prep"]) if r and r["prep"] else 0, tree.cls[w(h)], t))
            tree.against(cmp, t, ROLE[role], w(h))
    was = pq.read_table(COUNTS / "constituents.parquet", columns=["clause_key", "ord", "role", "head", "first", "last"]).to_pylist()
    if sorted(said) != sorted((r["clause_key"], r["ord"], r["role"], r["head"], r["first"], r["last"]) for r in was):
        raise SystemExit("the Greek clause parts are not those of referent-counts v0.3: the ids of shared-ids would not fit")
    write(out / "greek-nt/clause_parts.parquet", PARTS, rows)
    crow, cfig = [], collections.Counter()
    for L in pq.read_table(pack.REL["greek-nt-clause-layout"][2] / "data/clauses.parquet", columns=["first", "words"]).to_pylist():
        k, ws = L["first"], [w(x) for x in L["words"]]
        t = line[k] if line[k] in tree.groups else tree.at(ws)
        cfig["with a group of the tree" if t else "a line of our own: no group of the tree has exactly these words"] += 1
        crow.append((line[k], min(ws), max(ws), MOOD.get(mood.get(k), 0), t))
    write(out / "greek-nt/clauses.parquet", CLAUSES, crow)
    return {"clause parts": len(rows), "clause parts by role": dict(collections.Counter(r[3] for r in rows)), "clause parts against the tree": dict(fig),
            "with a preposition": sum(bool(r[7]) for r in rows), "role and head against the tree": {k: dict(v) for k, v in cmp.items()},
            "clauses": len(crow), "clauses against the tree": dict(cfig),
            "clauses by mood": dict(collections.Counter(r[3] for r in crow))}


def tanakh(out: Path, tree: Tree, ids: Path) -> dict:
    S = pack.REL["tanakh-clause-scheme"][2] / "data"
    span = {int(r["id"]): (int(r["first"]), int(r["last"])) for r in pq.read_table(ids / "groups/tanakh_nodes.parquet", columns=["id", "first", "last"]).to_pylist()}
    cid = {r["clause"]: int(r["id"]) for r in pq.read_table(ids / "groups/tanakh_clauses.parquet").to_pylist()}
    pid = {(r["clause"], r["ord"]): int(r["id"]) for r in pq.read_table(ids / "groups/tanakh_constituents.parquet").to_pylist()}
    word = lambda k, d: int("1" + k.split(":")[1] + d)                                                  # noqa: E731
    of = lambda a, b: tree.between(word(a, "0"), word(b, "9"))                                          # noqa: E731  the parts of the words a..b
    rows, fig, how, cmp = [], collections.Counter(), collections.Counter(), {"role": collections.Counter(), "head": collections.Counter()}
    for r in pq.read_table(S / "constituents.parquet", columns=["clause", "ord", "role", "head", "first", "last", "prep"]).to_pylist():
        i = pid[r["clause"], r["ord"]]
        ws = tree.between(*span[i]) if i in span else of(r["first"], r["last"])
        how["the words of MACULA's node" if i in span else "the words from first to last (an id of our own)"] += 1
        inside = set(ws)
        mine = [p for p in of(r["head"], r["head"]) if p in inside] or of(r["head"], r["head"])
        if not mine or not ws:
            raise SystemExit(f"no word of the tree for {r['clause']} part {r['ord']}")
        head = next((p for p in mine if tree.cls[p] not in PREFIX), mine[0])
        prep = 0
        if r["prep"]:
            m = re.fullmatch(r"(\d+)([a-z]?)", r["prep"].rsplit(":", 1)[1])
            want = (int(m[1]), ord(m[2]) - 96 if m[2] else 0) if m else None
            prep = next((p for p in ws if tree.cls[p] == 50 and tree.lex[p] == want), 0) or next((p for p in ws if tree.cls[p] == 50 and want and tree.lex[p][0] == want[0]), 0)
            fig["with a preposition" if prep else "a preposition by name, not found among the words"] += 1
        t = tree.at(ws)
        fig["with a word or group of the tree" if t else "no word or group of the tree has exactly these words"] += 1
        rows.append((i, cid[r["clause"]], r["ord"], ROLE[r["role"]], head, ws[0], ws[-1], prep, tree.cls[head], t))
        tree.against(cmp, t, ROLE[r["role"]], head)
    write(out / "tanakh/clause_parts.parquet", PARTS, rows)
    seg = collections.defaultdict(list)
    for s in pq.read_table(S / "segments.parquet").to_pylist():
        vs = f"{pack_book(s['book']):02d}{s['chapter']:03d}{s['verse']:03d}"
        seg[s["clause"]] += [int(f"1{vs}{s['first_w']:03d}0"), int(f"1{vs}{s['last_w']:03d}9")]
    crow, cfig = [], collections.Counter()
    for r in pq.read_table(S / "clauses.parquet", columns=["clause", "mood"]).to_pylist():
        i = cid[r["clause"]]
        ws = tree.between(*span[i]) if i in span else tree.between(min(seg[r["clause"]]), max(seg[r["clause"]]))
        t = i if i in tree.groups else tree.at(ws)
        cfig["a group of the tree (the same id)" if t == i else "another group of the tree" if t else "a clause of our own: no group of the tree has exactly these words"] += 1
        crow.append((i, ws[0], ws[-1], MOOD_HEBREW[r["mood"]], t))
    write(out / "tanakh/clauses.parquet", CLAUSES, crow)
    return {"clause parts": len(rows), "clause parts by role": dict(collections.Counter(r[3] for r in rows)), "clause parts against the tree": dict(fig),
            "the words of a clause part": dict(how), "role and head against the tree": {k: dict(v) for k, v in cmp.items()},
            "clauses": len(crow), "clauses against the tree": dict(cfig),
            "clauses by mood": dict(collections.Counter(r[3] for r in crow))}


def pack_book(code: str) -> int:
    from macula.build_shared_ids import bb_book
    return bb_book(code)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--trees", type=Path, required=True, help="a packaged numbered-trees release")
    ap.add_argument("--shared-ids", type=Path, required=True, help="a packaged shared-ids release")
    ap.add_argument("--allow-dirty", action="store_true")
    a = ap.parse_args()
    release_guard.check(a)
    if a.out.exists():
        raise SystemExit(f"{a.out} exists")
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--", "datasets/macula"], cwd=ROOT, text=True).strip()
    if dirty and not a.allow_dirty:
        raise SystemExit(f"uncommitted changes in datasets/macula:\n{dirty}")
    code = subprocess.check_output(["git", "log", "-1", "--format=%h"], cwd=ROOT, text=True).strip() + ("+uncommitted" if dirty else "")
    trees, shared = json.loads((a.trees / "build.json").read_text()), json.loads((a.shared_ids / "build.json").read_text())
    if trees.get("dataset") != "bcv-commons/numbered-trees" or shared.get("dataset") != "bcv-commons/shared-ids":
        raise SystemExit("--trees must be a numbered-trees release and --shared-ids a shared-ids release")
    a.out.mkdir(parents=True)
    fig = {"greek": greek(a.out, Tree(a.trees / "greek-nt"), a.shared_ids), "tanakh": tanakh(a.out, Tree(a.trees / "tanakh"), a.shared_ids)}
    (a.out / "numbers").mkdir()
    registry.write_names(a.out / "numbers/names.en.tsv")
    names = (a.out / "numbers/names.en.tsv").read_text()
    (a.out / "numbers/numbers.tsv").write_text("".join("\t".join(l.split("\t")[:3]) + "\n" for l in names.splitlines()))
    (a.out / "numbers/fields.tsv").write_text("field\ttable\n" + "".join(f"{k}\t{kind}\n" for k, (_, kind, _) in sorted(registry.FIELD.items())))
    pins = {k: f"{pack.REL[k][0]} {pack.REL[k][1]}" for k in USED}
    build = {"dataset": "bcv-commons/numbered-trees-layers", "version": a.version, "built": datetime.date.today().isoformat(), "code": code,
             "inputs": {"numbered-trees": trees["version"], "shared-ids": shared["version"], "referent-counts (a check)": "v0.3 9b49ab8a", **pins}, "figures": fig}
    (a.out / "build.json").write_text(json.dumps(build, indent=1, ensure_ascii=False) + "\n")
    g, t = fig["greek"], fig["tanakh"]
    yes, no = "with a word or group of the tree", "no word or group of the tree has exactly these words"
    card = CARD.read_text()
    for k, v in {"VERSION": a.version, "DATE": build["built"], "CODE": code, "TREES": trees["version"], "SHARED": shared["version"],
                 "PINS": ", ".join(f"{k} {v}" for k, v in pins.items()),
                 "G_P": g["clause parts"], "T_P": t["clause parts"], "G_C": g["clauses"], "T_C": t["clauses"],
                 "G_PT": g["clause parts against the tree"].get(yes, 0), "G_PN": g["clause parts against the tree"].get(no, 0),
                 "T_PT": t["clause parts against the tree"].get(yes, 0), "T_PN": t["clause parts against the tree"].get(no, 0),
                 "G_PREP": g["with a preposition"], "T_PREP": t["clause parts against the tree"].get("with a preposition", 0),
                 "T_NOPREP": t["clause parts against the tree"].get("a preposition by name, not found among the words", 0),
                 "T_OWN": t["the words of a clause part"].get("the words from first to last (an id of our own)", 0),
                 "G_CT": g["clauses against the tree"].get("with a group of the tree", 0), "G_CN": g["clauses"] - g["clauses against the tree"].get("with a group of the tree", 0),
                 "T_CT": t["clauses against the tree"].get("a group of the tree (the same id)", 0) + t["clauses against the tree"].get("another group of the tree", 0),
                 "T_CN": t["clauses against the tree"].get("a clause of our own: no group of the tree has exactly these words", 0),
                 "G_DIR": g["clauses by mood"].get(2, 0), "T_DIR": t["clauses by mood"].get(2, 0), "G_NOMOOD": g["clauses by mood"].get(0, 0),
                 "T_NOMOOD": t["clauses by mood"].get(0, 0),
                 **{f"{x}_{k}": m["role and head against the tree"][f].get(name, 0) for x, m in (("G", g), ("T", t)) for k, f, name in (
                     ("R_SAME", "role", "the same in the tree"), ("R_NONE", "role", "the tree has no role there"), ("R_OTHER", "role", "another role in the tree"),
                     ("H_SAME", "head", "the same in the tree"), ("H_OTHER", "head", "another head in the tree"))}}.items():
        card = card.replace(f"@{k}@", f"{v:,}" if isinstance(v, int) else v)
    assert "@" not in card, [x for x in card.splitlines() if "@" in x][:3]
    (a.out / "README.md").write_text(card)
    files = sorted(p for p in a.out.rglob("*") if p.is_file())
    (a.out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(a.out)}\n" for p in files))
    print(json.dumps(fig, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

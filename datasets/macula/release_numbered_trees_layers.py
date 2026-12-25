"""Package bcv-commons/numbered-trees-layers: our share-alike layers as numbers on the ids of the numbered trees. Nothing is uploaded.

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.release_numbered_trees_layers --version v0.2 --out DIR --trees TREES --shared-ids IDS --ids-before DIR [--allow-dirty]

TREES is a packaged numbered-trees release, IDS a packaged shared-ids release. For the Greek New Testament and the Tanakh: the mood of a clause
on the tree's clause groups, how many a word refers to on the tree's words, and (from v0.2) the role of a clause part of ours where the tree
has no role on the same words, and (from v0.3) whether a "we" includes the one spoken to. Every row's id is an id of the tree and every row says its text (field 71); numbers only. What the tree says
itself (a part's role, head, preposition, clause) is not repeated here.

From v0.4 the two share-alike tables of shared-ids v0.4 are here too, in shared-ids/ (shared_ids_companions.py). DIR holds them as published
last: shared-ids-v0.4/groups for v0.4, after that the last release's own shared-ids folder.
"""
from __future__ import annotations

import argparse
import bisect
import collections
import datetime
import hashlib
import json
import subprocess
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from macula import release_guard, shared_ids_companions
from macula import source_feature_pack as pack
from macula.build_shared_ids import bb_book
from macula.numbered_tree import numbers as N
from macula.numbered_tree import registry

ROOT = Path(__file__).resolve().parents[2]
D = Path(__file__).resolve().parent / "data"
CARD = Path(__file__).with_name("numbered_trees_layers_card.md")
COUNTS = ("v0.3", "9b49ab8a", D / "referent-counts-v0.3")
WE = ("v0.3", "c84f003d", D / "inclusive-we-v0.3")
USED = ("tanakh-clause-scheme", "clause-extras", "greek-nt-clause-layout", "argument-roles", "clause-columns")
TEXT = {"greek-nt": 2, "tanakh": 1}                         # field 71 of every row, by folder
ROLE = {"v": 1, "s": 2, "o": 3, "o2": 4, "io": 5, "p": 6, "adv": 7, "pp": 7}
MOOD = {name: k for k, (name, _) in N.CLAUSE_MOOD.items()}
MOOD_HEBREW = {"הַגָּדָה": 1, "צִוּוּי": 2, "שְׁאֵלָה": 3, "תְּנַאי": 4, "אִי מְצִיאוּת": 5, None: 0}      # the clause scheme's names for clause-extras' values
BASIS = {name: k for k, (name, _) in N.COUNT_BASIS.items()}
CLAUSE = 200                                                # the tree's class of a clause
PREFIX = (40, 50, 51, 52)                                   # article, preposition, joining word, particle: not what a Hebrew word stands on
F_MOOD, F_COUNT, F_FROM = ("id", "clause mood", "of clause"), ("id", "role", "how many", "at most", "count kind", "count basis"), ("id", "role", "counted from")
F_ROLE = ("id", "role", "of clause", "elsewhere in the tree")
F_WE = ("id", "inclusive we")
WE_VALUE = {"i": 1, "e": 2, "split": 3}                      # table 42; "unknown" gets no row


class Tree:
    """A numbered tree: its words in order, each word's class, and the clause group a word stands in (its nearest one)."""

    def __init__(self, folder: Path):
        self.folder = folder
        w = pq.read_table(folder / "words.parquet", columns=["1", "3", "8", "9"]).to_pydict()
        g = pq.read_table(folder / "groups.parquet", columns=["1", "3", "8", "9"]).to_pydict()
        up, cls = dict(zip(g["1"], g["3"])), dict(zip(g["1"], g["8"]))
        self.role, self.up = {**dict(zip(w["1"], w["9"])), **dict(zip(g["1"], g["9"]))}, {**dict(zip(w["1"], w["3"])), **up}
        cover = collections.defaultdict(list)
        for i, p in zip(w["1"], w["3"]):
            while p:
                cover[p].append(i)
                p = up[p]
        self.same, self.by = collections.defaultdict(list), {}     # the groups that have exactly a set of words; of these the outermost
        for i, ws in cover.items():
            k = frozenset(ws)
            self.same[k].append(i)
            if k not in self.by or frozenset(cover.get(up[i], ())) != k:
                self.by[k] = i
        self.words, self.cls, self.clauses = sorted(w["1"]), dict(zip(w["1"], w["8"])), sum(c == CLAUSE for c in g["8"])
        near = {}

        def clause(i: int) -> int:
            if i not in near:
                near[i] = i if cls[i] == CLAUSE else clause(up[i]) if up[i] else 0
            return near[i]
        self.clause = {i: clause(p) if p else 0 for i, p in zip(w["1"], w["3"])}
        deep = {0: 0}

        def depth(i: int) -> int:
            if i not in deep:
                deep[i] = depth(up[i]) + 1
            return deep[i]
        self.depth = {c: depth(c) for c in set(self.clause.values())}

    def at(self, words: list) -> int:
        """the word, or the outermost group, that has exactly these words; 0 if none"""
        return words[0] if len(words) == 1 else self.by.get(frozenset(words), 0)

    def between(self, lo: int, hi: int) -> list:
        return self.words[bisect.bisect_left(self.words, lo):bisect.bisect_right(self.words, hi)]


def write(path: Path, fields: tuple, rows: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = {str(registry.BY_NAME[f]): pa.array([r[i] for r in rows], pa.int64()) for i, f in enumerate(fields)}
    cols[str(registry.BY_NAME["text"])] = pa.array([TEXT[path.parent.name]] * len(rows), pa.int64())      # every row says its text, as the last column
    pq.write_table(pa.table(cols), path, compression="zstd")


def roles(path: Path, tree: Tree, parts: list) -> dict:
    """parts: (our clause's shared id, the role of a clause part of ours, its words in the tree). A row where the tree has no role on the word or
    group with exactly these words; with where the tree does have the same role: on another group with the same words, or on the group above."""
    rows, fig = set(), collections.Counter()
    for clause, role, ws in parts:
        t = tree.at(ws)
        if not t:
            fig["no word or group of the tree has exactly these words"] += 1
        elif tree.role[t] == role:
            fig["the same role in the tree"] += 1
        elif tree.role[t]:
            fig["another role in the tree: the tree's stands"] += 1
        else:
            fig["the tree has no role there: a row"] += 1
            near = 1 if any(tree.role[x] == role for x in tree.same.get(frozenset(ws), ()) if x != t) else 2 if tree.role.get(tree.up.get(t), 0) == role else 0
            rows.add((t, role, clause, near))
    if len({(r[0], r[2]) for r in rows}) != len(rows):
        raise SystemExit(f"{path}: a word or group of the tree has two roles in one clause of ours")
    write(path, F_ROLE, sorted(rows))
    names = {0: "nowhere near", **{k: name for k, (name, _) in N.ELSEWHERE.items()}}
    return {"clause parts of ours": len(parts), **dict(fig), "rows": len(rows), "rows on a word or group with several rows": len(rows) - len({r[0] for r in rows}),
            "by role": dict(sorted(collections.Counter(r[1] for r in rows).items())),
            "the tree has that role": dict(collections.Counter(names[r[3]] for r in rows))}


def moods(path: Path, tree: Tree, ours: list) -> dict:
    """ours: (our clause's shared id, its mood, its own words, its verb or predicate word or 0). Our clause is the clause of the tree its verb
    or predicate stands in; without one, the clause of the tree that has most of its words. So a clause of the tree inside it (a participle's,
    an infinitive's) is not given its mood, and a joining word that hangs higher up does not move it."""
    got, fig = collections.defaultdict(dict), collections.Counter()
    for i, m, ws, pred in ours:
        on = collections.Counter(tree.clause[x] for x in ws if tree.clause[x])
        if pred and tree.clause[pred]:
            c, sure = tree.clause[pred], True
            fig["our clauses placed by their verb or predicate"] += 1
        elif on:
            c, sure = max(on, key=lambda c: (on[c], -tree.depth[c], -c)), False
            fig["our clauses placed by most of their words"] += 1
        else:
            fig["our clauses whose words are in no clause of the tree"] += 1
            continue
        got[c][i] = (m, on, sure)
    rows = []
    for c, by in sorted(got.items()):
        if any(sure for *_, sure in by.values()) and not all(sure for *_, sure in by.values()):
            fig["clauses of the tree with a clause of ours placed by its verb and another by its words: the verb's counts"] += 1
            by = {i: v for i, v in by.items() if v[2]}
        said = {m for m, *_ in by.values() if m}
        if len(said) > 1:
            fig["clauses of the tree on which our clauses have two moods: left out"] += 1
        elif not said:
            fig["clauses of the tree whose clause of ours has no mood: left out"] += 1
        else:
            fig["clauses of the tree with a mood"] += 1
            rows.append((c, said.pop(), max(by, key=lambda i: (bool(by[i][0]), by[i][1][c], -i))))
    write(path, F_MOOD, rows)
    return {"clauses of the tree": tree.clauses, **dict(fig), "by mood": dict(sorted(collections.Counter(r[1] for r in rows).items()))}


def value(count: str) -> tuple:
    """A count of referent-counts as (how many, at most, count kind)."""
    if count in ("few", "many"):
        return 0, 0, 2 if count == "few" else 3
    if "-" in count:
        lo, hi = count.split("-")
        return int(lo), int(hi), 4
    return int(count), 0, 1


def counts(out: Path, folder: str, tree: Tree, word, key: str) -> dict:
    """word(id) gives the tree's word for a word id of referent-counts; key is the name of the clause column."""
    R = COUNTS[2] / "data" / ("tanakh" if folder == "tanakh" else "")
    rows, frm, verb, fig = [], [], {}, collections.Counter()
    for r in pq.read_table(R / "constituents.parquet").to_pylist():
        if r["role"] == "v":
            verb[r[key]] = word(r["head"])
        if r["count"]:
            rows.append((word(r["head"]), 0, *value(r["count"]), BASIS[r["count_basis"]]))
            frm += [(word(r["head"]), 0, word(x)) for x in (r["count_from"] or "").split()]
    fig["words that are two clause parts with the same count: one row"] = len(rows) - len(set(rows))
    rows = sorted(set(rows))
    own = len(rows)
    for r in pq.read_table(R / "clauses.parquet").to_pylist():
        for role, col in ((2, "subject"), (3, "object")):
            if not r[f"{col}_count"]:
                continue
            if r[key] not in verb:
                fig[f"a {col} count on a clause without a verb: on the {col}'s own word only"] += 1
                continue
            rows.append((verb[r[key]], role, *value(r[f"{col}_count"]), BASIS[r[f"{col}_count_basis"]]))
            frm += [(verb[r[key]], role, word(x)) for x in (r[f"{col}_count_from"] or "").split()]
    if len({r[:2] for r in rows}) != len(rows):
        raise SystemExit(f"{folder}: a word has two counts in one role")
    if not all(x in tree.cls for r in rows for x in r[:1]) or not all(r[0] in tree.cls and r[2] in tree.cls for r in frm):
        raise SystemExit(f"{folder}: a counted word is not a word of the tree")
    write(out / folder / "counts.parquet", F_COUNT, sorted(rows))
    write(out / folder / "counted_from.parquet", F_FROM, sorted(set(frm)))
    kinds = {k: name for k, (name, _) in N.COUNT_KIND.items()}
    names = {k: name for k, (name, _) in N.COUNT_BASIS.items()}
    return {"words with a count of their own": own, "verbs with their subject's count": sum(r[1] == 2 for r in rows),
            "verbs with their object's count": sum(r[1] == 3 for r in rows), **dict(fig),
            "by kind": dict(collections.Counter(kinds[r[4]] for r in rows)), "by basis": dict(collections.Counter(names[r[5]] for r in rows)),
            "counted-from rows": len(set(frm))}


def we(out: Path, folder: str, tree: Tree) -> dict:
    """the first person plurals of inclusive-we on the tree's words: 1 inclusive, 2 exclusive, 3 the translators differ; no row where it does not know"""
    lang = "grc" if folder == "greek-nt" else "hbo"
    ours = [r for r in pq.read_table(WE[2] / "data/words.parquet", columns=["key", "lang", "value"]).to_pylist() if r["lang"] == lang]
    rows = sorted((int(f"{TEXT[folder]}{r['key']}"), WE_VALUE[r["value"]]) for r in ours if r["value"] != "unknown")
    if len({i for i, _ in rows}) != len(rows) or not all(i in tree.cls and i not in tree.up.values() for i, _ in rows):
        raise SystemExit(f"{folder}: a first person plural has two rows or is no word of the tree")
    w = pq.read_table(tree.folder / "words.parquet", columns=["1", "11", "12"]).to_pydict()
    plural, known = {i for i, p, n in zip(w["1"], w["11"], w["12"]) if (p, n) == (1, 2)}, {int(f"{TEXT[folder]}{r['key']}") for r in ours}
    write(out / folder / "inclusive_we.parquet", F_WE, rows)
    by = collections.Counter(v for _, v in rows)
    return {"rows": len(rows), "inclusive": by[1], "exclusive": by[2], "divided": by[3], "unknown: no row": len(ours) - len(rows),
            "rows on a word that the tree does not call a first person plural": sum(i not in plural for i, _ in rows),
            "first person plurals of the tree that inclusive-we does not have": len(plural - known)}


def greek(out: Path, tree: Tree, ids: Path) -> dict:
    w = lambda k: int("2" + k)                                                                          # noqa: E731
    line = {r["line"]: int(r["id"]) for r in pq.read_table(ids / "groups/greek_lines.parquet").to_pylist()}
    mood = {r["clause_key"]: r["mood"] for r in pq.read_table(pack.REL["clause-extras"][2] / "data/greek-nt.parquet", columns=["clause_key", "mood"]).to_pylist()}
    lay = pq.read_table(pack.REL["greek-nt-clause-layout"][2] / "data/clauses.parquet", columns=["first", "words"]).to_pylist()
    verb = {r["clause_key"]: w(r["head"]) for r in pq.read_table(COUNTS[2] / "data/constituents.parquet", columns=["clause_key", "role", "head"]).to_pylist() if r["role"] == "v"}
    ours = [(line[L["first"]], MOOD.get(mood.get(L["first"]), 0), [w(x) for x in L["words"]], verb.get(L["first"], 0)) for L in lay]
    g = lambda name: pq.read_table(pack.REL[name][2] / "data/greek-nt.parquet").to_pylist()            # noqa: E731
    parts = [(line[r["clause_key"]], ROLE[r["relation"]], sorted(w(x) for x in r["words"].split())) for r in g("argument-roles")]
    parts += [(line[r["clause_key"]], 1, [w(r["verb"])]) for r in g("clause-columns") if r.get("verb")]
    return {"mood": moods(out / "greek-nt/clause_mood.parquet", tree, ours), "counts": counts(out, "greek-nt", tree, w, "clause_key"),
            "roles": roles(out / "greek-nt/roles.parquet", tree, parts), "we": we(out, "greek-nt", tree)}


def tanakh(out: Path, tree: Tree, ids: Path) -> dict:
    S = pack.REL["tanakh-clause-scheme"][2] / "data"
    cid = {r["clause"]: int(r["id"]) for r in pq.read_table(ids / "groups/tanakh_clauses.parquet").to_pylist()}
    own = collections.defaultdict(list)
    for s in pq.read_table(S / "segments.parquet", columns=["clause", "book", "chapter", "verse", "first_w", "last_w"]).to_pylist():
        vs = f"1{bb_book(s['book']):02d}{s['chapter']:03d}{s['verse']:03d}"
        own[s["clause"]] += tree.between(int(f"{vs}{s['first_w']:03d}0"), int(f"{vs}{s['last_w']:03d}9"))

    def word(k: str) -> int:                                # a word of our tables as a word part of the tree: the part the word stands on
        n = int("1" + k.split(":")[1])
        parts = tree.between(n * 10, n * 10 + 9)
        return next((p for p in parts if tree.cls[p] not in PREFIX), parts[0])
    ours = [(cid[r["clause"]], MOOD_HEBREW[r["mood"]], own[r["clause"]], word(r["pred"]) if (r["pred"] or "").startswith("wlc:") else 0)
            for r in pq.read_table(S / "clauses.parquet", columns=["clause", "mood", "pred"]).to_pylist()]
    span = {int(r["id"]): (int(r["first"]), int(r["last"])) for r in pq.read_table(ids / "groups/tanakh_nodes.parquet", columns=["id", "first", "last"]).to_pylist()}
    pid = {(r["clause"], r["ord"]): int(r["id"]) for r in pq.read_table(ids / "groups/tanakh_constituents.parquet").to_pylist()}
    of = lambda a, b: tree.between(int("1" + a.split(":")[1] + "0"), int("1" + b.split(":")[1] + "9"))  # noqa: E731  the parts of the words a..b
    parts = []
    for r in pq.read_table(S / "constituents.parquet", columns=["clause", "ord", "role", "first", "last"]).to_pylist():
        i = pid[r["clause"], r["ord"]]                      # the words of a clause part: those of MACULA's node where its id is one, else first to last
        parts.append((cid[r["clause"]], ROLE[r["role"]], tree.between(*span[i]) if i in span else of(r["first"], r["last"])))
    return {"mood": moods(out / "tanakh/clause_mood.parquet", tree, ours), "counts": counts(out, "tanakh", tree, word, "clause"),
            "roles": roles(out / "tanakh/roles.parquet", tree, parts), "we": we(out, "tanakh", tree)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--trees", type=Path, required=True, help="a packaged numbered-trees release")
    ap.add_argument("--shared-ids", type=Path, required=True, help="a packaged shared-ids release (the ids of our own clauses)")
    ap.add_argument("--ids-before", type=Path, required=True, help="the folder with greek_constituents and tanakh_added as published last")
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
    fig["shared ids"] = shared_ids_companions.build(a.out / "shared-ids", a.ids_before, a.shared_ids)
    (a.out / "numbers").mkdir()
    registry.write_names(a.out / "numbers/names.en.tsv")
    names = (a.out / "numbers/names.en.tsv").read_text()
    (a.out / "numbers/numbers.tsv").write_text("".join("\t".join(l.split("\t")[:3]) + "\n" for l in names.splitlines()))
    (a.out / "numbers/fields.tsv").write_text("field\ttable\n" + "".join(f"{k}\t{kind}\n" for k, (_, kind, _) in sorted(registry.FIELD.items())))
    pins = {"referent-counts": f"{COUNTS[0]} {COUNTS[1]}", "inclusive-we": f"{WE[0]} {WE[1]}", **{k: f"{pack.REL[k][0]} {pack.REL[k][1]}" for k in USED}}
    build = {"dataset": "bcv-commons/numbered-trees-layers", "version": a.version, "built": datetime.date.today().isoformat(), "code": code,
             "inputs": {"numbered-trees": trees["version"], "shared-ids": shared["version"], **pins}, "figures": fig}
    (a.out / "build.json").write_text(json.dumps(build, indent=1, ensure_ascii=False) + "\n")
    card = CARD.read_text()
    marks = {"VERSION": a.version, "DATE": build["built"], "CODE": code, "TREES": trees["version"], "SHARED": shared["version"],
             "PINS": ", ".join(f"{k} {v}" for k, v in pins.items())}
    gc, ta = fig["shared ids"]["greek_constituents"], fig["shared ids"]["tanakh_added"]
    marks |= {"G_CO_M": gc["macula"], "G_CO_O": gc["own"], "T_AD": ta["id"], "T_AD_NO": ta["no role"]}
    for x, m in (("G", fig["greek"]), ("T", fig["tanakh"])):
        marks |= {f"{x}_CL": m["mood"]["clauses of the tree"], f"{x}_M": m["mood"].get("clauses of the tree with a mood", 0), f"{x}_DIR": m["mood"]["by mood"].get(2, 0),
                  f"{x}_M2": m["mood"].get("clauses of the tree on which our clauses have two moods: left out", 0),
                  f"{x}_M0": m["mood"].get("clauses of the tree whose clause of ours has no mood: left out", 0),
                  f"{x}_OWN": m["counts"]["words with a count of their own"], f"{x}_ROWS": sum(m["counts"]["by kind"].values()), f"{x}_VS": m["counts"]["verbs with their subject's count"],
                  f"{x}_VO": m["counts"]["verbs with their object's count"], f"{x}_FROM": m["counts"]["counted-from rows"],
                  f"{x}_ONE": m["counts"]["by basis"].get("singular", 0), f"{x}_RANGE": m["counts"]["by kind"].get("a range", 0),
                  f"{x}_MANY": m["counts"]["by kind"].get("many", 0), f"{x}_FEW": m["counts"]["by kind"].get("a few", 0),
                  f"{x}_WE": m["we"]["rows"], f"{x}_WI": m["we"]["inclusive"], f"{x}_WX": m["we"]["exclusive"], f"{x}_WD": m["we"]["divided"],
                  f"{x}_WU": m["we"]["unknown: no row"], f"{x}_WN": m["we"]["first person plurals of the tree that inclusive-we does not have"],
                  f"{x}_WP": m["we"]["rows on a word that the tree does not call a first person plural"],
                  f"{x}_R": m["roles"]["rows"], f"{x}_RP": m["roles"]["clause parts of ours"], f"{x}_RSAME": m["roles"].get("the same role in the tree", 0),
                  f"{x}_ROTHER": m["roles"].get("another role in the tree: the tree's stands", 0),
                  f"{x}_RNONE": m["roles"].get("no word or group of the tree has exactly these words", 0),
                  f"{x}_R1": m["roles"]["the tree has that role"].get("on another group with the same words", 0),
                  f"{x}_R2": m["roles"]["the tree has that role"].get("on the group above", 0), f"{x}_R0": m["roles"]["the tree has that role"].get("nowhere near", 0)}
    for k, v in marks.items():
        card = card.replace(f"@{k}@", f"{v:,}" if isinstance(v, int) else v)
    assert "@" not in card, [x for x in card.splitlines() if "@" in x][:3]
    (a.out / "README.md").write_text(card)
    files = sorted(p for p in a.out.rglob("*") if p.is_file())
    (a.out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(a.out)}\n" for p in files))
    print(json.dumps(fig, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

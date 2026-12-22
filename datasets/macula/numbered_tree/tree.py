"""The numbered tree of the Greek New Testament on the shared ids, from MACULA Greek alone (CC BY 4.0).

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.numbered_tree.tree --out DIR --shared-ids DIR_OF_A_SHARED_IDS_RELEASE

Words and groups are built by greek.py from MACULA's lowfat files and their heads mended from its nodes files (greek_heads.py).
Then every id becomes a shared id: text number 2 + MACULA's own id.
  word      2 + the word's 11 digits
  sentence  2 + the nodeId of the sentence's root node (category S)
  group     2 + the nodeId of the node that holds exactly the group's words. Of several such nodes: the one with the group's own
            rule, else with its category, else the outermost; a node is given once. A group with no node (a joining word wrapped
            with what it introduces; "not" with what it denies) gets an id by MACULA's rule: first word, number of words, and a
            level from 6. Where a clause line of ours with an id of its own has exactly these words, it is that id.
Files (no word of any language in them: the first row holds field numbers, registry.FIELD):
  words.tsv, groups.tsv, rules.tsv (number -> MACULA's rule name), names.en.tsv, build.json
The ids themselves are held by bcv-commons/shared-ids (groups/greek_tree, made by table() below): this builder looks them up.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from . import check, greek, greek_heads, greek_nodes, registry

HERE = Path(__file__).resolve().parents[1]
GREEK = HERE / "data" / "macula-nodes" / "greek"
LOWFAT, NODES = GREEK / "Nestle1904" / "lowfat", GREEK / "Nestle1904" / "nodes"
TEXT = 2
CAT = {"cl": "CL", "np": "np", "pp": "pp", "vp": "vp", "adjp": "adjp", "advp": "advp", "nump": "nump"}
ID_FIELDS_W = ("id", "sentence", "parent")
ID_FIELDS_G = ("id", "sentence", "parent", "head", "first", "last", "content", "prep")


def node_ids(folder: Path) -> tuple:
    """{words of a node: [(nodeId, Cat, Rule)], the outermost first}, [root nodeId per sentence, in order]"""
    by, roots = collections.defaultdict(list), []

    def walk(n):
        kids = [k for k in n if k.tag == "Node"]
        if not kids:
            return (int(n.get(greek_nodes.XML_ID)[1:]),)
        ws = tuple(w for k in kids for w in walk(k))
        by[frozenset(ws)].append((n.get("nodeId"), n.get("Cat") or "", n.get("Rule") or ""))
        return ws

    for f in sorted(folder.glob("*.xml")):
        for t in ET.parse(f).getroot().iter("Tree"):
            for n in t:
                if n.tag == "Node":
                    walk(n)
                    roots.append(n.get("nodeId"))
    # walk appends a node after its children: turn each list round, the outermost first
    return {k: v[::-1] for k, v in by.items()}, roots


def raw() -> tuple:
    """the tree with the builder's own numbers, and every cell the fuller files changed"""
    tree = greek.build(LOWFAT, files="[0-9]*.xml")
    return tree, greek_heads.mend(tree, greek_nodes.sentences(NODES))


def keyed(tree) -> list:
    """One row per sentence and group, parents before their parts: the builder's number and the key the shared-ids table names it
    by: what (sentence | group), first and last word (in the text's order), number of words, and depth: its place, from the outermost,
    among the groups with the same first, last and number of words. `start` is the first word in the tree's order (a word that must stand
    second in its clause is first in the tree): MACULA's ids begin with it, and so do ours."""
    cover, groups = collections.defaultdict(list), {g["id"]: g for g in tree.nodes}
    for w in tree.words:
        up = w["parent"]
        while up:
            cover[up].append(w["id"])
            up = groups[up]["parent"]
    rule = {n: name for name, n in tree.rules.items()}
    depth_of = {}

    def deep(i):                                            # a group added by the mending can stand before its parent in the list
        chain = []
        while i and i not in depth_of:
            chain.append(i)
            i = groups[i]["parent"]
        d = depth_of[i] if i else -1
        for j in reversed(chain):
            d += 1
            depth_of[j] = d
    for g in tree.nodes:
        deep(g["id"])
    seen, rows = collections.Counter(), []
    for g in sorted(tree.nodes, key=lambda g: (g["sentence"], depth_of[g["id"]], g["id"])):
        ws = cover[g["id"]]
        what = "sentence" if g["class"] == 300 else "group"
        k = (what, min(ws), max(ws), len(ws))
        seen[k] += 1
        rows.append({"n": g["id"], "what": what, "first": min(ws), "last": max(ws), "size": len(ws), "depth": seen[k], "words": frozenset(ws), "start": ws[0],
                     "cat": tree.cats.get(g["id"], ""), "rule": rule.get(g["rule"], "")})
    return rows


def table(tree, lines_own: dict, taken: dict) -> tuple:
    """The shared id of every sentence and group (called by build_shared_ids, which holds the ids).
    lines_own: {(first word, number of words): (id, words)} of the clause lines that have an id of our own; taken: {(first word,
    number of words): levels in use}. Gives the rows of groups/greek_tree and the counts by basis."""
    by, roots = node_ids(NODES)
    rows = keyed(tree)
    sentences = [r for r in rows if r["what"] == "sentence"]
    if len(sentences) != len(roots):
        raise SystemExit(f"{len(sentences)} sentences in the lowfat files, {len(roots)} in the nodes files")
    used, basis, mine = set(roots), collections.Counter(), collections.defaultdict(set)
    for r, root in zip(sorted(sentences, key=lambda r: r["n"]), roots):
        r.update(id=root, id_basis="macula", nodes=len(by.get(r["words"], [])))
    for r in rows:
        if r["what"] == "sentence":
            continue
        every = by.get(r["words"], [])
        cand = [c for c in every if c[0] not in used]
        cat = CAT.get(r["cat"], r["cat"])
        pick = next((c for c in cand if r["rule"] and c[2] == r["rule"]), None) or next((c for c in cand if cat and c[1] == cat), None) or (cand[0] if cand else None)
        if pick:
            how = "macula" if len(every) == 1 else "macula, by rule" if r["rule"] and pick[2] == r["rule"] else "macula, by category" if cat and pick[1] == cat else "macula, outermost"
            used.add(pick[0])
            i = pick[0]
        else:
            line = lines_own.get((r["first"], r["size"]))
            key = (int(line[0][:11]), r["size"]) if line and line[1] == r["words"] else (r["start"], r["size"])
            if line and line[1] == r["words"] and int(line[0][-1]) not in mine[key]:
                i, how = line[0], "own, the clause line's"
            else:
                level = next((v for v in range(6, 10) if v not in taken.get(key, ()) and v not in mine[key]), None)
                if level is None:
                    raise SystemExit(f"no level left for a group of our own at {key}")
                i, how = f"{r['start']:011d}{r['size']:03d}{level}", "own"
            mine[key].add(int(i[-1]))
        r.update(id=i, id_basis=how, nodes=len(every))
        basis[how] += 1
    if len({r["id"] for r in rows}) != len(rows):
        raise SystemExit("two groups with one id")
    T = str(TEXT)
    return [{"what": r["what"], "first": T + f"{r['first']:011d}", "last": T + f"{r['last']:011d}", "size": r["size"], "depth": r["depth"],
             "start": T + f"{r['start']:011d}", "cat": r["cat"],
             "rule": r["rule"], "id": T + r["id"], "id_basis": r["id_basis"], "macula_nodes": r["nodes"]} for r in rows], dict(basis)


def build(out: Path, shared: Path):
    import pyarrow.parquet as pq
    tree, changes = raw()
    ids = {(r["what"], r["first"], r["last"], r["size"], r["depth"]): r for r in pq.read_table(shared / "groups" / "greek_tree.parquet").to_pylist()}
    gid, id_rows, basis = {}, [], collections.Counter()
    T = str(TEXT)
    for r in keyed(tree):
        row = ids.get((r["what"], T + f"{r['first']:011d}", T + f"{r['last']:011d}", r["size"], r["depth"]))
        if row is None or row["rule"] != r["rule"]:
            raise SystemExit(f"shared-ids has no id for {r['what']} {r['first']}-{r['last']} ({r['size']} words, depth {r['depth']}, rule {r['rule']})")
        gid[r["n"]] = row["id"][1:]
        basis[row["id_basis"]] += 1
    if len(set(gid.values())) != len(gid):
        raise SystemExit("two groups with one id")
    fixed = 0                                               # the words MACULA gives no number of their own (shared-ids numbers/)
    with open(shared / "numbers" / "macula_number_fixes.tsv", encoding="utf-8") as f:
        fix = {int(r[0][1:]): int(r[2]) for r in (l.rstrip("\n").split("\t") for l in list(f)[1:]) if r[0][0] == T}
    for w in tree.words:
        if w["id"] in fix:
            w["lexeme"], w["sub"], fixed = fix[w["id"]], 0, fixed + 1
    T = TEXT * 10 ** 11
    tid = lambda w: T + w if w else 0
    sid = lambda g: int(f"{TEXT}{gid[g]}") if g else 0
    for w in tree.words:
        w.update(id=tid(w["id"]), sentence=sid(w["sentence"]), parent=sid(w["parent"]))
    for g in tree.nodes:
        g.update(id=sid(g["id"]), sentence=sid(g["sentence"]), parent=sid(g["parent"]), **{k: tid(g[k]) for k in ("head", "first", "last", "content", "prep")})
    report = check.report(tree.words, tree.nodes)
    out.mkdir(parents=True, exist_ok=False)
    cols_w, cols_g = greek.WORD_COLUMNS, greek_heads.NODE_COLUMNS
    for name, rows, cols in (("words", tree.words, cols_w), ("groups", tree.nodes, cols_g)):
        with open(out / f"{name}.tsv", "w") as f:
            f.write("\t".join(registry.to_numbers(list(cols))) + "\n")
            f.writelines("\t".join(str(r[c]) for c in cols) + "\n" for r in rows)
    with open(out / "rules.tsv", "w") as f:
        f.write("number\tsource rule\n")
        f.writelines(f"{k}\t{name}\n" for name, k in sorted(tree.rules.items(), key=lambda r: r[1]))
    registry.write_names(out / "names.en.tsv")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=GREEK, text=True).strip()
    sums = lambda d: hashlib.sha256("".join(hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.glob("[0-9]*.xml"))).encode()).hexdigest()
    meta = {"source": f"github:Clear-Bible/macula-greek {commit}", "lowfat": sums(LOWFAT), "nodes": sums(NODES), "report": report, "id basis": dict(basis),
            "cells changed by the fuller files": len(changes), "dictionary numbers from shared-ids": fixed, "groups by class": dict(collections.Counter(g["class"] for g in tree.nodes)),
            "not numbered (source value: places)": {f"{a}: {' '.join(v.split())[:60]}": n for (a, v), n in sorted(tree.unknown.items(), key=lambda r: -r[1])}}
    (out / "build.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")
    return meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--shared-ids", type=Path, required=True, help="a shared-ids release from v0.2 (groups/greek_tree.parquet)")
    a = ap.parse_args()
    print(json.dumps(build(a.out, a.shared_ids), ensure_ascii=False, indent=1))

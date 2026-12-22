"""The numbered tree of the Greek New Testament on the shared ids, from MACULA Greek alone (CC BY 4.0).

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.numbered_tree.tree --out DIR [--shared-ids DIR_OF_A_SHARED_IDS_RELEASE]

Words and groups are built by greek.py from MACULA's lowfat files and their heads mended from its nodes files (greek_heads.py).
Then every id becomes a shared id: text number 2 + MACULA's own id.
  word      2 + the word's 11 digits
  sentence  2 + the nodeId of the sentence's root node (category S)
  group     2 + the nodeId of the node that holds exactly the group's words. Of several such nodes: the one with the group's own
            rule, else with its category, else the outermost; a node is given once. A group with no node (a joining word wrapped
            with what it introduces; "not" with what it denies) gets an id by MACULA's rule: first word, number of words, and a
            level from 6 (ids.py's own cuts; the same words keep the id shared-ids already gave them).
Files (no word of any language in them: the first row holds field numbers, registry.FIELD):
  words.tsv, groups.tsv, rules.tsv (number -> MACULA's rule name), ids.tsv (group, id_basis, MACULA nodes on the same words),
  names.en.tsv, build.json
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


def shared_ids(tree, by, roots, earlier: dict) -> tuple:
    """{group number of the builder: shared id}, rows for ids.tsv"""
    cover, order = collections.defaultdict(list), {}
    groups = {g["id"]: g for g in tree.nodes}
    for w in tree.words:                                   # words in the order of the files
        order[w["id"]] = len(order)
        up = w["parent"]
        while up:
            cover[up].append(w["id"])
            up = groups[up]["parent"]
    rule = {n: name for name, n in tree.rules.items()}
    sentences = [g["id"] for g in tree.nodes if g["class"] == 300]
    if len(sentences) != len(roots):
        raise SystemExit(f"{len(sentences)} sentences in the lowfat files, {len(roots)} in the nodes files")
    out, rows, used, basis = {}, [], set(), collections.Counter()
    for g, r in zip(sentences, roots):
        out[g] = r
        used.add(r)
    own = collections.Counter()
    depth = lambda i: 0 if not groups[i]["parent"] else 1 + depth(groups[i]["parent"])
    for g in sorted((g for g in tree.nodes if g["class"] != 300), key=lambda g: (g["sentence"], depth(g["id"]), g["id"])):
        ws = cover[g["id"]]
        cand = [c for c in by.get(frozenset(ws), []) if c[0] not in used]
        mine, cat = rule.get(g["rule"], ""), tree.cats.get(g["id"], "")
        pick = next((c for c in cand if mine and c[2] == mine), None) or next((c for c in cand if cat and c[1] == CAT.get(cat, cat)), None) \
            or (cand[0] if cand else None)
        if pick:
            how = "macula" if len(by[frozenset(ws)]) == 1 else "macula, by rule" if mine and pick[2] == mine else "macula, by category" if cat and pick[1] == CAT.get(cat, cat) else "macula, outermost"
            out[g["id"]] = pick[0]
            used.add(pick[0])
        else:
            first = min(ws, key=order.get)
            key = (first, len(ws))
            old = earlier.get(key)
            level = int(old[-1]) if old and not own[key] else 6 + own[key] + (1 if old and int(old[-1]) == 6 + own[key] else 0)
            own[key] += 1
            if level > 9:
                raise SystemExit(f"no level left for an own group at {key}")
            out[g["id"]] = f"{first:011d}{len(ws):03d}{level}"
            how = "own, as in shared-ids" if old and out[g["id"]] == old else "own"
        basis[how] += 1
        rows.append((out[g["id"]], how, len(by.get(frozenset(ws), []))))
    if len(set(out.values())) != len(out):
        raise SystemExit("two groups with one id")
    return out, rows, dict(basis)


def build(out: Path, shared: Path | None):
    tree = greek.build(LOWFAT, files="[0-9]*.xml")
    changes = greek_heads.mend(tree, greek_nodes.sentences(NODES))
    by, roots = node_ids(NODES)
    earlier = {}
    if shared:
        import pyarrow.parquet as pq
        for f in ("greek_lines", "greek_constituents"):
            for r in pq.read_table(shared / "groups" / f"{f}.parquet").to_pylist():
                if r["id"] and r["id_basis"] == "own":
                    earlier[(int(r["id"][1:12]), int(r["id"][12:15]))] = r["id"][1:]
    fixed = 0
    if shared:                                              # the words MACULA gives no number of their own (shared-ids numbers/)
        with open(shared / "numbers" / "macula_number_fixes.tsv", encoding="utf-8") as f:
            fix = {int(r[0][1:]): int(r[2]) for r in (l.rstrip("\n").split("\t") for l in list(f)[1:]) if r[0][0] == str(TEXT)}
        for w in tree.words:
            if w["id"] in fix:
                w["lexeme"], w["sub"], fixed = fix[w["id"]], 0, fixed + 1
    gid, id_rows, basis = shared_ids(tree, by, roots, earlier)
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
    with open(out / "ids.tsv", "w") as f:
        f.write("id\tid_basis\tmacula_nodes_on_the_same_words\n")
        f.writelines(f"{TEXT}{i}\t{how}\t{n}\n" for i, how, n in id_rows)
    registry.write_names(out / "names.en.tsv")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=GREEK, text=True).strip()
    sums = lambda d: hashlib.sha256("".join(hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.glob("[0-9]*.xml"))).encode()).hexdigest()
    meta = {"source": f"github:Clear-Bible/macula-greek {commit}", "lowfat": sums(LOWFAT), "nodes": sums(NODES), "report": report, "id basis": basis,
            "cells changed by the fuller files": len(changes), "dictionary numbers from shared-ids": fixed, "groups by class": dict(collections.Counter(g["class"] for g in tree.nodes)),
            "not numbered (source value: places)": {f"{a}: {' '.join(v.split())[:60]}": n for (a, v), n in sorted(tree.unknown.items(), key=lambda r: -r[1])}}
    (out / "build.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")
    return meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--shared-ids", type=Path)
    a = ap.parse_args()
    print(json.dumps(build(a.out, a.shared_ids), ensure_ascii=False, indent=1))

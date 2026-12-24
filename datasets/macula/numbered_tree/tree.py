"""The numbered trees of the Greek New Testament and of the Tanakh on the shared ids, from MACULA alone (CC BY 4.0).

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.numbered_tree.tree --text greek|tanakh --out DIR --shared-ids DIR_OF_A_SHARED_IDS_RELEASE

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
from multiprocessing import Pool
from pathlib import Path

from . import check, greek, greek_heads, greek_nodes, hebrew, registry

HERE = Path(__file__).resolve().parents[1]
GREEK, HEBREW = HERE / "data" / "macula-nodes" / "greek", HERE / "data" / "macula-nodes" / "hebrew"
LOWFAT, NODES = GREEK / "Nestle1904" / "lowfat", GREEK / "Nestle1904" / "nodes"
HEBREW_LOWFAT, HEBREW_NODES = HERE / ".lowfat-src" / "WLC" / "lowfat", HEBREW / "WLC" / "nodes"
TEXTS = {"greek": (2, 11, "greek_tree"), "tanakh": (1, 12, "tanakh_tree")}          # text number, digits of a word, table of shared-ids
EARLIER = {"greek": "own, the clause line's", "tanakh": "own, the clause's"}
CAT = {"cl": "CL", "relp": "relp", "cjp": "cjp", "ijp": "ijp"}                        # a lowfat class as the nodes files' category, where the two differ


def node_ids(folder: Path) -> tuple:
    """Greek: {words of a node: [(nodeId, Cat, Rule)], the outermost first}, [root nodeId per sentence, in order]"""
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


def _leaf_numbers(f: str) -> dict:
    # a leaf's `n` is its part; a name of several written words has none, and its nodeId begins with its first part (morphId does not)
    return {(n.get("n")[1:] if n.get("n") else n.get("nodeId")[:12]): n.get("StrongNumberX") or "" for n in ET.parse(f).getroot().iter("Node")
            if not any(k.tag == "Node" for k in n)}


def hebrew_numbers() -> dict:
    """{first part of a leaf of the nodes files: its dictionary number}: a name of several written words has its number only there"""
    with Pool(8) as p:
        return {k: v for d in p.map(_leaf_numbers, sorted(str(x) for x in HEBREW_NODES.glob("*.xml"))) for k, v in d.items()}


def raw(text: str = "greek") -> tuple:
    """the tree with the builder's own numbers, and every cell the fuller files changed"""
    if text == "tanakh":
        return hebrew.build(HEBREW_LOWFAT, numbers=hebrew_numbers()), []
    tree = greek.build(LOWFAT, files="[0-9]*.xml")
    return tree, greek_heads.mend(tree, greek_nodes.sentences(NODES))


def keyed(tree) -> list:
    """One row per sentence and group, parents before their parts: the builder's number and the key the shared-ids table names it
    by: what (sentence | group), first and last word (in the text's order), number of words, and depth: its place, from the outermost,
    among the groups with the same first, last and number of words. `start` is the first word in the tree's order (a word that must stand
    second in its clause is first in the tree): MACULA's ids begin with it, and so do ours. `parts` is the size an id says: the words,
    and in Hebrew the hidden articles too."""
    cover, groups = collections.defaultdict(list), {g["id"]: g for g in tree.nodes}
    for w in tree.words:
        up = w["parent"]
        while up:
            cover[up].append(w["id"])
            up = groups[up]["parent"]
    rule = {n: name for name, n in tree.rules.items()}
    starts, sizes = getattr(tree, "starts", {}), getattr(tree, "sizes", {})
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
        rows.append({"n": g["id"], "what": what, "first": min(ws), "last": max(ws), "size": len(ws), "depth": seen[k], "words": frozenset(ws),
                     "start": starts.get(g["id"], ws[0]), "parts": sizes.get(g["id"], len(ws)), "cat": tree.cats.get(g["id"], ""), "rule": rule.get(g["rule"], "")})
    return rows


def table(rows: list, by: dict, roots: list, earlier: dict, taken: dict, text: str) -> tuple:
    """The shared id of every sentence and group (called by build_shared_ids, which holds the ids).
    rows: keyed(tree). by: {words of a node of the fuller tree: [(id, category, rule)], the outermost first}. roots: the id of each
    sentence's root node, in order. earlier: {(first word, number of words): (id, words)} of the clauses or clause lines of our tables
    that have an id of their own. taken: {(start, parts): levels in use}. Gives the rows of the table and the counts by basis."""
    number, digits, _ = TEXTS[text]
    sentences = sorted((r for r in rows if r["what"] == "sentence"), key=lambda r: r["n"])
    if len(sentences) != len(roots):
        raise SystemExit(f"{len(sentences)} sentences in the lowfat files, {len(roots)} in the nodes files")
    used, basis, mine = set(roots), collections.Counter(), collections.defaultdict(set)
    for r, root in zip(sentences, roots):
        if root not in [c[0] for c in by.get(r["words"], [])]:
            raise SystemExit(f"sentence {r['first']}-{r['last']}: the root node {root} does not hold its words")
        r.update(id=root, id_basis="macula", nodes=len(by.get(r["words"], [])))
    for r in rows:
        if r["what"] == "sentence":
            continue
        # a name of several written words is one leaf of the fuller tree: its group takes that leaf's id, and no other group does
        every = [c for c in by.get(r["words"], []) if (c[1] == "name") == (r["cat"] == "name")]
        cand = [c for c in every if c[0] not in used]
        cat = CAT.get(r["cat"], r["cat"])
        pick = next((c for c in cand if r["rule"] and c[2] == r["rule"]), None) or next((c for c in cand if cat and c[1] == cat), None) or (cand[0] if cand else None)
        if pick:
            how = "macula" if len(every) == 1 else "macula, by rule" if r["rule"] and pick[2] == r["rule"] else "macula, by category" if cat and pick[1] == cat else "macula, outermost"
            used.add(pick[0])
            i = pick[0]
        else:
            line = earlier.get((r["first"], r["size"]))
            same = line is not None and line[1] == r["words"]
            key = (int(line[0][:digits]), int(line[0][digits:digits + 3])) if same else (r["start"], r["parts"])
            if same and int(line[0][-1]) not in mine[key]:
                i, how = line[0], EARLIER[text]
            else:
                level = next((v for v in range(6, 10) if v not in taken.get(key, ()) and v not in mine[key]), None)
                if level is None:
                    raise SystemExit(f"no level left for a group of our own at {key}")
                i, how = f"{r['start']:0{digits}d}{r['parts']:03d}{level}", "own"
            mine[key].add(int(i[-1]))
        r.update(id=i, id_basis=how, nodes=len(every))
        basis[how] += 1
    if len({r["id"] for r in rows}) != len(rows):
        raise SystemExit("two groups with one id")
    T = str(number)
    w = lambda x: T + f"{x:0{digits}d}"
    return [{"what": r["what"], "first": w(r["first"]), "last": w(r["last"]), "size": r["size"], "depth": r["depth"], "start": w(r["start"]), "parts": r["parts"],
             "cat": r["cat"], "rule": r["rule"], "id": T + r["id"], "id_basis": r["id_basis"], "macula_nodes": r["nodes"]} for r in rows], dict(basis)


def old_greek(given: list, swapped: bool = True) -> tuple:
    """The old Greek translation's dictionary word for a Tanakh word, in the Greek tree's numbering. given: (word, MACULA Hebrew's number, its
    Greek form). MACULA Hebrew numbers some forms as older lists do (a form of "I", "you", "be", "say" with a number of its own), and
    MACULA Greek has no such word. There the number is the one MACULA Greek gives the same written form in the New Testament, where it gives
    that form one number in 9 of 10 places; else no number (0). Gives rows (word, number, the source's number or 0) and figures.
    swapped: the forms are MACULA Hebrew's, which swap xi and chi; False for forms of another source (the Septuagint's own words)."""
    import re
    import unicodedata
    fold = lambda s: "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn").replace("ς", "σ")
    swap = str.maketrans("ξχΞΧ", "χξΧΞ")                   # MACULA Hebrew's `greek` swaps xi and chi in every form (our fault note F0016)
    by = collections.defaultdict(collections.Counter)
    for f in sorted(LOWFAT.glob("[0-9]*.xml")):
        for m in re.finditer(r"<w ([^>]*)>([^<]*)", f.read_text(encoding="utf-8")):
            a = dict(re.findall(r'([\w:]+)="([^"]*)"', m[1]))
            if (a.get("strong") or "").isdigit():
                by[fold(a.get("normalized") or m[2])][int(a["strong"])] += 1
    words = {n for c in by.values() for n in c}
    rows, fig = set(), collections.Counter()
    for i, n, form in given:
        if n in words:
            rows.add((i, n, 0))
            fig["the source's number is a word of the Greek tree"] += 1
            continue
        c = by.get(fold(form.translate(swap) if swapped else form))
        top, k = c.most_common(1)[0] if c else (0, 0)
        if top and 10 * k >= 9 * sum(c.values()):
            rows.add((i, top, n))
            fig["not a word of the Greek tree: the number of the same form in the Greek New Testament"] += 1
        else:
            rows.add((i, 0, n))
            fig["not a word of the Greek tree, and its form does not settle it: no number"] += 1
    fig["rows"], fig["words with a row"] = len(rows), len({r[0] for r in rows})
    fig["numbers of the source that are no word of the Greek tree"] = len({r[2] for r in rows if r[2]})
    return sorted(rows), dict(fig)


def build(out: Path, shared: Path, text: str = "greek"):
    import pyarrow.parquet as pq
    number, digits, name = TEXTS[text]
    tree, changes = raw(text)
    T = str(number)
    w = lambda x: T + f"{x:0{digits}d}"
    ids = {(r["what"], r["first"], r["last"], r["size"], r["depth"]): r for r in pq.read_table(shared / "groups" / f"{name}.parquet").to_pylist()}
    gid, basis = {}, collections.Counter()
    for r in keyed(tree):
        row = ids.get((r["what"], w(r["first"]), w(r["last"]), r["size"], r["depth"]))
        if row is None or row["rule"] != r["rule"]:
            raise SystemExit(f"shared-ids has no id for {r['what']} {r['first']}-{r['last']} ({r['size']} words, depth {r['depth']}, rule {r['rule']})")
        gid[r["n"]] = row["id"]
        basis[row["id_basis"]] += 1
    if len(set(gid.values())) != len(gid):
        raise SystemExit("two groups with one id")
    fixed = 0                                               # the words MACULA gives no number of their own (shared-ids numbers/)
    with open(shared / "numbers" / "macula_number_fixes.tsv", encoding="utf-8") as f:
        fix = {int(r[0][1:]): r[2] for r in (l.rstrip("\n").split("\t") for l in list(f)[1:]) if r[0][0] == T}
    for x in tree.words:
        if x["id"] in fix:
            n = fix[x["id"]]
            x["lexeme"], x["sub"], fixed = int(n.rstrip("abcdefghij")), (ord(n[-1]) - 96 if n[-1].isalpha() else 0), fixed + 1
    tid = lambda x: int(w(x)) if x else 0
    sid = lambda g: int(gid[g]) if g else 0
    for x in tree.words:
        x.update(id=tid(x["id"]), sentence=sid(x["sentence"]), parent=sid(x["parent"]))
    for g in tree.nodes:
        g.update(id=sid(g["id"]), sentence=sid(g["sentence"]), parent=sid(g["parent"]), **{k: tid(g[k]) for k in ("head", "first", "last", "content", "prep") if k in g})
    report = check.report(tree.words, tree.nodes)
    out.mkdir(parents=True, exist_ok=False)
    cols_w, cols_g = (greek.WORD_COLUMNS, greek_heads.NODE_COLUMNS) if text == "greek" else (hebrew.WORD_COLUMNS, hebrew.NODE_COLUMNS)
    # the word a word hangs on, on the word's own row (v0.4, lashon): the head of the group above the highest group the word leads; 0 at the top of a sentence.
    # Its role and relation there are that highest group's (the word's own where it leads none). The groups say the same; this is one way of reading every text.
    group = {g["id"]: g for g in tree.nodes}
    for x in tree.words:
        cur, g = x, group.get(x["parent"])
        while g is not None and g["head"] == x["id"]:
            cur, g = g, group.get(g["parent"])
        x["hangs on"], x["role where it hangs"], x["relation where it hangs"] = (g["head"], cur["role"], cur["relation"]) if g is not None else (0, 0, 0)
    cols_w = cols_w + ("hangs on", "role where it hangs", "relation where it hangs")
    if text == "tanakh":
        cols_w += ("joined to the word before",)            # the maqaf (v0.6)
    cols_w, cols_g = cols_w + ("text",), cols_g + ("text",)             # every row says its text (2026-12-23); the id's first digit says the same
    for r in tree.words + tree.nodes:
        r["text"] = number
    for name, rows, cols in (("words", tree.words, cols_w), ("groups", tree.nodes, cols_g)):
        with open(out / f"{name}.tsv", "w") as f:
            f.write("\t".join(registry.to_numbers(list(cols))) + "\n")
            f.writelines("\t".join(str(r[c]) for c in cols) + "\n" for r in rows)
    if text == "tanakh":                                    # the old Greek translation's dictionary word for a word, where MACULA Hebrew names its number (a file of its own)
        with open(out / "old_greek.tsv", "w") as f:
            f.write("\t".join(registry.to_numbers(["id", "language", "lexeme", "source's number", "text"])) + "\n")
            greek_rows, greek_fig = old_greek(tree.greek)
            f.writelines(f"{tid(i)}\t3\t{g}\t{n}\t{number}\n" for i, g, n in greek_rows)
    with open(out / "rules.tsv", "w") as f:
        f.write("number\tsource rule\n")
        f.writelines(f"{k}\t{name}\n" for name, k in sorted(tree.rules.items(), key=lambda r: r[1]))
    registry.write_names(out / "names.en.tsv")
    repo, lowfat, nodes, files = (GREEK, LOWFAT, NODES, "[0-9]*.xml") if text == "greek" else (HEBREW, HEBREW_LOWFAT, HEBREW_NODES, "[0-9]*.xml")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    sums = lambda d: hashlib.sha256("".join(hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.glob(files))).encode()).hexdigest()
    meta = {"source": f"github:Clear-Bible/macula-{'greek' if text == 'greek' else 'hebrew'} {commit}", "lowfat": sums(lowfat), "nodes": sums(nodes), "report": report,
            "id basis": dict(basis), "dictionary numbers from shared-ids": fixed, "groups by class": dict(collections.Counter(g["class"] for g in tree.nodes)),
            "not numbered (source value: places)": {f"{a}: {' '.join(v.split())[:60]}": n for (a, v), n in sorted(tree.unknown.items(), key=lambda r: -r[1])}}
    meta["who leads a run of joined parts"] = dict(tree.runs)
    if text == "greek":
        meta["cells changed by the fuller files"] = len(changes)
        meta["pronouns whose person is read from the source's form code"] = tree.pronoun_persons
    else:
        agree = hebrew.against_source(tree)
        meta["the old Greek translation's dictionary word"] = {**greek_fig, "words with a Greek word that has no number in the source: no row": tree.greek_only}
        meta.update({"stems of written words": dict(tree.stems), "articles hidden in a preposition (no word here)": tree.hidden, "names of several written words (a group each)": tree.names,
                     "the source's head mark against ours": dict(tree.named), "sentences whose one group without class or rule is the sentence itself": tree.merged,
                     "heads as the source names them": [sum(a for a, _ in agree.values()), sum(b for _, b in agree.values())]})
    (out / "build.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")
    return meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", choices=list(TEXTS), default="greek")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--shared-ids", type=Path, required=True, help="a shared-ids release from v0.2 (groups/greek_tree.parquet, groups/tanakh_tree.parquet)")
    a = ap.parse_args()
    print(json.dumps(build(a.out, a.shared_ids, a.text), ensure_ascii=False, indent=1))

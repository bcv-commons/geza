"""Shared ids and numbers for the source texts: one number for one thing (agreed with lashon, 2026-12-22). Nothing is uploaded.

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.build_shared_ids --out DIR [--before DIR_OF_LAST_RELEASE]

An id is a text number followed by the id inside the text, digits only:
  word 11 digits (book 2, chapter 3, verse 3, word 3); Hebrew word part 12 (+ part); group = first word (Greek) or first word part
  (Hebrew, as the tree orders them) + size, 3 digits (how many words / parts, a count, not a span) + level, 1 digit.
Levels: 0-5 MACULA's (0 the word itself, then upward among groups with the same start and size); 6-9 our own cuts, upward from 6;
size 000: a group without a word, on its verb: 6 subject, 7 object, 8 receiver.
MACULA's published node ids (`nodeId`) are these ids, in Greek throughout. In Hebrew an article that hides in a preposition has no
letters and no part number: MACULA gives it the preposition's id. Here it is <preposition's part> + 0009 (no word, level 9). The few
Hebrew ids that are missing or wrong are made by the rule. The tree files' `morphId` is NOT the part number: it counts the hidden
article, and takes a name of two written words (Tubal-cain) as one word; it is read only to put the leaves in order.

DIR/texts.tsv
DIR/groups/tanakh_nodes.parquet, greek_nodes.parquet          MACULA's branching nodes (a leaf is its word: size 001, level 0)
DIR/groups/tanakh_clauses, tanakh_constituents, tanakh_added, greek_lines, greek_constituents (.parquet)   our tables -> group id
DIR/numbers/dictionary_words.tsv, written_forms.tsv, macula_number_fixes.tsv, hebrew_nt_words.parquet, septuagint_words.parquet
DIR/macula-hebrew-node-ids/repeated_or_missing.tsv            for MACULA's makers
DIR/figures.json
The number of a dictionary word is never changed or reused: --before reads the last release's tables and keeps them.
"""
from __future__ import annotations

import argparse
import bisect
import collections
import csv
import json
import sqlite3
import unicodedata
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher
from multiprocessing import Pool
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from macula import build_bridge_corpus as bb

HERE = Path(__file__).resolve().parent
D = HERE / "data"
NODES = {"hbo": D / "macula-nodes/hebrew/WLC/nodes", "grc": D / "macula-nodes/greek/Nestle1904/nodes"}
SCHEME = D / "releases-2026-12-02/tanakh-clause-scheme-v0.5/data"
LINES = D / "releases-2026-12-14b/greek-nt-clause-layout-v0.12/data/clauses.parquet"
GREEK_CONS = D / "referent-counts-v0.3/data/constituents.parquet"
HNT = D / "releases-2026-12-07/hebrew-nt-source-v0.6"
ANALYSIS = D / "bridge-corpus/inputs/hebrew-nt-analysis@v0.22"
LINKS = D / "bridge-corpus/inputs/hebrew-nt-bridge@v0.4/links"
TEXTS = [(1, "wlc", "Tanakh (Hebrew and Aramaic), Westminster Leningrad Codex, MACULA Hebrew", "11", "12", "16"),
         (2, "n1904", "Greek New Testament, Nestle 1904, MACULA Greek", "11", "", "15"),
         (3, "lxx", "Septuagint, GLAUx (KU Leuven); a word's id is GLAUx's own id of the word, which says nothing of its place", "9", "", ""),
         (4, "scg", "Hebrew New Testament, Salkinson-Ginsburg", "11", "12", "16"),
         (5, "del", "Hebrew New Testament, Delitzsch", "11", "12", "16")]
TEXT = {p: str(n) for n, p, *_ in TEXTS}
ROLE = {"s": "S", "o": "O", "o2": "O2", "io": "IO", "p": "P", "pp": "PP", "adv": "ADV", "v": "V"}
CLAUSE = ("CL", "S")
WORDLESS = {"s": 6, "o": 7}
DICT_FROM, GREEK_FROM = 920000, 950000                 # written forms keep 900001-; dictionary words 920001-; Greek 950001-
GREEK_WORDS = [("ἐκπερισσῶς", "other"), ("Ἀρνί", "name"), ("εἰκοσιτρεῖς", "other"), ("ὑπερεκπερισσοῦ", "other"),
               ("ὑπερεκπερισσῶς", "other"), ("δισμυριάς", "other"), ("ἄμωμον", "other")]
TANAKH_FIX = {"070090410032": "0725", "070190130041": "2050b", "130020520071": "7204a", "380020130061": "5921", "380020130062": "3963a"}


def bare(x: str | None) -> str | None:
    return x.split(":")[-1] if x else None


def read_tree(f: str) -> list[tuple]:
    """(macula id, cat, rule, morph id of a leaf, is a leaf, parent index), parents before children"""
    out = []

    def walk(e, up):
        me = len(out)
        ks = [k for k in e if k.tag == "Node"]
        out.append((e.get("nodeId"), e.get("Cat"), e.get("Rule"), None if ks else e.get("morphId") or e.get("n")[1:], not ks, up))
        for k in ks:
            walk(k, me)
    for t in ET.parse(f).getroot().iter("Tree"):
        for n in t:
            if n.tag == "Node":
                walk(n, None)
    return out


def spine(lang: str) -> dict[str, str]:
    db = sqlite3.connect(f"file:{HERE / 'macula-spine.db'}?mode=ro", uri=True)
    return dict(db.execute("select key, class from macula_words where lang=? order by key", (lang,)))


def number_leaves(leaves: list[tuple], parts: dict[str, str]) -> tuple[dict, dict, dict]:
    """leaves of the corpus as (key, macula id, cat, morph id) -> {key: part}, {key: last part it covers}, {key: how it was numbered}"""
    w = len(next(iter(parts)))
    order = sorted(leaves, key=lambda x: x[3])
    names = list(parts)
    at = {k: i for i, k in enumerate(names)}
    part, how, taken = {}, {}, set()
    prev = None                                            # (key, macula id, cat) of the leaf before
    for k, m, cat, _ in order:
        if m and prev and cat == "art" and prev[2] == "prep" and m == prev[1] and prev[0] in part:
            part[k], how[k] = part[prev[0]], "hidden article"
        elif m and m[:w] in parts and m[:w] not in taken:
            part[k], how[k] = m[:w], "macula"
            taken.add(m[:w])
        prev = (k, m, cat)
    last = None
    for n, (k, m, cat, _) in enumerate(order):             # missing or wrong: the part after the last one, if it is free
        if k in part:
            last = part[k]
            continue
        i = at[last] + 1
        nxt = next((part[x[0]] for x in order[n + 1:n + 400] if x[0] in part), None)
        if cat == "art" and order[n - 1][2] == "prep" and parts[names[i]] != "art":
            part[k], how[k] = last, "hidden article"
            continue
        while names[i] in taken or (parts[names[i]] != cat and nxt and names[i + 1] < nxt):
            i += 1
        assert names[i] not in taken and (nxt is None or names[i] < nxt), (k, m, cat, last, nxt)
        part[k], how[k] = last, _ = names[i], "by order"
        taken.add(last)
    end = {}
    seq = [k for k, *_ in order if how[k] != "hidden article"]
    for a, b in zip(seq, [*seq[1:], None]):                # a leaf of two written words runs up to the next leaf
        i, e = at[part[a]], at[part[b]] if b else len(names)
        assert e > i, (a, b, part[a], part[b])
        end[a] = names[e - 1]
    for k, *_ in order:
        if how[k] == "hidden article":
            end[k] = part[k]
    return part, end, how


def nodes(lang: str) -> list[dict]:
    with Pool(8) as p:
        files = p.map(read_tree, sorted(str(x) for x in NODES[lang].glob("*.xml")))
    t = TEXT["wlc" if lang == "hbo" else "n1904"]
    part, end, how = number_leaves([((n, i), x[0], x[1], x[3]) for n, f in enumerate(files) for i, x in enumerate(f) if x[4]], spine(lang))
    names = {k: i for i, k in enumerate(spine(lang))}
    covers = {k: names[end[k]] - names[part[k]] + 1 for k in part}
    rows, level = [], collections.Counter()
    for n, f in enumerate(files):
        new = [None] * len(f)
        kids = collections.defaultdict(list)
        for i in range(len(f) - 1, -1, -1):                # children before parents
            m, cat, rule, _, leaf, up = f[i]
            if leaf:
                a, lo, hi, size = part[(n, i)], part[(n, i)], end[(n, i)], 1
                shown = 0 if how[(n, i)] == "hidden article" else covers[(n, i)]
                tail = "0009" if how[(n, i)] == "hidden article" else "0010"
                level[(a, 1)] = max(level[(a, 1)], 1)
            else:
                ks = kids[i][::-1]
                a, lo, hi, size = ks[0]["start"], min(k["lo"] for k in ks), max(k["hi"] for k in ks), sum(k["size"] for k in ks)
                shown = sum(k["shown"] for k in ks)
                tail = f"{size:03d}{level[(a, size)]}"
                assert level[(a, size)] <= 5, (a, size)
                level[(a, size)] += 1
            new[i] = dict(id=t + a + tail, up=up, cat=cat, rule=rule, start=a, lo=lo, hi=hi, first=t + lo, last=t + hi, size=size, shown=shown, leaf=leaf,
                          macula_id=m, how=how.get((n, i)))
            if up is not None:
                kids[up].append(new[i])
        for r in new:
            r["parent"] = new[r["up"]]["id"] if r["up"] is not None else None
        rows += new
    assert len({r["id"] for r in rows}) == len(rows)
    return rows


class Cuts:
    """group ids for our own tables: the MACULA node where exactly one row claims it, else a cut of our own (level 6-9)"""

    def __init__(self, rows):
        self.span = collections.defaultdict(list)
        self.clauses = [r for r in rows if r["cat"] == "CL"]
        self.leaves = [r for r in sorted((r for r in rows if r["leaf"]), key=lambda r: (r["start"], r["how"] == "hidden article"))]
        self.word = collections.defaultdict(list)
        for i, r in enumerate(self.leaves):
            for w in {r["lo"][:11], r["hi"][:11]}:
                self.word[w].append(i)
        for r in rows:                                  # parents come before children: the first match is the highest node
            self.span[(r["lo"][:11], r["hi"][:11])].append(r)
        self.t = rows[0]["id"][0]
        self.rows = rows
        self.own = collections.Counter()

    def mint(self, first: str, size: int) -> str:
        lv = 6 + self.own[(first, size)]
        self.own[(first, size)] += 1
        if lv > 9:
            raise SystemExit(f"more than four cuts of our own at {first} size {size}")
        return f"{self.t}{first}{size:03d}{lv}"

    def settle(self, claims: list[tuple]) -> list[tuple]:
        """[(node id | None, first leaf, size)] -> [(id, basis)]"""
        n = collections.Counter(c[0] for c in claims if c[0])
        return [(c[0], "macula") if c[0] and n[c[0]] == 1 else (self.mint(c[1], c[2]), "own") for c in claims]

    def between(self, a: str, b: str) -> tuple[str, int]:
        x, y = self.word[a][0], self.word[b][-1]
        return self.leaves[x]["start"], y - x + 1

    def part(self, first: str, last: str, role: str) -> str | None:
        c = self.span.get((first, last), [])
        want = ROLE.get(role)
        r = next((x for x in c if x["cat"] == want and not x["leaf"]), None) or \
            next((x for x in c if x["cat"] not in CLAUSE and x["cat"] not in ROLE.values() and not x["leaf"]), None)
        return r["id"] if r else None


def write(p: Path, rows: list[dict]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows), p, compression="zstd")


def tsv(p: Path, rows: list[dict]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys(), delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None)
        w.writeheader()
        w.writerows(rows)


def groups(out: Path, fig: dict) -> None:
    for lang, name in (("hbo", "tanakh"), ("grc", "greek")):
        rows = nodes(lang)
        use = collections.Counter(r["macula_id"] for r in rows if r["macula_id"])
        for r in rows:
            m, own = r["macula_id"], r["id"][1:]
            r["macula"] = "none" if not m else "same" if m == own else "repeated" if use[m] > 1 else "other"
        fig_leaves = collections.Counter(r["how"] for r in rows if r["leaf"])
        branch = [r for r in rows if not r["leaf"]]
        write(out / f"groups/{name}_nodes.parquet", [
            {"id": r["id"], "parent": r["parent"], "cat": r["cat"], "rule": r["rule"], "first": r["first"], "last": r["last"],
             "size": r["size"], "level": int(r["id"][-1]), "macula": r["macula"],
             "macula_id": None if r["macula"] == "same" else r["macula_id"]} for r in branch])
        fig[name] = {"nodes": len(rows), "groups": len(branch), "against MACULA's id": dict(collections.Counter(r["macula"] for r in rows)),
                     "leaves": dict(fig_leaves), "MACULA ids used more than once": sum(v > 1 for v in use.values())}
        if lang == "hbo":
            art = {r["macula_id"] for r in rows if r["how"] == "hidden article" and r["macula_id"]}
            tsv(out / "macula-hebrew-node-ids/repeated_or_missing.tsv", [
                {"nodeId": r["macula_id"] or "", "problem": "missing" if not r["macula_id"] else "repeated" if use[r["macula_id"]] > 1 else "wrong", "Cat": r["cat"], "Rule": r["rule"] or "",
                 "cause": "hidden article" if r["how"] == "hidden article" else "shared with a hidden article" if r["macula_id"] in art else "", "first_part": r["start"], "parts": r["size"],
                 "id_here": r["id"][1:]}
                for r in sorted(rows, key=lambda r: (r["start"], r["size"], r["id"])) if not r["macula_id"] or use[r["macula_id"]] > 1
                or r["macula"] == "other"])
        c = Cuts(rows)
        (tanakh_tables if lang == "hbo" else greek_tables)(out, c, fig[name])


def tanakh_tables(out: Path, c: Cuts, fig: dict) -> None:
    cl = pq.read_table(SCHEME / "clauses.parquet", columns=["clause", "source_clause"]).to_pylist()
    clause = {}
    for r in c.clauses:
        clause.setdefault((r["start"], r["shown"]), r["id"])
    seg = collections.defaultdict(list)
    for s in pq.read_table(SCHEME / "segments.parquet").to_pylist():
        vs = f"{bb_book(s['book']):02d}{s['chapter']:03d}{s['verse']:03d}"
        seg[s["clause"]].append((f"{vs}{s['first_w']:03d}", f"{vs}{s['last_w']:03d}"))
    claims = []
    for r in cl:
        p = (r["source_clause"] or "").split(":")          # cl:o<first part>:<number of parts>, hidden articles not counted
        node = clause.get((p[1][1:], int(p[2]))) if len(p) == 3 else None
        sp = [c.between(a, b) for a, b in sorted(seg[r["clause"]])]
        claims.append((node, sp[0][0], sum(n for _, n in sp)))
    rows = clause_rows = [{"clause": r["clause"], "id": i, "id_basis": b} for r, (i, b) in zip(cl, c.settle(claims))]
    write(out / "groups/tanakh_clauses.parquet", rows)
    fig["clauses"] = dict(collections.Counter(r["id_basis"] for r in rows))

    q = pq.read_table(SCHEME / "constituents.parquet", columns=["clause", "ord", "role", "first", "last"]).to_pylist()
    claims = [(c.part(bare(r["first"]), bare(r["last"]), r["role"]), *c.between(bare(r["first"]), bare(r["last"]))) for r in q]
    rows = [{"clause": r["clause"], "ord": r["ord"], "id": i, "id_basis": b} for r, (i, b) in zip(q, c.settle(claims))]
    write(out / "groups/tanakh_constituents.parquet", rows)
    fig["constituents"] = dict(collections.Counter(r["id_basis"] for r in rows))

    verb = {k for (k,) in sqlite3.connect(f"file:{HERE / 'trees-macula.db'}?mode=ro", uri=True).execute(
        "select key from words where corpus='hbo' and class='verb'")}
    rows, seen = [], set()
    for r in pq.read_table(SCHEME / "added.parquet", columns=["clause", "verb", "role"]).to_pylist():
        w = bare(r["verb"])[:11]
        part = next((c.leaves[k]["start"] for k in c.word[w] if c.leaves[k]["start"] in verb), None)
        i = f"{c.t}{part}000{WORDLESS[r['role']]}" if part and r["role"] in WORDLESS else None
        why = "no role" if r["role"] not in WORDLESS else "no verb part" if not part else "same verb and role twice" if i in seen else ""
        seen.add(i)
        rows.append({"clause": r["clause"], "verb": "1" + w, "role": r["role"], "id": None if why else i, "no_id": why or None})
    write(out / "groups/tanakh_added.parquet", rows)
    fig["added"] = dict(collections.Counter(r["no_id"] or "id" for r in rows))
    tanakh_tree(out, c, fig, cl, clause_rows, seg)


def tanakh_tree(out: Path, c: Cuts, fig: dict, cl: list, clause_rows: list, seg: dict) -> None:
    """v0.2: the groups of MACULA's simpler (lowfat) trees, as the numbered tree has them. A node of the fuller tree is known by its
    written parts (a hidden article is no word of the tree)."""
    from macula.numbered_tree import tree as nt
    names = list(spine("hbo"))
    at = {k: i for i, k in enumerate(names)}
    words, by, roots = {}, collections.defaultdict(list), []
    for r in reversed(c.rows):                              # children before parents
        if r["leaf"]:
            mine = set() if r["how"] == "hidden article" else {int(k) for k in names[at[r["lo"]]:at[r["hi"]] + 1]}
            if len(mine) > 1:                               # a name of several written words: one leaf, a group of the tree
                by[frozenset(mine)].append((r["id"][1:], "name", ""))
        else:
            mine = words.pop(r["id"], set())
            if mine:
                by[frozenset(mine)].append((r["id"][1:], r["cat"] or "", r["rule"] or ""))
        if r["parent"]:
            words.setdefault(r["parent"], set()).update(mine)
        else:
            roots.append(r["id"][1:])
    by = {k: v[::-1] for k, v in by.items()}                # the outermost first
    earlier = {}
    for r, x in zip(cl, clause_rows):
        if x["id_basis"] == "own":
            parts = frozenset(int(k) for a, b in seg[r["clause"]] for k in names[bisect.bisect_left(names, a):bisect.bisect_right(names, b + "9")])
            earlier[(min(parts), len(parts))] = (x["id"][1:], parts)
    taken = collections.defaultdict(set)
    for (first, size), n in c.own.items():
        taken[(int(first), size)] |= set(range(6, 6 + n))
    rows, basis = nt.table(nt.keyed(nt.raw("tanakh")[0]), by, roots[::-1], earlier, taken, "tanakh")
    write(out / "groups/tanakh_tree.parquet", rows)
    fig["tree"] = {"sentences": sum(r["what"] == "sentence" for r in rows), "groups": sum(r["what"] == "group" for r in rows), "id basis": basis,
                   "names of several written words": sum(r["cat"] == "name" for r in rows)}


def greek_tables(out: Path, c: Cuts, fig: dict) -> None:
    ln = pq.read_table(LINES, columns=["first", "last", "words"]).to_pylist()
    claims = []
    for r in ln:
        k = (r["first"], r["last"])
        n = len(r["words"])
        node = next((x["id"] for x in c.span.get(k, []) if x["cat"] == "CL" and x["size"] == n), None)
        claims.append((node, r["first"], n))
    rows = [{"line": r["first"], "id": i, "id_basis": b} for r, (i, b) in zip(ln, c.settle(claims))]
    lines_own = {(int(r["first"]), len(r["words"])): (x["id"][1:], frozenset(int(bare(w)[:11]) for w in r["words"])) for r, x in zip(ln, rows) if x["id_basis"] == "own"}
    write(out / "groups/greek_lines.parquet", rows)
    fig["lines"] = dict(collections.Counter(r["id_basis"] for r in rows))
    q = pq.read_table(GREEK_CONS, columns=["clause_key", "ord", "role", "first", "last"]).to_pylist()
    claims = [(c.part(r["first"], r["last"], r["role"]), *c.between(r["first"], r["last"])) for r in q]
    rows = [{"line": r["clause_key"], "ord": r["ord"], "id": i, "id_basis": b} for r, (i, b) in zip(q, c.settle(claims))]
    write(out / "groups/greek_constituents.parquet", rows)
    fig["constituents"] = dict(collections.Counter(r["id_basis"] for r in rows))
    # v0.2: the groups of MACULA's simpler (lowfat) trees, as the numbered tree has them. Levels our tables use are not given again;
    # a wrapper group with exactly the words of a clause line that has an id of its own is that line
    from macula.numbered_tree import tree as nt
    taken = collections.defaultdict(set)
    for (first, size), n in c.own.items():
        taken[(int(first), size)] |= set(range(6, 6 + n))
    rows, basis = nt.table(nt.keyed(nt.raw("greek")[0]), *nt.node_ids(nt.NODES), lines_own, taken, "greek")
    write(out / "groups/greek_tree.parquet", rows)
    fig["tree"] = {"sentences": sum(r["what"] == "sentence" for r in rows), "groups": sum(r["what"] == "group" for r in rows), "id basis": basis}


_books: dict = {}


def bb_book(b: str) -> int:
    if not _books:
        for k, n in sqlite3.connect(f"file:{HERE / 'macula-spine.db'}?mode=ro", uri=True).execute(
                "select book, min(substr(key,1,2)) from macula_words group by book"):
            _books[k] = int(n)
    return _books[b]


# ------------------------------------------------------------------ dictionary words outside the lexicon
GREEK_LETTER = dict(zip("βγδζθκλμνξπρσςτφχψ", ["ב", "ג", "ד", "ז", "ת", "ק", "ל", "מ", "נ", "כס", "פ", "ר", "ס", "ס", "ט", "פ", "כ", "פס"]))
FOLD = str.maketrans("שצתחק", "ססטככ")
ENDINGS = ("ותיהמ ותיכמ יהמ יכמ ותיו ינו ותי ימ ינ ות יו יכ יה הו כמ המ נו תי תמ י ו ה ת כ").split()
APART = {frozenset(("אלכסנדריא", "והאלכסנדריימ"))}     # read by hand: the city and its people


def ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def skeleton(c: str) -> str:
    return "".join(x for x in c if x not in "אהוי")


def fold(c: str) -> str:
    return skeleton(c).translate(FOLD).replace("ע", "")


def like_greek(form: str, lemma: str) -> float:
    g = "".join(GREEK_LETTER.get(x, "") for x in unicodedata.normalize("NFD", lemma.lower()))
    return ratio(fold(form), fold(g))


def stems(c: str) -> set[str]:
    return {c} | {c[:-len(e)] for e in ENDINGS if c.endswith(e) and len(c) - len(e) >= 3}


LXX = HERE.parents[1] / "shoresh" / "lxx" / "data"


def septuagint(before: Path | None, taken: dict) -> tuple:
    """Numbers for the Septuagint's dictionary words that the Greek New Testament does not have (GLAUx's dictionary words, as our word stores hold them:
    the words without a New Testament number). A dictionary word that is, letter for letter, one of MACULA Greek's with one number, or one of `taken`
    (the Greek words numbered here before), takes that number; every other gets a number of its own from the Greek stretch, never changed after.
    A dictionary word that is not made of Greek letters only (a misreading with a loose accent, a hyphen, a numeral sign) gets no number.
    -> rows for dictionary_words.tsv, rows for septuagint_words.parquet, figures"""
    nfc = lambda s: unicodedata.normalize("NFC", s)
    nt = collections.defaultdict(set)
    for l, s in sqlite3.connect(f"file:{HERE / 'trees-macula.db'}?mode=ro", uri=True).execute("select lemma, strong from words where corpus='grc' and lemma is not null"):
        nt[nfc(l)].add(s)
    count, forms, where = collections.Counter(), collections.defaultdict(set), []
    for file, only in (("lxx-glaux.db", ""), ("lxx-glaux-dan-theodotion.db", " and book = 'DAN'")):
        db = sqlite3.connect(f"file:{LXX / file}?mode=ro", uri=True)
        for i, l, sf in db.execute("select glaux_id, lemma, surface from lxx_words where strong is null" + only):
            count[nfc(l)] += 1
            forms[nfc(l)].add(sf)
            where.append((f"3{i}", nfc(l)))
    letters = lambda w: all(unicodedata.category(c)[0] == "L" and unicodedata.name(c, "").startswith("GREEK") for c in w)
    broken = {l for l in count if not letters(l)}
    lost = sum(count.pop(l) for l in broken)
    where = [(i, l) for i, l in where if l not in broken]
    old = {}
    if before:
        with (before / "numbers/dictionary_words.tsv").open(encoding="utf-8") as f:
            old = {nfc(r["word"]): int(r["number"]) for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE) if r["language"] == "grc"}
    number, how = {}, collections.Counter()
    nxt = max([GREEK_FROM + len(taken), *old.values()])
    for l in sorted(count):
        own = [s for s in nt.get(l, ()) if s and s.isdigit()]
        if l in taken:
            number[l], kind = taken[l], "a Greek word numbered here before"
        elif len(nt.get(l, ())) == 1 and own:
            number[l], kind = int(own[0]), "MACULA Greek's own number (the same dictionary word, letter for letter)"
        elif l in old:
            number[l], kind = old[l], "a number of its own"
        else:
            nxt += 1
            number[l], kind = nxt, "a number of its own"
        how[kind] += 1
    rows = [{"number": number[l], "language": "grc", "word": l, "kind": "name" if l[:1].isupper() else "other", "joined": "not joined", "forms": len(forms[l]),
             "scg": 0, "del": 0, "greek": ""} for l in sorted(count, key=lambda l: number[l]) if number[l] > GREEK_FROM and l not in taken]
    fig = {"dictionary words": len(count), "words": len(where), "not made of Greek letters only, no number": {"dictionary words": len(broken), "words": lost}, "by number": dict(how), "names (written with a capital)": sum(1 for r in rows if r["kind"] == "name"),
           "dictionary words that stand once only": sum(1 for l, n in count.items() if n == 1 and number[l] > GREEK_FROM)}
    return rows, [{"id": i, "number": number[l]} for i, l in sorted(where)], fig


def dictionary(out: Path, fig: dict, before: Path | None) -> None:
    db = sqlite3.connect(f"file:{HERE / 'trees-macula.db'}?mode=ro", uri=True)
    proper = {k for (k,) in db.execute("select key from words where corpus='grc' and wtype='proper'")}
    forms, count, greek, where = {}, collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter), []
    for ed, pre in (("heb_scg", "scg"), ("heb_mod", "del")):
        parts = {bb.part_key(x["part_id"]): x for x in pq.read_table(HNT / ed / "parts.parquet").to_pylist() if x["level"] == 1}
        for x in parts.values():
            if x["lexeme"].startswith("hbo:new-"):
                count[int(x["strong"])][pre] += 1
                where.append((TEXT[pre] + bare(x["part_id"]), int(x["strong"])))
        with (HNT / ed / "new_lexemes.tsv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                forms.setdefault(int(r["strong"]), r)
        moved = bb.bridge_parts(ANALYSIS, ed) or {}
        for r in pq.read_table(LINKS / f"{ed}.parquet").to_pylist():
            k = (r["book"], r["chapter"], r["verse"], r["i"], r["part"])
            x = parts.get(moved.get(k, k))
            if x and x["lexeme"].startswith("hbo:new-"):
                greek[int(x["strong"])][(r["greek_strong"], r["greek_lemma"], r["greek_class"], r["greek_id"].lstrip("n") in proper)] += 1
    info = {}
    for n in sorted(count):                                # a form no word carries any more gets no dictionary number
        c, g = forms[n]["consonants"], greek.get(n)
        top, k = g.most_common(1)[0] if g else (None, 0)
        if top and k / sum(g.values()) < .5:
            top = None
        kind = "other"
        if top and top[3]:
            kind = "name" if len(c) >= 3 and like_greek(c, top[1]) >= .5 else "unsure"
        info[n] = dict(c=c, top=top, kind=kind)
    up, basis = {n: n for n in info}, {}

    def root(x):
        while up[x] != x:
            x = up[x]
        return x

    by = collections.defaultdict(list)
    for n, v in info.items():
        if v["top"]:
            by[v["top"][0]].append(n)
    for ns in by.values():
        for i, a in enumerate(ns):
            for b in ns[:i]:
                x, y = info[a], info[b]
                if frozenset((x["c"], y["c"])) in APART:
                    continue
                why = None
                if x["c"] == y["c"] and len(x["c"]) >= 2:
                    why = "lemma"
                elif min(len(x["c"]), len(y["c"])) >= 3:
                    if x["kind"] == y["kind"] == "name":
                        s, t = skeleton(x["c"]), skeleton(y["c"])
                        if ratio(x["c"], y["c"]) >= .7 or (len(s) >= 2 and ratio(s, t) >= .8):
                            why = "greek"
                    elif not x["top"][3] and x["top"][2] in ("noun", "adj", "verb") and stems(x["c"]) & stems(y["c"]):
                        why = "greek"
                if why:
                    basis.setdefault(a, why)
                    basis.setdefault(b, why)
                    ra, rb = root(a), root(b)
                    up[max(ra, rb)] = min(ra, rb)
    number, old = {}, {}
    if before:
        with (before / "numbers/written_forms.tsv").open(encoding="utf-8") as f:
            old = {int(r["form_number"]): int(r["number"]) for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}
    nxt = max([DICT_FROM, *old.values()])
    members = collections.defaultdict(list)
    for n in info:
        members[root(n)].append(n)
    for r in sorted(members):
        had = sorted({old[n] for n in members[r] if n in old})
        if had:
            number[r] = had[0]
        else:
            nxt += 1
            number[r] = nxt
    words, frm = [], []
    for r in sorted(members, key=lambda r: number[r]):
        ns = sorted(members[r], key=lambda n: (-sum(count[n].values()), n))
        kinds = {info[n]["kind"] for n in ns}
        kind = "name" if "name" in kinds else "unsure" if "unsure" in kinds else "other"
        words.append({"number": number[r], "language": "hbo", "word": forms[ns[0]]["lemma"], "kind": kind,
                      "joined": "not joined" if len(ns) == 1 else "+".join(sorted({basis[n] for n in ns if n in basis})), "forms": len(ns),
                      "scg": sum(count[n]["scg"] for n in ns), "del": sum(count[n]["del"] for n in ns),
                      "greek": (info[ns[0]]["top"] or ("",))[0]})
    for i, (w, kind) in enumerate(GREEK_WORDS, 1):
        words.append({"number": GREEK_FROM + i, "language": "grc", "word": w, "kind": kind, "joined": "not joined", "forms": 1,
                      "scg": 0, "del": 0, "greek": ""})
    for n in sorted(info):
        frm.append({"form_number": n, "number": number[root(n)], "consonants": info[n]["c"], "class": forms[n]["class"],
                    "joined": {"lemma": "by lemma", "greek": "by the Greek word"}.get(basis.get(n), "not joined"),
                    "kind": info[n]["kind"], "greek": (info[n]["top"] or ("",))[0], "scg": count[n]["scg"], "del": count[n]["del"]})
    lxx_rows, lxx_where, lxx_fig = septuagint(before, {unicodedata.normalize("NFC", w): GREEK_FROM + i for i, (w, _) in enumerate(GREEK_WORDS, 1)})
    words += lxx_rows
    if len({w["number"] for w in words}) != len(words):
        raise SystemExit("two dictionary words with one number")
    write(out / "numbers/septuagint_words.parquet", lxx_where)
    tsv(out / "numbers/dictionary_words.tsv", words)
    tsv(out / "numbers/written_forms.tsv", frm)
    write(out / "numbers/hebrew_nt_words.parquet", [{"id": i, "number": number[root(n)], "form_number": n} for i, n in sorted(where)])
    sp = sqlite3.connect(f"file:{HERE / 'macula-spine.db'}?mode=ro", uri=True)
    gn = {unicodedata.normalize("NFC", w): GREEK_FROM + i for i, (w, _) in enumerate(GREEK_WORDS, 1)}
    fixes = []
    for k, s, l, lang in sp.execute("select key, strong, lemma, lang from macula_words where strong='0' or strong like '%|%' "
                                    "or (lang='grc' and strong like '%+%') order by key"):
        fixes.append({"id": ("1" if lang == "hbo" else "2") + k, "macula_strong": s,
                      "number": TANAKH_FIX[k] if lang == "hbo" else gn[unicodedata.normalize("NFC", l)]})
    tsv(out / "numbers/macula_number_fixes.tsv", fixes)
    fig["numbers"] = {"written forms": len(info), "dictionary words": len(members), "kinds": dict(collections.Counter(w["kind"] for w in words if w["language"] == "hbo")),
                      "forms joined": dict(collections.Counter(f["joined"] for f in frm)), "word parts": len(where), "fixes": len(fixes),
                      "words in both editions": sum(1 for w in words if w["scg"] and w["del"]), "septuagint": lxx_fig}


def build(out: Path, before: Path | None = None) -> dict:
    fig: dict = {}
    out.mkdir(parents=True)
    tsv(out / "texts.tsv", [dict(zip(("text", "prefix", "name", "word_digits", "part_digits", "group_digits"), t)) for t in TEXTS])
    dictionary(out, fig, before)
    groups(out, fig)
    if before:                                              # no published id changes: every row of every group table of the last release is kept
        fig["rows added to a group table of the last release"] = {}
        for f in sorted((before / "groups").glob("*.parquet")):
            old, new = pq.read_table(f), pq.read_table(out / "groups" / f.name)
            if old.equals(new):
                continue
            if old.schema.names != new.schema.names:
                raise SystemExit(f"groups/{f.name}: the columns are not the last release's")
            rows = lambda t: collections.Counter(zip(*(t.column(c).to_pylist() for c in t.schema.names)))
            lost = rows(old) - rows(new)
            if lost:
                raise SystemExit(f"groups/{f.name}: {sum(lost.values())} rows of the last release are changed or gone, e.g. {next(iter(lost))}")
            fig["rows added to a group table of the last release"][f.name] = new.num_rows - old.num_rows
    (out / "figures.json").write_text(json.dumps(fig, indent=1, ensure_ascii=False) + "\n")
    return fig


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--before", type=Path)
    a = ap.parse_args()
    if a.out.exists():
        raise SystemExit(f"{a.out} exists")
    print(json.dumps(build(a.out, a.before), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

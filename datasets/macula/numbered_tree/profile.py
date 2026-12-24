# SPDX-License-Identifier: MIT
"""What each word class carries: the profile of a numbered tree (lashon's request of 2026-12-23; the index of synthesis, stated for every word class).

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.numbered_tree.profile --tree DIR_WITH_WORDS_AND_GROUPS --out DIR

The method is written apart from this program, in profile_method.md (method 1), and this program follows it; a release ships both the method and a
record of how its texts were measured.

It reads nothing but a tree's words and groups (field numbers as column names), so the same program runs on the tree of any text. No judgement: every
value follows from the tree by the rules below, and 0 stands where the tree does not tell.

A WRITTEN WORD is a stem (field 40 = 1) with the parts before it (2) and after it (3), in the order of the text; without field 40 every row is a word of
its own. Its word class, language, form group (of a verb) and pronoun kind (of a pronoun) are its stem's. Rows with form group 0 and pronoun kind 0 are
every word of the class; the finer rows repeat some of them. Every row begins with its text (field 71; 0 where the tree does not say it).

What a word carries, one row for each way (profile):
  - a field of the stem itself (of part 0): by the choice of stem or pattern (4) for field 20, else in the word's own form (6; the tree does not tell
    whether together with other fields or alone, nor where in the form: place 0);
  - a part written into the word (how 1), with the part's word class, its place, and one more row for each field the part has;
  - an article the group has though no article row hangs on the group's head (how 7): it lies in a part before the stem;
  - a word beside it (how 5): an article, preposition, joining word or particle that is a written word of its own and hangs on this word (relation 3,
    7, 8 or 9), with its place and one more row for each field it has.
Whose a stem's field is (profile, with every count in agreement): the tree is read as words hanging on words (a word hangs on the head of the group above
the highest group it leads, by that group's role or relation). A pair is two such words that both carry the field; a gender pair with "common" on either
side is no pair (that form does not tell the gender). `same by chance` is what the two words' own values would give if they had nothing to do with each
other (the sum over the values of: pairs with it on this side x pairs with it on the other side / pairs). Read for copying are: the word describes or is
the article of the other (relations 2 and 3), and the other is the word's subject (role 2). A field counts as copied (2) where, of at least 100 such
pairs, `same` lies at least half of the way from `same by chance` to all of them; as the word's own (1) where there are 100 pairs and it does not; 0
with fewer pairs (the tree does not tell).
"""
from __future__ import annotations

import argparse
import collections
import csv
from pathlib import Path

from . import numbers as N
from . import other_names
from . import registry

F = registry.BY_NAME
GRAMMAR = tuple(range(11, 21)) + (F["verb form"],)
FUNCTION = (40, 50, 51, 52)                 # article, preposition, joining word, particle
HANGS = (3, 7, 8, 9)                        # article; joining word, object mark and preposition on their group
COPIES = lambda side, role, relation: side == 1 and relation in (2, 3) or side == 2 and role == 2
PAIRS = 100
COMMON = (13, 4)                            # gender: common
PROFILE = ("text", "language", "class", "form group", "pronoun kind", "of part", "field", "words", "carrying", "how carried", "place", "whose", "from role", "from relation", "pairs", "same", "same by chance")
AGREEMENT = ("text", "language", "class", "form group", "pronoun kind", "field", "side", "from role", "from relation", "words", "pairs", "same", "same by chance")
SUMMARY = ("text", "language", "class", "form group", "pronoun kind", "words", "fields in all", "most fields", "parts in all", "most parts",
           "stem's fields in all", "marked fields in all", "stem's marked fields in all", "fields per word", "parts per word", "fields per part",
           "marked fields per word", "marked fields per part", "text of the class")
METHOD = 1                                  # the number of the written method (profile_method.md) this program follows
METHOD_FILE = Path(__file__).with_name("profile_method.md")
PLAIN = {(f, v) for f, vs in N.PLAIN.items() for v in vs}


def per(a: int, b: int) -> int:
    """a over b, of a thousand, a half rounded up; 0 where b is 0"""
    return (2000 * a + b) // (2 * b) if b else 0


def parts_known(rows: list, length: int) -> int | None:
    """Method 2 (profile_method.md, part C): the parts of one written word whose rows may lie inside each other. rows: (where it is, first letter, last
    letter), fields 97, 100 and 101; length: the letters of the word. None: not known. Not used for the texts made here: each of their rows is one part."""
    if not rows or any(where in (0, 4, 5) for where, _, _ in rows):
        return None
    pieces = {(a, b) for where, a, b in rows if where in (1, 2)}
    letters = {p: set(range(p[0], p[1] + 1)) for p in pieces}
    # a piece that is nothing but smaller pieces side by side is no part of its own
    own = {p for p in pieces if set().union(*(letters[q] for q in pieces if letters[q] < letters[p])) != letters[p]}
    rest = set(range(1, length + 1)) - set().union(*letters.values())          # letters no row covers: one part more, in however many stretches
    return len(own) + bool(rest)


def read(path: Path) -> list:
    """rows as {field number: value}; a parquet file or the builder's tsv"""
    if path.suffix == ".parquet":
        import pyarrow.parquet as pq
        t = pq.read_table(path)
        cols = [int(c) for c in t.schema.names]
        return [dict(zip(cols, r)) for r in zip(*(t.column(i).to_pylist() for i in range(t.num_columns)))]
    with open(path, encoding="utf-8", newline="") as f:
        rows = csv.reader(f, delimiter="\t")
        cols = [int(c) for c in next(rows)]
        return [dict(zip(cols, map(int, r))) for r in rows]


def form_group(w: dict) -> int:
    if w[8] != 20:
        return 0
    mood, form = w.get(17, 0), w.get(F["verb form"], 0)
    return 2 if mood == 6 or form in (10, 11) else 3 if mood == 5 or form in (8, 9) else 1 if mood or form else 0


def profile(words: list, groups: list) -> tuple:
    words = sorted(words, key=lambda w: w[1])            # an id is a place in the text
    group = {g[1]: g for g in groups}
    part = F["part of word"]
    written, at, before = [], {}, 0         # written words as lists of rows; the written word of every row
    for w in words:
        k = w.get(part, 1)
        if k == 3 or before == 2:           # a part after the stem; or the row before was a part before the stem
            written[-1].append(w)
        else:
            written.append([w])
        at[w[1]], before = len(written) - 1, k
    stem = []
    for n, parts in enumerate(written):
        s = [w for w in parts if w.get(part, 1) == 1]
        if len(s) != 1:
            raise SystemExit(f"a written word with {len(s)} stems at {parts[0][1]}")
        stem.append(s[0])
    by_id = {w[1]: w for w in words}

    own_head = F["hangs on"]

    def hangs(w):                           # (the word it hangs on, role, relation), or None at the top of a sentence
        if own_head in w:                   # a text that names each word's head on the word's row (field 76), with its role and relation there (84, 85; else 9, 10)
            return (by_id[w[own_head]], w.get(84, w.get(9, 0)), w.get(85, w.get(10, 0))) if w[own_head] else None
        cur, g = w, group.get(w[3])
        while g is not None and g[22] == w[1]:
            cur, g = g, group.get(g[3])
        return None if g is None else (by_id[g[22]], cur[9], cur[10])

    kind = F["pronoun kind"]
    text = F["text"]                        # a row's text, where the tree says it: the first key, so that two texts in one file stay apart
    keys = lambda s: (((s.get(text, 0), s[5], s[8], 0, 0),) + (((s.get(text, 0), s[5], s[8], form_group(s), 0),) if form_group(s) else ())
                      + (((s.get(text, 0), s[5], s[8], 0, s[kind]),) if s[8] == 12 and s.get(kind) else ()))
    items = [set() for _ in written]        # (of part, field, how, place) of every written word
    fields, count, agree = [0] * len(written), collections.Counter(), collections.Counter()
    of_stem, marked, stem_marked = [0] * len(written), [0] * len(written), [0] * len(written)
    values = collections.defaultdict(collections.Counter)
    for n, parts in enumerate(written):
        s = stem[n]
        for f in GRAMMAR:
            if s.get(f):
                items[n].add((0, f, 4 if f == 20 else 6, 0))
                fields[n] += 1
                of_stem[n] += 1
                marked[n] += (f, s[f]) not in PLAIN
                stem_marked[n] += (f, s[f]) not in PLAIN
        for w in parts:
            if w is not s:
                place = w[part]
                items[n].add((w[8], 0, 1, place))
                for f in GRAMMAR:
                    if w.get(f):
                        items[n].add((w[8], f, 1, place))
                        fields[n] += 1
                        marked[n] += (f, w[f]) not in PLAIN
    article = set()                         # the words an article row hangs on
    for w in words:
        if w[8] == 40:
            h = hangs(w)
            if h is not None:
                article.add(h[0][1])
    for g in groups:
        if g.get(28) and g[22] and g[8] < 200 and g[22] not in article and by_id[g[22]][8] != 40:
            items[at[g[22]]].add((40, 0, 7, 2))
    for n, s in enumerate(stem):
        h = hangs(s)
        if h is None:
            continue
        other, role, relation = h
        m = at[other[1]]
        if s[8] in FUNCTION and relation in HANGS and m != n:
            place = 2 if s[1] < other[1] else 3
            items[m].add((s[8], 0, 5, place))
            for f in GRAMMAR:
                if s.get(f):
                    items[m].add((s[8], f, 5, place))
        for side, mine, theirs in ((1, s, other), (2, other, s)):
            if side == 2 and mine is not stem[m]:
                continue
            for key in keys(mine):
                agree[key, 0, side, role, relation, "words"] += 1
                for f in GRAMMAR:
                    if mine.get(f) and theirs.get(f) and not (f == COMMON[0] and COMMON[1] in (mine[f], theirs[f])):
                        agree[key, f, side, role, relation, "pairs"] += 1
                        agree[key, f, side, role, relation, "same"] += mine[f] == theirs[f]
                        values[key, f, side, role, relation][0, mine[f]] += 1
                        values[key, f, side, role, relation][1, theirs[f]] += 1
    total, most = collections.Counter(), collections.Counter()
    for n, parts in enumerate(written):
        s = stem[n]
        for key in keys(s) + ((s.get(text, 0), s[5], 0, 0, 0),):
            total[key, "words"] += 1
            total[key, "fields"] += fields[n]
            total[key, "parts"] += len(parts)
            total[key, "stem"] += of_stem[n]
            total[key, "marked"] += marked[n]
            total[key, "stem marked"] += stem_marked[n]
            most[key, "fields"], most[key, "parts"] = max(most[key, "fields"], fields[n]), max(most[key, "parts"], len(parts))
            if key[2]:
                for it in items[n]:
                    count[key, it] += 1
    def chance(key, f, via):
        v, pairs = values[key, f, *via], agree[key, f, *via, "pairs"]
        return round(sum(n * v[1, x] for (side, x), n in v.items() if side == 0) / pairs) if pairs else 0

    vias = collections.defaultdict(set)
    for key, f, side, role, relation, what in agree:
        vias[key].add((side, role, relation))
    rows = []
    for (key, (of, f, how, place)), n in sorted(count.items()):
        whose = role = relation = pairs = same = by_chance = 0
        if not of and f:
            stand = [(agree[key, f, *v, "pairs"], agree[key, f, *v, "same"], chance(key, f, v), v) for v in vias[key] if COPIES(*v)]
            stand = [x for x in stand if x[0] >= PAIRS]
            copied = [x for x in stand if 2 * (x[1] - x[2]) >= x[0] - x[2]]
            if copied:
                pairs, same, by_chance, (side, r, rel) = max(copied)
                whose, role, relation = 2, (r if side == 2 else 0), (rel if side == 1 else 0)
            elif stand:
                whose, pairs, same, by_chance = 1, sum(x[0] for x in stand), sum(x[1] for x in stand), sum(x[2] for x in stand)
        rows.append((*key, of, f, total[key, "words"], n, how, place, whose, role, relation, pairs, same, by_chance))
    seen = sorted({(key, f, side, role, relation) for key, f, side, role, relation, _ in agree if f})
    agreement = [(*key, f, side, role, relation, agree[key, 0, side, role, relation, "words"], agree[key, f, side, role, relation, "pairs"],
                  agree[key, f, side, role, relation, "same"], chance(key, f, (side, role, relation)))
                 for key, f, side, role, relation in seen if agree[key, f, side, role, relation, "pairs"]]
    summary = [(*key, total[key, "words"], total[key, "fields"], most[key, "fields"], total[key, "parts"], most[key, "parts"],
                total[key, "stem"], total[key, "marked"], total[key, "stem marked"], per(total[key, "fields"], total[key, "words"]),
                per(total[key, "parts"], total[key, "words"]), per(total[key, "fields"], total[key, "parts"]), per(total[key, "marked"], total[key, "words"]),
                per(total[key, "marked"], total[key, "parts"]), key[0])
               for key in sorted({k for k, _ in total})]
    return rows, agreement, summary


def write(path: Path, names: tuple, rows: list) -> None:
    import pyarrow as pa
    import pyarrow.parquet as pq
    cols = list(zip(*rows)) if rows else [[] for _ in names]
    pq.write_table(pa.table({str(F[n]): pa.array(c, pa.int64()) for n, c in zip(names, cols)}), path, compression="zstd")


def build(tree: Path, out: Path) -> dict:
    ext = ".parquet" if (tree / "words.parquet").exists() else ".tsv"
    words, groups, text = read(tree / f"words{ext}"), read(tree / f"groups{ext}"), F["text"]
    rows, agreement, summary = [], [], []
    for t in sorted({w.get(text, 0) for w in words}):       # each text of the file by itself: an id is an id of its row's text
        for all_, one in zip((rows, agreement, summary), profile([w for w in words if w.get(text, 0) == t], [g for g in groups if g.get(text, 0) == t])):
            all_.extend(one)
    out.mkdir(parents=True, exist_ok=True)
    for name, cols, r in (("profile", PROFILE, rows), ("agreement", AGREEMENT, agreement), ("summary", SUMMARY, summary)):
        write(out / f"{name}.parquet", cols, r)
    col = {n: i for i, n in enumerate(SUMMARY)}
    shown = {}                              # the rows of every word, of the nouns and of the verbs, for the record of how a text was measured
    for r in summary:
        if not r[col["form group"]] and not r[col["pronoun kind"]] and r[col["class"]] in (0, 10, 20):
            shown[f"text {r[0]}, language {r[1]}, class {r[2]}"] = {str(F[n]): r[col[n]] for n in SUMMARY[5:-1]}
    return {"profile": len(rows), "agreement": len(agreement), "summary": len(summary), "method": METHOD, "summary rows of every word (class 0), nouns (10) and verbs (20)": shown}


def ship(root: Path) -> None:
    """Into a release that has a profile: the written method (profile-method.md), the plain values (numbers/plain.tsv) and the names others use for our numbers"""
    other_names.write(root / "numbers")
    (root / "profile-method.md").write_text(METHOD_FILE.read_text())
    with open(root / "numbers" / "plain.tsv", "x", encoding="utf-8") as f:
        f.write("field\tvalue\n" + "".join(f"{k}\t{v}\n" for k, vs in sorted(N.PLAIN.items()) for v in vs))


def record(code: str, tree: str, choices: dict) -> dict:
    """What a release says of how its texts were measured (profile_method.md, part B)"""
    return {"method": METHOD, "program": "geza datasets/macula/numbered_tree/profile.py", "commit": code, "tree": tree,
            "fields counted": list(GRAMMAR), "plain values": {str(k): list(v) for k, v in sorted(N.PLAIN.items())},
            "pairs needed for 'whose'": PAIRS, "the choices the method leaves open, as taken here": choices}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    print(build(a.tree, a.out))

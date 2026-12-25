"""Numbers for the Septuagint's dictionary words that the Greek New Testament does not have.

Up to v0.4 of bcv-commons/shared-ids these were made and published there. They rest on GLAUx's dictionary words (CC BY-SA 4.0), so from
septuagint-numbered-trees v0.4 on they are made and published there, with the same numbers, and shared-ids (CC BY 4.0) has none of them.
"""
from __future__ import annotations

import collections
import csv
import sqlite3
import unicodedata
from pathlib import Path

from macula.build_shared_ids import GREEK_FROM, GREEK_WORDS, HERE

LXX = HERE.parents[1] / "shoresh" / "lxx" / "data"


def septuagint(before: Path) -> tuple:
    """Numbers for the Septuagint's dictionary words that the Greek New Testament does not have (GLAUx's dictionary words, as our word stores hold them:
    the words without a New Testament number). A dictionary word that is, letter for letter, one of MACULA Greek's with one number, or one of `taken`
    (the Greek words shared-ids numbers), takes that number; every other gets a number of its own from the Greek stretch, never changed after.
    A dictionary word that is not made of Greek letters only (a misreading with a loose accent, a hyphen, a numeral sign) gets no number.
    before: the dictionary_words.tsv published last; its numbers are kept, and a row of it that changes stops the build.
    -> rows for dictionary_words.tsv, [{id, number}] of the words, figures"""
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
    taken = {nfc(w): GREEK_FROM + i for i, (w, _) in enumerate(GREEK_WORDS, 1)}
    with before.open(encoding="utf-8") as f:
        last = [r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE) if int(r["number"]) > GREEK_FROM + len(GREEK_WORDS)]
    old = {nfc(r["word"]): int(r["number"]) for r in last}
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
    now = {r["number"]: {k: str(v) for k, v in r.items()} for r in rows}
    if [r["number"] for r in last if now.get(int(r["number"])) != r]:
        raise SystemExit("a dictionary word of the last release is changed or gone")
    fig = {"dictionary words": len(count), "words": len(where), "not made of Greek letters only, no number": {"dictionary words": len(broken), "words": lost}, "by number": dict(how), "names (written with a capital)": sum(1 for r in rows if r["kind"] == "name"),
           "dictionary words that stand once only": sum(1 for l, n in count.items() if n == 1 and number[l] > GREEK_FROM)}
    return rows, [{"id": i, "number": number[l]} for i, l in sorted(where)], fig

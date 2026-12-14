"""Who speaks, ours against Glyssen's, verse by verse for the whole Bible: where we have gaps and where we disagree (an internal
yardstick, asked by the user 2026-12-14; Glyssen's labels are English and are read here only to measure, never as data).

Ours: the Hebrew speaker layer (data/speaker-layer: segments/<BOOK>.tsv, quotations.tsv, characters in
resources/speaker_layer/characters.tsv) and the Greek NT clause layout (a release's data/clauses.parquet, characters in
resources/speaker_quotations/nt_characters.tsv). A verse has our speaker ids: the quotation of each segment and the quotations
around it; a group id counts with its members. Glyssen: CharacterVerse.txt (SIL / FCBH, MIT), English numbering; Hebrew verses
are taken to English through vrsmap ("org"), Greek verses as they are.

Per verse, Glyssen's characters split into expected speech (Normal, Dialogue, Implicit, Quotation, ImplicitWithPotentialSelfQuote,
Interruption) and optional (Potential, Alternate, Indirect, Hypothetical, Rare); narrator-*, "Needs Review" and "scripture" are no
speaker to compare. Classes:
  none        neither has speech
  gap         Glyssen expects speech, we have none
  gap_potential  Glyssen offers speech only as Potential / Alternate (the Song's dialogue), we have none
  extra       we have speech, Glyssen has no character at all (not even optional)
  agree       a speaker of the verse's nesting (the quotation and those around it) is one of Glyssen's characters (any type)
  differs     none of them is (Glyssen has some)
  unnamed     our quotation has no speaker id
  open        Glyssen has only "Needs Review" / "scripture"
  plus `missing`: Glyssen's expected characters our speakers do not cover (a second voice in a dialogue verse)

    cd datasets && ../shoresh/.venv/bin/python -m macula.glyssen_compare --out macula/data/glyssen-compare-<date> [--nt-layout PARQUET]
Out: books.tsv (per book), verses.tsv (every verse with speech on either side), report.md.
"""
from __future__ import annotations

import argparse
import collections
import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "datasets"), str(ROOT / "shoresh")]

LAYER = HERE / "data" / "speaker-layer"
GLYSSEN = LAYER / "_cache" / "CharacterVerse.txt"
HEB_CHARS = ROOT / "resources" / "speaker_layer" / "characters.tsv"
NT_CHARS = ROOT / "resources" / "speaker_quotations" / "nt_characters.tsv"
NT_LAYOUT = HERE / "data" / "releases-2026-12-10" / "greek-nt-clause-layout-v0.11" / "data" / "clauses.parquet"
EXPECTED = {"Normal", "Dialogue", "Implicit", "Quotation", "ImplicitWithPotentialSelfQuote", "Interruption"}
POTENTIAL = {"Potential", "Alternate"}                     # speech Glyssen offers for dramatising (the Song's dialogue is filed so)
NO_SPEAKER = {"Needs Review", "scripture"}
BOOKS = ("GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL AMO "
         "OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE "
         "2PE 1JN 2JN 3JN JUD REV").split()


def norm(label: str) -> set[str]:
    """A label and its parts: 'Abraham (Abram)' -> {'abraham (abram)', 'abraham', 'abram'}; 'A/B' -> both."""
    out = set()
    for part in label.split("/"):
        p = part.strip().lower()
        if not p:
            continue
        out.add(p)
        out.add(re.sub(r"\s*\(.*?\)", "", p).strip())
        out.add(p.split(",")[0].strip())                                   # "nebuchadnezzar, king of babylon" -> "nebuchadnezzar"
        out.update(x.strip() for x in re.split(r"\band\b|,", re.sub(r"\s*\(.*?\)", "", p)) if len(x.strip()) > 2)
        out.update(x.strip() for x in re.findall(r"\((.*?)\)", p))
    return {x for x in out if x}


def glyssen() -> dict:
    """(book, chapter, verse) English -> {"exp": set, "opt": set, "nar": bool, "open": bool}."""
    g = collections.defaultdict(lambda: {"exp": set(), "opt": set(), "pot": set(), "nar": False, "open": False})
    for line in GLYSSEN.read_text(encoding="utf-8").splitlines():
        p = line.split("\t")
        if line.startswith("#") or len(p) < 7 or not p[1].isdigit():
            continue
        try:
            lo, hi = (int(x) for x in (p[2].split("-")[0], p[2].split("-")[-1]))
        except ValueError:
            continue
        ch, qt = p[3], p[6]
        for v in range(lo, hi + 1):
            e = g[(p[0], int(p[1]), v)]
            if ch.startswith("narrator-"):
                e["nar"] = True
            elif ch in NO_SPEAKER:
                e["open"] = True
            else:
                e["exp" if qt in EXPECTED else "opt"].add(ch)
                if qt in POTENTIAL:
                    e["pot"].add(ch)
    return g


ALIAS = {"woman (Song)": "beloved", "man (Song)": "Solomon, king", "daughters of Jerusalem": "maidens",
         "her brothers (Song)": "brothers of beloved"}   # Glyssen's names for them


def char_labels(path: Path) -> dict[str, set[str]]:
    lab = collections.defaultdict(set)
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            lab[r["id"]].add(r["label"])
            if r["label"] in ALIAS:
                lab[r["id"]].add(ALIAS[r["label"]])
    return lab


def hebrew_verses() -> dict:
    """(book, ch, v) Hebrew -> set of speaker ids ('' for a quotation with none)."""
    q = {r["id"]: r for r in csv.DictReader((l for l in open(LAYER / "quotations.tsv", encoding="utf-8") if not l.startswith("#")),
                                            delimiter="\t")}
    out = collections.defaultdict(set)
    for f in sorted((LAYER / "segments").glob("*.tsv")):
        book = f.stem
        for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"):
            x = q.get(r["quotation"])
            while x is not None:
                out[(book, int(r["chapter"]), int(r["verse"]))] |= {x["speaker_id"]} | set((x.get("speaker_members") or "").split())
                x = q.get(x.get("parent") or "")
            out.setdefault((book, int(r["chapter"]), int(r["verse"])), set())
    return out


def greek_verses(path: Path) -> dict:
    import pyarrow.parquet as pq
    rows = pq.read_table(path, columns=["book", "chapter", "verse", "quotation", "quotation_parent", "speaker_id", "speaker_members"]).to_pylist()
    spk = {}
    for r in rows:
        if r["quotation"] and r["quotation"] not in spk:
            spk[r["quotation"]] = ({r["speaker_id"] or ""} | set(r["speaker_members"] or []), r["quotation_parent"])
    out = collections.defaultdict(set)
    for r in rows:
        k = (r["book"], r["chapter"], r["verse"])
        out.setdefault(k, set())
        qid = r["quotation"]
        while qid:
            ids, parent = spk[qid]
            out[k] |= ids
            qid = parent
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--nt-layout", type=Path, default=NT_LAYOUT)
    a = ap.parse_args(argv)
    import vrsmap
    a.out.mkdir(parents=True, exist_ok=False)
    g = glyssen()
    labels = {**char_labels(HEB_CHARS), **char_labels(NT_CHARS)}
    ours = {**hebrew_verses(), **greek_verses(a.nt_layout)}
    nt = set(BOOKS[39:])
    per_book = collections.defaultdict(collections.Counter)
    rows = []
    for (b, c, v), ids in sorted(ours.items(), key=lambda kv: (BOOKS.index(kv[0][0]), kv[0][1], kv[0][2])):
        eng = [(b, c, v)] if b in nt else (vrsmap.to_eng((b, c, v), "org") or [(b, c, v)])
        G = {"exp": set(), "opt": set(), "pot": set(), "nar": False, "open": False}
        for e in eng:
            x = g.get(tuple(e))
            if x:
                G["exp"] |= x["exp"]; G["opt"] |= x["opt"]; G["pot"] |= x["pot"]; G["nar"] |= x["nar"]; G["open"] |= x["open"]
        gall = G["exp"] | G["opt"]
        gnorm = set().union(*(norm(x) for x in gall)) if gall else set()
        ids = {i for i in ids if i is not None}
        named = {i for i in ids if i}
        our_labels = {i: labels.get(i, set()) for i in named}
        if not ids:
            cls = "gap" if G["exp"] else "gap_potential" if G["pot"] else "none"
        elif "" in ids and not named:
            cls = "unnamed"
        elif not gall:
            cls = "open" if G["open"] else "extra"
        else:
            # agree: some speaker of the verse's nesting is one of Glyssen's (a message God gives Moses to speak is Moses'
            # quotation inside God's here, God's alone in Glyssen); differs: none is
            hit = [i for i in named if set().union(*(norm(x) for x in our_labels[i])) & gnorm]
            cls = "agree" if hit else ("unnamed" if not named else "differs")
        ours_norm = set().union(*(norm(x) for i in named for x in our_labels[i])) if named else set()
        missing = sorted(x for x in G["exp"] if not (norm(x) & ours_norm)) if ids else []
        per_book[b][cls] += 1
        per_book[b]["verses"] += 1
        per_book[b]["glyssen_speech"] += bool(G["exp"])
        per_book[b]["our_speech"] += bool(ids)
        per_book[b]["missing_voice"] += bool(missing and cls in ("agree", "differs"))
        if cls != "none":
            rows.append([b, c, v, cls, " | ".join(f"{i}:{'/'.join(sorted(our_labels.get(i, [])))}" for i in sorted(named)) + (" | (unnamed)" if "" in ids else ""),
                         " | ".join(sorted(G["exp"])), " | ".join(sorted(G["opt"])), " | ".join(missing)])
    with open(a.out / "verses.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["book", "chapter", "verse", "class", "ours (id:label)", "glyssen expected", "glyssen optional", "missing voice"])
        w.writerows(rows)
    cols = ["verses", "glyssen_speech", "our_speech", "agree", "differs", "gap", "gap_potential", "extra", "unnamed", "open", "missing_voice"]
    with open(a.out / "books.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["book", *cols, "agree_share", "gap_share"])
        for b in BOOKS:
            n = per_book[b]
            ad = n["agree"] + n["differs"]
            w.writerow([b, *(n[c] for c in cols), f"{n['agree'] / ad:.2f}" if ad else "", f"{n['gap'] / n['glyssen_speech']:.2f}" if n["glyssen_speech"] else ""])
    tot = {side: collections.Counter() for side in ("hebrew", "greek")}
    for b, n in per_book.items():
        tot["greek" if b in nt else "hebrew"].update(n)
    print({k: dict(v) for k, v in tot.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

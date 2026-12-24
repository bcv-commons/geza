"""Three helpers beside the numbered trees, asked for by lashon on 2026-12-24: where each word stands, ties between texts in one form, and verses.

  places/<text>.parquet          fields 1, 78, 79, 80, 81, 71: book, chapter, verse and place in the verse of every row of `words` of the four texts
                                 whose tables do not have these columns (the Septuagint's have them). The place counts rows: word parts in Hebrew.
  ties/septuagint-tanakh.parquet, ties/salkinson-greek.parquet, ties/delitzsch-greek.parquet
                                 fields 1 (from), 60 (to), 73 (text of 60), 65 (basis), 77 (sure of a thousand; 0: no figure), 102 (link class), 71 (text of 1)
  verses.parquet                 fields 1 (verse), 60 (the verse it answers to, 0 none), 73, 71. A verse's id: text, book 2, chapter 3, verse 3 digits,
                                 in the text's own numbering. GLAUx gives no lettered verses: an addition (Esther) has the number of the verse it stands in.

The Hebrew New Testaments' ties are hebrew-nt-bridge v0.4: `articles` for articles, `function_words` for prepositions, pronouns and conjunctions,
`links` for the rest, as its card asks. The bridge was made on an earlier cut of the words (hebrew-nt-analysis v0.18): a part cut anew
since is followed with the analysis's own table of moved parts, as hebrew-greek-cf does (build_bridge_corpus.bridge_parts). No text is written.

    ../shoresh/.venv/bin/python -m macula.build_tree_links --out FOLDER
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from macula import build_bridge_corpus as B
from macula import lxx_verses as lv
from macula.numbered_tree import numbers as N

D = Path(__file__).resolve().parent / "data"
TREES, LXX, HNT = D / "numbered-trees-v0.5", D / "septuagint-numbered-trees-v0.3", D / "hebrew-nt-numbered-trees-model-v0.2"
BRIDGE, OLD, NEW = D / "releases-2026-12-03/hebrew-nt-bridge-v0.4", D / "releases-2026-12-03/hebrew-nt-analysis-v0.18", D / "releases-2026-12-10/hebrew-nt-analysis-v0.22"
SOURCE = D / "releases-2026-12-22/hebrew-nt-source-v0.7"
WORDS = {"tanakh": (1, TREES / "tanakh"), "greek-nt": (2, TREES / "greek-nt"), "salkinson": (4, HNT / "salkinson"), "delitzsch": (5, HNT / "delitzsch")}
EDITION = {"heb_scg": ("salkinson", 4), "heb_mod": ("delitzsch", 5)}
CLASS = {name: k for k, (name, _) in N.LINK_CLASS.items()}
# the bridge's card: right in a sealed sample of about 200 per kind and edition, judged blind; articles, prepositions, pronouns, conjunctions
SURE = {"heb_scg": {"det": 805, "prep": 720, "pron": 693, "conj": 709}, "heb_mod": {"det": 835, "prep": 835, "pron": 704, "conj": 725}}
BOOK = {code: n for n, (code, _) in N.BOOK.items()}
CODE = {n: code for code, n in BOOK.items()}


def place(i: int) -> tuple:
    s = str(i)
    return int(s[1:3]), int(s[3:6]), int(s[6:9])


def vid(text: int, b: int, c: int, v: int) -> int:
    return int(f"{text}{b:02d}{c:03d}{v:03d}")


def save(path: Path, cols: tuple, rows: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    big = {"1", "60"}
    pq.write_table(pa.table({c: pa.array([r[k] for r in rows], pa.int64() if c in big else pa.int32()) for k, c in enumerate(cols)}), path, compression="zstd")


def places(out: Path) -> dict:
    fig, verses = {}, {}
    for name, (t, folder) in WORDS.items():
        n, rows = collections.Counter(), []
        for i in sorted(pq.read_table(folder / "words.parquet", columns=["1"])["1"].to_pylist()):
            p = place(i)
            n[p] += 1
            rows.append((i, *p, n[p], t))
        save(out / f"places/{name}.parquet", ("1", "78", "79", "80", "81", "71"), rows)
        fig[name], verses[t] = len(rows), set(n)
    return fig, verses


def septuagint(out: Path) -> dict:
    q = pq.read_table(LXX / "ties.parquet").to_pylist()
    save(out / "ties/septuagint-tanakh.parquet", ("1", "60", "73", "65", "77", "102", "71"), [(r["1"], r["60"], r["73"], r["65"], 0, 0, r["71"]) for r in q])
    return {"ties": len(q)}


def hebrew_nt(out: Path, ed: str) -> dict:
    name, text = EDITION[ed]
    key = lambda r: (r["book"], r["chapter"], r["verse"], r["i"], r["part"])                              # noqa: E731
    old = {key(r): r["text"] for r in pq.read_table(OLD / ed / "words.parquet").to_pylist()}
    moved = B.bridge_parts(NEW, ed) or {}
    new = {key(r): (r["text"], int(f"{text}{r['part_id'].split(':')[1]}")) for r in pq.read_table(NEW / ed / "words.parquet").to_pylist() if r["class"] != "verse-number"}
    stem = {int(f"{text}{r['part_id'].split(':')[1]}") for r in pq.read_table(SOURCE / ed / "parts.parquet").to_pylist() if r["level"] == 1 and int(r["carrier"])}
    of_word = collections.defaultdict(list)
    for k, (_, i) in new.items():
        of_word[k[:4]].append((k, i))
    greek = set(pq.read_table(WORDS["greek-nt"][1] / "words.parquet", columns=["1"])["1"].to_pylist())
    fig, rows = collections.Counter(), {}

    def put(r: dict, basis: int, sure: int, cls: int) -> None:
        g = int("2" + r["greek_id"][1:])
        if g not in greek:
            raise SystemExit(f"{ed}: no Greek word {g}")
        if r["i"] is None:
            fig["Greek words the bridge says no part stands for"] += 1
            return
        if r["part"] is None:                                       # the whole written word: its stem, if every part is as it was
            parts = of_word.get(key(r)[:4], [])
            whole = "".join(old.get(key(r)[:4] + (n,), "") for n in range(9)) == "".join(new[k][0] for k, _ in sorted(parts))
            i, basis = next((i for _, i in parts if i in stem), None) if whole else None, 13
        else:
            k = moved.get(key(r), key(r))
            fig["the part was cut anew since: followed"] += k is not None and k != key(r)
            i = new[k][1] if k in new else None
            fig["the part's letters are not what they were"] += i is not None and new[k][0] != old.get(key(r))
        if i is None:
            fig["left out: the part is gone since, or the whole word is not as it was"] += 1
            return
        if (i, g) in rows:
            fig["named twice: kept once"] += 1
            return
        rows[i, g] = (i, g, 2, basis, sure, cls, text)

    for r in pq.read_table(BRIDGE / f"articles/{ed}.parquet").to_pylist():
        put(r, 4 if r["by"] == "rule" else 12, SURE[ed]["det"], 0)
    for r in pq.read_table(BRIDGE / f"function_words/{ed}.parquet").to_pylist():
        put(r, 4 if r["by"] == "rule" else 12, SURE[ed][r["greek_class"]], 0)
    for r in pq.read_table(BRIDGE / f"links/{ed}.parquet").to_pylist():
        if r["greek_class"] not in SURE[ed]:
            put(r, 1, 0, CLASS[r["link"]])
    got = sorted(rows.values())
    save(out / f"ties/{name}-greek.parquet", ("1", "60", "73", "65", "77", "102", "71"), got)
    fig["ties"] = len(got)
    fig["ties to a Greek verse of another number"] = sum(place(r[0]) != place(r[1]) for r in got)
    for b, n in sorted(collections.Counter(r[3] for r in got).items()):
        fig[f"basis {b}"] = n
    return dict(fig)


def verse_table(out: Path, verses: dict) -> dict:
    rows, fig = [], {}
    english = collections.defaultdict(list)
    for b, c, v in sorted(verses[1]):
        for e in lv.hebrew_keys(CODE[b], c, v):
            english[tuple(e)].append((b, c, v))
    q = pq.read_table(LXX / "words.parquet", columns=["1", "78", "79", "80"])
    at = dict(zip(q["1"].to_pylist(), zip(q["78"].to_pylist(), q["79"].to_pylist(), q["80"].to_pylist())))
    for b, c, v in sorted(set(at.values())):
        if CODE[b] == "DNT":
            h = lv.dan_hebrew_verse(c, v)
            to = [(BOOK["DAN"], *h)] if h else []
        elif b > 39 and CODE[b] != "ESB":
            to = []
        else:                                                       # Esdras II is Ezra (1 to 10) and Nehemiah (11 to 23) in one book
            own = (CODE[b], c) if CODE[b] != "ESB" else ("EZR", c) if c <= 10 else ("NEH", c - 10)
            to = list(dict.fromkeys(t for e in lv.greek_keys(*own, v) for t in english.get(tuple(e), ())))
        to = [t for t in to if t in verses[1]]
        rows += [(vid(3, b, c, v), vid(1, *t), 1, 3) for t in to] or [(vid(3, b, c, v), 0, 0, 3)]
    pairs = {(r[0], r[1]) for r in rows}
    ties = collections.Counter((vid(3, *at[r["1"]]), vid(1, *place(r["60"]))) in pairs for r in pq.read_table(LXX / "ties.parquet").to_pylist())
    fig["septuagint"] = {"verses": len(set(at.values())), "with a Tanakh verse": len({r[0] for r in rows if r[1]}), "pairs": sum(r[1] > 0 for r in rows),
                         "same book, chapter and verse": sum(r[1] > 0 and str(r[0])[1:] == str(r[1])[1:] for r in rows),
                         "Tanakh verses no Septuagint verse answers to": len(verses[1]) - len({r[1] for r in rows if r[1]}),
                         "word ties inside a pair": ties[True], "word ties outside": ties[False]}
    for t in (4, 5):
        mine = [(vid(t, *p), vid(2, *p) if p in verses[2] else 0, 2 if p in verses[2] else 0, t) for p in sorted(verses[t])]
        rows += mine
        fig[f"text {t}"] = {"verses": len(mine), "no Greek verse of this number": sum(r[1] == 0 for r in mine), "Greek verses it lacks": len(verses[2] - verses[t])}
    save(out / "verses.parquet", ("1", "60", "73", "71"), sorted(rows))
    return fig


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty")
    fig = {}
    fig["places"], verses = places(out)
    fig["septuagint ties"] = septuagint(out)
    for ed in EDITION:
        fig[f"{ed} ties"] = hebrew_nt(out, ed)
    fig["verses"] = verse_table(out, verses)
    (out / "figures.json").write_text(json.dumps(fig, indent=1) + "\n")
    print(json.dumps(fig, indent=1))


if __name__ == "__main__":
    main()

"""JSON Lines copies of a release's Parquet tables, for readers in a web page (Gilyon's request, 2026-12-14): a large table split
into one file per book, a small table as one file. Same columns and values as the Parquet file, one object per line, in the
Parquet file's row order; books as USFM codes (GEN … MAL, MAT … REV), from the first two digits of a MACULA key (book number
01-66, the same in Hebrew and Greek keys). Made from the Parquet files written in the same release folder, so one revision pins
both.

    from macula import jsonl_books
    note = jsonl_books.by_book(out / "data" / "mentions.parquet", "key")     # -> data/mentions/<BOOK>.jsonl
    note = jsonl_books.whole(out / "data" / "entities.parquet")             # -> data/entities.jsonl
"""
from __future__ import annotations

import collections
import json
from pathlib import Path

import pyarrow.parquet as pq

BOOKS = ("GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL AMO "
         "OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE "
         "2PE 1JN 2JN 3JN JUD REV").split()


def book_of(key: str) -> str:
    n = int(str(key)[:2])
    if not 1 <= n <= 66:
        raise SystemExit(f"key {key!r}: no book number 01-66 in its first two digits")
    return BOOKS[n - 1]


def _line(row: dict) -> str:
    return json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"


def by_book(parquet: Path, key: str) -> dict:
    """One JSON Lines file per book beside the Parquet file (data/<table>/<BOOK>.jsonl); a row goes to the book of its `key`."""
    rows = pq.read_table(parquet).to_pylist()
    books: dict[str, list[str]] = collections.defaultdict(list)
    for r in rows:
        books[book_of(r[key])].append(_line(r))
    folder = parquet.with_suffix("")
    folder.mkdir(exist_ok=False)
    for b in BOOKS:
        if books.get(b):
            (folder / f"{b}.jsonl").write_text("".join(books[b]), encoding="utf-8")
    if sum(len(v) for v in books.values()) != len(rows):
        raise SystemExit(f"{parquet.name}: rows lost in the split")
    return {"made_from": f"data/{parquet.name}", "files": f"data/{folder.name}/<BOOK>.jsonl", "split_by": f"book of `{key}` (USFM)",
            "books": len(books), "rows": len(rows)}


def whole(parquet: Path) -> dict:
    """The whole table as one JSON Lines file beside the Parquet file (data/<table>.jsonl)."""
    rows = pq.read_table(parquet).to_pylist()
    path = parquet.with_suffix(".jsonl")
    path.write_text("".join(_line(r) for r in rows), encoding="utf-8")
    return {"made_from": f"data/{parquet.name}", "files": f"data/{path.name}", "rows": len(rows)}


def tsv_by_book(tsv: Path, key: str, folder: Path) -> tuple[dict, list[Path]]:
    """A TSV table (comment lines '#' skipped) as one JSON Lines file per book in `folder`, values as the TSV's strings, in its row
    order; a row goes to the book of its `key`. Returns the note and the files written."""
    import csv
    with open(tsv, encoding="utf-8") as fh:
        rows = list(csv.DictReader((line for line in fh if not line.startswith("#")), delimiter="\t"))
    books: dict[str, list[str]] = collections.defaultdict(list)
    for r in rows:
        books[book_of(r[key])].append(_line(r))
    folder.mkdir(parents=True, exist_ok=False)
    files = []
    for b in BOOKS:
        if books.get(b):
            (folder / f"{b}.jsonl").write_text("".join(books[b]), encoding="utf-8")
            files.append(folder / f"{b}.jsonl")
    if sum(len(v) for v in books.values()) != len(rows):
        raise SystemExit(f"{tsv.name}: rows lost in the split")
    return {"made_from": tsv.name, "files": f"{folder.name}/<BOOK>.jsonl", "split_by": f"book of `{key}` (USFM)",
            "books": len(books), "rows": len(rows)}, files

"""The chapter split of lashon's plan (draft 10, section 5, decision 3), computed exactly as written there, so that both sides
divide chapters identically.

- key: `BOOK.chapter` (USFM book code, chapter as a plain integer); Hebrew Bible chapters in the Hebrew numbering of the source
  (MACULA Hebrew / WLC), New Testament chapters in the Greek numbering (MACULA Greek, Nestle 1904), also for both Hebrew NTs;
- hash: sha256 of `seed|key` (UTF-8), the first 8 bytes as a big-endian integer; seed `lashon-split-1`;
- strata by the source's book numbers (English canon order): 1-5, 6-17, 18-22, 23-39, 40-44, 45-65, 66;
- within a stratum: research's closed chapters removed (lab/conventions/closed.json, whole books and chapters), the other n
  chapters sorted by hash (ties by key), cut by position, cumulatively, with R(x) = floor(x + 0.5):
  deal D (development languages): A = [0, R(.45n)), B = [R(.45n), R(.90n)), reserve1 = [R(.90n), R(.95n)), reserve2 = the rest;
  deal N (every other language): A = [0, R(.50n)), B = the rest.
A closed chapter has `closed` in both columns.

    python -m macula.lashon_split --out FILE.tsv [--closed PATH]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = "lashon-split-1"
BOOKS = ("GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL AMO "
         "OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE "
         "2PE 1JN 2JN 3JN JUD REV").split()
NUM = {b: i + 1 for i, b in enumerate(BOOKS)}
STRATA = ((1, 5), (6, 17), (18, 22), (23, 39), (40, 44), (45, 65), (66, 66))
CLOSED = Path.home() / "dev/make-tanakh-research/lab/conventions/closed.json"


def R(x: float) -> int:
    return math.floor(x + 0.5)


def h(key: str) -> int:
    return int.from_bytes(hashlib.sha256(f"{SEED}|{key}".encode("utf-8")).digest()[:8], "big")


def chapters():
    """[(book, chapter)] of the source: Hebrew numbering for the Hebrew Bible, Greek numbering for the NT"""
    s = sqlite3.connect(f"file:{HERE / 'macula-spine.db'}?mode=ro", uri=True)
    return sorted({(b, c) for b, c in s.execute("SELECT DISTINCT book, chapter FROM macula_words")}, key=lambda x: (NUM[x[0]], x[1]))


def split(closed_path: Path = CLOSED):
    cl = json.loads(closed_path.read_text(encoding="utf-8"))
    closed_books, closed_ch = set(cl.get("books", [])), {(b, int(c)) for b, c in cl.get("chapters", [])}
    rows, per = [], []
    for lo, hi in STRATA:
        chs = [(b, c) for b, c in chapters() if lo <= NUM[b] <= hi]
        open_ = sorted(((h(f"{b}.{c}"), f"{b}.{c}") for b, c in chs if b not in closed_books and (b, c) not in closed_ch))
        n = len(open_)
        cd = (R(.45 * n), R(.90 * n), R(.95 * n))
        cn = R(.50 * n)
        cnt = {"A": 0, "B": 0, "reserve1": 0, "reserve2": 0, "N_A": 0, "N_B": 0}
        for pos, (hv, key) in enumerate(open_):
            d = "A" if pos < cd[0] else "B" if pos < cd[1] else "reserve1" if pos < cd[2] else "reserve2"
            nn = "A" if pos < cn else "B"
            cnt[d] += 1
            cnt["N_" + nn] += 1
            rows.append({"key": key, "stratum": f"{lo}-{hi}", "hash": hv, "position": pos, "deal_D": d, "deal_N": nn})
        for b, c in chs:
            if b in closed_books or (b, c) in closed_ch:
                rows.append({"key": f"{b}.{c}", "stratum": f"{lo}-{hi}", "hash": h(f"{b}.{c}"), "position": None,
                             "deal_D": "closed", "deal_N": "closed"})
        per.append({"stratum": f"{lo}-{hi}", "chapters": len(chs), "closed": len(chs) - n, "n": n, **cnt})
    return rows, per


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--closed", default=str(CLOSED))
    a = ap.parse_args()
    rows, per = split(Path(a.closed))
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write("key\tstratum\thash\tposition\tdeal_D\tdeal_N\n")
        for r in sorted(rows, key=lambda r: (NUM[r["key"].split(".")[0]], int(r["key"].split(".")[1]))):
            fh.write(f"{r['key']}\t{r['stratum']}\t{r['hash']}\t{'' if r['position'] is None else r['position']}\t{r['deal_D']}\t{r['deal_N']}\n")
    print(json.dumps(per, indent=1))


if __name__ == "__main__":
    main()

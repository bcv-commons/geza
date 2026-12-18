"""The UBS Parallel Passage Database on MACULA word ids, and its evidence on the quotation table (passage-links plan,
internal-docs/passage-links-plan-2026-12-18.md, step 2). CC BY-SA 4.0 (UBS, and the GLAUx Septuagint for quotations).
Local until the user publishes.

The UBS file (ParallelPassages.xml, github.com/ubsicap/ubs-open-license, CC BY-SA 4.0, (c) 2023 United Bible Societies) marks
every word of every verse of a group of parallel passages: 0 no match, 1 partial, 2 full (3-8: the same, at a break; the mark
is the digit modulo 3). It counts words in BHS and UBSGNT5 and has no ids. Here the marks are put on MACULA's words where the
count of words agrees; in NT quotations the Tanakh verse's marks count the Septuagint's words, so they go to a GLAUx verse
and from its words to the Hebrew words whose Septuagint word (MACULA Hebrew) is the same lemma. Nothing is guessed: a verse
whose count does not agree is left out and counted by cause.

The file is a download: run with python -I.

    cd datasets && ../shoresh/.venv/bin/python -I -c 'import sys,runpy; sys.path.insert(0, "."); \\
        sys.argv = ["x", "--ubs", "PATH/ParallelPassages.xml", "--quotations", "DIR", "--out", "DIR"]; \\
        runpy.run_module("macula.build_quotations_sa", run_name="__main__")'

OUT/groups.tsv      group, kind (tanakh / nt / quotation), the verses
OUT/words.parquet   group, verse, word id (MACULA Hebrew part id or Greek word id), mark (0/1/2), basis
                    (position: same count; via_septuagint: the Tanakh side of a quotation)
OUT/nt_evidence.tsv one row per row of step 1's nt.tsv that a UBS group confirms: the share of its quoted words that UBS marks
OUT/build.json      counts, left out by cause
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import re
import sqlite3
import xml.etree.ElementTree as ET
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from macula import build_lxx_bridge_tiers as T

HERE = Path(__file__).resolve().parent
SPINE = HERE / "macula-spine.db"
GLAUX = HERE.parents[1] / "shoresh" / "lxx" / "data" / "lxx-glaux.db"
GLAUX_LIST = HERE.parents[1] / "resources" / "ot_nt_quotations" / "quotations.tsv"   # NT -> Tanakh through whole GLAUx verses
TANAKH_BOOKS = set("GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK "
                   "DAN HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL".split())
REF = re.compile(r"(\S+) (\d+):(\d+)(?:-(\d+))?$")


def verses(ref: str):
    m = REF.match(ref.strip())
    if not m:
        return []
    b, c, v1 = m[1], int(m[2]), int(m[3])
    return [(b, c, v) for v in range(v1, int(m[4] or v1) + 1)]


def hebrew_units():
    """{verse: [[part ids of one UBS word]]}: MACULA Hebrew words, joined where a maqqef joins them (one word in BHS's count);
    a paragraph mark (setumah, petuchah) after a word is a word of its own in BHS's count: an empty unit"""
    out = collections.defaultdict(list)
    prev = None
    for row in T._rows(T._src(T.HBO_URL, "MACULA_HBO_TSV")):
        m = re.match(r"(\S+) (\d+):(\d+)!(\d+)", row["ref"])
        v, w = (m[1], int(m[2]), int(m[3])), int(m[4])
        pid = row["xml:id"][1:]
        if prev and prev[0] == v and prev[1] == w:
            out[v][-1].append(pid)                       # another part of the same word
        elif prev and prev[0] == v and prev[2]:
            out[v][-1].append(pid)                       # the word before ends in a maqqef
        else:
            out[v].append([pid])
        after = row.get("after") or ""
        prev = (v, w, "־" in after)                 # maqqef
        if any("א" <= ch <= "ת" for ch in after):
            out[v].append([])                            # a paragraph mark (a Hebrew letter after the word)
            prev = (v, None, False)
    return out


def greek_words():
    db = sqlite3.connect(f"file:{SPINE}?mode=ro", uri=True)
    out = collections.defaultdict(list)
    for xid, b, c, v, s in db.execute("select xml_id, book, chapter, verse, strong from macula_words where lang='grc' order by key"):
        out[(b, c, v)].append((xid, int("".join(ch for ch in s or "" if ch.isdigit()) or 0)))
    return out


def lxx_words():
    db = sqlite3.connect(f"file:{GLAUX}?mode=ro", uri=True)
    out = collections.defaultdict(list)
    for b, c, v, s in db.execute("select book, chapter, verse, strong from lxx_words order by book, chapter, verse, idx"):
        out[(b, c, v)].append(s or 0)
    return out


def split(marks: str, sizes: list[int]):
    out, i = [], 0
    for n in sizes:
        out.append(marks[i:i + n])
        i += n
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ubs", type=Path, required=True)
    ap.add_argument("--quotations", type=Path, required=True, help="step 1's output folder (nt.tsv)")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)

    heb, grc, lxx = hebrew_units(), greek_words(), lxx_words()
    lxx_at = T.hebrew_words(T._src(T.HBO_URL, "MACULA_HBO_TSV"))      # {Hebrew part id: (strong, Septuagint strongs)}
    heb_parts = collections.defaultdict(list)
    for v, units in heb.items():
        for u in units:
            heb_parts[v] += u

    groups, words, left = [], [], collections.Counter()
    for gi, p in enumerate(ET.parse(args.ubs).getroot().findall("Passage")):
        items = [(x.text.strip(), x.get("HEB") or x.get("GRK") or "") for x in p.findall("Verse")]
        tan = any(r[:3] in TANAKH_BOOKS for r, _ in items)
        nt = any(r[:3] not in TANAKH_BOOKS for r, _ in items)
        kind = "quotation" if tan and nt else "tanakh" if tan else "nt"
        groups.append({"group": gi, "kind": kind, "verses": " | ".join(r for r, _ in items)})
        nt_strongs = set()
        for ref, marks in items:
            if ref[:3] not in TANAKH_BOOKS:
                vs = verses(ref)
                sizes = [len(grc.get(v, [])) for v in vs]
                if not vs or sum(sizes) != len(marks):
                    left[f"{kind}: Greek count differs"] += 1
                    continue
                for v, ms in zip(vs, split(marks, sizes)):
                    for (xid, s), d in zip(grc[v], ms):
                        words.append({"group": gi, "verse": "%s %d:%d" % v, "word": xid, "mark": int(d) % 3, "basis": "position"})
                        if int(d) % 3:
                            nt_strongs.add(s)
        for ref, marks in items:
            if ref[:3] not in TANAKH_BOOKS:
                continue
            vs = verses(ref)
            if kind != "quotation":
                sizes = [len(heb.get(v, [])) for v in vs]
                if not vs or sum(sizes) != len(marks):
                    left[f"{kind}: Hebrew count differs"] += 1
                    continue
                for v, ms in zip(vs, split(marks, sizes)):
                    for unit, d in zip(heb[v], ms):
                        for pid in unit:
                            words.append({"group": gi, "verse": "%s %d:%d" % v, "word": pid, "mark": int(d) % 3, "basis": "position"})
                continue
            if len(vs) != 1:
                left["quotation: Tanakh side is a range"] += 1
                continue
            b, c, v = vs[0]
            tries = [(b, c, v), (b, c, v - 1), (b, c, v + 1)] + (
                [(b, c - 1, v), (b, c - 1, v - 1), (b, c - 1, v + 1), (b, c + 1, v)] if b == "PSA" else [])
            found = None
            for t in tries:
                ws = lxx.get(t, [])
                if len(ws) == len(marks):
                    marked = {s for s, d in zip(ws, marks) if int(d) % 3 and s}
                    if marked and len(marked & nt_strongs) >= 0.5 * len(marked):
                        found = t
                        break
            if not found:
                left["quotation: no Septuagint verse fits"] += 1
                continue
            mark_of = collections.defaultdict(int)
            for s, d in zip(lxx[found], marks):
                if s:
                    mark_of[s] = max(mark_of[s], int(d) % 3)
            for pid in heb_parts.get(vs[0], []):
                gs = lxx_at.get(pid, (0, ()))[1]
                m = max((mark_of.get(g, 0) for g in gs), default=0)
                words.append({"group": gi, "verse": "%s %d:%d" % vs[0], "word": pid, "mark": m, "basis": "via_septuagint"})

    with open(args.out / "groups.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["group", "kind", "verses"], delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(groups)
    pq.write_table(pa.Table.from_pylist(words), args.out / "words.parquet")

    # evidence on step 1's rows: the share of each row's quoted Tanakh words and NT span that a UBS group marks
    marked = collections.defaultdict(set)      # word id -> groups that mark it 1 or 2
    for r in words:
        if r["mark"]:
            marked[r["word"]].add(r["group"])
    kinds = {g["group"]: g["kind"] for g in groups}
    order = {xid: i for v, ws in grc.items() for i, (xid, _) in enumerate(ws)}
    from macula.nt_example_verses import masoretic
    glaux = {}
    with open(GLAUX_LIST, encoding="utf-8") as f:
        for r in csv.DictReader((l for l in f if not l.startswith("#")), delimiter="\t"):
            if r["vrs"] != "kjv":
                continue
            b, c, v = masoretic(r["ot_ref"])
            glaux[(r["nt_ref"], "%s %d:%d" % (b, c, v))] = (r["confidence"], r["score"])
    ev, n = [], 0
    with open(args.quotations / "nt.tsv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            n += 1
            b, c, v = re.match(r"(\S+) (\d+):(\d+)", r["nt_verse"]).groups()
            span = [x for x, _ in grc[(b, int(c), int(v))] if order[r["nt_first"]] <= order[x] <= order[r["nt_last"]]]
            tan = [p for p in heb_parts.get(tuple([r["tanakh_verse"].split()[0]] + [int(x) for x in r["tanakh_verse"].split()[1].split(":")]), [])
                   if r["tanakh_first"] <= p <= r["tanakh_last"]]
            g_nt = set().union(*(marked.get(x, set()) for x in span)) if span else set()
            g_t = set().union(*(marked.get(x, set()) for x in tan)) if tan else set()
            both = {g for g in g_nt & g_t if kinds[g] == "quotation"}
            gl = glaux.get((r["nt_verse"], r["tanakh_verse"]))
            if both or gl:
                ev.append({"tanakh_clause": r["tanakh_clause"], "nt_verse": r["nt_verse"], "nt_first": r["nt_first"],
                           "ubs_groups": " ".join(str(g) for g in sorted(both)),
                           "ubs_nt_share": round(sum(1 for x in span if marked.get(x, set()) & both) / len(span), 3) if both else "",
                           "ubs_tanakh_share": round(sum(1 for x in tan if marked.get(x, set()) & both) / len(tan), 3) if both else "",
                           "glaux_confidence": gl[0] if gl else "", "glaux_score": gl[1] if gl else ""})
    with open(args.out / "nt_evidence.tsv", "w", encoding="utf-8", newline="") as f:
        if ev:
            w = csv.DictWriter(f, fieldnames=list(ev[0]), delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerows(ev)
    report = {
        "ubs_sha256": hashlib.sha256(args.ubs.read_bytes()).hexdigest(),
        "groups": collections.Counter(g["kind"] for g in groups),
        "words": len(words), "words_by_basis": collections.Counter(r["basis"] for r in words),
        "verse_rows_by_kind": collections.Counter(f"{kinds[g]}" for g, _ in {(r["group"], r["verse"]) for r in words}),
        "left_out": left, "step1_rows": n, "step1_rows_with_evidence": len(ev),
        "step1_rows_in_a_ubs_quotation_group": sum(1 for e in ev if e["ubs_groups"]),
        "step1_rows_in_the_glaux_list": sum(1 for e in ev if e["glaux_confidence"]),
    }
    report = json.loads(json.dumps(report, default=str))
    (args.out / "build.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()

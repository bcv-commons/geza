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
        sys.argv = ["x", "--ubs", "PATH/ParallelPassages.xml", "--hottp", "PATH/HOTTP.xml", "--quotations", "DIR", \\
        "--out", "DIR"]; \\
        runpy.run_module("macula.build_quotations_sa", run_name="__main__")'

OUT/groups.tsv      group, kind (tanakh / nt / quotation), the verses
OUT/words.parquet   group, verse, word id (MACULA Hebrew part id or Greek word id), mark (0/1/2), basis
                    (position: same count; via_septuagint: the Tanakh side of a quotation)
OUT/nt_evidence.tsv     per row of step 1's nt.tsv that has any: UBS group and the share of its words UBS marks; the GLAUx list
                        (whole Septuagint verses, pluses included); clause similarity (tanakh-nt-clauses-similar, verse level);
                        HOTTP entries on the quoted Hebrew words (the Hebrew text itself is uncertain there)
OUT/tanakh_evidence.tsv per row of step 1's tanakh.tsv: UBS group; the classical commentators' citations between the two verses
                        (hebrew-commentary-terms); clause similarity (clauses-similar); HOTTP entries on either side
OUT/build.json          counts, left out by cause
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
from macula import release_guard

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


BOOKS = ("GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL "
         "AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS "
         "1PE 2PE 1JN 2JN 3JN JUD REV").split()
HF = Path.home() / ".cache" / "huggingface" / "hub"
SIM_TN = HF / "datasets--bcv-commons--tanakh-nt-clauses-similar" / "snapshots" / "10ef8065072124776bcb42665ae7e36f22f15840" / "data" / "tanakh-nt.parquet"
SIM_TT = HF / "datasets--bcv-commons--clauses-similar" / "snapshots" / "03a9aa47e74e7367c11a4ac96aa92282ee03a11c" / "data" / "hebrew.parquet"
CITES = HF / "datasets--bcv-commons--hebrew-commentary-terms" / "snapshots" / "8459e1229ac67353ab5c5b955688ffa3973cc3ad" / "data" / "statements.parquet"


def parse(ref: str):
    b, c, v = re.match(r"(\S+) (\d+):(\d+)", ref).groups()
    return b, int(c), int(v)


def key_verse(k: str) -> str:
    """'%s %d:%d' of a MACULA key (Hebrew 12 digits, Greek 11; book number first)"""
    return "%s %d:%d" % (BOOKS[int(k[:2]) - 1], int(k[2:5]), int(k[5:8]))


def glaux_list():
    from macula.nt_example_verses import masoretic
    out = {}
    with open(GLAUX_LIST, encoding="utf-8") as f:
        for r in csv.DictReader((l for l in f if not l.startswith("#")), delimiter="\t"):
            if r["vrs"] != "kjv":
                continue
            out[(r["nt_ref"], "%s %d:%d" % masoretic(r["ot_ref"]))] = (r["confidence"], r["score"])
    return out


def similar():
    """{(Tanakh verse, NT verse): (best cosine, best rank)} and the same for pairs of Tanakh verses: verse level, since the
    clause sets of the layouts are not those of the clause scheme"""
    out = []
    for path, other in ((SIM_TN, "nt_clause"), (SIM_TT, "other")):
        d = {}
        for r in pq.read_table(path).to_pylist():
            k = (key_verse(r["clause_key"]), key_verse(r[other]))
            old = d.get(k, (0.0, 99))
            d[k] = (max(old[0], round(r["score"], 3)), min(old[1], r["rank"]))
        out.append(d)
    return out


def citations():
    """{(verse, cited verse): Counter(commentator)}: the classical commentators' verse citations (hebrew-commentary-terms)"""
    out = collections.defaultdict(collections.Counter)
    for r in pq.read_table(CITES, columns=["says", "subject_first", "object_first", "witness"]).to_pylist():
        if r["says"] == "cites" and r["object_first"]:
            out[(key_verse(r["subject_first"]), key_verse(r["object_first"]))][r["witness"]] += 1
    return out


def hottp_entries(path: Path, heb_parts: dict) -> dict:
    """{MACULA Hebrew part id: {HOTTP entry ids}}. A HOTTP reference is book, chapter, verse (3 digits each) and a word part
    counted in steps of two, close to MACULA's parts but not the same where a suffix is split. So an entry goes to the MACULA
    words, within eight parts of that position, whose consonants are a word of one of the entry's readings (`Source`)."""
    words = collections.defaultdict(list)       # verse -> [(part ids of one word, consonants)]
    for row in T._rows(T._src(T.HBO_URL, "MACULA_HBO_TSV")):
        m = re.match(r"(\S+) (\d+):(\d+)!(\d+)", row["ref"])
        v, w = (m[1], int(m[2]), int(m[3])), int(m[4])
        cons = "".join(ch for ch in (row.get("text") or "") if "\u05d0" <= ch <= "\u05ea")
        if words[v] and words[v][-1][2] == w:
            words[v][-1][0].append(row["xml:id"][1:])
            words[v][-1][1] += cons
        else:
            words[v].append([[row["xml:id"][1:]], cons, w])
    out = collections.defaultdict(set)
    for e in ET.parse(path).getroot().findall("HOTTP_Entry"):
        refs = [x.text.strip() for x in e.find("References")]
        b = int(refs[0][:3])
        if not 1 <= b <= 39:
            continue
        v = (BOOKS[b - 1], int(refs[0][3:6]), int(refs[0][6:9]))
        ps = heb_parts.get(v, [])
        at = [int(r[9:]) // 2 - 1 for r in refs]
        lo, hi = min(at) - 8, max(at) + 8
        tokens = set()
        for alt in e.find("Alternatives"):
            for t in re.split(r"[\s\u05be\[\]()]+", alt.findtext("Source") or ""):
                c = "".join(ch for ch in t if "\u05d0" <= ch <= "\u05ea")
                if c:
                    tokens.add(c)
        for pids, cons, _ in words.get(v, []):
            idx = [ps.index(p) for p in pids if p in ps]
            if idx and lo <= min(idx) <= hi and cons in tokens:
                for p in pids:
                    out[p].add("H" + e.get("Id"))
    return out


def write_tsv(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        if rows:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


CARD = """---
license: cc-by-sa-4.0
pretty_name: "Scripture quotations: share-alike evidence (UBS parallel passages on MACULA ids)"
language: [hbo, grc]
tags: [biblical-hebrew, koine-greek, intertextuality, parallel-passages, septuagint]
configs:
- {{config_name: groups, data_files: groups.tsv, sep: "\\t"}}
- {{config_name: words, data_files: words.parquet}}
- {{config_name: nt_evidence, data_files: nt_evidence.tsv, sep: "\\t"}}
- {{config_name: tanakh_evidence, data_files: tanakh_evidence.tsv, sep: "\\t"}}
---
# Scripture quotations, share-alike evidence, v0.1

The companion of [scripture-quotations](https://huggingface.co/datasets/bcv-commons/scripture-quotations) (CC0): the evidence
that comes from share-alike sources, on the same keys, so that a user who cannot take share-alike leaves this dataset out.
Ids, references, codes and numbers only.

## The UBS Parallel Passage Database on MACULA ids

The UBS database (the one behind Paratext's parallel passages) has {groups_all} groups: {g_tanakh} inside the Tanakh,
{g_nt} inside the New Testament, {g_q} NT quotations of the Tanakh. It marks every word of every verse: 0 no match, 1 partial,
2 full. It counts words in BHS and UBSGNT5 and has no ids; here the marks stand on MACULA's words.

| file | what |
|---|---|
| `groups.tsv` | `group` (the order in the UBS file), `kind` (`tanakh`, `nt`, `quotation`), `verses` |
| `words.parquet` | `group`, `verse`, `word` (MACULA Hebrew part id or Greek word id), `mark` (0, 1, 2), `basis` |

`basis` = `position`: the verse has as many words in MACULA as in UBS's count (a word joined to the next by maqqef is one;
a paragraph mark is one, with no MACULA word), so the marks go word by word. `via_septuagint`: in NT quotations UBS counts the
Septuagint's words of the Tanakh verse; those marks go to a GLAUx Septuagint verse of the same count whose marked words the NT
side shares, and from there to the Hebrew words whose Septuagint word (in MACULA Hebrew) is the same lemma.

Placed: {v_tanakh} verse rows in Tanakh groups, {v_nt} in NT groups, {v_q} in quotation groups. Left out, nothing guessed:
{left}. Check: a word UBS marks full is found in another verse of its group {chk_t} (Tanakh groups), {chk_n} (NT),
{chk_q} (quotations).

## Evidence on the rows of scripture-quotations

`nt_evidence.tsv`, {nt_ev} of {nt_rows} rows, keyed by `tanakh_clause`, `nt_verse`, `nt_first`:

| column | what |
|---|---|
| `ubs_groups`, `ubs_nt_share`, `ubs_tanakh_share` | the UBS quotation groups that mark words on both sides of the row ({nt_ubs} rows), and the share of the row's words they mark |
| `glaux_confidence`, `glaux_score` | the pair of verses is in a list found by shared vocabulary with whole GLAUx Septuagint verses, pluses included ({nt_gl} rows) |
| `clause_similarity`, `similarity_rank` | the best cosine and rank of a clause pair of these two verses in tanakh-nt-clauses-similar ({nt_sim} rows; verse level) |
| `hottp` | UBS Hebrew Old Testament Text Project entries on the quoted Hebrew words (`H00041`): the Hebrew text itself is uncertain there ({nt_ht} rows) |

`tanakh_evidence.tsv`, {t_ev} of {t_rows} rows, keyed by `clause_a`, `clause_b`: `ubs_groups`, `ubs_share_a`, `ubs_share_b`
({t_ubs} rows); `commentator_citations`, `commentators` (the classical commentators cite one verse at the other, from
hebrew-commentary-terms; {t_ct} rows); `clause_similarity` (clauses-similar, verse level; {t_sim} rows); `hottp_a`, `hottp_b`
({t_ht} rows).

A HOTTP reference counts the word parts of a verse in steps of two, close to MACULA's parts; an entry is placed on the MACULA
words near that position whose consonants are a word of one of its readings ({hottp} of 4,515 entries placed).

## Sources and licence

CC BY-SA 4.0. **UBS Parallel Passage Database and Hebrew Old Testament Text Project**, (c) 2023 United Bible Societies,
CC BY-SA 4.0 (github.com/ubsicap/ubs-open-license); changed: marks moved onto MACULA ids, entries reduced to ids. GLAUx
Septuagint (CC BY-SA 4.0), through bcv-commons' list of quotations. bcv-commons tanakh-nt-clauses-similar, clauses-similar and
hebrew-commentary-terms (CC BY-SA 4.0). MACULA Hebrew and Greek (Clear Bible, CC BY 4.0). Code: bcv-commons,
`datasets/macula/build_quotations_sa.py`. No person has checked the rows.
"""

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ubs", type=Path, required=True)
    ap.add_argument("--hottp", type=Path, required=True, help="HOTTP.xml of the same UBS repository (CC BY-SA 4.0)")
    ap.add_argument("--quotations", type=Path, required=True, help="step 1's output folder (nt.tsv)")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    release_guard.check(args)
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
    # an implied article has a MACULA id ending in a letter and no text; tanakh-analysis folds it into the word before, and so
    # does this table (it still counts for HOTTP's word numbers, which follow MACULA's parts)
    words = [r for r in words if r["word"].isascii()]
    pq.write_table(pa.Table.from_pylist(words), args.out / "words.parquet")

    # evidence on step 1's rows, from the share-alike sources
    marked = collections.defaultdict(set)      # word id -> groups that mark it 1 or 2
    for r in words:
        if r["mark"]:
            marked[r["word"]].add(r["group"])
    kinds = {g["group"]: g["kind"] for g in groups}
    order = {xid: i for v, ws in grc.items() for i, (xid, _) in enumerate(ws)}
    glaux = glaux_list()
    sim_tn, sim_tt = similar()
    cites = citations()
    hottp = hottp_entries(args.hottp, heb_parts)

    def tanakh_range(verse: str, first: str, last: str) -> list:
        return [p for p in heb_parts.get(parse(verse), []) if first <= p <= last]

    def hottp_at(parts: list) -> str:
        ps = set(parts)
        return " ".join(sorted({e for p in ps for e in hottp.get(p, ())}))

    ev, n = [], 0
    with open(args.quotations / "nt.tsv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            n += 1
            span = [x for x, _ in grc[parse(r["nt_verse"])] if order[r["nt_first"]] <= order[x] <= order[r["nt_last"]]]
            tan = tanakh_range(r["tanakh_verse"], r["tanakh_first"], r["tanakh_last"])
            g_nt = set().union(*(marked.get(x, set()) for x in span)) if span else set()
            g_t = set().union(*(marked.get(x, set()) for x in tan)) if tan else set()
            both = {g for g in g_nt & g_t if kinds[g] == "quotation"}
            gl = glaux.get((r["nt_verse"], r["tanakh_verse"]))
            sm = sim_tn.get((r["tanakh_verse"], r["nt_verse"]))
            ht = hottp_at(tan)
            if both or gl or sm or ht:
                ev.append({"tanakh_clause": r["tanakh_clause"], "nt_verse": r["nt_verse"], "nt_first": r["nt_first"],
                           "ubs_groups": " ".join(str(g) for g in sorted(both)),
                           "ubs_nt_share": round(sum(1 for x in span if marked.get(x, set()) & both) / len(span), 3) if both else "",
                           "ubs_tanakh_share": round(sum(1 for x in tan if marked.get(x, set()) & both) / len(tan), 3) if both else "",
                           "glaux_confidence": gl[0] if gl else "", "glaux_score": gl[1] if gl else "",
                           "clause_similarity": sm[0] if sm else "", "similarity_rank": sm[1] if sm else "",
                           "hottp": ht})
    write_tsv(args.out / "nt_evidence.tsv", ev)

    tev, tn = [], 0
    with open(args.quotations / "tanakh.tsv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            tn += 1
            a = tanakh_range(r["verse_a"], r["first_a"], r["last_a"])
            b = tanakh_range(r["verse_b"], r["first_b"], r["last_b"])
            g_a = set().union(*(marked.get(x, set()) for x in a)) if a else set()
            g_b = set().union(*(marked.get(x, set()) for x in b)) if b else set()
            both = {g for g in g_a & g_b if kinds[g] == "tanakh"}
            ct = cites.get((r["verse_a"], r["verse_b"]), collections.Counter()) + cites.get((r["verse_b"], r["verse_a"]), collections.Counter())
            sm = max(sim_tt.get((r["verse_a"], r["verse_b"]), (0, 99)), sim_tt.get((r["verse_b"], r["verse_a"]), (0, 99)))
            ha, hb = hottp_at(a), hottp_at(b)
            if both or ct or sm[0] or ha or hb:
                tev.append({"clause_a": r["clause_a"], "clause_b": r["clause_b"],
                            "ubs_groups": " ".join(str(g) for g in sorted(both)),
                            "ubs_share_a": round(sum(1 for x in a if marked.get(x, set()) & both) / len(a), 3) if both else "",
                            "ubs_share_b": round(sum(1 for x in b if marked.get(x, set()) & both) / len(b), 3) if both else "",
                            "commentator_citations": sum(ct.values()) or "", "commentators": " ".join(sorted(ct)),
                            "clause_similarity": sm[0] or "", "hottp_a": ha, "hottp_b": hb})
    write_tsv(args.out / "tanakh_evidence.tsv", tev)

    report = {
        "ubs_sha256": hashlib.sha256(args.ubs.read_bytes()).hexdigest(),
        "hottp_sha256": hashlib.sha256(args.hottp.read_bytes()).hexdigest(),
        "inputs": {"tanakh_nt_clauses_similar": SIM_TN.parent.parent.name, "clauses_similar": SIM_TT.parent.parent.name,
                   "hebrew_commentary_terms": CITES.parent.parent.name, "glaux_list": hashlib.sha256(GLAUX_LIST.read_bytes()).hexdigest()[:12]},
        "groups": collections.Counter(g["kind"] for g in groups),
        "words": len(words), "words_by_basis": collections.Counter(r["basis"] for r in words),
        "verse_rows_by_kind": collections.Counter(f"{kinds[g]}" for g, _ in {(r["group"], r["verse"]) for r in words}),
        "left_out": left,
        "nt": {"step1_rows": n, "with_evidence": len(ev), **{k: sum(1 for e in ev if e[c]) for k, c in (
            ("in_a_ubs_quotation_group", "ubs_groups"), ("in_the_glaux_list", "glaux_confidence"),
            ("with_clause_similarity", "clause_similarity"), ("with_hottp", "hottp"))}},
        "tanakh": {"step1_rows": tn, "with_evidence": len(tev), **{k: sum(1 for e in tev if e[c]) for k, c in (
            ("in_a_ubs_tanakh_group", "ubs_groups"), ("cited_by_commentators", "commentators"),
            ("with_clause_similarity", "clause_similarity"), ("with_hottp", "hottp_a"))}},
        "hottp_entries_placed": len({e for es in hottp.values() for e in es}),
    }
    # check: a word UBS marks full is found (same Strong's number) in another verse of its group
    strong = {k: st for k, st in sqlite3.connect(f"file:{SPINE}?mode=ro", uri=True).execute(
        "select key, strong from macula_words where lang='hbo'")}
    strong.update({x: st for v, ws in grc.items() for x, st in ws})
    per = collections.defaultdict(lambda: collections.defaultdict(lambda: [set(), set()]))
    for r in words:
        st = strong.get(r["word"])
        if st is not None:
            per[r["group"]][r["verse"]][0 if r["mark"] == 2 else 1].add((str(st), r["word"][0] == "n"))
    chk = collections.Counter()
    for g, vs in per.items():
        vv = list(vs.values())
        for i, (full, _) in enumerate(vv):
            others = set().union(*(a | b for j, (a, b) in enumerate(vv) if j != i))
            for x in full:
                if any(o[1] == x[1] for o in others):
                    chk[(kinds[g], x in others)] += 1
    report["check_full_found"] = {k: round(chk[(k, True)] / max(1, chk[(k, True)] + chk[(k, False)]), 3)
                                  for k in ("tanakh", "nt", "quotation")}
    report = json.loads(json.dumps(report, default=str))
    (args.out / "build.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    vr, nt_, tn_ = report["verse_rows_by_kind"], report["nt"], report["tanakh"]
    pct = lambda x: f"{x:.1%}"
    f = {"groups_all": len(groups), "g_tanakh": report["groups"]["tanakh"], "g_nt": report["groups"]["nt"],
         "g_q": report["groups"]["quotation"], "v_tanakh": vr["tanakh"], "v_nt": vr["nt"], "v_q": vr["quotation"],
         "left": "; ".join(f"{k} {v}" for k, v in sorted(left.items())),
         "chk_t": pct(report["check_full_found"]["tanakh"]), "chk_n": pct(report["check_full_found"]["nt"]),
         "chk_q": pct(report["check_full_found"]["quotation"]),
         "nt_ev": nt_["with_evidence"], "nt_rows": nt_["step1_rows"], "nt_ubs": nt_["in_a_ubs_quotation_group"],
         "nt_gl": nt_["in_the_glaux_list"], "nt_sim": nt_["with_clause_similarity"], "nt_ht": nt_["with_hottp"],
         "t_ev": tn_["with_evidence"], "t_rows": tn_["step1_rows"], "t_ubs": tn_["in_a_ubs_tanakh_group"],
         "t_ct": tn_["cited_by_commentators"], "t_sim": tn_["with_clause_similarity"], "t_ht": tn_["with_hottp"],
         "hottp": report["hottp_entries_placed"]}
    (args.out / "README.md").write_text(CARD.format(**f), encoding="utf-8")
    names = ["README.md", "build.json", "groups.tsv", "words.parquet", "nt_evidence.tsv", "tanakh_evidence.tsv"]
    (args.out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256((args.out / x).read_bytes()).hexdigest()}  {x}\n" for x in names))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()

"""Links between passages, graded: quotation, allusion, echo, topic (passage-links plan,
internal-docs/passage-links-plan-2026-12-18.md, step 4). Joins scripture-quotations (step 1), scripture-echoes (step 3) and
a new allusion search; the share-alike evidence goes to a companion folder on the same keys. Local until the user publishes.

Allusion: two verses that share meaning more than wording. A verse is a weighted set of Hebrew lexemes (the Tanakh's; the
NT's from both Hebrew NTs of hebrew-nt-analysis), idf over verses, widened by near words (semantic-neighbors v0.3) and by
usable substitutes (hebrew-substitutes-model v0.3, agreed = usable) at weight NEAR. On a GPU every verse gets its TOP most
alike verses outside its chapter. For each pair: `exact` = summed idf of the lexemes both verses have; `near` = summed idf of
lexemes of one verse that stand for a different lexeme of the other through a near word or a substitute (each lexeme used
once). Allusion = a rare lexeme both verses have (idf >= ANCHOR), `exact` + `near` >= MIN_TOTAL, `near` >= MIN_NEAR, and not a
quotation of step 1. A Hebrew NT lexeme minted new (`hbo:new-...`) counts as the Tanakh lexeme of the same pointed lemma;
near words of the same consonants (Hebrew and Aramaic forms of one word) do not count as near.

The Treasury of Scripture Knowledge (public domain, through the BSB data of alim) is a "source says" column only: no grade
rests on it.

    cd datasets && ../shoresh/.venv/bin/python -m macula.build_passage_links --out DIR --out-sa DIR \\
        [--treasury PATH/bible-index.jsonl] [--set NAME=VALUE]

OUT/links.parquet, links.tsv (CC0); OUT_SA/links_sa.tsv (CC BY-SA: UBS groups, commentators, clause similarity).
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import torch

from macula import release_guard
from macula.build_quotations import DATA, HNT, NEIGHBOURS, ORDER, TANAKH, sha
from macula.nt_example_verses import masoretic

STEP1 = DATA / "quotations-2026-12-18"
STEP2 = DATA / "quotations-sa-2026-12-18"
STEP3 = DATA / "echoes-2026-12-18"
SUBSTITUTES = DATA / "hebrew-substitutes-model-v0.3-final" / "substitutes.tsv"
TREASURY = Path(__file__).resolve().parents[2] / "alim" / "ingest" / "_staging" / "bsb" / "_raw" / "bible-index.jsonl"
CONTENT = {"noun", "verb", "adj", "adv"}
P = {
    "NEAR": 0.5,         # weight of a near word or substitute next to the word itself
    "MAX_DF": 0.02,      # lexemes in more than this share of verses are left out
    "TOP": 20,           # partners per verse
    "MIN_COS": 0.2,      # verse cosine for a partner
    "ANCHOR": 7.0,       # idf of the rarest lexeme both verses have (7 = in at most about 28 verses)
    "MIN_TOTAL": 16.0,   # exact + near
    "MIN_NEAR": 3.0,     # near, with at least one near-only pair
}
DEV = "cuda" if torch.cuda.is_available() else "cpu"
TANAKH_BOOKS = set(ORDER[:39])


def vref(v) -> str:
    return "%s %d:%d" % v


def pv(s: str):
    b, c, v = re.match(r"(\S+) (\d+):(\d+)", s).groups()
    return b, int(c), int(v)


def key(v):
    return (ORDER.index(v[0]), v[1], v[2])


# ---------------------------------------------------------------- verses and relations


def canonical():
    """{lexeme: lexeme}: a Hebrew NT lexeme minted new maps to the Tanakh lexeme of the same pointed lemma; and {lexeme: consonants}"""
    import unicodedata
    lem = {}
    for r in pq.read_table(TANAKH, columns=["lexeme", "lemma"]).to_pylist():
        if r["lexeme"]:
            lem.setdefault(r["lexeme"], r["lemma"] or "")
    for d in ("heb_scg", "heb_mod"):
        for r in pq.read_table(HNT / d / "words.parquet", columns=["lexeme", "lemma"]).to_pylist():
            if r["lexeme"]:
                lem.setdefault(r["lexeme"], r["lemma"] or "")
    by = {}
    for l, s in lem.items():
        if not l.startswith("hbo:new"):
            by.setdefault(s, l)
    canon = {l: (by.get(s, l) if l.startswith("hbo:new") else l) for l, s in lem.items()}
    fin = str.maketrans("\u05da\u05dd\u05df\u05e3\u05e5", "\u05db\u05de\u05e0\u05e4\u05e6")
    cons = {l: "".join(c for c in unicodedata.normalize("NFD", s) if "\u05d0" <= c <= "\u05ea").translate(fin) for l, s in lem.items()}
    return canon, cons


CANON, CONS = {}, {}


def verses():
    """{verse: set of lexemes}: the Tanakh, and the NT as the union of both Hebrew NTs (canonical lexemes)"""
    CANON.update(canonical()[0])
    CONS.update(canonical()[1])
    out = collections.defaultdict(set)
    for r in pq.read_table(TANAKH, columns=["book", "chapter", "verse", "class", "lexeme"]).to_pylist():
        if r["class"] in CONTENT and r["lexeme"]:
            out[(r["book"], r["chapter"], r["verse"])].add(CANON.get(r["lexeme"], r["lexeme"]))
    for d in ("heb_scg", "heb_mod"):
        for r in pq.read_table(HNT / d / "words.parquet", columns=["book", "chapter", "verse", "class", "lexeme"]).to_pylist():
            if r["class"] in CONTENT and r["lexeme"]:
                out[(r["book"], r["chapter"], r["verse"])].add(CANON.get(r["lexeme"], r["lexeme"]))
    return out


def related():
    """{lexeme: {related lexeme: basis}}: near words (semantic-neighbors, model yes or two signals) and usable substitutes"""
    rel = collections.defaultdict(dict)

    def add(a, b, basis):
        a, b = CANON.get(a, a), CANON.get(b, b)
        if a != b and CONS.get(a) != CONS.get(b):
            rel[a].setdefault(b, basis)
            rel[b].setdefault(a, basis)
    with open(NEIGHBOURS, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["llm"] == "yes" or "cross_signal" in (r["checked"] or ""):
                add(r["word_a"], r["word_b"], "near")
    with open(SUBSTITUTES, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["agreed"] == "usable":
                add(r["word_a"], r["word_b"], "substitute")
    return rel


def treasury(path: Path) -> set:
    """{(verse, verse)} both ways: the Treasury's cross references, Tanakh verses moved to Masoretic numbers"""
    out = set()
    if not path or not path.exists():
        return out

    def mt(b, c, v):
        return masoretic(f"{b} {c}:{v}") if b in TANAKH_BOOKS else (b, c, v)
    with open(path, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            a = mt(d["b"], d["c"], d["v"])
            for x in d.get("x") or ():
                m = re.match(r"([1-3]?[A-Z]{2,3})\.(\d+)\.(\d+)(?:-(\d+))?$", x)
                if not m or m[1] not in ORDER:
                    continue
                for v in range(int(m[3]), int(m[4] or m[3]) + 1):
                    b = mt(m[1], int(m[2]), v)
                    out.add((a, b))
                    out.add((b, a))
    return out


OSIS = dict(zip(
    "Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov Eccl Song Isa Jer Lam Ezek Dan "
    "Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess "
    "2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev".split(), ORDER))


def openbible(path: Path | None) -> dict:
    """{(verse, verse): votes} both ways: OpenBible.info cross references (CC BY 4.0), Tanakh verses moved to Masoretic
    numbers; a range counts for each of its verses; the highest votes of a pair are kept"""
    out = {}
    if not path:
        return out

    def one(ref):
        b, c, v = ref.split(".")
        b = OSIS[b]
        return masoretic(f"{b} {c}:{v}") if b in TANAKH_BOOKS else (b, int(c), int(v))
    with open(path, encoding="utf-8") as f:
        next(f)
        for line in f:
            x, y, votes = line.rstrip("\n").split("\t")
            a = one(x)
            lo, _, hi = y.partition("-")
            b0 = one(lo)
            b1 = one(hi) if hi else b0
            vs = [b0] if b0 == b1 else [(b0[0], b0[1], v) for v in range(b0[2], b1[2] + 1)] if b0[:2] == b1[:2] else [b0, b1]
            for b in vs:
                for k in ((a, b), (b, a)):
                    if k not in out or int(votes) > out[k]:
                        out[k] = int(votes)
    return out


# ---------------------------------------------------------------- allusions


def candidates(bags, rel, idf, vocab):
    vs = sorted(bags, key=key)
    ix = {l: i for i, l in enumerate(vocab)}
    rows, cols, vals = [], [], []
    for k, v in enumerate(vs):
        acc = collections.defaultdict(float)
        for l in bags[v]:
            if l not in ix:
                continue
            acc[ix[l]] += idf[l]
            for m in rel.get(l, ()):
                if m in ix:
                    acc[ix[m]] += P["NEAR"] * idf[l]
        for j, w in acc.items():
            rows.append(k), cols.append(j), vals.append(w)
    rows, vals = np.array(rows), np.array(vals, dtype=np.float32)
    norm = np.sqrt(np.bincount(rows, weights=vals ** 2, minlength=len(vs))).clip(1e-6)
    x = torch.zeros((len(vs), len(vocab)), dtype=torch.float16, device=DEV)
    x[torch.tensor(rows, device=DEV), torch.tensor(cols, device=DEV)] = torch.tensor(vals / norm[rows], device=DEV).half()
    chap = torch.tensor([ORDER.index(v[0]) * 1000 + v[1] for v in vs], device=DEV)
    out = set()
    for i in range(0, len(vs), 2048):
        s = x[i:i + 2048] @ x.T
        s[chap[i:i + 2048, None] == chap[None, :]] = -1
        val, j = s.float().topk(P["TOP"], dim=1)
        val, j = val.cpu().numpy(), j.cpu().numpy()
        for r in range(val.shape[0]):
            for c in range(val.shape[1]):
                if val[r, c] < P["MIN_COS"]:
                    break
                a, b = vs[i + r], vs[int(j[r, c])]
                out.add((a, b) if key(a) < key(b) else (b, a))
    return out


def score(a: set, b: set, rel, idf):
    """exact, near (summed idf), the near-only lexeme pairs and their bases"""
    shared = {l for l in a & b if l in idf}
    exact = sum(idf[l] for l in shared)
    pairs = []
    for l in a - b:
        if l not in idf:
            continue
        for m, basis in rel.get(l, {}).items():
            if m in b and m not in a and m in idf:
                pairs.append((min(idf[l], idf[m]), l, m, basis))
    pairs.sort(reverse=True)
    used_a, used_b, near, kept = set(), set(), 0.0, []
    for w, l, m, basis in pairs:
        if l in used_a or m in used_b:
            continue
        used_a.add(l), used_b.add(m)
        near += w
        kept.append(basis)
    anchor = max((idf[l] for l in shared), default=0.0)
    return exact, near, kept, anchor


# ---------------------------------------------------------------- the join


def read_tsv(path: Path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


GRADE = {"quotation": 3, "possible": 2, "loose": 1, "verbatim": 3, "close": 2}


def kind(a, b):
    return ("tanakh" if a[0] in TANAKH_BOOKS else "nt") + "-" + ("tanakh" if b[0] in TANAKH_BOOKS else "nt")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--out-sa", type=Path, required=True)
    ap.add_argument("--treasury", type=Path, default=TREASURY)
    ap.add_argument("--openbible", type=Path, help="cross_references.txt of OpenBible.info (CC BY 4.0), for the share-alike companion")
    ap.add_argument("--set", action="append", default=[])
    args = ap.parse_args()
    release_guard.check(args)
    for s in args.set:
        k, v = s.split("=")
        P[k] = type(P[k])(v)
    args.out.mkdir(parents=True, exist_ok=False)
    args.out_sa.mkdir(parents=True, exist_ok=False)

    bags, rel = verses(), related()
    n = len(bags)
    df = collections.Counter(l for ls in bags.values() for l in ls)
    vocab = sorted(l for l, c in df.items() if c <= P["MAX_DF"] * n)
    idf = {l: math.log(n / df[l]) for l in vocab}
    tsk = treasury(args.treasury)
    print(n, "verses", len(vocab), "lexemes", len(tsk) // 2, "treasury pairs", flush=True)

    # step 1 and 3
    quot = {}
    for r in read_tsv(STEP1 / "nt.tsv"):
        k = (pv(r["tanakh_verse"]), pv(r["nt_verse"]))
        g = GRADE[r["grade"]] if r["best"] == "1" else 0
        old = quot.get(k)
        if old is None or g > old[0]:
            quot[k] = (g, r["grade"] if g else "", r["lxx_differs"], r["pair_score"])
        elif g == old[0] and r["lxx_differs"] == "check_meaning":
            quot[k] = (old[0], old[1], "check_meaning", old[3])
    for r in read_tsv(STEP1 / "tanakh.tsv"):
        a, b = pv(r["verse_a"]), pv(r["verse_b"])
        k = (a, b) if key(a) < key(b) else (b, a)
        g = GRADE.get(r["grade"], 1)
        if k not in quot or g > quot[k][0]:
            quot[k] = (g, r["grade"], "", r["score"])
    echoes = read_tsv(STEP3 / "echoes.tsv")

    # allusions
    cand = candidates(bags, rel, idf, vocab)
    gpu = set(cand)
    cand |= {(a, b) for a, b in tsk if key(a) < key(b) and a in bags and b in bags and a[:2] != b[:2]}
    print(len(cand), "pairs to score", flush=True)
    allu = {}
    for a, b in cand:
        e, nr, bases, an = score(bags[a], bags[b], rel, idf)
        _, nr2, bases2, _ = score(bags[b], bags[a], rel, idf)
        if nr2 > nr:
            nr, bases = nr2, bases2
        allu[(a, b)] = (round(e, 2), round(nr, 2), len(bases), "+".join(sorted(set(bases))), round(an, 2))

    def is_allusion(k):
        e, nr, t, _, an = allu[k]
        q = quot.get(k) or quot.get((k[1], k[0]))
        return an >= P["ANCHOR"] and e + nr >= P["MIN_TOTAL"] and nr >= P["MIN_NEAR"] and t >= 1 and not (q and q[0] >= 2)

    # echo rows covering a verse pair
    cover = collections.defaultdict(list)
    for i, r in enumerate(echoes):
        a0, a1, b0, b1 = pv(r["verse_a"]), pv(r["verse_a_last"]), pv(r["verse_b"]), pv(r["verse_b_last"])
        cover[(a0[0], b0[0])].append((key(a0), key(a1), key(b0), key(b1), i))
        cover[(b0[0], a0[0])].append((key(b0), key(b1), key(a0), key(a1), i))

    def echo_of(a, b):
        best = None
        for x0, x1, y0, y1, i in cover.get((a[0], b[0]), ()):
            if x0 <= key(a) <= x1 and y0 <= key(b) <= y1:
                if best is None or float(echoes[i]["score"]) > float(echoes[best]["score"]):
                    best = i
        return best

    rows = []
    keys = {k for k, q in quot.items() if q[0] >= 2} | {k for k in allu if is_allusion(k)}
    for k in sorted(keys, key=lambda k: (key(k[0]), key(k[1]))):
        a, b = k
        q = quot.get(k) or quot.get((b, a)) or (0, "", "", "")
        sc = score(bags.get(a, set()), bags.get(b, set()), rel, idf)
        e, nr, t, basis, an = allu.get(k) or allu.get((b, a)) or (round(sc[0], 2), round(sc[1], 2), len(sc[2]), "+".join(sorted(set(sc[2]))), round(sc[3], 2))
        ei = echo_of(a, b)
        grades = []
        if q[0] >= 2:
            grades.append("quotation")
        if (k in allu or (b, a) in allu) and is_allusion(k if k in allu else (b, a)):
            grades.append("allusion")
        if ei is not None and echoes[ei]["in_order"] == "1":
            grades.append("echo")
        rows.append({"unit": "verse", "a_first": vref(a), "a_last": vref(a), "b_first": vref(b), "b_last": vref(b), "kind": kind(a, b),
                     "grades": " ".join(grades), "quotation": q[1], "lxx_differs": q[2], "quotation_score": q[3],
                     "allusion_near": nr, "allusion_terms": t, "allusion_basis": basis, "exact": e, "anchor": an,
                     "echo_row": "" if ei is None else ei, "echo_order_z": "" if ei is None else echoes[ei]["order_z"],
                     "treasury": int((a, b) in tsk)})
    for i, r in enumerate(echoes):
        a0, a1, b0, b1 = pv(r["verse_a"]), pv(r["verse_a_last"]), pv(r["verse_b"]), pv(r["verse_b_last"])
        tsk_hit = any(((x, y) in tsk) for x in {a0, a1} for y in {b0, b1})
        rows.append({"unit": "stretch", "a_first": r["verse_a"], "a_last": r["verse_a_last"], "b_first": r["verse_b"], "b_last": r["verse_b_last"],
                     "kind": r["kind"], "grades": "echo" if r["in_order"] == "1" else "topic", "quotation": "", "lxx_differs": "",
                     "quotation_score": "", "allusion_near": "", "allusion_terms": "", "allusion_basis": "", "exact": "", "anchor": "",
                     "echo_row": i, "echo_order_z": r["order_z"], "treasury": int(tsk_hit)})
    for i, r in enumerate(rows):
        r["link"] = i
    cols = ["link"] + [c for c in rows[0] if c != "link"]
    rows = [{c: r[c] for c in cols} for r in rows]
    write(args.out, "links", rows)

    # share-alike companion on the same link ids
    from macula.build_quotations_sa import citations, similar
    sim_tn, sim_tt = similar()
    cites = citations()
    ubs = collections.defaultdict(set)
    for g in read_tsv(STEP2 / "groups.tsv"):
        vs = [pv(x.strip()) for x in g["verses"].split("|")]
        for x in vs:
            for y in vs:
                if x != y:
                    ubs[(x, y)].add(g["group"])
    ob = openbible(args.openbible)
    sa = []
    for r in rows:
        a0, a1, b0, b1 = pv(r["a_first"]), pv(r["a_last"]), pv(r["b_first"]), pv(r["b_last"])
        span = lambda x0, x1: [x for x in (x0, x1)] if x0 == x1 else [x0, x1]
        gs = set().union(*(ubs.get((x, y), set()) for x in span(a0, a1) for y in span(b0, b1)))
        ct = collections.Counter()
        for x in span(a0, a1):
            for y in span(b0, b1):
                ct += cites.get((vref(x), vref(y)), collections.Counter()) + cites.get((vref(y), vref(x)), collections.Counter())
        sm = 0.0
        for x in span(a0, a1):
            for y in span(b0, b1):
                for d in (sim_tn, sim_tt):
                    sm = max(sm, d.get((vref(x), vref(y)), (0,))[0], d.get((vref(y), vref(x)), (0,))[0])
        votes = [ob[(x, y)] for x in span(a0, a1) for y in span(b0, b1) if (x, y) in ob]
        if gs or ct or sm or votes:
            sa.append({"link": r["link"], "ubs_groups": " ".join(sorted(gs, key=int)), "commentator_citations": sum(ct.values()) or "",
                       "commentators": " ".join(sorted(ct)), "clause_similarity": sm or "",
                       "openbible_votes": max(votes) if votes else ""})
    write(args.out_sa, "links_sa", sa)

    report = {"params": P, "inputs": {"tanakh_words": sha(TANAKH), "neighbours": sha(NEIGHBOURS), "substitutes": sha(SUBSTITUTES),
                                      "treasury": sha(args.treasury) if args.treasury.exists() else "",
                                      "openbible": sha(args.openbible) if args.openbible else "",
                                      "step1": sha(STEP1 / "nt.tsv"), "step3": sha(STEP3 / "echoes.tsv")},
              "verses": n, "lexemes": len(vocab), "treasury_pairs": len(tsk) // 2, "scored_pairs": len(cand),
              "rows": len(rows), "by_unit": collections.Counter(r["unit"] for r in rows),
              "by_grade": collections.Counter(g for r in rows for g in (r["grades"].split() or ["none"])),
              "allusions_by_kind": collections.Counter(r["kind"] for r in rows if "allusion" in r["grades"]),
              "sa_rows": len(sa),
              "treasury_rate": {"gpu_candidates": round(sum(k in tsk for k in gpu) / max(1, len(gpu)), 3),
                                "allusions_from_gpu": round(sum(k in tsk for k in gpu if is_allusion(k)) / max(1, sum(1 for k in gpu if is_allusion(k))), 3),
                                "allusions_from_gpu_n": sum(1 for k in gpu if is_allusion(k)),
                                "allusions_all_n": sum(1 for k in allu if is_allusion(k))}}
    report["left_out_common"] = sum(1 for c in df.values() if c > P["MAX_DF"] * n)
    if args.openbible:
        head = args.openbible.open(encoding="utf-8").readline()
        m = re.search(r"(\d{4}-\d{2}-\d{2})", head)
        report["openbible_date"] = m[1] if m else ""
        report["openbible_pairs"] = len(ob) // 2
    report = json.loads(json.dumps(report, default=str))
    (args.out / "build.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    cards(args.out, args.out_sa, rows, sa, report, n)
    print(json.dumps(report, indent=1))


CARD = """---
license: cc0-1.0
pretty_name: "Scripture links, graded: quotation, allusion, echo, topic"
language: [hbo]
tags: [biblical-hebrew, intertextuality, quotations, allusion, cross-references]
configs:
- {{config_name: default, data_files: links.tsv, sep: "\\t"}}
---
# Scripture links, graded, v0.1

One table of links between passages of the Tanakh and the New Testament, each with the grades it earns: **quotation**
(shared wording), **allusion** (a rare shared word with near words around it), **echo** (related ideas in the same order),
**topic** (related ideas, order not shown). It joins
[scripture-quotations](https://huggingface.co/datasets/bcv-commons/scripture-quotations) and
[scripture-echoes](https://huggingface.co/datasets/bcv-commons/scripture-echoes) and adds the allusions. Ids, references,
codes and numbers only. The share-alike evidence on the same `link` ids is in
[scripture-links-sa](https://huggingface.co/datasets/bcv-commons/scripture-links-sa).

> **Computed, not checked by a person.** Near words and substitutes include verdicts of language models
> (semantic-neighbors, hebrew-substitutes-model). The upper grades are only roughly measured.

## Rows

{rows} rows: {verse_rows} verse to verse (`unit` = `verse`), {stretch_rows} stretch to stretch (`unit` = `stretch`, the
rows of scripture-echoes).

| grade | rows | in the Treasury | in a UBS parallel group | cited by the classical commentators |
|---|---|---|---|---|
{grade_rows}

The Treasury of Scripture Knowledge and the UBS database are yardsticks here, not sources of rows (Treasury pairs are only
scored like any other pair). Among all verse pairs the GPU search proposed, {gpu_rate} are in the Treasury; among the
allusions it proposed, {allu_rate}. For quotations UBS is the better yardstick (see scripture-quotations).

## Columns

| column | what |
|---|---|
| `link` | the row id (the key of scripture-links-sa) |
| `unit` | `verse` or `stretch` |
| `a_first`, `a_last`, `b_first`, `b_last` | the two passages (Masoretic numbers in the Tanakh; `a` is the earlier in Bible order for verse rows) |
| `kind` | `tanakh-tanakh`, `tanakh-nt`, `nt-nt` |
| `grades` | the grades the row earns, space-separated |
| `quotation`, `lxx_differs`, `quotation_score` | from scripture-quotations: the best grade of the pair of verses, the Septuagint flag, the score |
| `allusion_near`, `allusion_terms`, `allusion_basis` | summed idf of the lexemes that stand for a different lexeme on the other side, their number, and through what (`near`, `substitute`) |
| `exact`, `anchor` | summed idf of the lexemes both verses have; the idf of the rarest of them |
| `echo_row`, `echo_order_z` | the row of scripture-echoes that covers the pair (verse rows) or is the row (stretch rows), and its order test |
| `treasury` | 1 = the Treasury of Scripture Knowledge links the verses (a reference work says so; no grade rests on it) |

## How

A verse is a weighted set of Hebrew lexemes: the Tanakh's (tanakh-analysis), and in the NT those of both Hebrew NTs
(Salkinson-Ginsburg and Delitzsch, hebrew-nt-analysis); a Hebrew NT lexeme minted new counts as the Tanakh lexeme of the same
pointed lemma. Weights by rarity (idf over verses; the {cap} most common lexemes left out), widened by near words
(semantic-neighbors v0.3: model yes or two signals) and usable substitutes (hebrew-substitutes-model v0.3) at half weight. On
a GPU, every verse gets its {top} most alike verses outside its chapter; the Treasury's pairs are added and scored too.

**allusion**: the two verses share a rare lexeme (idf {anchor} or more, that is in at most about {anchor_verses} verses),
`exact` + `allusion_near` reach {min_total} with near-only lexemes worth {min_near} or more, and scripture-quotations does
not grade the pair `quotation` or `possible` (or `verbatim`, `close` inside the Tanakh). Pairs that share only a topic
(synonyms without a rare shared word) were tried first and failed: the Treasury lists them no more often than chance.

**quotation**: `quotation` or `possible` (NT) and `verbatim` or `close` (Tanakh) in scripture-quotations, best Tanakh verse
only. **echo** and **topic**: `in_order` 1 and 0 in scripture-echoes; a verse row is also an echo when an echo row covers
both verses.

Read on 2026-12-19 (samples of allusions the Treasury does not list): good finds next to lists and inventories (temple
measures, offerings) that share rare words by their subject. No person has checked the rows.

## Sources and licence

CC0 1.0. Built from scripture-quotations v0.1 and scripture-echoes v0.1 (CC0), tanakh-analysis v0.4 (MACULA Hebrew, Clear
Bible, CC BY 4.0), hebrew-nt-analysis v0.22 (Hebrew NTs in the public domain), semantic-neighbors v0.3 and
hebrew-substitutes-model v0.3 (CC0). The `treasury` column: the Treasury of Scripture Knowledge (public domain), as carried
in BSB-publishing/bsb-data-output. Measured against the UBS Parallel Passage Database (CC BY-SA 4.0), not copied here.
Code: bcv-commons, `datasets/macula/build_passage_links.py`.
"""

CARD_SA = """---
license: cc-by-sa-4.0
pretty_name: "Scripture links, share-alike evidence"
language: [hbo]
tags: [biblical-hebrew, intertextuality, parallel-passages]
configs:
- {{config_name: default, data_files: links_sa.tsv, sep: "\\t"}}
---
# Scripture links, share-alike evidence, v0.1

The companion of [scripture-links](https://huggingface.co/datasets/bcv-commons/scripture-links) (CC0): evidence from
share-alike sources on its `link` ids, so that a user who cannot take share-alike leaves this out. {rows} of its rows have
some. Ids, references and numbers only.

| column | what |
|---|---|
| `link` | the row of scripture-links |
| `ubs_groups` | UBS parallel-passage groups that hold both passages (group numbers of scripture-quotations-sa `groups.tsv`) |
| `commentator_citations`, `commentators` | how often the classical commentators cite one verse at the other, and who (hebrew-commentary-terms) |
| `clause_similarity` | the best cosine of a clause pair of the two passages (clauses-similar, tanakh-nt-clauses-similar) |
| `openbible_votes` | OpenBible.info's cross references: the votes of the pair (highest, if a range or a stretch gives several; can be negative) |

Share of each grade that OpenBible.info links (votes above 0), as a loose yardstick (most of its pairs come from the
Treasury of Scripture Knowledge, with votes added):

| grade | rows | in OpenBible.info | median votes there |
|---|---|---|---|
{ob_rows}

For a stretch row the first and last verse of each side are checked.

## Sources and licence

CC BY-SA 4.0. UBS Parallel Passage Database, (c) 2023 United Bible Societies, CC BY-SA 4.0, through scripture-quotations-sa;
hebrew-commentary-terms, clauses-similar and tanakh-nt-clauses-similar (bcv-commons, CC BY-SA 4.0). `openbible_votes`:
**OpenBible.info Cross References** (www.openbible.info/labs/cross-references, download of {ob_date}, CC BY 4.0); changed:
verse references moved to MACULA's numbering, ranges spread over their verses. Code: bcv-commons,
`datasets/macula/build_passage_links.py`.
"""


def cards(out: Path, out_sa: Path, rows: list, sa: list, report: dict, n_verses: int) -> None:
    by = {r["link"]: r for r in sa}
    lines = []
    for g in ("quotation", "allusion", "echo", "topic"):
        rs = [r for r in rows if g in r["grades"].split()]
        if not rs:
            continue
        pct = lambda k: f"{k / len(rs):.0%}"
        lines.append(f"| {g} | {len(rs)} | {pct(sum(r['treasury'] == 1 for r in rs))} | "
                     f"{pct(sum(bool(by.get(r['link'], {}).get('ubs_groups')) for r in rs))} | "
                     f"{pct(sum(bool(by.get(r['link'], {}).get('commentators')) for r in rs))} |")
    tr = report["treasury_rate"]
    f = {"rows": len(rows), "verse_rows": sum(r["unit"] == "verse" for r in rows), "stretch_rows": sum(r["unit"] == "stretch" for r in rows),
         "grade_rows": "\n".join(lines), "gpu_rate": f"{tr['gpu_candidates']:.1%}", "allu_rate": f"{tr['allusions_from_gpu']:.1%}",
         "cap": report["left_out_common"], "top": P["TOP"], "anchor": P["ANCHOR"], "anchor_verses": round(n_verses / math.exp(P["ANCHOR"])),
         "min_total": P["MIN_TOTAL"], "min_near": P["MIN_NEAR"]}
    (out / "README.md").write_text(CARD.format(**f), encoding="utf-8")
    import statistics
    ob_lines = []
    for g in ("quotation", "allusion", "echo", "topic"):
        rs = [r for r in rows if g in r["grades"].split()]
        v = [by[r["link"]]["openbible_votes"] for r in rs if by.get(r["link"], {}).get("openbible_votes") not in (None, "") and by[r["link"]]["openbible_votes"] > 0]
        if rs:
            ob_lines.append(f"| {g} | {len(rs)} | {len(v) / len(rs):.0%} | {int(statistics.median(v)) if v else '-'} |")
    (out_sa / "README.md").write_text(CARD_SA.format(rows=len(sa), ob_rows="\n".join(ob_lines), ob_date=report.get("openbible_date", "")), encoding="utf-8")
    for d, names in ((out, ["README.md", "build.json", "links.parquet", "links.tsv"]), (out_sa, ["README.md", "links_sa.parquet", "links_sa.tsv"])):
        (d / "SHA256SUMS").write_text("".join(f"{hashlib.sha256((d / x).read_bytes()).hexdigest()}  {x}\n" for x in names))

def write(out: Path, name: str, rows: list[dict]) -> None:
    pq.write_table(pa.Table.from_pylist([{k: ("" if v is None else str(v)) for k, v in r.items()} for r in rows]), out / f"{name}.parquet")
    with open(out / f"{name}.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()

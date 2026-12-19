"""Ideas in the same order: pairs of stretches of clauses that say related things in the same order, with or without shared
wording (passage-links plan, internal-docs/passage-links-plan-2026-12-18.md, step 3; free signature). Local until the user
publishes.

A clause is a weighted set of Hebrew lexemes (a clause whose summed idf is below INFO counts in proportion): its content words (nouns, verbs, adjectives, adverbs, names), each by idf
over all clauses, widened by its near words (semantic-neighbors v0.3, CC0: model yes or two signals) at weight NEAR. The
Tanakh comes from tanakh-analysis (clause = tanakh-clause-scheme id); the NT from the Salkinson-Ginsburg Hebrew NT of
hebrew-nt-analysis (clause = its scheme id), so Tanakh and NT are compared Hebrew to Hebrew.

1. Candidates (GPU): stretches of WINDOW clauses every STEP clauses; each stretch's vector is the sum of its clauses'
   unit vectors; for each stretch the TOP partners by cosine outside its own chapter.
2. Lining up: around each candidate pair, the clause sequences (the two stretches widened by PAD clauses on both sides) are
   aligned by Smith-Waterman, clause likeness = cosine - THRESHOLD, gap cost GAP. Batched on the GPU.
3. Order test: the same pair with one side's clauses shuffled SHUFFLES times; order_z = (score - mean) / sd.
4. Overlapping results are merged: the best score per pair of regions.

    cd datasets && ../shoresh/.venv/bin/python -m macula.build_echoes --out DIR [--set NAME=VALUE]

OUT/echoes.parquet, echoes.tsv: one row per pair of stretches; OUT/build.json.
"""
from __future__ import annotations

import argparse
import collections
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
from macula.build_quotations import HNT, NEIGHBOURS, ORDER, TANAKH, sha

CONTENT = {"noun", "verb", "adj", "adv"}
P = {
    "NEAR": 0.5,        # weight of a near word next to the word itself
    "WINDOW": 10,       # clauses in a candidate stretch
    "STEP": 3,          # clauses between the starts of two stretches
    "TOP": 30,          # partners kept per stretch
    "MIN_COS": 0.25,    # stretch cosine below which a partner is not kept
    "PAD": 4,           # clauses added on both sides before lining up
    "THRESHOLD": 0.15,  # clause likeness that counts as neither like nor unlike
    "INFO": 12.0,       # summed idf a clause needs to count in full: a clause of one common word is weak evidence
    "GAP": 0.15,        # cost of a clause skipped on either side
    "SHUFFLES": 20,
    "ORDER_Z": 2.0,     # order_z from which a row is called in order (else: same topic)
    "MIN_SCORE": 0.8,   # alignment score to keep a row
    "MIN_MATCHED": 3,   # matched clause pairs to keep a row
    "MIN_DF_SHARE": 0.02,  # lexemes in more than this share of clauses are left out (formulas, very common words)
}
LEFT_OUT = [0]
DEV = "cuda" if torch.cuda.is_available() else "cpu"


# ---------------------------------------------------------------- clauses


def clauses():
    """[(clause id, (book, chapter, verse) of its first word, [lexemes in order])] in Bible order, Tanakh then NT"""
    out = []
    rows = pq.read_table(TANAKH, columns=["book", "chapter", "verse", "macula_id", "class", "lexeme", "clause"]).to_pylist()
    rows.sort(key=lambda r: r["macula_id"])
    seen = {}
    for r in rows:
        c = r["clause"]
        if c is None:
            continue
        if c not in seen:
            seen[c] = len(out)
            out.append([c, (r["book"], r["chapter"], r["verse"]), []])
        if r["class"] in CONTENT and r["lexeme"]:
            out[seen[c]][2].append(r["lexeme"])
    d = HNT / "heb_scg"
    seg = {(r["book"], r["chapter"], r["verse"], r["seg"]): r["clause"]
           for r in pq.read_table(d / "scheme" / "segments.parquet", columns=["clause", "book", "chapter", "verse", "seg"]).to_pylist()}
    rows = pq.read_table(d / "words.parquet", columns=["book", "chapter", "verse", "i", "part", "seg", "class", "lexeme"]).to_pylist()
    rows.sort(key=lambda r: (ORDER.index(r["book"]), r["chapter"], r["verse"], r["i"], r["part"]))
    for r in rows:
        c = seg.get((r["book"], r["chapter"], r["verse"], r["seg"]))
        if c is None:
            continue
        if c not in seen:
            seen[c] = len(out)
            out.append([c, (r["book"], r["chapter"], r["verse"]), []])
        if r["class"] in CONTENT and r["lexeme"]:
            out[seen[c]][2].append(r["lexeme"])
    return [tuple(x) for x in out]


def near_words():
    near = collections.defaultdict(set)
    import csv
    with open(NEIGHBOURS, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["llm"] == "yes" or "cross_signal" in (r["checked"] or ""):
                near[r["word_a"]].add(r["word_b"])
                near[r["word_b"]].add(r["word_a"])
    return near


def vectors(cl, near):
    """unit clause vectors (dense, on the GPU), the vocabulary and the idf"""
    n = len(cl)
    df = collections.Counter(l for _, _, ls in cl for l in set(ls))
    cap = P["MIN_DF_SHARE"] * n
    vocab = sorted(l for l, c in df.items() if c <= cap)
    ix = {l: i for i, l in enumerate(vocab)}
    idf = {l: math.log(n / df[l]) for l in vocab}
    rows, cols, vals = [], [], []
    for k, (_, _, ls) in enumerate(cl):
        acc = collections.defaultdict(float)
        for l in set(ls):
            if l not in ix:
                continue
            acc[ix[l]] += idf[l]
            for m in near.get(l, ()):
                if m in ix:
                    acc[ix[m]] += P["NEAR"] * idf[l]
        for j, v in acc.items():
            rows.append(k), cols.append(j), vals.append(v)
    rows, vals = np.array(rows), np.array(vals, dtype=np.float32)
    norm = np.sqrt(np.bincount(rows, weights=vals ** 2, minlength=n)).clip(1e-6)
    x = torch.zeros((n, len(vocab)), dtype=torch.float16, device=DEV)
    x[torch.tensor(rows, device=DEV), torch.tensor(cols, device=DEV)] = torch.tensor(vals / norm[rows], device=DEV).half()
    info = np.zeros(n, dtype=np.float32)
    for k, (_, _, ls) in enumerate(cl):
        info[k] = sum(idf[l] for l in set(ls) if l in ix)
    global INFO_T
    INFO_T = torch.tensor(np.minimum(1.0, info / P["INFO"]), device=DEV)
    LEFT_OUT[0] = sum(1 for c in df.values() if c > cap)
    return x, vocab, idf


# ---------------------------------------------------------------- candidates


def stretches(cl):
    """[(first, last)] clause index ranges that do not cross a book"""
    out, n, W, S = [], len(cl), P["WINDOW"], P["STEP"]
    start = 0
    while start < n:
        b = cl[start][1][0]
        end = start
        while end + 1 < n and cl[end + 1][1][0] == b:
            end += 1
        for s in range(start, max(start, end - W + 1) + 1, S):
            out.append((s, min(s + W - 1, end)))
        start = end + 1
    return out


def candidates(x, cl, st):
    """{(stretch a, stretch b): cosine} with a < b, outside the same chapter"""
    # stretch vectors: the sum of their clauses' vectors, in chunks
    idx = torch.tensor([[min(a + k, b) for k in range(P["WINDOW"])] for a, b in st], device=DEV)
    valid = torch.tensor([[a + k <= b for k in range(P["WINDOW"])] for a, b in st], device=DEV)
    sv = torch.empty((len(st), x.shape[1]), dtype=torch.float16, device=DEV)
    for i in range(0, len(st), 1024):
        v = (x[idx[i:i + 1024]].float() * valid[i:i + 1024, :, None]).sum(dim=1)
        sv[i:i + 1024] = v.half()
    sv = (sv / sv.norm(dim=1, keepdim=True).clamp_min(1e-6)).half()
    chap = [cl[a][1][:2] for a, _ in st]
    cid = {c: i for i, c in enumerate(sorted(set(chap)))}
    chap_t = torch.tensor([cid[c] for c in chap], device=DEV)
    out = {}
    B = 2048
    for i in range(0, len(st), B):
        s = sv[i:i + B] @ sv.T
        s[chap_t[i:i + B, None] == chap_t[None, :]] = -1
        v, j = s.float().topk(P["TOP"], dim=1)
        v, j = v.cpu().numpy(), j.cpu().numpy()
        for r in range(v.shape[0]):
            for c in range(v.shape[1]):
                if v[r, c] < P["MIN_COS"]:
                    break
                a, b = i + r, int(j[r, c])
                k = (min(a, b), max(a, b))
                out[k] = max(out.get(k, 0.0), float(v[r, c]))
    return out


# ---------------------------------------------------------------- lining up


def sw_batch(s: torch.Tensor):
    """Smith-Waterman over a batch of likeness matrices [B, n, m]: best score, end cell, and the path matrix"""
    Bn, n, m = s.shape
    H = torch.zeros(Bn, n + 1, m + 1, device=s.device)
    T = torch.zeros(Bn, n + 1, m + 1, dtype=torch.int8, device=s.device)   # 1 diag 2 up 3 left
    g = P["GAP"]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d = H[:, i - 1, j - 1] + s[:, i - 1, j - 1]
            u = H[:, i - 1, j] - g
            l = H[:, i, j - 1] - g
            best = torch.stack([torch.zeros_like(d), d, u, l], dim=1)
            v, w = best.max(dim=1)
            H[:, i, j] = v
            T[:, i, j] = w.to(torch.int8)
    flat = H.view(Bn, -1)
    best, at = flat.max(dim=1)
    return best, at, T


def trace(T, at, m):
    i, j = divmod(int(at), m + 1)
    pairs = []
    while i > 0 and j > 0:
        t = int(T[i, j])
        if t == 0:
            break
        if t == 1:
            pairs.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif t == 2:
            i -= 1
        else:
            j -= 1
    return pairs[::-1]


def line_up(x, cl, st, cand, seed=0):
    rng = np.random.default_rng(seed)
    n = len(cl)
    pad, L = P["PAD"], P["WINDOW"] + 2 * P["PAD"]
    keys = sorted(cand)
    rows = []
    B = 512
    book = torch.tensor([ORDER.index(c[1][0]) for c in cl], device=DEV)
    for i in range(0, len(keys), B):
        ks = keys[i:i + B]
        ra, rb = [], []
        for a, b in ks:
            fa, la = st[a]
            fb, lb = st[b]
            ra.append([min(max(fa - pad + k, 0), n - 1) for k in range(L)])
            rb.append([min(max(fb - pad + k, 0), n - 1) for k in range(L)])
        ra_t, rb_t = torch.tensor(ra, device=DEV), torch.tensor(rb, device=DEV)
        # keep each region inside its book: clauses of another book get likeness -1
        own_a = book[ra_t] == book[ra_t[:, pad:pad + 1]]
        own_b = book[rb_t] == book[rb_t[:, pad:pad + 1]]
        xa, xb = x[ra_t].float(), x[rb_t].float()
        fa, fb = INFO_T[ra_t], INFO_T[rb_t]
        sim = torch.bmm(xa, xb.transpose(1, 2)) * torch.minimum(fa[:, :, None], fb[:, None, :]) - P["THRESHOLD"]
        sim[~own_a[:, :, None].expand_as(sim)] = -1
        sim[~own_b[:, None, :].expand_as(sim)] = -1
        best, at, T = sw_batch(sim)
        # order test: shuffle side b
        shuf = []
        for _ in range(P["SHUFFLES"]):
            perm = torch.tensor(np.array([rng.permutation(L) for _ in ks]), device=DEV)
            shuf.append(sw_batch(torch.gather(sim, 2, perm[:, None, :].expand_as(sim)))[0])
        sh = torch.stack(shuf, dim=1)
        mu, sd = sh.mean(dim=1), sh.std(dim=1).clamp_min(1e-3)
        best_c, at_c, T_c, mu_c, sd_c, sim_c = best.cpu(), at.cpu(), T.cpu(), mu.cpu(), sd.cpu(), sim.cpu()
        for r, (a, b) in enumerate(ks):
            sc = float(best_c[r])
            if sc < P["MIN_SCORE"]:
                continue
            pairs = trace(T_c[r], at_c[r], L)
            pairs = [(p, q) for p, q in pairs if sim_c[r, p, q] > 0]
            if len(pairs) < P["MIN_MATCHED"]:
                continue
            ia = [ra[r][p] for p, _ in pairs]
            ib = [rb[r][q] for _, q in pairs]
            rows.append({"a": ia, "b": ib, "score": round(sc, 3), "order_z": round(float((best_c[r] - mu_c[r]) / sd_c[r]), 2),
                         "shuffled_mean": round(float(mu_c[r]), 3), "stretch_cos": round(cand[(a, b)], 3)})
        if (i // B) % 50 == 0:
            print(f"lined up {min(i + B, len(keys))}/{len(keys)}, kept {len(rows)}", flush=True)
    return rows


def merge(rows):
    """best row per pair of regions: a row is dropped if a better one covers half of its clauses on both sides"""
    rows.sort(key=lambda r: -r["score"])
    kept, used = [], collections.defaultdict(list)
    for r in rows:
        a, b = set(r["a"]), set(r["b"])
        if a & b:
            continue
        clash = False
        for k in used[(min(a) // 50, min(b) // 50)] + used[(min(a) // 50 + 1, min(b) // 50)] + used[(min(a) // 50, min(b) // 50 + 1)] + \
                used[(min(a) // 50 - 1, min(b) // 50)] + used[(min(a) // 50, min(b) // 50 - 1)]:
            ka, kb = k
            if len(a & ka) * 2 >= len(a) and len(b & kb) * 2 >= len(b):
                clash = True
                break
        if clash:
            continue
        kept.append(r)
        used[(min(a) // 50, min(b) // 50)].append((a, b))
    return kept


# ---------------------------------------------------------------- output


def finish(rows, cl):
    out = []
    for r in rows:
        a, b = r["a"], r["b"]
        la = [set(cl[i][2]) for i in a]
        lb = [set(cl[i][2]) for i in b]
        shared = sum(len(p & q) for p, q in zip(la, lb))
        total = sum(len(p | q) for p, q in zip(la, lb)) or 1
        va, vb = cl[a[0]][1], cl[b[0]][1]
        side = lambda v: "tanakh" if v[0] in ORDER[:39] else "nt"
        out.append({
            "first_a": cl[a[0]][0], "last_a": cl[a[-1]][0], "verse_a": "%s %d:%d" % va, "verse_a_last": "%s %d:%d" % cl[a[-1]][1],
            "first_b": cl[b[0]][0], "last_b": cl[b[-1]][0], "verse_b": "%s %d:%d" % vb, "verse_b_last": "%s %d:%d" % cl[b[-1]][1],
            "kind": side(va) + "-" + side(vb), "matched": len(a), "clause_pairs": " ".join(f"{cl[i][0]}={cl[j][0]}" for i, j in zip(a, b)),
            "score": r["score"], "order_z": r["order_z"], "shuffled_mean": r["shuffled_mean"], "stretch_cos": r["stretch_cos"],
            "shared_wording": round(shared / total, 3), "in_order": int(r["order_z"] >= P["ORDER_Z"]),
        })
    return out


CARD = """---
license: cc0-1.0
pretty_name: "Scripture echoes: ideas in the same order (Tanakh and NT)"
language: [hbo]
tags: [biblical-hebrew, intertextuality, allusion, parallel-passages]
configs:
- {{config_name: default, data_files: echoes.tsv, sep: "\\t"}}
---
# Scripture echoes, v0.1

Pairs of passages that say related things **in the same order**, with or without shared wording: inside the Tanakh,
inside the New Testament, and between them. Ids, references and numbers only: no Hebrew or Greek words, no glosses.
Companion of [scripture-quotations](https://huggingface.co/datasets/bcv-commons/scripture-quotations): that set has the
quotations word by word; this one finds longer stretches whose ideas follow each other, which is where allusions and echoes
show.

> **Computed, not checked by a person.** The near words that widen each word include verdicts of a language model (the
> `llm` column of semantic-neighbors). No row has been read by a person; the reading below is ours, for figures only.

## Where to start

{rows} rows: {k_tt} Tanakh-Tanakh, {k_tn} Tanakh-NT, {k_nn} NT-NT. `in_order` = 1 ({in_order} rows) where the order of the
ideas is measured to matter; `shared_wording` tells a quotation (high) from an echo (low). For echoes without much shared
wording, take `in_order` = 1 and `shared_wording` below 0.35 ({echo_rows} rows, {echo_tn} of them Tanakh-NT).

Read on 2026-12-18 (20 Tanakh-NT rows of that kind, chosen at random): about 16 link passages that share a line of thought
(Ezekiel 18:19-20 and Romans 5:16-17 on the one and the many and sin; 1 Kings 3:11 and James 4:2-3 on asking; Numbers
15:13-14 and 2 Corinthians 2:15-16 on the pleasing aroma), some only a topic, and about 2 are chance (a word shared in two
senses). Formulas (doxologies, regnal summaries, building measures) are found as well and are real parallels of form.

Measured against the UBS Parallel Passage Database (runs of two or more parallel verses in sequence; a run counts as found
when one row covers at least one of its verse pairs):

| kind | runs | found |
|---|---|---|
{ubs_rows}

## Columns

| column | what |
|---|---|
| `first_a`, `last_a`, `verse_a`, `verse_a_last` | side a: the first and last matched clause and their verses |
| `first_b`, `last_b`, `verse_b`, `verse_b_last` | side b, the same |
| `kind` | `tanakh-tanakh`, `tanakh-nt`, `nt-nt` |
| `matched`, `clause_pairs` | the matched clauses, `clause_a=clause_b` in order |
| `score` | the alignment score |
| `order_z` | the score against 20 alignments with side b's clauses shuffled, in their standard deviations |
| `shuffled_mean` | the mean score of those |
| `in_order` | 1 = `order_z` 2 or more; 0 = the passages share a topic, not shown to share an order |
| `stretch_cos` | the likeness of the candidate stretches that led to the row |
| `shared_wording` | share of the matched clauses' words (lexemes) that are the same word on both sides |

Clause ids: Tanakh `cl:hbo:...` (tanakh-clause-scheme); NT `cl:heb_scg:...`, the clause scheme of the Salkinson-Ginsburg
Hebrew NT in hebrew-nt-analysis (its verses are those of the Greek NT; the Greek words of a clause are reached through
hebrew-nt-bridge).

## How

A clause is a weighted set of Hebrew lexemes: its nouns, verbs, adjectives and adverbs (names included), each weighted by
rarity (idf over all clauses; the {cap} most common words left out), widened by its near words (semantic-neighbors v0.3, half
weight). A clause with little content counts in proportion. The NT is compared through the Salkinson-Ginsburg Hebrew NT, so
both sides are Hebrew.

1. Candidates, on a GPU: stretches of {window} clauses every {step} clauses; for each, the {top} most alike stretches outside its
   chapter.
2. Lining up: around each candidate pair, the two clause sequences are aligned (Smith-Waterman; clause likeness = cosine minus
   {threshold}, a skipped clause costs {gap}).
3. Order test: the same with side b shuffled {shuffles} times.
4. Overlapping rows are merged; rows need {min_matched} matched clauses and a score of {min_score}.

Known limits: one edition of the Hebrew NT (its wording choices count); words shared in two senses; lists and laws chain into
long runs; a long parallel can come as several rows.

## Sources and licence

CC0 1.0. Built from tanakh-analysis v0.4 (MACULA Hebrew, Clear Bible, CC BY 4.0), hebrew-nt-analysis v0.22 (the
Salkinson-Ginsburg Hebrew NT, public domain) and semantic-neighbors v0.3 (CC0). Measured against the UBS Parallel Passage
Database (CC BY-SA 4.0), which is not copied here. Code: bcv-commons, `datasets/macula/build_echoes.py`.
"""


def ubs_runs(groups_tsv: Path):
    """runs of UBS verse pairs (two or more pairs in sequence, different chapters), from step 2's groups.tsv"""
    import csv

    def pv(s):
        b, c, v = re.match(r"(\S+) (\d+):(\d+)", s).groups()
        return (ORDER.index(b), int(c), int(v))
    pairs = set()
    for r in csv.DictReader(open(groups_tsv, encoding="utf-8"), delimiter="\t"):
        vs = [pv(x.strip()) for x in r["verses"].split("|")]
        pairs |= {(a, b) for a in vs for b in vs if a < b and a[:2] != b[:2]}
    pairs = sorted(pairs)
    par = list(range(len(pairs)))

    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    by = collections.defaultdict(list)
    for i, (a, b) in enumerate(pairs):
        by[(a[:2], b[:2])].append(i)
    for ix in by.values():
        for i in ix:
            for j in ix:
                (a, b), (c, d) = pairs[i], pairs[j]
                if i < j and abs(a[2] - c[2]) <= 3 and abs(b[2] - d[2]) <= 3:
                    par[f(i)] = f(j)
    comp = collections.defaultdict(list)
    for i in range(len(pairs)):
        comp[f(i)].append(pairs[i])
    return [c for c in comp.values() if len(c) >= 2]


def card(out: Path, rows: list, report: dict) -> None:
    import os
    ubs = "| (not measured) | | |"
    if os.environ.get("UBS_GROUPS"):
        V = lambda s: (lambda m: (ORDER.index(m[1]), int(m[2]), int(m[3])))(re.match(r"(\S+) (\d+):(\d+)", s))
        spans = collections.defaultdict(list)
        for r in rows:
            a0, a1, b0, b1 = V(r["verse_a"]), V(r["verse_a_last"]), V(r["verse_b"]), V(r["verse_b_last"])
            spans[a0[0]].append((a0, a1, b0, b1))
            spans[b0[0]].append((b0, b1, a0, a1))
        hit = lambda a, b: any(x0 <= a <= x1 and y0 <= b <= y1 for x0, x1, y0, y1 in spans.get(a[0], ()))
        c = collections.Counter()
        for run in ubs_runs(Path(os.environ["UBS_GROUPS"])):
            k = {(True, True): "Tanakh-Tanakh", (True, False): "Tanakh-NT", (False, False): "NT-NT"}[(run[0][0][0] < 39, run[0][1][0] < 39)]
            c[k, 0] += 1
            c[k, 1] += any(hit(a, b) for a, b in run)
        ubs = "\n".join(f"| {k} | {c[k, 0]} | {c[k, 1]} |" for k in ("Tanakh-Tanakh", "Tanakh-NT", "NT-NT"))
        report["ubs_runs"] = {k: [c[k, 0], c[k, 1]] for k in ("Tanakh-Tanakh", "Tanakh-NT", "NT-NT")}
    kinds = collections.Counter(r["kind"] for r in rows)
    echo = [r for r in rows if r["in_order"] and r["shared_wording"] < 0.35]
    f = {"rows": len(rows), "k_tt": kinds["tanakh-tanakh"], "k_tn": kinds["tanakh-nt"], "k_nn": kinds["nt-nt"],
         "in_order": sum(r["in_order"] for r in rows), "echo_rows": len(echo),
         "echo_tn": sum(r["kind"] == "tanakh-nt" for r in echo), "ubs_rows": ubs, "cap": report["left_out_common"],
         "window": P["WINDOW"], "step": P["STEP"], "top": P["TOP"], "threshold": P["THRESHOLD"], "gap": P["GAP"],
         "shuffles": P["SHUFFLES"], "min_matched": P["MIN_MATCHED"], "min_score": P["MIN_SCORE"]}
    (out / "README.md").write_text(CARD.format(**f), encoding="utf-8")

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--set", action="append", default=[], help="NAME=VALUE for a parameter")
    args = ap.parse_args()
    release_guard.check(args)
    for s in args.set:
        k, v = s.split("=")
        P[k] = type(P[k])(v)
    args.out.mkdir(parents=True, exist_ok=False)
    torch.manual_seed(0)
    cl = clauses()
    near = near_words()
    x, vocab, idf = vectors(cl, near)
    st = stretches(cl)
    print(len(cl), "clauses", len(vocab), "lexemes", len(st), "stretches", flush=True)
    cand = candidates(x, cl, st)
    print(len(cand), "candidate pairs", flush=True)
    rows = finish(merge(line_up(x, cl, st, cand)), cl)
    tab = pa.Table.from_pylist(rows)
    pq.write_table(tab, args.out / "echoes.parquet")
    import csv
    with open(args.out / "echoes.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    report = {"params": P, "inputs": {"tanakh_words": sha(TANAKH), "neighbours": sha(NEIGHBOURS),
                                      "hebrew_nt": sha(HNT / "heb_scg" / "words.parquet")},
              "clauses": len(cl), "lexemes": len(vocab), "stretches": len(st), "candidates": len(cand), "rows": len(rows),
              "by_kind": collections.Counter(r["kind"] for r in rows), "left_out_common": LEFT_OUT[0]}
    card(args.out, rows, report)
    (args.out / "build.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    names = ["README.md", "build.json", "echoes.parquet", "echoes.tsv"]
    (args.out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256((args.out / x).read_bytes()).hexdigest()}  {x}\n" for x in names))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()

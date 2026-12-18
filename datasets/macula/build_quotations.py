"""Quotations between the Tanakh and the New Testament, and inside the Tanakh, clause by clause (passage-links plan,
internal-docs/passage-links-plan-2026-12-18.md, step 1). Free of share-alike sources. Local until the user publishes.

    cd datasets && ../shoresh/.venv/bin/python -m macula.build_quotations --out DIR

Two routes find shared wording, each in word order (local alignment, Smith-Waterman, content words only):
  septuagint  NT Greek lemmas (Strong's numbers) against the Septuagint's Greek words that MACULA Hebrew gives at each
              Hebrew word (CC BY 4.0), so the Septuagint is reached without a share-alike Septuagint text
  hebrew      the Hebrew lexemes of each Hebrew NT (Salkinson-Ginsburg `scg`, Delitzsch `mod`) against the Tanakh's
              lexemes; the Hebrew NT words reach the Greek words through hebrew-nt-bridge v0.4
Tanakh-Tanakh uses the Hebrew lexemes only.

OUT/nt.parquet + nt.tsv: one row per Tanakh clause and NT verse; the NT span as first and last Greek word id; the parts of
the two Hebrew NTs inside that span; the grade; the score of each route; per quoted word whether the NT follows the
Septuagint where it is an unusual rendering of the Hebrew (`flag_*` counts, `lxx_differs`; `check_meaning` = a word to check,
about half of them differ in meaning when read, 2026-12-18).
OUT/tanakh.parquet + tanakh.tsv: one row per pair of Tanakh clauses.
OUT/build.json: inputs, counts, settings.
Ids, codes and numbers only: no Hebrew or Greek words, no glosses.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
import re
import sqlite3
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from macula import build_lxx_bridge_tiers as T
from macula import release_guard

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
SPINE = HERE / "macula-spine.db"
TANAKH = DATA / "releases-2026-12-08" / "tanakh-analysis-v0.4-final" / "hbo" / "words.parquet"
HNT = DATA / "releases-2026-12-10" / "hebrew-nt-analysis-v0.22"
BRIDGE = DATA / "releases-2026-12-03" / "hebrew-nt-bridge-v0.4" / "links"
NEIGHBOURS = DATA / "semantic-neighbors-v0.3-final" / "word_pairs.tsv"
GREEK_NEIGHBOURS = DATA / "greek-semantic-neighbors-v0.1-final" / "pairs.tsv"
EDITIONS = {"scg": "heb_scg", "mod": "heb_mod"}

HEB_CONTENT = {"noun", "verb", "adj", "adv"}
GRC_CONTENT = {"noun", "verb", "adj", "adv"}
MAX_DF = 1500          # keys in more Tanakh verses than this do not propose candidates (they still align)
TOP = 15               # candidates kept per verse and route
MIN_CAND = 8.0         # summed idf of the distinct shared keys, to be a candidate
GAP = 1.5              # Smith-Waterman: cost of a content word skipped on either side
MIN_SW = 12.0          # best route's alignment score, to keep a pair
QUOTATION = 40.0       # septuagint + better Hebrew NT score of a verse pair, for the grade `quotation` (set on UBS, 2026-12-18)
POSSIBLE = 30.0        # the same for `possible`
MIN_ROUTE = 8.0        # both routes must reach this for either grade
TIE = 0.9              # a Tanakh verse within this share of a better one on the same NT words is graded too (parallels)
MIN_TT_SW = 18.0       # the same inside the Tanakh (formulas and lists are everywhere)
USUAL = 0.05           # share of a Hebrew lexeme's Septuagint renderings above which a Greek word is a usual rendering
HNT_NEAR = 0.10        # share of a Greek word's Hebrew NT renderings that must be the Tanakh lexeme or near it
CHRONICLES = {"1CH", "2CH"}
SAMUEL_KINGS = {"1SA", "2SA", "1KI", "2KI"}
# a closed list of Greek lemmas that introduce scripture: "it is written", "that it might be fulfilled", "what was spoken",
# "scripture", "have you not read", and a speaker of scripture with a verb of saying
FORMULA_ALWAYS = {"γραφή", "ἀναγινώσκω"}
SPEAKERS = {"Δαυίδ", "Μωϋσῆς", "Ἠσαΐας", "Ἰερεμίας", "Ἠλίας", "προφήτης", "νόμος", "Δανιήλ", "Ὡσηέ", "Ἰωήλ"}
SAYING = {"λέγω", "εἶπον", "γράφω", "λαλέω", "κράζω"}
ORDER = ("GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN "
         "HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI "
         "TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV").split()


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]


# ---------------------------------------------------------------- reading


def tanakh_words():
    """{verse: [token]}; a token is a content word part of the Tanakh: macula id, clause, lexeme, Septuagint strongs"""
    lxx = T.hebrew_words(T._src(T.HBO_URL, "MACULA_HBO_TSV"))
    cols = ["book", "chapter", "verse", "i", "part", "lexeme", "class", "macula_id", "clause"]
    out = collections.defaultdict(list)
    for r in pq.read_table(TANAKH, columns=cols).to_pylist():
        if r["class"] not in HEB_CONTENT:
            continue
        g = lxx.get(r["macula_id"])
        out[(r["book"], r["chapter"], r["verse"])].append(
            {"id": r["macula_id"], "i": r["i"], "clause": r["clause"], "lex": r["lexeme"], "lxx": set(g[1]) if g else set()})
    for v in out.values():
        v.sort(key=lambda t: t["id"])
    return out


FORMULA_AT = {}   # {verse: [word numbers of formula words]}
NAMES = set()     # Greek Strong's numbers whose lemma is a name (capitalised): no meaning flag on a name


def is_formula(lemma, tense, voice, mood, speaker):
    return (lemma in FORMULA_ALWAYS or (lemma == "γράφω" and tense == "perfect")
            or (lemma == "πληρόω" and "passive" in voice and mood in ("subjunctive", "indicative"))
            or (lemma in ("εἶπον", "λέγω", "ῥέω") and voice == "passive" and mood == "participle")
            or (lemma in SAYING and speaker))


def greek_words():
    """{verse: [token]} of the Greek NT (MACULA, Nestle 1904): Greek word id, Strong's number; plus {id: order}"""
    out, order = collections.defaultdict(list), {}
    db = sqlite3.connect(f"file:{SPINE}?mode=ro", uri=True)
    speaker = {(b, c, v) for b, c, v in db.execute(
        "select book, chapter, verse from macula_words where lang='grc' and lemma in (%s)" % ",".join("?" * len(SPEAKERS)),
        tuple(SPEAKERS))}
    for xid, b, c, v, w, s, cls, lem, tense, voice, mood in db.execute(
            "select xml_id, book, chapter, verse, word, strong, class, lemma, tense, voice, mood from macula_words "
            "where lang='grc' order by key"):
        order[xid] = (b, c, v, w)
        if lem and lem[0].isupper() and s:
            NAMES.add(int("".join(ch for ch in s if ch.isdigit()) or 0))
        if is_formula(lem, tense or "", voice or "", mood or "", (b, c, v) in speaker):
            FORMULA_AT.setdefault((b, c, v), []).append(w)
        digits = "".join(ch for ch in (s or "") if ch.isdigit())
        if cls in GRC_CONTENT and digits:
            out[(b, c, v)].append({"id": xid, "key": int(digits)})
    return out, order


def hebrew_nt(edition: str):
    """{verse: [token]} of one Hebrew NT: part id, lexeme, the Greek word ids it renders; and {greek id: [part ids]}"""
    d = EDITIONS[edition]
    cols = ["book", "chapter", "verse", "i", "part", "lexeme", "class", "part_id"]
    words = pq.read_table(HNT / d / "words.parquet", columns=cols).to_pylist()
    link = collections.defaultdict(set)
    quoted = set()
    for r in pq.read_table(BRIDGE / f"{d}.parquet", columns=["greek_id", "book", "chapter", "verse", "i", "part", "tanakh"]).to_pylist():
        if r["i"] is not None:
            k = (r["book"], r["chapter"], r["verse"], r["i"], r["part"] or 0)
            link[k].add(r["greek_id"])
            if r["tanakh"]:
                quoted.add(k)
    out, parts = collections.defaultdict(list), collections.defaultdict(list)
    for r in words:
        k = (r["book"], r["chapter"], r["verse"], r["i"], r["part"])
        for g in link.get(k, ()):
            parts[g].append(r["part_id"])
        if r["class"] in HEB_CONTENT and r["lexeme"]:
            out[k[:3]].append({"id": r["part_id"], "i": (r["i"], r["part"]), "key": r["lexeme"], "greek": link.get(k, set()),
                               "quoted": k in quoted})
    for v in out.values():
        v.sort(key=lambda t: t["i"])
    return out, parts


def near_words():
    """{lexeme: set of near lexemes} from semantic-neighbors v0.3 and {Greek strong: set} from greek-semantic-neighbors v0.1
    (both CC0): pairs a model judged yes or two signals confirmed"""
    near = collections.defaultdict(set)
    for path, a, b in ((NEIGHBOURS, "word_a", "word_b"), (GREEK_NEIGHBOURS, "strong_a", "strong_b")):
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                if r["llm"] == "yes" or "cross_signal" in (r["checked"] or ""):
                    x, y = r[a], r[b]
                    if x.startswith("G"):
                        x, y = int(x[1:]), int(y[1:])
                    near[x].add(y)
                    near[y].add(x)
    return near


# ---------------------------------------------------------------- matching


def idf(bags: list[set], n_extra: list[set] = ()) -> dict:
    df = collections.Counter()
    for b in list(bags) + list(n_extra):
        df.update(b)
    n = len(bags) + len(n_extra)
    return {k: math.log((n + 1) / (c + 1)) for k, c in df.items()}


def candidates(queries: dict, targets: dict, weight: dict, same=False) -> dict:
    """{query verse: [target verses]} by summed idf of distinct shared keys (numpy bincount over postings)"""
    tv = list(targets)
    index = {v: n for n, v in enumerate(tv)}
    post = collections.defaultdict(list)
    for v, keys in targets.items():
        for k in keys:
            post[k].append(index[v])
    post = {k: np.array(p) for k, p in post.items() if len(p) <= MAX_DF}
    out = {}
    for q, keys in queries.items():
        ks = [k for k in keys if k in post]
        if len(ks) < 2:
            continue
        idx = np.concatenate([post[k] for k in ks])
        score = np.bincount(idx, weights=np.concatenate([np.full(len(post[k]), weight[k]) for k in ks]), minlength=len(tv))
        count = np.bincount(idx, minlength=len(tv))
        if same and q in index:
            score[index[q]] = 0
        ok = np.where((score >= MIN_CAND) & (count >= 2))[0]
        if len(ok) > TOP:
            ok = ok[np.argpartition(-score[ok], TOP)[:TOP]]
        if len(ok):
            out[q] = [tv[n] for n in ok]
    return out


def align(a: list, b: list, match, weight) -> tuple[float, list, list]:
    """local alignment of two token lists; returns (score, matched [(index in a, index in b)], substituted pairs: one word
    of a standing in the slot of one different word of b, with matched words right before and after)"""
    n, m = len(a), len(b)
    if not n or not m:
        return 0.0, [], []
    h = [[0.0] * (m + 1) for _ in range(n + 1)]
    best, at = 0.0, (0, 0)
    for i in range(1, n + 1):
        ai = a[i - 1]
        wa = weight(ai)
        row, prev = h[i], h[i - 1]
        for j in range(1, m + 1):
            s = prev[j - 1] + (wa if match(ai, b[j - 1]) else -GAP)
            if prev[j] - GAP > s:
                s = prev[j] - GAP
            if row[j - 1] - GAP > s:
                s = row[j - 1] - GAP
            if s < 0.0:
                s = 0.0
            row[j] = s
            if s > best:
                best, at = s, (i, j)
    pairs, subs, (i, j) = [], [], at
    while i > 0 and j > 0 and h[i][j] > 0:
        hit = match(a[i - 1], b[j - 1])
        if hit and abs(h[i][j] - (h[i - 1][j - 1] + weight(a[i - 1]))) < 1e-9:
            pairs.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif not hit and abs(h[i][j] - (h[i - 1][j - 1] - GAP)) < 1e-9:
            subs.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif abs(h[i][j] - (h[i - 1][j] - GAP)) < 1e-9:
            i -= 1
        elif abs(h[i][j] - (h[i][j - 1] - GAP)) < 1e-9:
            j -= 1
        else:
            i, j = i - 1, j - 1
    done = set(pairs)
    subs = [(i, j) for i, j in subs if (i - 1, j - 1) in done and (i + 1, j + 1) in done]   # one word in one word's slot
    return best, pairs[::-1], subs[::-1]


# ---------------------------------------------------------------- Tanakh -> NT


def lxx_counts(tan: dict):
    """{lexeme: Counter(greek strong)} over the Tanakh: how the Septuagint renders each Hebrew lexeme"""
    out = collections.defaultdict(collections.Counter)
    for toks in tan.values():
        for t in toks:
            out[t["lex"]].update(t["lxx"])
    return out


def hnt_counts(grc: dict, hnts: dict):
    """{greek strong: Counter(lexeme)} over both Hebrew NTs: how the Hebrew NTs render each Greek word"""
    key = {t["id"]: t["key"] for toks in grc.values() for t in toks}
    out = collections.defaultdict(collections.Counter)
    for verses in hnts.values():
        for toks in verses.values():
            for t in toks:
                if t["quoted"]:
                    continue    # inside a stretch where the translator wrote the Tanakh's words, not a rendering
                for g in t["greek"]:
                    if g in key:
                        out[key[g]][t["key"]] += 1
    return out


def nt_rows(tan, grc, order, hnts, parts, near, report):
    tan_bag = {v: {k for t in toks for k in t["lxx"]} for v, toks in tan.items()}
    grc_bag = {v: {t["key"] for t in toks} for v, toks in grc.items()}
    w_g = idf(list(tan_bag.values()), list(grc_bag.values()))
    tan_lex = {v: {t["lex"] for t in toks} for v, toks in tan.items()}
    hnt_bag = {e: {v: {t["key"] for t in toks} for v, toks in verses.items()} for e, verses in hnts.items()}
    w_h = idf(list(tan_lex.values()), list(hnt_bag["scg"].values()))

    cand = collections.defaultdict(set)
    for q, ts in candidates(grc_bag, tan_bag, w_g).items():
        cand[q].update(ts)
    for e in hnts:
        for q, ts in candidates(hnt_bag[e], tan_lex, w_h).items():
            cand[q].update(ts)
    report["nt_candidate_pairs"] = sum(len(v) for v in cand.values())

    by_lex, by_greek = lxx_counts(tan), hnt_counts(grc, hnts)
    gkey = {t["id"]: t["key"] for toks in grc.values() for t in toks}
    rows = []
    for ntv, tvs in cand.items():
        g = grc.get(ntv, [])
        for tv in sorted(tvs):
            b = tan[tv]
            routes = {}
            s, pr, sb = align(g, b, lambda x, y: x["key"] in y["lxx"], lambda x: w_g.get(x["key"], 0))
            routes["septuagint"] = (s, {b[j]["id"]: {g[i]["id"]} for i, j in pr}, {b[j]["id"]: {g[i]["id"]} for i, j in sb})
            for e, verses in hnts.items():
                a = verses.get(ntv, [])
                s, pr, sb = align(a, b, lambda x, y: x["key"] == y["lex"], lambda x: w_h.get(x["key"], 0))
                routes[e] = (s, {b[j]["id"]: set(a[i]["greek"]) for i, j in pr}, {b[j]["id"]: set(a[i]["greek"]) for i, j in sb})
            if max(r[0] for r in routes.values()) < MIN_SW:
                continue
            rows += clause_rows(ntv, tv, b, g, routes, order, parts, gkey, by_lex, by_greek, near)
    rank(rows, order)
    return rows


def rank(rows, order):
    """per NT verse: rank of each Tanakh verse by its best route score; `best` = no higher-scoring Tanakh verse covers
    half or more of the same NT words (two Tanakh verses quoted in two parts of one NT verse are both best)"""
    per = collections.defaultdict(dict)
    for r in rows:
        lo, hi = order[r["nt_first"]][3], order[r["nt_last"]][3]
        sc = max(r["septuagint_score"], r["scg_score"], r["mod_score"])
        old = per[r["nt_verse"]].get(r["tanakh_verse"])
        per[r["nt_verse"]][r["tanakh_verse"]] = (sc, min(lo, old[1]) if old else lo, max(hi, old[2]) if old else hi)
    for ntv, d in per.items():
        kept, out = [], {}
        for n, (tv, (sc, lo, hi)) in enumerate(sorted(d.items(), key=lambda x: -x[1][0])):
            over = [(k, ksc) for k, (klo, khi, ksc) in kept if min(hi, khi) - max(lo, klo) + 1 >= 0.5 * (hi - lo + 1)]
            out[tv] = (n + 1, int(not over or sc >= TIE * over[0][1]), over[0][0] if over else "")
            if not over:
                kept.append((tv, (lo, hi, sc)))
        per[ntv] = out
    for r in rows:
        r["rank"], r["best"], r["shadowed_by"] = per[r["nt_verse"]][r["tanakh_verse"]]
    pair = collections.defaultdict(lambda: [0.0, 0.0, 0])
    for r in rows:
        p = pair[(r["nt_verse"], r["tanakh_verse"])]
        p[0] = max(p[0], r["septuagint_score"])
        p[1] = max(p[1], r["scg_score"], r["mod_score"])
        p[2] += r["quoted_words"]
    for r in rows:
        sg, sh, n = pair[(r["nt_verse"], r["tanakh_verse"])]
        ok = r["best"] and n >= 3 and min(sg, sh) >= MIN_ROUTE
        r["pair_score"] = round(sg + sh, 2)
        r["grade"] = "quotation" if ok and sg + sh >= QUOTATION else "possible" if ok and sg + sh >= POSSIBLE else "loose"


DIVINE = {"hbo:3068", "hbo:0430", "hbo:0410", "hbo:0136", "hbo:0433", "hbo:3050", "hbo:7706", "hbo:5945", "hbo:0113"}


def word_flag(h: dict, gk: int, by_lex, by_greek, near) -> tuple[str, bool]:
    """code of one quoted word and whether the Greek likely says something else than the Hebrew there. How usual a Greek
    word is for the Hebrew lexeme is counted over the Tanakh without this place (leave one out)."""
    lex = h["lex"]
    if gk in NAMES:
        return ("both" if gk in h["lxx"] else "hebrew"), False
    here = 1 if gk in h["lxx"] else 0
    total = sum(by_lex[lex].values()) - len(h["lxx"])
    usual = total > 0 and (by_lex[lex][gk] - here) / total >= USUAL
    code = ("both" if usual else "septuagint") if here else ("hebrew" if usual else "own")
    if usual:
        return code, False
    others = [g for g, c in by_lex[lex].items() if g != gk and (c - (1 if g in h["lxx"] else 0)) / max(total, 1) >= 0.1]
    if any(g in near.get(gk, ()) for g in others):
        return code, False      # the Greek word is near a usual Septuagint rendering of the Hebrew lexeme
    ren = by_greek.get(gk, collections.Counter())
    close = {lex} | near.get(lex, set()) | (DIVINE if lex in DIVINE else set())
    share = sum(c for k, c in ren.items() if k in close) / (sum(ren.values()) or 1)
    return code, share < HNT_NEAR


def clause_rows(ntv, tv, b, g, routes, order, parts, gkey, by_lex, by_greek, near):
    """one row per Tanakh clause that has quoted words"""
    out = []
    by_clause = collections.defaultdict(list)
    for t in b:
        by_clause[t["clause"]].append(t)
    nt_content = [t["id"] for t in g]
    for clause, toks in by_clause.items():
        hit = {t["id"]: set().union(*(r[1].get(t["id"], set()) for r in routes.values())) for t in toks}
        hit = {k: v for k, v in hit.items() if v}
        sub = {t["id"]: set().union(*(r[2].get(t["id"], set()) for r in routes.values())) for t in toks if t["id"] not in hit}
        sub = {k: v for k, v in sub.items() if v}
        if not hit:
            continue
        greek = sorted(set().union(*hit.values()), key=lambda x: order.get(x, ("", 0, 0, 0)))
        greek = [x for x in greek if order.get(x, (None,))[:3] == ntv]
        if not greek:
            continue
        first, last = greek[0], greek[-1]
        lo, hi = order[first][3], order[last][3]
        span_content = [x for x in nt_content if lo <= order[x][3] <= hi]
        matched_nt = set(greek) | {x for v in sub.values() for x in v}
        per_route = {r: sum(1 for t in toks if routes[r][1].get(t["id"])) for r in routes}
        codes, meaning, at = collections.Counter(), 0, []
        for t in toks:
            gs = sorted((x for x in hit.get(t["id"], ()) if x in gkey), key=lambda x: order.get(x, ("", 0, 0, 0)))
            if not gs:
                rs = sorted((x for x in sub.get(t["id"], ()) if x in gkey and order.get(x, (None,))[:3] == ntv and lo <= order[x][3] <= hi),
                            key=lambda x: order[x])
                if rs:
                    codes["replaced"] += 1
                    if word_flag(t, gkey[rs[0]], by_lex, by_greek, near)[1]:
                        meaning += 1
                        at.append((t["id"], rs[0]))
                else:
                    codes["not_quoted"] += 1
                continue
            c, m = word_flag(t, gkey[gs[0]], by_lex, by_greek, near)
            codes[c] += 1
            if m:
                meaning += 1
                at.append((t["id"], gs[0]))
        codes["no_hebrew"] = sum(1 for x in span_content if x not in matched_nt)
        n = len(hit)
        cover = n / len(toks)
        differs = ("check_meaning" if meaning else
                   "wording" if codes["septuagint"] + codes["own"] + codes["replaced"] + codes["no_hebrew"] + codes["not_quoted"] else "none")
        ids = sorted(hit)
        prev = (ntv[0], ntv[1], ntv[2] - 1)
        formula = int(any(w < lo for w in FORMULA_AT.get(ntv, ())) or bool(FORMULA_AT.get(prev)))
        out.append({
            "tanakh_clause": clause, "tanakh_verse": "%s %d:%d" % tv, "tanakh_first": ids[0], "tanakh_last": ids[-1],
            "nt_verse": "%s %d:%d" % ntv, "nt_first": first, "nt_last": last,
            "scg_parts": " ".join(sorted({p for x in span_greek(order, ntv, lo, hi) for p in parts["scg"].get(x, ()) if p.startswith("scg:")})),
            "mod_parts": " ".join(sorted({p for x in span_greek(order, ntv, lo, hi) for p in parts["mod"].get(x, ()) if p.startswith("del:")})),
            "grade": "", "quoted_words": n, "clause_words": len(toks), "cover": round(cover, 3),
            "nt_span_words": len(span_content),
            "septuagint_score": round(routes["septuagint"][0], 2), "scg_score": round(routes["scg"][0], 2),
            "mod_score": round(routes["mod"][0], 2),
            "septuagint_words": per_route["septuagint"], "scg_words": per_route["scg"], "mod_words": per_route["mod"],
            "flag_both": codes["both"], "flag_septuagint": codes["septuagint"], "flag_hebrew": codes["hebrew"],
            "flag_own": codes["own"], "flag_replaced": codes["replaced"], "flag_no_hebrew": codes["no_hebrew"], "flag_not_quoted": codes["not_quoted"],
            "meaning_words": meaning, "meaning_tanakh": " ".join(a for a, _ in at), "meaning_nt": " ".join(b for _, b in at),
            "lxx_differs": differs, "formula": formula,
        })
    return out


_SPAN = {}


def span_greek(order, ntv, lo, hi):
    if not _SPAN:
        for x, (b, c, v, w) in order.items():
            _SPAN.setdefault((b, c, v), []).append((w, x))
    return [x for w, x in _SPAN.get(ntv, []) if lo <= w <= hi]


# ---------------------------------------------------------------- Tanakh <-> Tanakh


def tanakh_rows(tan, report):
    lex = {v: {t["lex"] for t in toks} for v, toks in tan.items()}
    w = idf(list(lex.values()))
    cand = candidates(lex, lex, w, same=True)
    done, rows = set(), []
    for a, bs in cand.items():
        for b in bs:
            key = tuple(sorted((a, b), key=lambda v: (ORDER.index(v[0]), v[1], v[2])))
            if key in done:
                continue
            done.add(key)
            a, b = key
            if a[0] == b[0] and a[1] == b[1] and abs(a[2] - b[2]) <= 3:
                continue
            ta, tb = tan[a], tan[b]
            s, pr, _ = align(ta, tb, lambda x, y: x["lex"] == y["lex"], lambda x: w.get(x["lex"], 0))
            if s < MIN_TT_SW or len(pr) < 3:
                continue
            groups = collections.defaultdict(list)
            for i, j in pr:
                groups[(ta[i]["clause"], tb[j]["clause"])].append((ta[i]["id"], tb[j]["id"]))
            size_a = collections.Counter(t["clause"] for t in ta)
            size_b = collections.Counter(t["clause"] for t in tb)
            for (ca, cb), m in groups.items():
                cover = min(len(m) / size_a[ca], len(m) / size_b[cb])
                if len(m) < 2 and cover < 1:
                    continue
                later = ("b" if a[0] in SAMUEL_KINGS and b[0] in CHRONICLES else
                         "a" if a[0] in CHRONICLES and b[0] in SAMUEL_KINGS else "")
                rows.append({
                    "clause_a": ca, "verse_a": "%s %d:%d" % a, "first_a": min(x for x, _ in m), "last_a": max(x for x, _ in m),
                    "clause_b": cb, "verse_b": "%s %d:%d" % b, "first_b": min(y for _, y in m), "last_b": max(y for _, y in m),
                    "grade": "verbatim" if len(m) >= 3 and cover >= 0.75 else "close" if len(m) >= 2 and cover >= 0.5 else "loose",
                    "quoted_words": len(m), "words_a": size_a[ca], "words_b": size_b[cb], "cover": round(cover, 3),
                    "score": round(s, 2), "same_book": int(a[0] == b[0]), "later": later,
                })
    report["tanakh_candidate_pairs"] = len(done)
    return rows


# ---------------------------------------------------------------- main


CARD = """---
license: cc0-1.0
pretty_name: "Scripture quotations: Tanakh in the New Testament and inside the Tanakh"
language: [hbo, grc]
tags: [biblical-hebrew, koine-greek, intertextuality, quotations, septuagint]
configs:
- {{config_name: nt, data_files: nt.tsv, sep: "\\t"}}
- {{config_name: tanakh, data_files: tanakh.tsv, sep: "\\t"}}
---
# Scripture quotations, v0.1

Where the New Testament quotes the Tanakh, clause by clause and word span by word span, and where the Tanakh repeats itself
(Samuel-Kings and Chronicles, psalms, laws, formulas). Ids, references, codes and numbers only: no Hebrew or Greek words, no
glosses. Free of share-alike sources; the share-alike evidence (the UBS Parallel Passage Database, the Septuagint text,
clause similarity, the commentators) is in the companion dataset
[scripture-quotations-sa](https://huggingface.co/datasets/bcv-commons/scripture-quotations-sa), on the same keys.

## Where to start

`nt.tsv`, `grade` = `quotation`: {q_rows} rows, {q_pairs} pairs of verses. Of these pairs {q_ubs} stand in a UBS group of
quotations; of 20 pairs outside UBS read on 2026-12-18 (against the lemmas) 18 are real quotations or strong verbal allusions and 2
are lists of tribes. `possible` adds {p_rows} rows: about a third quotations, a third allusions, a third chance where UBS has
none. `loose` ({l_rows} rows) is for search, not for drafting.

| grade | rows | pairs of verses | UBS quotation groups found (of 249) |
|---|---|---|---|
| `quotation` | {q_rows} | {q_pairs} | {q_groups} |
| `quotation` + `possible` | {qp_rows} | {qp_pairs} | {qp_groups} |
| all | {nt_rows} | {nt_pairs} | {all_groups} |

Short quotations with few content words (Hosea 11:1 in Matthew 2:15, Leviticus 19:18 in Matthew 22:39) are mostly missed.

`tanakh.tsv`: {t_rows} rows, {t_pairs} pairs of verses; {t_groups} of the 1,184 UBS groups of Tanakh parallels are found. Of 30
pairs outside UBS with `score` 40 or more, 30 were real repeated wording; of 25 pairs across books with `score` 18 to 25, nearly
all were shared formulas.

## nt.tsv: one row per Tanakh clause and NT verse

| column | what |
|---|---|
| `tanakh_clause` | the clause (tanakh-clause-scheme id, `cl:hbo:ISA.7.14.21`) |
| `tanakh_verse`, `tanakh_first`, `tanakh_last` | the verse (Masoretic numbers) and the first and last quoted word (MACULA Hebrew ids) |
| `nt_verse`, `nt_first`, `nt_last` | the NT verse and the first and last Greek word of the span (MACULA Greek ids, Nestle 1904) |
| `scg_parts`, `mod_parts` | the parts of Salkinson-Ginsburg and of Delitzsch inside the span (hebrew-nt-analysis part ids) |
| `grade` | `quotation`, `possible`, `loose` (below) |
| `quoted_words`, `clause_words`, `cover` | content words of the clause matched, in the clause, and the share |
| `nt_span_words` | content words in the NT span |
| `septuagint_score`, `scg_score`, `mod_score` | each route's alignment score for the pair of verses |
| `septuagint_words`, `scg_words`, `mod_words` | the clause's words each route matched |
| `flag_both` ... `flag_not_quoted` | counts per word, below |
| `meaning_words`, `meaning_tanakh`, `meaning_nt` | words to check for a difference in meaning, and their ids on both sides |
| `lxx_differs` | `none`, `wording`, `check_meaning` |
| `formula` | 1 = the verse, before the span, or the verse before introduces scripture (a closed list of Greek lemmas) |
| `rank`, `best`, `shadowed_by` | the Tanakh verse's rank for this NT verse; 1 = best on these NT words (or within 90% of the best, so parallel Tanakh verses both count); the better verse |
| `pair_score` | Septuagint score + the better Hebrew NT score |

## How

Two routes, each a local alignment (Smith-Waterman) of the content words (nouns, verbs, adjectives, adverbs) in their order:
the **Septuagint route** matches the NT's Greek words with the Septuagint's Greek word that MACULA Hebrew gives at each Hebrew
word; the **Hebrew route** matches the Hebrew lexemes of each Hebrew NT (Salkinson-Ginsburg, Delitzsch) with the Tanakh's.
Words weigh by rarity (idf). Grades are per pair of verses and were set on the UBS groups: `quotation` = `pair_score` 40 or more,
three quoted words or more, both routes 8 or more, `best` = 1; `possible` the same from 30.

**Does the NT follow a Septuagint that says something else?** Per quoted Hebrew word: `both` the NT has the Septuagint's word
and it is a usual rendering of the Hebrew lexeme (5% or more of its renderings in the Tanakh, this place left out); `septuagint`
the Septuagint's word, an unusual rendering; `hebrew` another word, a usual rendering; `own` another word, unusual; `replaced`
one NT word in the slot of one Hebrew word, between matched words; `not_quoted` a Hebrew word the NT leaves out; `no_hebrew` an
NT word in the span with no Hebrew word. An unusual or replaced word is cleared when the Hebrew NTs render the Greek word with
the Hebrew lexeme or a near word (semantic-neighbors) in 10% of its uses outside quotations, or when the Greek word is near a
usual Septuagint rendering (greek-semantic-neighbors); divine names count as one group; names are left out. What is left is
`check_meaning`. Read on 2026-12-18 (two samples of 40 words): about half differ in meaning. Found: Psalm 8:3, 16:9, 40:7,
Isaiah 11:10, 28:16, 61:1, Jeremiah 31:32, Proverbs 3:34, 11:31, Habakkuk 1:5, Amos 9:12. Not found: Isaiah 7:14 and Psalm 16:10
(the Septuagint's word is a usual rendering there). Not visible at all: a passage only the Septuagint has (Deuteronomy 32:43)
and numbers (Genesis 46:27); the companion's Septuagint column sees whole verses.

## tanakh.tsv: one row per pair of Tanakh clauses

`clause_a`, `verse_a`, `first_a`, `last_a`, and the same for `b` (`a` is the earlier in the book order); `grade` by coverage
(`verbatim` three words or more and 75% of both clauses, `close` two and 50%, `loose`); `quoted_words`, `words_a`, `words_b`,
`cover`; `score` (alignment of the two verses, Hebrew lexemes); `same_book`; `later` (`b` or `a` = the Chronicles side of a
Samuel-Kings pair). Pairs inside one chapter within three verses are left out.

## Model verdicts inside

The near words that clear a flag include verdicts of a language model (the `llm` column of semantic-neighbors and
greek-semantic-neighbors). They touch `check_meaning` only; the rows and grades use no model.

## Sources and licence

CC0 1.0. Built from MACULA Hebrew and MACULA Greek (Clear Bible, CC BY 4.0), hebrew-nt-analysis v0.22 and hebrew-nt-bridge v0.4
(bcv-commons; Salkinson-Ginsburg and Delitzsch are in the public domain), tanakh-analysis v0.4 (clause ids), semantic-neighbors
v0.3 and greek-semantic-neighbors v0.1 (CC0). Measured against the UBS Parallel Passage Database (CC BY-SA 4.0), which is not
copied here. Code: bcv-commons, `datasets/macula/build_quotations.py`. No person has checked the rows.
"""

def card(out: Path, nt: list, tt: list, report: dict) -> None:
    """README.md with the figures, measured against the UBS groups if UBS_XML points at ParallelPassages.xml (read only for
    the counts), and SHA256SUMS"""
    import os
    import xml.etree.ElementTree as ET
    ubs_q, ubs_t = [], []
    if os.environ.get("UBS_XML"):
        for p in ET.parse(os.environ["UBS_XML"]).getroot().findall("Passage"):
            vs = []
            for x in p.findall("Verse"):
                m = re.match(r"(\S+) (\d+):(\d+)(?:-(\d+))?$", x.text.strip())
                if m:
                    vs += ["%s %d:%d" % (m[1], int(m[2]), v) for v in range(int(m[3]), int(m[4] or m[3]) + 1)]
            t = [v for v in vs if v[:3] in ORDER[:39]]
            n = [v for v in vs if v[:3] not in ORDER[:39]]
            (ubs_q if t and n else ubs_t if t else []).append((t, n))
    def pairs(ok):
        return {(r["nt_verse"], r["tanakh_verse"]) for r in nt if r["grade"] in ok}
    def found(mine):
        return sum(1 for t, n in ubs_q if any((a, b) in mine for a in n for b in t)) if ubs_q else "-"
    q, qp, al = pairs({"quotation"}), pairs({"quotation", "possible"}), pairs({"quotation", "possible", "loose"})
    ubs_pairs = {(a, b) for t, n in ubs_q for a in n for b in t}
    tp = {frozenset((r["verse_a"], r["verse_b"])) for r in tt}
    f = {"q_rows": sum(r["grade"] == "quotation" for r in nt), "p_rows": sum(r["grade"] == "possible" for r in nt),
         "l_rows": sum(r["grade"] == "loose" for r in nt), "nt_rows": len(nt), "q_pairs": len(q), "qp_pairs": len(qp),
         "nt_pairs": len(al), "q_ubs": len(q & ubs_pairs) if ubs_q else "-", "q_groups": found(q), "qp_groups": found(qp),
         "all_groups": found(al), "t_rows": len(tt), "t_pairs": len(tp),
         "t_groups": sum(1 for t, _ in ubs_t if any(frozenset((a, b)) in tp for a in t for b in t if a != b)) if ubs_t else "-"}
    f["qp_rows"] = f["q_rows"] + f["p_rows"]
    (out / "README.md").write_text(CARD.format(**f), encoding="utf-8")
    report["card"] = f
    (out / "build.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    names = ["README.md", "build.json", "nt.parquet", "nt.tsv", "tanakh.parquet", "tanakh.tsv"]
    (out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256((out / x).read_bytes()).hexdigest()}  {x}\n" for x in names))


def write(rows: list[dict], out: Path, name: str) -> None:
    if not rows:
        return
    pq.write_table(pa.Table.from_pylist(rows), out / f"{name}.parquet")
    with open(out / f"{name}.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--skip-tanakh", action="store_true", help="only Tanakh -> NT")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="change a setting, e.g. MIN_SW=8")
    args = ap.parse_args()
    for kv in args.set:
        k, v = kv.split("=")
        assert k in ("MAX_DF", "TOP", "MIN_CAND", "GAP", "MIN_SW", "MIN_TT_SW", "USUAL", "HNT_NEAR", "QUOTATION", "POSSIBLE", "MIN_ROUTE", "TIE"), k
        globals()[k] = type(globals()[k])(v)
    release_guard.check(args)
    args.out.mkdir(parents=True, exist_ok=False)
    report = {"inputs": {"tanakh_words": sha(TANAKH), "neighbours": sha(NEIGHBOURS), "greek_neighbours": sha(GREEK_NEIGHBOURS),
                         **{f"{e}_words": sha(HNT / d / "words.parquet") for e, d in EDITIONS.items()},
                         **{f"{e}_links": sha(BRIDGE / f"{d}.parquet") for e, d in EDITIONS.items()}},
              "settings": {k: globals()[k] for k in ("MAX_DF", "TOP", "MIN_CAND", "GAP", "MIN_SW", "MIN_TT_SW", "USUAL", "HNT_NEAR", "QUOTATION", "POSSIBLE", "MIN_ROUTE", "TIE")}}
    tan = tanakh_words()
    grc, order = greek_words()
    hnts, parts = {}, {}
    for e in EDITIONS:
        hnts[e], parts[e] = hebrew_nt(e)
    near = near_words()
    nt = nt_rows(tan, grc, order, hnts, parts, near, report)
    write(nt, args.out, "nt")
    report["nt_rows"] = len(nt)
    report["nt_grades"] = collections.Counter(r["grade"] for r in nt)
    report["nt_lxx_differs"] = collections.Counter(r["lxx_differs"] for r in nt)
    report["nt_verse_pairs"] = len({(r["nt_verse"], r["tanakh_verse"]) for r in nt})
    if not args.skip_tanakh:
        tt = tanakh_rows(tan, report)
        write(tt, args.out, "tanakh")
        report["tanakh_rows"] = len(tt)
        report["tanakh_grades"] = collections.Counter(r["grade"] for r in tt)
    (args.out / "build.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if not args.skip_tanakh:
        card(args.out, nt, tt, report)
    print(json.dumps({k: v for k, v in report.items() if k != "inputs"}, indent=1))


if __name__ == "__main__":
    main()

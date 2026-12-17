"""Hebrew semantic neighbours in the format of the Greek ones (build_greek_neighbors): one column per signal, an order, rare words, opposites marked.

    cd datasets && ../shoresh/.venv/bin/python -m macula.build_hebrew_neighbors --out DIR [--llm VERDICTS.tsv] [--evaluate]

Content words of the Tanakh (Hebrew and Aramaic), no names, every frequency. The files stand beside published_pairs.tsv of semantic-neighbors, which
stays as it is. Same columns, same thresholds and same meaning as in Greek, read from the Hebrew side:
  vec       BEREL 3.0 (vector store tanakh.npy), same recipe
  lxx       both are translated by the same Greek words in the Septuagint (MACULA Hebrew `greekstrong`)
  hnt       both translate the same Greek words in two Hebrew New Testaments (hebrew-nt-bridge v0.4)
  synoptic  one stands for the other in parallel passages (Samuel-Kings // Chronicles and others)
  lexicon   Radak's Sefer HaShorashim names both in one entry. Mostly a shared root only: a mark, no vote
  gloss     MACULA's English glosses share words. FROM ENGLISH
  llm       a language model's verdict. FROM A LANGUAGE MODEL
and two more:
  parallelism  a word pair of Hebrew poetry confirmed by scholars (T'OMIM). A mark only: the two are often contrasted or just go together, and on
               --evaluate such pairs were confirmed no more often than others
  v1_gate      how the pair passed in published_pairs.tsv (empty: it is not there)
--by word: exact words (MACULA lexemes, hbo:6793 "cold" and hbo:6793a "shield") instead of Strong's numbers, columns word_a, word_b. vec, lxx, gloss, hnt
and synoptic are counted per word; family is routed to the word whose glosses fit; lexicon, parallelism and v1_gate exist per number only and stand on
every word of it. A verdict given per number (--llm) is kept only where both words are the main word of their number (DOMINANT of its uses); every other
pair needs a verdict of its own (--llm-word). llm_by tells which.
family = the same root in Brown-Driver-Briggs. opposite = `llm` only: no Hebrew source here names opposites.
"""
from __future__ import annotations

import argparse
import collections
import csv
import math
import re
import sqlite3
import sys
from pathlib import Path

import numpy as np

from macula import build_greek_neighbors as G
from macula.build_greek_neighbors import BRIDGE, CONTENT, LINKS, NATIVE, PCS, ROOT, SPINE, STOP, STORE, TOP, counts, order, pair, profile_pairs

RES = ROOT / "resources"
NT_SOURCE = G.HERE / "data" / "releases-2026-12-03" / "hebrew-nt-source-v0.4"
VOICE = {**G.VOICE, "lxx": "greek", "hnt": "greek", "synoptic": "passages", "lexicon": None}
OWN = ((NATIVE - {"hebrew", "gospels"}) | {"greek", "passages"}) - {"lexicon"}


def hs(s):
    m = re.match(r"H?0*(\d+)", str(s or ""))
    return f"H{int(m.group(1)):04d}" if m else None


def table(path):
    return csv.DictReader((x for x in open(path, encoding="utf-8") if not x.startswith("#")), delimiter="\t")


DOMINANT = .8
LEX = G.HERE / "lexeme-spine-macula.db"


class Words:
    def __init__(self, by="number"):
        self.by = by
        lex = dict(sqlite3.connect(f"file:{LEX}?mode=ro", uri=True).execute("SELECT key, lexeme FROM spine_words WHERE lexeme LIKE 'hbo:%'"))
        from macula.build_semantic_neighbors import non_content_strongs, proper_strongs
        c = lambda: collections.defaultdict(collections.Counter)  # noqa: E731
        self.n, self.lemmas, self.cls, self.gloss, self.langs = collections.Counter(), c(), c(), c(), c()
        self.of, self.number, self.words_of, self.text = {}, {}, c(), {}
        for k, lem, s, g, cl, la in sqlite3.connect(f"file:{SPINE}?mode=ro", uri=True).execute(
                "SELECT key, lemma, strong, gloss, class, wlang FROM macula_words WHERE lang='hbo' ORDER BY key"):
            num = hs(s)
            s = self.of[k] = num if by == "number" else lex[k]
            if not num:
                continue
            self.number[s] = num
            self.words_of[num][s] += 1
            self.n[s] += 1
            self.lemmas[s][lem] += 1
            self.cls[s][cl] += 1
            self.langs[s][la] += 1
            self.gloss[s].update(w for w in re.findall(r"[a-z]+", re.sub(r"\[[^\]]*\]", " ", (g or "").lower())) if w not in STOP and len(w) > 1)
        self.pos = {s: x.most_common(1)[0][0] for s, x in self.cls.items()}
        self.lemma = {s: x.most_common(1)[0][0] for s, x in self.lemmas.items()}
        self.lang = {s: x.most_common(1)[0][0] for s, x in self.langs.items()}
        sys.path.insert(0, str(ROOT / "shoresh"))
        from macula import build_lxx_bridge_tiers as T
        name = collections.defaultdict(collections.Counter)                       # MACULA's own mark: Np a name, Ng a people
        for r in T._rows(T._src(T.HBO_URL, "MACULA_HBO_TSV")):
            u = self.of.get(r["xml:id"][1:])
            if u and hs(r["strongnumberx"]):
                name[u][(r["morph"] or "")[:2] in ("Np", "Ng")] += 1
        step = proper_strongs()
        names = {s for s, x in name.items() if x[True] > x[False]} | {s for s in self.n if self.number[s] in step and len(self.words_of[self.number[s]]) == 1}
        func = non_content_strongs()
        assert len(names) > 1000 and func, "the lists of names and function words are missing"
        self.keys = sorted(s for s in self.n if self.pos[s] in CONTENT and s not in names and (self.number[s] not in func or self.pos[s] == "adv"))
        self.content = set(self.keys)

    def main(self, s):
        x = self.words_of[self.number[s]]
        return x[s] >= DOMINANT * sum(x.values())


def vectors(w):
    import pyarrow.parquet as pq
    ix = {k: i for i, k in enumerate(w.keys)}
    stored = pq.read_table(STORE / "tanakh.parquet", columns=["key"])["key"].to_pylist()
    units = list(w.of.values())                                               # the store has the words of the spine in its order
    assert len(stored) == len(units) and all(hs(k[1:]) == w.number.get(u) for k, u in zip(stored, units) if k and u), "vector store and spine differ"
    row = np.array([ix.get(u, -1) for u in units])
    X = np.load(STORE / "tanakh.npy", mmap_mode="r")
    A, n = np.zeros((len(w.keys), X.shape[1])), np.zeros(len(w.keys))
    for i in range(0, len(row), 50000):
        r = row[i:i + 50000]
        q = r >= 0
        np.add.at(A, r[q], np.asarray(X[i:i + 50000], dtype=np.float64)[q])
        np.add.at(n, r[q], 1)
    miss = [k for k, m in zip(w.keys, n) if not m]
    if miss:
        print(f"{len(miss)} words without a vector, left out:", miss[:10])
        w.keys = [k for k in w.keys if k not in set(miss)]
        w.content = set(w.keys)
        A, n, ix = A[n > 0], n[n > 0], {k: i for i, k in enumerate(w.keys)}
    A = A / n[:, None]
    A -= A.mean(0)
    vt = np.linalg.svd(A, full_matrices=False)[2][:PCS]
    A -= (A @ vt.T) @ vt
    A /= np.linalg.norm(A, axis=1, keepdims=True)
    sim = (A @ A.T).astype(np.float32)
    np.fill_diagonal(sim, -9)
    o = np.argsort(-sim, axis=1)
    rank = np.empty_like(o)
    np.put_along_axis(rank, o, np.arange(1, len(o) + 1)[None, :].repeat(len(o), 0), 1)
    return ix, sim, rank


def septuagint(w):
    from macula import build_lxx_bridge_tiers as T
    C = collections.defaultdict(collections.Counter)
    for k, (h, gg) in T.hebrew_words(T._src(T.HBO_URL, "MACULA_HBO_TSV")).items():
        for g in dict.fromkeys(gg):
            C[f"H{h:04d}" if w.by == "number" else w.of[k]][g] += 1
    return profile_pairs(C, w.content)


def hebrew_nt(w):
    import pyarrow.parquet as pq
    C = collections.defaultdict(collections.Counter)
    st = collections.Counter()
    for ed in ("heb_scg", "heb_mod"):
        at = collections.defaultdict(set)
        if w.by == "word":                                # the NT words' lexemes: our assignment (lexeme_basis), read per verse, number and lemma
            for r in pq.read_table(NT_SOURCE / ed / "words.parquet", columns=["book", "chapter", "verse", "strong", "lemma", "lexeme"]).to_pylist():
                if r["lexeme"] and r["strong"]:
                    v = (r["book"], r["chapter"], r["verse"], hs(r["strong"]))
                    at[v].add(r["lexeme"])
                    at[v + (r["lemma"],)].add(r["lexeme"])
        for r in pq.read_table(BRIDGE / f"{ed}.parquet", columns=["greek_strong", "greek_class", "hebrew_strong", "hebrew_lemma", "link", "book", "chapter", "verse"]).to_pylist():
            if r["link"] in LINKS and r["greek_class"] in CONTENT and r["hebrew_strong"] and r["greek_strong"]:
                u = h = hs(r["hebrew_strong"])
                if w.by == "word":
                    v = (r["book"], r["chapter"], r["verse"], h)
                    x = at.get(v + (r["hebrew_lemma"],)) or at.get(v) or set()
                    if len(w.words_of[h]) == 1:
                        u = next(iter(w.words_of[h]))
                    elif len(x) == 1:
                        u = next(iter(x))
                        st["split number, word found"] += 1
                    else:
                        st["split number, word not found or two: left out"] += 1
                        continue
                C[u][r["greek_strong"]] += 1
    if st:
        print("hnt:", dict(st))
    return profile_pairs(C, w.content)


def pairs_of(rows_, w):
    """A table's pairs; one that has numbers only stands for all the words of them."""
    for r in rows_:
        if w.by == "word" and r.get("lexeme_a"):
            P = [(r["lexeme_a"], r["lexeme_b"])]
        elif w.by == "word" and "word_a" in r:
            P = [(r["word_a"], r["word_b"])]
        elif w.by == "word":
            P = [(x, y) for x in w.words_of[hs(r["strong_a"])] for y in w.words_of[hs(r["strong_b"])]]
        else:
            P = [(hs(r["strong_a"]), hs(r["strong_b"]))]
        for p in P:
            if p[0] != p[1] and set(p) <= w.content:
                yield pair(*p), r


def load(a):
    w = Words(a.by)
    ix, sim, rank = vectors(w)
    S = {"lxx": septuagint(w), "hnt": hebrew_nt(w), "gloss": profile_pairs(w.gloss, w.content)}
    S["synoptic"] = collections.Counter()
    for p, r in pairs_of(table(RES / "parallel_substitutions" / "candidate_pairs.tsv"), w):
        S["synoptic"][p] += int(r["count"])
    S["parallelism"] = {p for p, _ in pairs_of(table(RES / "parallelism" / "parallelism_pairs.tsv"), w)}
    S["lexicon"] = {p for p, _ in pairs_of(table(RES / "sefer_hashorashim" / "candidate_pairs.tsv"), w)}
    root = collections.defaultdict(set)
    if a.by == "number":
        for r in table(RES / "bdb_roots" / "root_groups.tsv"):
            root[hs(r["strong"])].add(r["root_id"])
    else:
        from macula.build_semantic_neighbors import _bdb_lexeme_pairs
        for i, p in enumerate(_bdb_lexeme_pairs(w.content)):
            for x in p:
                root[x].add(i)
    v1 = {p: r["gate"] for p, r in pairs_of(table(a.v1), w)}
    llm = {}
    if a.llm:
        llm = {p: r["verdict"] for p, r in pairs_of(table(a.llm), w) if a.by == "number" or (w.main(p[0]) and w.main(p[1]))}
        w.llm_word = {p: r["verdict"] for p, r in pairs_of(table(a.llm_word), w)} if a.llm_word else {}
        llm.update(w.llm_word)
    else:
        for r in table(RES / "semantic_neighbors" / "llm_edges.tsv"):
            p = pair(hs(r["target"]), hs(r["neighbor"]))
            if p[0] != p[1] and set(p) <= w.content and llm.get(p) != "opposite":
                llm[p] = "yes" if r["relation"] == "syn" else "opposite"
        for d in ("semantic_neighbors", "sefer_hashorashim"):
            for p, r in pairs_of(table(RES / d / "llm_pair_verification.tsv"), w):
                if llm.get(p) != "opposite":
                    llm[p] = r["verdict"]
    return w, ix, sim, rank, S, root, v1, llm


def rows(a, data=None):
    w, ix, sim, rank, S, root, v1, llm = data or load(a)
    near, place = order(w, ix, sim, S)
    k, best = w.keys, np.minimum(rank, rank.T)
    pool = {(k[i], k[j]) for i, j in zip(*np.where(np.triu(best <= TOP, 1)))}
    pool |= {(k[i], k[j]) for i, j in zip(*np.where(np.triu(np.minimum(place, place.T) <= TOP, 1)))}
    pool |= {p for n in ("lxx", "hnt", "gloss") for p, (v, c) in S[n].items() if counts(n, v, c, float(sim[ix[p[0]], ix[p[1]]]))}
    pool |= set(S["synoptic"]) | S["parallelism"] | S["lexicon"] | set(v1) | {p for p, v in llm.items() if v in ("yes", "opposite")}
    out = []
    for p in sorted(pool):
        x, y = p
        i, j = ix[x], ix[y]
        cos = float(sim[i, j])
        A, B = ("strong_a", "strong_b") if w.by == "number" else ("word_a", "word_b")
        r = {A: x, B: y, "class_a": w.pos[x], "class_b": w.pos[y], "uses_a": w.n[x], "uses_b": w.n[y],
             "near": round(float(near[i, j]), 3), "order_a": int(place[i, j]), "order_b": int(place[j, i]), "vec": round(cos, 3), "vec_rank": int(best[i, j])}
        sig = ["vec"] if counts("vec", cos, best[i, j], cos) else []
        for n in ("lxx", "hnt", "gloss"):
            v, c = S[n].get(p, (0.0, 0))
            r[n], r[n + "_support"] = round(v, 3), c
            if counts(n, v, c, cos):
                sig.append(n)
        r["synoptic"], r["lexicon"] = S["synoptic"].get(p, 0), int(p in S["lexicon"])
        r["llm"] = llm.get(p, "")
        r["opposite"] = "llm" if r["llm"] == "opposite" else ""
        r["family"] = int(bool(root[x] & root[y]))
        par = int(p in S["parallelism"])
        sig += [n for n, q in (("synoptic", counts("synoptic", r["synoptic"], 0, cos)), ("llm", r["llm"] == "yes")) if q]
        voices = {VOICE[n] for n in sig}
        r["signals"], r["voices"], r["voices_native"] = "+".join(sig), len(voices), len(voices & OWN)
        r["checked"] = "+".join(n for n, q in (("cross_signal", len(voices - {"llm"}) >= 2), ("llm", r["llm"] == "yes")) if q)
        r["relation"] = "opposite" if r["opposite"] else "similar" if r["checked"] else ""
        r["checked_native"] = int(len(voices & OWN) >= 2)
        r["lang_a"], r["lang_b"], r["parallelism"], r["v1_gate"] = {"H": "hbo", "A": "arc"}[w.lang[x]], {"H": "hbo", "A": "arc"}[w.lang[y]], par, v1.get(p, "")
        if w.by == "word":
            r["split"] = int(len(w.words_of[w.number[x]]) > 1 or len(w.words_of[w.number[y]]) > 1)
            r["llm_by"] = "" if not r["llm"] else "word" if p in w.llm_word else "number"
        out.append(r)
    return w, out


def evaluate(a):
    data = load(a)
    w, ix, sim, rank, S, root, v1, llm = data
    _, R = rows(a, data)
    near, place = order(w, ix, sim, S)
    rng = np.random.default_rng(7)
    band = lambda s: (w.pos[s], min(6, int(math.log2(w.n[s]))))  # noqa: E731
    by = collections.defaultdict(list)
    for s in w.keys:
        by[band(s)].append(s)
    hwn = {p for p, _ in pairs_of(table(RES / "semantic_neighbors" / "hwn_benchmark.tsv"), w)}
    one = len(w.keys) // 100
    cover = lambda P: {x for p in P for x in p}  # noqa: E731
    tests = {"vectors": (lambda p: min(rank[ix[p[0]], ix[p[1]]], rank[ix[p[1]], ix[p[0]]]) <= one, None),
             "greek": (lambda p: any(S[n].get(p, (0, 0))[0] >= .3 for n in ("lxx", "hnt")), cover(S["lxx"]) | cover(S["hnt"])),
             "english": (lambda p: S["gloss"].get(p, (0, 0))[0] >= .3, cover(S["gloss"])),
             "wordnet": (lambda p: p in hwn, cover(hwn))}
    V = {pair(*list(r.values())[:2]): {VOICE[n] for n in r["signals"].split("+") if n} - {"llm"} for r in R if not r["opposite"]}
    main3 = ("vectors", "greek", "english")
    print("held_out\tpair_found_by\twords\tpairs\tshare\trandom")
    for t, (hit, cov) in tests.items():
        o = [v for v in main3 if v != t]
        gates = {"only " + v: {v} for v in o} | {f"{x} + {y}": {x, y} for n, x in enumerate(o) for y in o[n + 1:]} | {f"only {v}": {v} for v in ("passages",)}
        for g, want in gates.items():
            for nm, rare in (("all", None), ("rarer word < 10", True), ("both >= 10", False)):
                P = [p for p, q in V.items() if q - {t} == want and (cov is None or set(p) <= cov) and (rare is None or (min(w.n[p[0]], w.n[p[1]]) < 10) == rare)]
                if not P:
                    continue
                Z = [pair(x, by[band(y)][rng.integers(len(by[band(y)]))]) for x, y in P for _ in range(5)]
                Z = [p for p in Z if p[0] != p[1] and (cov is None or set(p) <= cov)]
                print(t, g, nm, len(P), round(sum(map(hit, P)) / len(P), 3), round(sum(map(hit, Z)) / max(1, len(Z)), 4), sep="\t")
    for nm, sc in (("vec", rank), ("near", place)):
        for lab, f in (("all", lambda s: True), ("from a word used 1-4 times", lambda s: w.n[s] <= 4)):
            D = [int(sc[ix[x], ix[y]]) for p in hwn for x, y in (p, p[::-1]) if f(x)]
            print(f"# WordNet pairs ({len(hwn)}), {nm}, {lab}, {len(D)} lookups:", " ".join(f"first {q}: {sum(d <= q for d in D) / len(D):.3f}" for q in (1, 3, 5, 10)))
    for nm, f in (("checked", lambda r: "cross" in r["checked"]), ("native", lambda r: r["checked_native"]), ("llm yes", lambda r: r["llm"] == "yes"), ("v1", lambda r: r["v1_gate"])):
        Q = {tuple(list(r.values())[:2]) for r in R if f(r)}
        print(f"# {nm}: {len(Q)} pairs; finds {len(Q & hwn) / len(hwn):.3f} of the WordNet pairs")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path)
    ap.add_argument("--llm", type=Path)
    ap.add_argument("--v1", type=Path, required=True, help="published_pairs.tsv")
    ap.add_argument("--by", choices=["number", "word"], default="number")
    ap.add_argument("--llm-word", type=Path, help="verdicts per exact word")
    ap.add_argument("--evaluate", action="store_true")
    a = ap.parse_args()
    if a.evaluate:
        return evaluate(a)
    w, R = rows(a)
    a.out.mkdir(parents=True, exist_ok=False)
    kept = [r for r in R if r["checked"] or r["opposite"]]
    for name, Q in (("pairs.tsv", kept), ("candidates.tsv", R)):
        with open(a.out / name, "w", encoding="utf-8", newline="") as f:
            c = csv.DictWriter(f, list(R[0]), delimiter="\t", lineterminator="\n")
            c.writeheader()
            c.writerows(Q)
        assert (a.out / name).read_text(encoding="utf-8").isascii(), "only numbers and codes belong in the data"
    one, two, u = ("strong_a", "strong_b", "strong") if a.by == "number" else ("word_a", "word_b", "word")
    near10 = sorted(((r[x], r["order_" + x[-1]], r[y], r) for r in R for x, y in ((one, two), (two, one)) if r["order_" + x[-1]] <= TOP), key=lambda t: t[:2])
    assert len(near10) == TOP * len(w.keys)
    with open(a.out / "neighbours.tsv", "w", encoding="utf-8") as f:
        f.write(u + "\torder\tneighbour\tnear\tvec\tsignals\trelation\tchecked\tchecked_native\tuses\tneighbour_uses\n")
        for x, o, y, r in near10:
            f.write("\t".join(map(str, (x, o, y, r["near"], r["vec"], r["signals"], r["relation"], r["checked"], r["checked_native"], w.n[x], w.n[y]))) + "\n")
    cov = lambda Q: {x for r in Q for x in (r[one], r[two])}  # noqa: E731
    sim = [r for r in kept if r["relation"] == "similar"]
    nat = [r for r in sim if r["checked_native"]]
    cross = [r for r in sim if "cross" in r["checked"]]
    v1 = [r for r in R if r["v1_gate"]]
    for nm, Q in (("candidates", R), ("similar, checked", sim), ("similar, cross_signal", cross), ("similar, native", nat), ("opposites", [r for r in R if r["opposite"]]), ("in published_pairs", v1), ("in published_pairs and checked here", [r for r in v1 if r["checked"]])):
        print(f"{nm}: {len(Q)} pairs, {len(cov(Q))} words")
    c, n, o = cov(sim), cov(nat), cov(v1)
    for lo, hi in ((1, 1), (2, 4), (5, 9), (10, 10 ** 9)):
        W = [x for x in w.keys if lo <= w.n[x] <= hi]
        print(f"words used {lo}-{hi if hi < 99 else ''}: {len(W)}, checked {sum(x in c for x in W)}, native {sum(x in n for x in W)}, in published_pairs {sum(x in o for x in W)}")
    print("words", len(w.keys), collections.Counter(w.lang[x] for x in w.keys))


if __name__ == "__main__":
    main()

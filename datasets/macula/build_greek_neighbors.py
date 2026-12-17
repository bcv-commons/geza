"""Greek semantic neighbours: pairs of Greek New Testament lexemes (Strong's numbers) that are near in meaning, one column per signal.

    cd datasets && ../shoresh/.venv/bin/python -m macula.build_greek_neighbors --out DIR [--llm VERDICTS.tsv] [--calibrate]

The Greek counterpart of semantic-neighbors. Content words only (noun, verb, adjective, adverb; no names), every frequency.

Signals, each in a column of its own, so that a reader can leave any of them out:
  vec       GreBerta (bowphs/GreBerta): cosine of the two lexemes' mean vectors in context, over their New Testament occurrences
            (vector store greek_nt.npy), centred, the 3 strongest common directions removed. Given for every pair. vec_rank = the better of the two
            ranks (b among a's neighbours, a among b's).
  lxx       both translate the same Hebrew words in the Septuagint (MACULA Hebrew `greekstrong`): cosine of their tf-idf Hebrew profiles.
  hnt       both are translated by the same Hebrew words in two Hebrew New Testaments (hebrew-nt-bridge v0.4): the same measure.
  synoptic  one stands where the other stands in a parallel Gospel verse: number of such places.
  lexicon   Abbott-Smith, Manual Greek Lexicon of the New Testament (1922, public domain), names the two together under SYN. (1 / 0).
  gloss     their English glosses (MACULA Greek) share content words: cosine of tf-idf gloss profiles. FROM ENGLISH.
  llm       a language model's verdict (yes / no / unsure / opposite; empty: not asked). FROM A LANGUAGE MODEL.
Order (no English, no language model):
  near      vec + 0.3 x the higher of lxx and hnt (a value that rests on one occurrence counts 2/3). 0.3: best range 0.3-0.5 on Abbott-Smith's pairs.
  order_a   the place of b among all neighbours of a by near (1 = nearest); order_b = the place of a among the neighbours of b.
Marks, not signals:
  opposite  why the pair is an opposite: `lexicon` (Abbott-Smith: "opp. to"), `privative` (one is the other with the negative prefix), `llm`
  family    1 = the same word family (Abbott-Smith's derivations; nearness may come from the shared root)
No Louw-Nida / UBS domain, no Septuagint text under a share-alike licence (GLAUx), and not MACULA's Proximity.tsv.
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
import sys
import unicodedata as ud
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STORE = HERE / "data" / "vector-store"
BRIDGE = HERE / "data" / "releases-2026-12-03" / "hebrew-nt-bridge-v0.4" / "links"
SPINE = HERE / "macula-spine.db"
PARALLELS = ROOT / "resources" / "synoptic_parallels" / "parallels.tsv"
ABBOTT = Path.home() / "dev/make-tanakh-research/external/grammar-data/grc/abbott-smith/abbott-smith.tei.xml"
CONTENT = ("noun", "verb", "adj", "adv")
LINKS = ("kept", "edited", "part")                 # a link to the word itself, not to a wider phrase
TOP, PCS = 10, 3
STOP = set("the a an of to and in be is was were are been being for from with by on at as or not no his her its their this that these those he she it they them him "
           "you your i we us our who which what will would shall should may might let has have had having do did one ones thing things man men person people "
           "up out into upon over down off away forth so also very "
           "fellow beforehand without together self again greatly fully completely more most about like around above before after through having am own".split())


def gs(s):
    m = re.match(r"G?0*(\d+)", str(s or ""))
    return f"G{int(m.group(1)):04d}" if m else None


def accented(s):
    return ud.normalize("NFC", s).strip(" .,;·()")


def bare(s):
    return "".join(c for c in ud.normalize("NFD", s.lower()) if not ud.combining(c)).replace("ς", "σ").strip(" .,;·()")


class Words:
    def __init__(self):
        d = sqlite3.connect(f"file:{SPINE}?mode=ro", uri=True)
        self.rows = d.execute("SELECT key, book, chapter, verse, lemma, strong, gloss, text, class FROM macula_words WHERE lang='grc' ORDER BY key").fetchall()
        c = lambda: collections.defaultdict(collections.Counter)  # noqa: E731
        self.n, self.lemmas, self.cls, self.gloss, self.form = collections.Counter(), c(), c(), c(), c()
        for _k, _b, _c, _v, lem, s, g, t, cl in self.rows:
            s = gs(s)
            if not s:
                continue
            self.n[s] += 1
            self.lemmas[s][re.sub(r"\s*\(.*", "", lem)] += 1
            self.cls[s][cl] += 1
            self.gloss[s].update(w for w in re.findall(r"[a-z]+", re.sub(r"\[[^\]]*\]", " ", (g or "").lower())) if w not in STOP and len(w) > 1)
            for f in {accented(t), accented(t.lower())}:
                self.form[f][s] += 1
        self.pos = {s: c.most_common(1)[0][0] for s, c in self.cls.items()}
        self.lemma = {s: c.most_common(1)[0][0] for s, c in self.lemmas.items()}
        self.keys = sorted(s for s in self.n if self.pos[s] in CONTENT and not (self.lemma[s][:1] != self.lemma[s][:1].lower()))
        self.content = set(self.keys)


# Pairs the form rule takes for a negative prefix and that are not one (ἀνα- compounds, chance likeness), by the bare lemma that carries it
NOT_PRIVATIVE = set("αβυσσος αγωνια αναιρεω αναιρεσισ αλυσισ αναλυσισ αναπτω ανεκτος ανερχομαι ανευρισκω ανιστημι ανοικοδομεω ανομωσ ατομοσ".replace("ς", "σ").split())


def pair(a, b):
    return (a, b) if a < b else (b, a)


# ---------------------------------------------------------------- the signals
def vectors(w: Words):
    import pyarrow.parquet as pq
    ix = {k: i for i, k in enumerate(w.keys)}
    X = np.load(STORE / "greek_nt.npy").astype(np.float32)
    row = np.array([ix.get(gs(k[1:]) if k else None, -1) for k in pq.read_table(STORE / "greek_nt.parquet", columns=["key"])["key"].to_pylist()])
    A, n = np.zeros((len(w.keys), X.shape[1])), np.zeros(len(w.keys))
    q = row >= 0
    np.add.at(A, row[q], X[q])
    np.add.at(n, row[q], 1)
    assert n.min() > 0, "a content lexeme has no vector"
    A = A / n[:, None]
    A -= A.mean(0)
    vt = np.linalg.svd(A, full_matrices=False)[2][:PCS]
    A -= (A @ vt.T) @ vt
    A /= np.linalg.norm(A, axis=1, keepdims=True)
    sim = (A @ A.T).astype(np.float32)
    np.fill_diagonal(sim, -9)
    order = np.argsort(-sim, axis=1)
    rank = np.empty_like(order)
    np.put_along_axis(rank, order, np.arange(1, len(order) + 1)[None, :].repeat(len(order), 0), 1)
    return ix, sim, rank


def profile_pairs(C: dict, content: set):
    """{pair: (cosine of the tf-idf profiles, least support)}; C = {greek: Counter(renderings)}. Support = the fewer of the two words' occurrences
    that go to renderings both have."""
    C = {g: c for g, c in C.items() if g in content and c}
    df = collections.Counter(h for c in C.values() for h in c)
    V = {}
    for g, c in C.items():
        v = {h: math.log1p(n) * math.log(1 + len(C) / df[h]) for h, n in c.items()}
        z = math.sqrt(sum(x * x for x in v.values())) or 1.0
        V[g] = {h: x / z for h, x in v.items()}
    inv = collections.defaultdict(list)
    for g, v in V.items():
        for h, x in v.items():
            inv[h].append((g, x, C[g][h]))
    S, na, nb = collections.defaultdict(float), collections.Counter(), collections.Counter()
    for lst in inv.values():
        lst.sort()
        for i, (a, x, n) in enumerate(lst):
            for b, y, m in lst[i + 1:]:
                S[(a, b)] += x * y
                na[(a, b)] += n
                nb[(a, b)] += m
    return {p: (v, min(na[p], nb[p])) for p, v in S.items()}


def septuagint(w: Words):
    sys.path.insert(0, str(ROOT / "shoresh"))
    from macula import build_lxx_bridge_tiers as T
    forms = collections.Counter()
    words = T.hebrew_words(T._src(T.HBO_URL, "MACULA_HBO_TSV"), forms)
    to_nt = {g: t for g, t, *_ in T.greek_number_map(forms) if t}
    C = collections.defaultdict(collections.Counter)
    for h, gg in words.values():
        for g in dict.fromkeys(gg):
            C[f"G{to_nt.get(g, g):04d}"][h] += 1
    return profile_pairs(C, w.content)


def hebrew_nt(w: Words):
    import pyarrow.parquet as pq
    C = collections.defaultdict(collections.Counter)
    for ed in ("heb_scg", "heb_mod"):
        for r in pq.read_table(BRIDGE / f"{ed}.parquet", columns=["greek_strong", "hebrew_strong", "hebrew_class", "link"]).to_pylist():
            if r["link"] in LINKS and r["hebrew_class"] in CONTENT and r["hebrew_strong"] and r["greek_strong"]:
                C[gs(r["greek_strong"])][r["hebrew_strong"]] += 1
    return profile_pairs(C, w.content)


def english(w: Words):
    return profile_pairs(w.gloss, w.content)


def synoptic(w: Words):
    """In two parallel Gospel verses (high confidence), the content words one has and the other lacks; a pair counts where each side has exactly
    one such word of that class."""
    V = collections.defaultdict(list)
    for _k, b, c, v, _l, s, _g, _t, _cl in w.rows:
        s = gs(s)
        if b in ("MAT", "MRK", "LUK", "JHN") and s in w.content:
            V[f"{b} {c}:{v}"].append(s)
    out = collections.Counter()
    for r in csv.DictReader((x for x in open(PARALLELS, encoding="utf-8") if not x.startswith("#")), delimiter="\t"):
        if r["confidence"] != "high":
            continue
        a, b = set(V[r["ref_a"]]), set(V[r["ref_b"]])
        for cl in CONTENT:
            x, y = [s for s in a - b if w.pos[s] == cl], [s for s in b - a if w.pos[s] == cl]
            if len(x) == 1 and len(y) == 1:
                out[pair(x[0], y[0])] += 1
    return out


def abbott(w: Words, path: Path):
    """(synonym pairs, opposites, derivation links, counts) from the TEI text; only words that resolve to one Strong's number"""
    x = path.read_text(encoding="utf-8")
    exact, plain = collections.defaultdict(set), collections.defaultdict(set)
    for s, c in w.lemmas.items():
        for lem in c:
            exact[accented(lem)].add(s)
            plain[bare(lem)].add(s)

    def res(t, n=None):
        t = accented(re.sub(r"<[^>]+>", "", t))
        if not t or " " in t:
            return None
        for k in (exact.get(t), exact.get(t.lower())):
            if k and len(k) == 1:
                return next(iter(k))
        f = w.form.get(t) or w.form.get(t.lower())
        if f and f.most_common(1)[0][1] >= .9 * sum(f.values()):
            return f.most_common(1)[0][0]
        k = plain.get(bare(t))
        return next(iter(k)) if k and len(k) == 1 else gs(n)

    W = r'(?:<ref[^>]*>)?<foreign xml:lang="grc"(?: n="(G\d+)")?>([^<]*)</foreign>(?:</ref>)?'
    lead = re.compile(r"(?:\s|,|;|\(?q\.v\.\)?|v\.s\.|v\.|and|see|cf\.|\.|:|\(|\))*" + W)
    syn, opp, deriv, st = set(), set(), collections.defaultdict(set), collections.Counter()
    for head, body in re.findall(r'<entry n="([^"]+)"[^>]*>(.*?)</entry>', x, re.S):
        lem, _, num = head.partition("|")
        h = res(lem, num or None)
        if not h:
            st["entries not in the NT text or not resolved"] += 1
            continue
        for r in re.findall(r"<re>(.*?)</re>", body, re.S):
            if "SYN." not in r:
                continue
            st["SYN. notes"] += 1
            t, p = re.sub(r"^\s*</emph>\s*:?", "", r.split("SYN.", 1)[1]), 0
            while m := lead.match(t, p):
                p = m.end()
                q = res(m.group(2), m.group(1))
                if q and q != h:
                    syn.add(pair(h, q))
                elif not q:
                    st["SYN. words not resolved"] += 1
        for m in re.finditer(r"opp\. to\s+((?:" + W + r"(?:\s|,|and|or)*)+)", re.sub(r"<re>.*?</re>", "", body, flags=re.S)):
            for n, t in re.findall(W, m.group(1)):
                q = res(t, n or None)
                if q and q != h:
                    opp.add(pair(h, q))
                elif not q:
                    st["opp. words not resolved"] += 1
        for seg in re.findall(r'<seg type="derivation">(.*?)</seg>', body, re.S):
            for n, t in re.findall(W, re.split(r"\s=\s", seg)[0]):
                q = res(t, n or None)
                if q and q != h:
                    deriv[h].add(q)
    return {p for p in syn if set(p) <= w.content}, {p for p in opp if set(p) <= w.content}, deriv, st


def families(w: Words, deriv):
    """same_family(a, b): one derives from the other, or both from the same word (prefixes and particles do not count as a shared root)"""
    root = {h: {q for q in qs if w.pos.get(q) in CONTENT} for h, qs in deriv.items()}

    def same(a, b):
        ra, rb = root.get(a, set()), root.get(b, set())
        return a in rb or b in ra or bool(ra & rb)
    return same


def privatives(w: Words):
    """Pairs X / ἀ(ν)-X by form: the negative prefix before the whole of a same-class lemma (accents aside)."""
    by = collections.defaultdict(list)
    for s in w.keys:
        by[(bare(w.lemma[s]), w.pos[s])].append(s)
    out = set()
    for s in w.keys:
        t = bare(w.lemma[s])
        if t in NOT_PRIVATIVE:
            continue
        for pre in ("αν", "α"):
            base = t[len(pre):]
            if t.startswith(pre) and len(base) >= 4 and (base[0] in "αεηιουω") == (pre == "αν"):
                out |= {pair(s, q) for q in by.get((base, w.pos[s]), []) if q != s}
    return out


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(a):
    w = Words()
    ix, sim, rank = vectors(w)
    syn, opp, deriv, st = abbott(w, a.abbott)
    return w, ix, sim, rank, {"lxx": septuagint(w), "hnt": hebrew_nt(w), "gloss": english(w), "synoptic": synoptic(w)}, syn, opp, deriv, st


def calibrate(a):
    """Each signal by strength, against two things it does not read: the vectors (how often the pair stands among the 1% nearest) and the lexicon."""
    w, ix, sim, rank, S, syn, opp, deriv, st = load(a)
    fam = families(w, deriv)
    priv = privatives(w)
    print(dict(st), "SYN pairs", len(syn), "opposites", len(opp), "privative", len(priv), "derivations", sum(map(len, deriv.values())))
    print("privative sample", [(w.lemma[x], w.lemma[y]) for x, y in sorted(priv)[::max(1, len(priv) // 25)]])
    one = len(w.keys) // 100
    near = lambda p: min(rank[ix[p[0]], ix[p[1]]], rank[ix[p[1]], ix[p[0]]]) <= one  # noqa: E731
    synw = {x for p in syn for x in p}
    rare = lambda p: min(w.n[p[0]], w.n[p[1]]) < 10  # noqa: E731

    def line(name, P):
        if not P:
            return print(f"  {name:34} 0")
        in_lex = [p for p in P if p[0] in synw and p[1] in synw]
        print(f"  {name:34} {len(P):7} pairs, rare {sum(map(rare, P)) / len(P):.2f}, family {sum(fam(*p) for p in P) / len(P):.2f} | nearest 1% of vectors {sum(map(near, P)) / len(P):.3f}"
              f" (rare {np.mean([near(p) for p in P if rare(p)] or [0]):.3f}) | SYN. {sum(p in syn for p in P) / max(1, len(in_lex)):.3f} of {len(in_lex)}")
    rng = np.random.default_rng(1)
    k = w.keys
    line("random", list({pair(k[i], k[j]) for i, j in rng.integers(0, len(k), (20000, 2)) if i != j}))
    line("lexicon SYN.", sorted(syn))
    line("lexicon opposites", sorted(opp))
    line("privative", sorted(priv))
    for name in ("lxx", "hnt", "gloss"):
        for lo, hi in ((.1, .2), (.2, .3), (.3, .4), (.4, .5), (.5, .7), (.7, 1.01)):
            for s0, s1 in ((1, 1), (2, 3), (4, 10 ** 9)):
                line(f"{name} {lo}-{hi} support {s0}{'' if s0 == s1 else '+' if s1 > 99 else '-' + str(s1)}", [p for p, (v, n) in S[name].items() if lo <= v < hi and s0 <= n <= s1])
    for n in (1, 2, 3):
        line(f"synoptic {n}{'+' if n == 3 else ''}", [p for p, c in S["synoptic"].items() if c == n or (n == 3 and c > 3)])
    iu = np.triu_indices(len(k), 1)
    v = sim[iu]
    r = np.minimum(rank, rank.T)[iu]
    both = np.maximum(rank, rank.T)[iu]
    strong = {n: {p for p, (x, c) in S[n].items() if x >= .3} for n in ("lxx", "hnt")}
    cov = {n: {x for p in S[n] for x in p} for n in ("lxx", "hnt")}
    for name, q in [(f"rank {x}-{y}", (r >= x) & (r <= y)) for x, y in ((1, 1), (2, 3), (4, 5), (6, 10), (11, 20))] + [(f"cos {x:.1f}-{x + .1:.1f}", (r <= 10) & (v >= x) & (v < x + .1)) for x in (.1, .2, .3, .4, .5, .6, .7)] + [("both ranks <= 5", both <= 5)]:
        P = [(k[i], k[j]) for i, j in zip(iu[0][q], iu[1][q])]
        t = " ".join(f"{n}>=.3 {np.mean([p in strong[n] for p in P if p[0] in cov[n] and p[1] in cov[n]] or [0]):.3f}" for n in strong)
        tr = " ".join(f"{n} {np.mean([p in strong[n] for p in P if rare(p) and p[0] in cov[n] and p[1] in cov[n]] or [0]):.3f}" for n in strong)
        print(f"  vec {name:16} {len(P):7} pairs, rare {np.mean([rare(p) for p in P] or [0]):.2f}, family {np.mean([fam(*p) for p in P] or [0]):.2f} | {t} | rare: {tr} | SYN. {sum(p in syn for p in P)}")


# From which strength a signal counts (set on --calibrate, then once more after reading 170 random pairs: README, "How the check was set")
def counts(name, v, n, cos):
    """v = the signal's value, n = its support (vec: the better rank), cos = the pair's vec"""
    if name == "vec":
        return v >= .30 and n <= TOP
    if name in ("lxx", "hnt"):
        return v >= .40 and n >= 2 or v >= .50 and cos >= .20       # one occurrence only: with some backing from the vectors
    if name == "gloss":
        return v >= .30 and (n >= 2 or cos >= .20)
    if name == "synoptic":
        return v >= 2
    return v >= 1


# Signals that share a source count as one voice: both Hebrew columns go through Hebrew lexemes
VOICE = {"vec": "vectors", "lxx": "hebrew", "hnt": "hebrew", "synoptic": "gospels", "lexicon": "lexicon", "gloss": "english", "llm": "llm"}
NATIVE = {"vectors", "hebrew", "gospels", "lexicon"}


def order(w, ix, sim, S):
    heb = np.zeros_like(sim)
    for n in ("lxx", "hnt"):
        for (x, y), (v, c) in S[n].items():
            i, j = ix[x], ix[y]
            heb[i, j] = heb[j, i] = max(heb[i, j], v * min(1, (c + 1) / 3))
    near = sim + .3 * heb
    o = np.argsort(-near, axis=1, kind="stable")
    place = np.empty_like(o)
    np.put_along_axis(place, o, np.arange(1, len(o) + 1)[None, :].repeat(len(o), 0), 1)
    return near, place


def rows(a):
    w, ix, sim, rank, S, syn, opp, deriv, st = load(a)
    near, place = order(w, ix, sim, S)
    fam, priv = families(w, deriv), privatives(w)
    llm = {}
    if a.llm:
        llm = {pair(r["strong_a"], r["strong_b"]): r["verdict"] for r in csv.DictReader((x for x in open(a.llm, encoding="utf-8") if not x.startswith("#")), delimiter="\t")}
    k = w.keys
    best = np.minimum(rank, rank.T)
    pool = {(k[i], k[j]) for i, j in zip(*np.where(np.triu(best <= TOP, 1)))}
    pool |= {(k[i], k[j]) for i, j in zip(*np.where(np.triu(np.minimum(place, place.T) <= TOP, 1)))}
    pool |= {p for n in ("lxx", "hnt", "gloss") for p, (v, c) in S[n].items() if counts(n, v, c, float(sim[ix[p[0]], ix[p[1]]]))}
    pool |= set(S["synoptic"]) | syn | opp | priv | set(llm)
    out = []
    for p in sorted(pool):
        x, y = p
        i, j = ix[x], ix[y]
        r = {"strong_a": x, "strong_b": y, "class_a": w.pos[x], "class_b": w.pos[y], "uses_a": w.n[x], "uses_b": w.n[y],
             "near": round(float(near[i, j]), 3), "order_a": int(place[i, j]), "order_b": int(place[j, i]),
             "vec": round(float(sim[i, j]), 3), "vec_rank": int(best[i, j])}
        cos = float(sim[i, j])
        sig = ["vec"] if counts("vec", cos, best[i, j], cos) else []
        for n in ("lxx", "hnt", "gloss"):
            v, c = S[n].get(p, (0.0, 0))
            r[n], r[n + "_support"] = round(v, 3), c
            if counts(n, v, c, cos):
                sig.append(n)
        r["synoptic"], r["lexicon"] = S["synoptic"].get(p, 0), int(p in syn)
        sig += [n for n in ("synoptic", "lexicon") if counts(n, r[n], 0, cos)]
        r["llm"] = llm.get(p, "")
        sig += ["llm"] if r["llm"] == "yes" else []
        r["opposite"] = "+".join(n for n, q in (("lexicon", p in opp), ("privative", p in priv), ("llm", r["llm"] == "opposite")) if q)
        r["family"] = int(fam(x, y))
        r["signals"] = "+".join(sig)
        voices = {VOICE[n] for n in sig}
        r["voices"], r["voices_native"] = len(voices), len(voices & NATIVE)
        r["checked"] = "+".join(n for n, q in (("cross_signal", len(voices - {"llm"}) >= 2), ("lexicon", r["lexicon"]), ("llm", r["llm"] == "yes")) if q)
        contrast = r["opposite"] and not (r["lexicon"] and r["opposite"] != "llm")      # the lexicon has three pairs both ways: similar
        r["relation"] = "opposite" if contrast else "similar" if r["checked"] else ""
        r["checked_native"] = int(len(voices & NATIVE) >= 2 or bool(r["lexicon"]))
        out.append(r)
    return w, out, st


def evaluate(a):
    """Each check scored on a signal it does not use, beside random pairs of the same word classes and frequencies."""
    w, R, _ = rows(a)
    _, ix, sim, rank, S, syn, opp, _, _ = load(a)
    rng = np.random.default_rng(7)
    band = lambda s: (w.pos[s], min(6, int(math.log2(w.n[s]))))  # noqa: E731
    by = collections.defaultdict(list)
    for s in w.keys:
        by[band(s)].append(s)
    one = len(w.keys) // 100
    tests = {"vectors": (lambda p: min(rank[ix[p[0]], ix[p[1]]], rank[ix[p[1]], ix[p[0]]]) <= one, None),
             "hebrew": (lambda p: any(S[n].get(p, (0, 0))[0] >= .3 for n in ("lxx", "hnt")), {x for n in ("lxx", "hnt") for p in S[n] for x in p}),
             "english": (lambda p: S["gloss"].get(p, (0, 0))[0] >= .3, {x for p in S["gloss"] for x in p}),
             "lexicon": (lambda p: p in syn, {x for p in syn for x in p})}
    V = {pair(r["strong_a"], r["strong_b"]): {VOICE[n] for n in r["signals"].split("+") if n} for r in R if not r["opposite"]}
    out = []
    for t, (hit, cov) in tests.items():
        others = [v for v in ("vectors", "hebrew", "english") if v != t]
        gates = {"only " + v: (lambda q, v=v: q - {t, "lexicon", "gospels", "llm"} == {v}) for v in others}
        gates[" + ".join(others)] = lambda q: q - {t, "lexicon", "gospels", "llm"} == set(others)
        if t == "lexicon":
            gates = {g: f for g, f in gates.items() if g.startswith("only")}
            gates |= {f"{x} + {y}": (lambda q, x=x, y=y: q - {"lexicon", "gospels", "llm"} == {x, y}) for x, y in (("vectors", "hebrew"), ("vectors", "english"), ("hebrew", "english"))}
            gates["all three"] = lambda q: {"vectors", "hebrew", "english"} <= q
        for g, f in gates.items():
            for nm, rare in (("all", None), ("rarer word < 10", True), ("both >= 10", False)):
                P = [p for p, q in V.items() if f(q) and (cov is None or (p[0] in cov and p[1] in cov)) and (rare is None or (min(w.n[p[0]], w.n[p[1]]) < 10) == rare)]
                if not P:
                    continue
                Z = [pair(x, by[band(y)][rng.integers(len(by[band(y)]))]) for x, y in P for _ in range(5)]
                Z = [p for p in Z if p[0] != p[1] and (cov is None or (p[0] in cov and p[1] in cov))]
                out.append({"held_out": t, "pair_found_by": g, "words": nm, "pairs": len(P), "share": round(sum(map(hit, P)) / len(P), 3), "random": round(sum(map(hit, Z)) / max(1, len(Z)), 4)})
    print("held_out\tpair_found_by\twords\tpairs\tshare\trandom")
    for r in out:
        print(*r.values(), sep="\t")
    q = {p: v - {"lexicon", "llm"} for p, v in V.items()}
    for nm, P in (("all", syn), ("rarer word < 10", [p for p in syn if min(w.n[p[0]], w.n[p[1]]) < 10]), ("rarer word < 3", [p for p in syn if min(w.n[p[0]], w.n[p[1]]) < 3])):
        P = [p for p in P if p not in opp]
        print(f"# Abbott-Smith SYN. pairs, {nm}: {len(P)}; one voice or more {sum(bool(q.get(p)) for p in P) / len(P):.3f}; two or more {sum(len(q.get(p, ())) >= 2 for p in P) / len(P):.3f}; "
              f"two without English {sum(len(q.get(p, set()) & NATIVE) >= 2 for p in P) / len(P):.3f}; vec_rank <= 10 {sum(min(rank[ix[x], ix[y]], rank[ix[y], ix[x]]) <= 10 for x, y in P) / len(P):.3f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path)
    ap.add_argument("--abbott", type=Path, default=ABBOTT)
    ap.add_argument("--llm", type=Path)
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--evaluate", action="store_true")
    a = ap.parse_args()
    if a.evaluate:
        return evaluate(a)
    if a.calibrate:
        return calibrate(a)
    w, R, st = rows(a)
    a.out.mkdir(parents=True, exist_ok=False)
    kept = [r for r in R if r["checked"] or r["opposite"]]
    for name, Q in (("pairs.tsv", kept), ("candidates.tsv", R)):
        with open(a.out / name, "w", encoding="utf-8", newline="") as f:
            c = csv.DictWriter(f, list(R[0]), delimiter="\t", lineterminator="\n")
            c.writeheader()
            c.writerows(Q)
        assert (a.out / name).read_text(encoding="utf-8").isascii(), "only numbers and codes belong in the data"
    near10 = [(r[x], r["order_" + x[-1]], r[y], r) for r in R for x, y in (("strong_a", "strong_b"), ("strong_b", "strong_a")) if r["order_" + x[-1]] <= TOP]
    near10.sort(key=lambda t: t[:2])
    assert len(near10) == TOP * len(w.keys)
    with open(a.out / "neighbours.tsv", "w", encoding="utf-8") as f:
        f.write("strong\torder\tneighbour\tnear\tvec\tsignals\trelation\tchecked\tchecked_native\tuses\tneighbour_uses\n")
        for x, o, y, r in near10:
            f.write("\t".join(map(str, (x, o, y, r["near"], r["vec"], r["signals"], r["relation"], r["checked"], r["checked_native"], w.n[x], w.n[y]))) + "\n")
    for lo, hi in ((1, 1), (2, 4), (5, 9), (10, 10 ** 9)):
        W = [x for x in w.keys if lo <= w.n[x] <= hi]
        c, n = ({x for r in Q for x in (r["strong_a"], r["strong_b"])} for Q in ([r for r in kept if r["relation"] == "similar"], [r for r in kept if r["checked_native"] and r["relation"] == "similar"]))
        print(f"words used {lo}-{hi if hi < 99 else ''}: {len(W)}, in a checked pair {sum(x in c for x in W)}, without English {sum(x in n for x in W)}")
    low = lambda r, k: min(r["uses_a"], r["uses_b"]) < k  # noqa: E731
    cov = lambda Q, k: len({x for r in Q for x in (r["strong_a"], r["strong_b"]) if w.n[x] < k})  # noqa: E731
    sim = [r for r in kept if r["relation"] == "similar"]
    nat = [r for r in sim if r["checked_native"]]
    for nm, Q in (("candidates", R), ("pairs.tsv", kept), ("similar, checked", sim), ("similar, checked without English or LLM", nat), ("opposites", [r for r in R if r["opposite"]])):
        print(f"{nm}: {len(Q)} pairs, {sum(low(r, 10) for r in Q)} with a word under 10 uses; words {cov(Q, 10 ** 9)}, under 10 uses {cov(Q, 10)}, under 3 {cov(Q, 3)}")
    print("content words", len(w.keys), "under 10", sum(w.n[x] < 10 for x in w.keys), "under 3", sum(w.n[x] < 3 for x in w.keys), "|", dict(st))

if __name__ == "__main__":
    main()

"""GLAUx's heads turned into the numbered trees' way, with how each head was found; and the rule's figure on the New Testament.

GLAUx draws a tree in another way than the numbered trees: a preposition leads its noun, a subordinating word leads its clause, a joining
word leads what it joins, and a word that is left out is supplied as a node. The rule turns these (the noun leads and the preposition hangs
on it; the first joined part leads, the others hang on it, a joining word on the part after it; a supplied word's place is taken by its
predicate, else its subject; a word GLAUx leaves outside the tree hangs on the sentence's verb), and says for every word how its head was
found (HOW, table 37 of the registry).

The figure: GLAUx also has the New Testament (documents 0031-*, nearly all analysed by hand), and internal-docs/glaux-macula-nt-2026-11-22
pairs its words with MACULA's. measure() compares the rule's head with field 76 of the Greek tree for every kind of case (a cell: how the
head was found x GLAUx's own tie), and counts apart the words whose two heads differ only because the two sources cut sentences
differently or because one text lacks the word. A release writes a head as a fact only for the cells at LINE or better (lashon, 2026-12-23).
It is not bent toward MACULA where the two read a sentence differently (a noun on the participle that says something of it; a "for" at the
head of a sentence): a figure won by copying one source's habits would not carry over to another text.
"""
from __future__ import annotations

import collections
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
NT = ROOT / "shoresh" / "lxx" / "data" / "glaux-nt-b077d8f6ff42"
CROSSWALK = ROOT / "internal-docs" / "glaux-macula-nt-2026-11-22" / "out" / "crosswalk.tsv"
LINE, LEAST = 0.9, 50                                       # a cell counts as settled at this share of same heads, measured on at least so many words
HOW = {"kept": 1, "prep, itself": 2, "prep, what it introduces": 3, "prep, beside": 4, "sub, itself": 5, "sub, what it introduces": 6, "sub, beside": 7,
       "joined, the joining word": 8, "joined, first": 9, "joined, later": 10, "joined, shared": 11, "supplied, what it introduces": 12,
       "supplied, beside": 13, "outside the tree, on the sentence's verb": 14}
ATTR = re.compile(r'([\w:]+)="([^"]*)"')
base = lambda r: r[:-3] if r.endswith("_CO") else r         # noqa: E731


def read(files) -> tuple:
    """GLAUx's files -> {token id: its row}, the ids in the text's order, {sentence: 'manual' or 'auto'}"""
    tok, order, analysis = {}, [], {}
    for f in files:
        s = None
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                if "<sentence " in line:
                    a = dict(ATTR.findall(line))
                    s = a["struct_id"]
                    analysis[s] = a.get("analysis", "")
                elif "<word " in line:
                    a = dict(ATTR.findall(line))
                    i, tag = int(a["id"]), a.get("postag") or "u"
                    ell = bool(a.get("artificial"))             # a word GLAUx supplies (a verb left out); its class letter z alone is also on a few real words
                    tok[i] = dict(id=i, form=a.get("form", ""), head=int(a.get("head") or 0), rel=a.get("relation") or "", tag=tag, n=len(order), sent=s,
                                  ell=ell, word=tag[:1] != "u" and not ell)
                    order.append(i)
    return tok, order, analysis


def turn(tok: dict, order: list, is_word=None) -> dict:
    """{word id: (the word it hangs on in the numbered trees' way or 0, how)} for every token that is a word. is_word: a narrower test of what counts
    as a word of the text (a head that is none is climbed over)."""
    word = is_word or (lambda i: tok[i]["word"])
    kids = collections.defaultdict(list)
    for i in order:
        if tok[i]["head"] in tok:
            kids[tok[i]["head"]].append(i)

    def members(c):
        return [k for k in kids[c] if tok[k]["rel"].endswith("_CO")] if base(tok[c]["rel"]) == "COORD" else []

    def usable(k):
        return tok[k]["word"] or tok[k]["ell"] or bool(members(k))

    def content(p):
        t = tok[p]
        if base(t["rel"]) in ("AuxP", "AuxC") and not t["ell"]:
            c = [k for k in kids[p] if (not tok[k]["rel"].startswith("Aux") or base(tok[k]["rel"]) in ("AuxP", "AuxC")) and usable(k)]
            c = [k for k in c if tok[k]["tag"][:1] != "l"] or c     # "the (ones) in the heavens": the article hangs on the preposition in GLAUx; the noun is what is introduced
            return c[0] if c else None
        if t["ell"]:
            c = [k for k in kids[p] if usable(k) and not tok[k]["rel"].startswith("Aux")] or [k for k in kids[p] if usable(k)]
            for want in ("PNOM", "SBJ", "OBJ"):
                for k in c:
                    if base(tok[k]["rel"]) == want:
                        return k
            return c[0] if c else None
        return None

    def kind(p):
        t = tok[p]
        return "supplied" if t["ell"] else "prep" if base(t["rel"]) == "AuxP" else "sub" if base(t["rel"]) == "AuxC" else "joined"

    def rep(x, d=0):                                        # the word that stands for x as a unit
        if d > 60:
            return x
        m = members(x)
        if m:
            return rep(m[0], d + 1)
        c = content(x)
        return rep(c, d + 1) if c is not None else x

    tops = collections.defaultdict(list)                    # sentence -> the nodes without a head that are a clause's verb, or joined clauses
    for i in order:
        if tok[i]["head"] not in tok and (base(tok[i]["rel"]) == "PRED" or (base(tok[i]["rel"]) == "COORD" and any(base(tok[k]["rel"]) == "PRED" for k in members(i)))):
            tops[tok[i]["sent"]].append(i)

    def place(x, d=0):                                      # (where x as a unit hangs, how)
        p = tok[x]["head"]
        if p not in tok and d == 0 and base(tok[x]["rel"]) not in ("PRED", "COORD") and tok[x]["word"]:
            # a word GLAUx leaves outside the tree (a call, "behold", "amen"): on the sentence's verb, the next one after it, else the last before it
            c = [t for t in tops[tok[x]["sent"]] if t != x]
            after = [t for t in c if tok[t]["n"] > tok[x]["n"]]
            if c:
                return rep(after[0] if after else c[-1]), "outside the tree, on the sentence's verb"
        if p not in tok or d > 60:
            return 0, "kept"
        m = members(p)
        if m:
            if x in m:
                if x == m[0]:
                    return place(p, d + 1)[0], "joined, first"
                return rep(m[0]), "joined, later"
            if tok[x]["rel"] == "AuxY":
                after = [k for k in m if tok[k]["n"] > tok[x]["n"]]
                return rep(after[0] if after else m[0]), "joined, the joining word"
            return rep(m[0]), "joined, shared"
        if content(p) == x:
            return place(p, d + 1)[0], kind(p) + ", what it introduces"
        r = rep(p)
        return r, ("kept" if r == p else kind(p) + ", beside")

    def head(x):
        m = members(x)
        if m:
            after = [k for k in m if tok[k]["n"] > tok[x]["n"]]
            return rep(after[0] if after else m[0]), "joined, the joining word"
        c = content(x)
        if c is not None:
            return rep(c), kind(x) + ", itself"
        return place(x)

    out = {}
    for x in order:
        if not word(x):
            continue
        h, how = head(x)
        n = 0
        while h and not word(h) and n < 60:
            h, n = head(h)[0], n + 1
        out[x] = ((h if h and word(h) and h != x else 0), how)
    return out


def word_kind(t: dict) -> str:
    """what of a word the role table looks at beside how and tie: its class letter and its case letter in GLAUx's code (an object in the dative is a receiver)"""
    return t["tag"][:1] + t["tag"][7:8]


def measure(trees: Path) -> dict:
    """The rule on GLAUx's New Testament against the Greek tree (trees: bcv-commons/numbered-trees v0.4 or later).
    -> cells {(how, tie): [words, same head]} without the cut cases; roles {(how, tie, word kind): Counter of (field 84, field 85)} over the words with the
    same head; totals; rows (glaux id, MACULA id, how, tie, result) for a closer look"""
    import pyarrow.parquet as pq
    tok, order, analysis = read(sorted(NT.glob("0031-*.xml")))
    got_ = turn(tok, order)
    g2m = {}
    with open(CROSSWALK, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["glaux_id"] and r["macula_id"] and r["kind"] not in ("glaux_only", "macula_only"):
                g2m[int(r["glaux_id"])] = int("2" + r["macula_id"])
    m2g = {m: g for g, m in g2m.items()}
    W = {w["1"]: w for w in pq.read_table(trees / "greek-nt" / "words.parquet", columns=["1", "2", "76", "84", "85"]).to_pylist()}
    cells, roles, tot, rows = collections.defaultdict(lambda: [0, 0]), collections.defaultdict(collections.Counter), collections.Counter(), []
    asis = 0
    for g, m in g2m.items():
        if g not in tok or m not in W:
            continue
        h, how = got_[g]
        want = W[m]["76"]
        got = g2m.get(h, -1) if h else 0
        wg = m2g.get(want)
        own = tok[g]["head"]
        n = 0
        while own in tok and not tok[own]["word"] and n < 60:
            own, n = tok[own]["head"], n + 1
        asis += (g2m.get(own, -1) if own in tok else 0) == want
        if got == want:
            res = "same"
        elif (want and (wg not in tok or tok[wg]["sent"] != tok[g]["sent"])) or got == -1 or (got and W[got]["2"] != W[m]["2"]):
            res = "cut"
        elif not got or not want:
            res = "top"
        else:
            res = "other"
        tot[res] += 1
        tot[("hand " if analysis[tok[g]["sent"]] == "manual" else "machine ") + res] += 1
        rows.append((g, m, how, tok[g]["rel"], res, h, wg))
        if res != "cut":
            c = cells[how, tok[g]["rel"]]
            c[0] += 1
            c[1] += res == "same"
        if res == "same" and want:
            roles[how, tok[g]["rel"], word_kind(tok[g])][W[m]["84"], W[m]["85"]] += 1
    tot["GLAUx's head as it stands"] = asis
    return {"cells": dict(cells), "roles": dict(roles), "totals": dict(tot), "rows": rows, "tok": tok, "order": order}


def settled(cells: dict) -> dict:
    """{(how, tie): share of same heads in thousandths} for the measured cells (LEAST words or more); a cell is settled at LINE or better"""
    return {k: round(1000 * same / n) for k, (n, same) in cells.items() if n >= LEAST}


def role_table(roles: dict) -> dict:
    """{(how, tie, word kind): (field 84, field 85, share in thousandths)}: the role and relation MACULA's tree mostly gives such a word, where LEAST
    words or more with the same head were seen"""
    out = {}
    for k, c in roles.items():
        n = sum(c.values())
        if n >= LEAST:
            (r, rel), top = c.most_common(1)[0]
            out[k] = (r, rel, round(1000 * top / n))
    return out

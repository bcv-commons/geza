"""Measure a rule that turns GLAUx's heads into the numbered trees' way, on the New Testament, against MACULA's Greek tree. Writes nothing.

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.measure_glaux_heads TREES     (TREES: bcv-commons/numbered-trees v0.4 or later)

GLAUx draws a tree in another way than the numbered trees: a preposition leads its noun, a subordinating word leads its clause, a joining word
leads what it joins, and a word that is left out is supplied as a node. The rule turns these (the noun leads and the preposition hangs on
it; the first joined part leads, the others hang on it, a joining word on the part after it; a supplied word's place is taken by its
predicate, else its subject), and says for every word how its head was found. GLAUx also has the New Testament (documents 0031-*, nearly all
analysed by hand), and internal-docs/glaux-macula-nt-2026-11-22 pairs its words with MACULA's: so the rule's head can be compared with field
76 of the Greek tree, by how it was found and by GLAUx's own tie. Words whose two heads differ only because the two sources cut sentences
differently, or because one text lacks the word, are counted apart.

Figures of 2026-12-23 (numbered-trees v0.4): GLAUx's head as it stands 56.8 %; this rule 88.2 %, without the cut cases 90.3 %.
The rule is not yet used by any release: the Septuagint's field 76 waits for it (release_septuagint_numbered_trees.py).
"""
import sys, re, glob, csv, collections
from pathlib import Path
import pyarrow.parquet as pq
ROOT, TREES = str(Path(__file__).resolve().parents[2]), sys.argv[1]
ATTR = re.compile(r'([\w:]+)="([^"]*)"')
tok, order, analysis = {}, [], {}
for f in sorted(glob.glob(ROOT + "/shoresh/lxx/data/glaux-nt-b077d8f6ff42/0031-*.xml")):
    s = None
    for line in open(f, encoding="utf-8"):
        if "<sentence " in line:
            a = dict(ATTR.findall(line)); s = a["struct_id"]; analysis[s] = a.get("analysis", "")
        elif "<word " in line:
            a = dict(ATTR.findall(line)); i = int(a["id"]); tag = a.get("postag") or "u"
            ell = bool(a.get("artificial")) or tag[:1] == "z"
            tok[i] = dict(id=i, form=a.get("form", ""), head=int(a.get("head") or 0), rel=a.get("relation") or "", tag=tag, n=len(order), sent=s, ell=ell, word=tag[:1] != "u" and not ell)
            order.append(i)
kids = collections.defaultdict(list)
for i in order:
    if tok[i]["head"] in tok: kids[tok[i]["head"]].append(i)
base = lambda r: r[:-3] if r.endswith("_CO") else r
def members(c):
    return [k for k in kids[c] if tok[k]["rel"].endswith("_CO")] if base(tok[c]["rel"]) == "COORD" else []
def usable(k): return tok[k]["word"] or tok[k]["ell"] or bool(members(k))
def content(p):
    t = tok[p]
    if base(t["rel"]) in ("AuxP", "AuxC") and not t["ell"]:
        c = [k for k in kids[p] if (not tok[k]["rel"].startswith("Aux") or base(tok[k]["rel"]) in ("AuxP", "AuxC")) and usable(k)]
        return c[0] if c else None
    if t["ell"]:
        c = [k for k in kids[p] if usable(k) and not tok[k]["rel"].startswith("Aux")] or [k for k in kids[p] if usable(k)]
        for want in ("PNOM", "SBJ", "OBJ"):
            for k in c:
                if base(tok[k]["rel"]) == want: return k
        return c[0] if c else None
    return None
def kind(p):
    t = tok[p]
    return "supplied" if t["ell"] else "prep" if base(t["rel"]) == "AuxP" else "sub" if base(t["rel"]) == "AuxC" else "joined"
def rep(x, d=0):
    if d > 60: return x
    m = members(x)
    if m: return rep(m[0], d + 1)
    c = content(x)
    return rep(c, d + 1) if c is not None else x
def place(x, d=0):                   # (where x as a unit hangs, how)
    p = tok[x]["head"]
    if p not in tok or d > 60: return 0, "kept"
    m = members(p)
    if m:
        if x in m:
            if x == m[0]:
                h, how = place(p, d + 1); return h, "joined, first"
            return rep(m[0]), "joined, later"
        if tok[x]["rel"] == "AuxY":
            after = [k for k in m if tok[k]["n"] > tok[x]["n"]]
            return rep(after[0] if after else m[0]), "joined, the joining word"
        return rep(m[0]), "joined, shared"
    if content(p) == x:
        h, how = place(p, d + 1); return h, kind(p) + ", what it introduces"
    r = rep(p)
    return r, ("kept" if r == p else kind(p) + ", beside")
def head(x):
    m = members(x)
    if m:
        after = [k for k in m if tok[k]["n"] > tok[x]["n"]]
        return rep(after[0] if after else m[0]), "joined, the joining word"
    c = content(x)
    if c is not None: return rep(c), kind(x) + ", itself"
    return place(x)
def final(x):
    h, how = head(x); n = 0
    while h and not tok[h]["word"] and n < 60:
        h, n = head(h)[0], n + 1
    return (h if h and tok[h]["word"] and h != x else 0), how
g2m = {}
for r in csv.DictReader(open(ROOT + "/internal-docs/glaux-macula-nt-2026-11-22/out/crosswalk.tsv", encoding="utf-8"), delimiter="\t"):
    if r["glaux_id"] and r["macula_id"] and r["kind"] not in ("glaux_only", "macula_only"): g2m[int(r["glaux_id"])] = int("2" + r["macula_id"])
m2g = {m: g for g, m in g2m.items()}
W = {w["1"]: w for w in pq.read_table(TREES + "/greek-nt/words.parquet").to_pylist()}
tab = collections.Counter(); tot = collections.Counter()
for g, m in g2m.items():
    if g not in tok or m not in W: continue
    h, how = final(g); want = W[m]["76"]; got = g2m.get(h, -1) if h else 0
    wg = m2g.get(want)
    if got == want: res = "same"
    elif (want and (wg not in tok or tok[wg]["sent"] != tok[g]["sent"])) or got == -1 or (got and W[got]["2"] != W[m]["2"]) or (not want and not got): res = "cut"
    elif not got or not want: res = "top"
    else: res = "other"
    tab[how, base(tok[g]["rel"]) + ("_CO" if tok[g]["rel"].endswith("_CO") else ""), res] += 1; tot[res] += 1; tot["hand " + res if analysis[tok[g]["sent"]] == "manual" else "machine " + res] += 1
n = sum(tot[r] for r in ("same", "cut", "top", "other"))
print(f"words {n}: same {tot['same']} ({tot['same'] / n:.4f}); differ by the sentence cut or a word only one text has {tot['cut']}; one of the two has no head {tot['top']}; another head {tot['other']}")
print(f"without the cut cases: {tot['same'] / (n - tot['cut']):.4f} | machine-analysed sentences: {tot['machine same']} of {tot['machine same'] + tot['machine top'] + tot['machine other']}")
hows = collections.Counter(); 
for (how, rel, res), k in tab.items():
    if res != "cut": hows[how, res == "same"] += k
print("by how:"); [print(f"  {how:32s} {hows[how, True] + hows[how, False]:7d} {hows[how, True] / (hows[how, True] + hows[how, False]):.3f}") for how in sorted({h for h, _ in hows}, key=lambda h: -(hows[h, True] + hows[h, False]))]
cells = collections.Counter()
for (how, rel, res), k in tab.items():
    if res != "cut": cells[how, rel, res == "same"] += k
rows = sorted({(h, r) for h, r, _ in cells}, key=lambda c: -(cells[c + (True,)] + cells[c + (False,)]))
print("by how and GLAUx's tie (cells of 300 words or more):")
for c in rows:
    k = cells[c + (True,)] + cells[c + (False,)]
    if k >= 300: print(f"  {c[0]:32s} {c[1]:10s} {k:7d} {cells[c + (True,)] / k:.3f}")
for th in (0.9, 0.85, 0.8):
    keep = [c for c in rows if cells[c + (True,)] / (cells[c + (True,)] + cells[c + (False,)]) >= th and cells[c + (True,)] + cells[c + (False,)] >= 50]
    a = sum(cells[c + (True,)] for c in keep); b = sum(cells[c + (True,)] + cells[c + (False,)] for c in keep)
    print(f"cells at {th} or better: {b} words ({b / (n - tot['cut']):.3f} of all), same head in {a / b:.4f}")

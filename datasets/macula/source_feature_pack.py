"""lashon's delivery, Part 1 (not TBTA): the source-feature pack (lashon plan draft 10, section 3a, items 1-4).

1. The vocabulary of source conditions: research's rule-language paths (clause.*, constituent.*, unsaid.*, pair.*, grc.*, and
   speech.* from the addressee layers), each with its release, revision, table and column, its values, its coverage and its
   basis (given / derived / model / linked ...), per route. Rebuilt on today's pins (the old one: tbta-line/formal/build_vocab.py
   on hebrew-nt-analysis v0.18).
2. The Greek New Testament as a route of its own (`grc`): the same paths read from the Greek layers, in the scheme's own values
   (clause-scheme.toml maps the layers' codes to the scheme's terms, as rule D9 does on the Tanakh), written as three tables:
   grc/clauses.parquet (one row per Greek layout line, `clause` = cl:grc:<the line's first word>), grc/constituents.parquet
   (one row per constituent of argument-roles, plus the verb), grc/words.parquet (MACULA Greek's own grammar per word).
   pair.* on the Greek route is noun-relations' greek-nt table as published (pinned, not copied).
3. For every path and route: filled or empty, and why (routes.tsv).
4. The pins of the class table (source-lexeme-classes 0.2) and of the display data (spine release, hebrew-nt-source).

    cd datasets && ../shoresh/.venv/bin/python -I -m macula.source_feature_pack --out macula/data/lashon-delivery-2026-12/part1

Reads only geza's released tables (local copies whose SHA256SUMS equal the hub's at the pinned revision) and the MACULA spine and
trees. No TBTA input; no target-language text.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sqlite3
import subprocess
import tomllib
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
D = HERE / "data"
R10, R14 = D / "releases-2026-12-10", D / "releases-2026-12-14b"
REL = {  # name: (version, hub revision, local folder)
    "hebrew-nt-analysis": ("v0.22", "3e590b30", R10 / "hebrew-nt-analysis-v0.22"),
    "tanakh-clause-scheme": ("v0.5", "9ade3f46", D / "releases-2026-12-02/tanakh-clause-scheme-v0.5"),
    "tanakh-analysis": ("v0.4", "0d98191d", D / "releases-2026-12-08/tanakh-analysis-v0.4-final"),
    "clause-columns": ("v1.7", "1b3be623", R10 / "clause-columns-v1.7"),
    "clause-extras": ("v0.3", "6ef30852", R10 / "clause-extras-v0.3"),
    "time-aspect": ("v0.5", "0a2bb82a", R10 / "time-aspect-v0.5"),
    "clause-connectives": ("v0.4", "fc73851e", R10 / "clause-connectives-v0.4"),
    "argument-roles": ("v0.6", "3c3a974a", R10 / "argument-roles-v0.6"),
    "reference-status": ("v0.5", "de5fb7fe", R10 / "reference-status-v0.5"),
    "noun-relations": ("v0.2", "41fd919d", D / "releases-2026-11-30/noun-relations-v0.2"),
    "greek-nt-clause-layout": ("v0.12", "e05cfea6", R14 / "greek-nt-clause-layout-v0.12"),
    "addressees": ("v0.10", "71f62a8e", R14 / "addressees-v0.10"),
}
OTHER_PINS = [  # item 4, as already pinned with lashon / research
    ("class table", "source-lexeme-classes 0.2", "datasets/macula/data/source-lexeme-classes-2026-12-12c/classes.tsv", "7dfde2a9",
     "pinned by research (source_classes_v1) and lashon; 0.3 (-12d, 6b649ad2) has the same base columns"),
    ("spine", "spine-releases macula-spine-2026-10-07", "bcv-commons/spine-releases", "9cdda337",
     "the MACULA spine this pack reads (Greek words, lemmas, Strong's, grammar)"),
    ("trees", "spine-releases trees-macula-2026-10-08", "bcv-commons/spine-releases", "efe5b5a1",
     "MACULA trees (the Greek article: a det sibling before the noun)"),
    ("display", "spine-releases macula-spine-2026-10-07", "bcv-commons/spine-releases (one release per spine build)", "9cdda337",
     "lemma, gloss-free display of Hebrew and Greek words; Hebrew NT new lexemes from hebrew-nt-source"),
    ("display", "hebrew-nt-source v0.6", "bcv-commons/hebrew-nt-source", "94b91bd9", "hbo:new keys of the Hebrew NTs"),
]
ROUTES = ("tanakh", "heb_scg", "heb_mod", "grc")
CLAUSE = ["kind", "rule", "pattern", "pred_kind", "force", "polarity", "mood", "time", "time_abs", "aspect", "relation", "voice",
          "negator", "connective", "line_kind", "fronted", "subject_form", "transitivity", "neg_scope", "subject_switch",
          "wayyiqtol_pos", "depth"]
CONST = ["role", "class", "prep", "frame_role", "sem_role", "ref_status", "ref_form"]
UNSAID = ["role", "frame_role", "kind", "where", "form", "person", "number", "gender", "who"]
PAIR = {"form": "form", "relation": "relation", "animacy": "animacy", "carried": "relation_carried"}
GRC = {"tense": "grc_tense", "mood": "grc_mood", "voice": "grc_voice", "case": "grc_case", "article": "grc_article"}
SPEECH = {"addressee_number": ("addressee_number", "number"), "addressee_relation": (None, "relation")}
NEG = {"3756": "οὐ", "3780": "οὐχί", "3361": "μή", "3364": "οὐ μή", "3761": "οὐδέ", "3777": "οὔτε", "3366": "μηδέ", "3383": "μήτε",
       "3762": "οὐδείς", "3367": "μηδείς", "3765": "οὐκέτι", "3371": "μηκέτι", "3768": "οὔπω", "3380": "μήπω", "3369": "μηδέπω"}
EMPTY_GRC = {
    "clause.pattern": "the Greek layout's `shape` is another notation (A for every adverbial); not mapped",
    "clause.wayyiqtol_pos": "Hebrew only (the wayyiqtol chain)",
    "constituent.frame_role": "Hebrew only (frames looked up in the Tanakh)",
    "pair.carried": "the Greek route is the source of what is carried",
    **{f"unsaid.{c}": "no table of unsaid arguments for the Greek NT" for c in UNSAID},
}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rel(name: str) -> str:
    v, r, _ = REL[name]
    return f"{name} {v} ({r})"


# ---------------------------------------------------------------- Hebrew routes (as tbta-line/formal/build_vocab.py)
def heb_src(route, table):
    nt, tsch, tan = REL["hebrew-nt-analysis"][2], REL["tanakh-clause-scheme"][2] / "data", REL["tanakh-analysis"][2] / "hbo"
    if route == "tanakh":
        return {"clauses": (tsch / "clauses.parquet", "tanakh-clause-scheme"),
                "constituents": (tsch / "constituents.parquet", "tanakh-clause-scheme"),
                "added": (tsch / "added.parquet", "tanakh-clause-scheme"),
                "noun_relations": (tan / "noun_relations.parquet", "tanakh-analysis"),
                "greek_carried": (tan / "greek_carried.parquet", "tanakh-analysis"),
                "speech": (REL["addressees"][2] / "data/quotations.parquet", "addressees")}[table]
    if table in ("clauses", "constituents", "added"):
        return nt / route / "scheme" / f"{table}.parquet", "hebrew-nt-analysis"
    return nt / route / f"{table}.parquet", "hebrew-nt-analysis"


def describe(p: Path, release: str, col: str, where=None):
    names = pq.read_schema(p).names
    if col not in names:
        return None
    cols = [col] + ([f"{col}_basis"] if f"{col}_basis" in names else []) + (["corpus"] if where and "corpus" in names else [])
    t = pq.read_table(p, columns=cols).to_pylist()
    if where:
        t = [r for r in t if r.get("corpus") == where]
    has = [r for r in t if r[col] not in (None, "", "-", [])]
    c = collections.Counter(json.dumps(r[col], ensure_ascii=False) if isinstance(r[col], list) else str(r[col]) for r in has)
    out = {"release": rel(release), "file": str(p.relative_to(D)), "column": col, "rows": len(t), "with_value": len(has),
           "values": dict(c.most_common(40)), "distinct": len(c)}
    if f"{col}_basis" in names:
        out["basis"] = dict(collections.Counter(str(r[f"{col}_basis"]) for r in has).most_common())
    return out


# ---------------------------------------------------------------- the Greek route
def terms(toml_path: Path):
    s = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    out = {}
    for k, v in s.get("values", {}).items():
        name = k.split(".", 1)[1] if k.startswith("clauses.") else k
        if "terms" in v:
            out[name] = {t["code"]: t["term"] for t in v["terms"]}
        elif "codes" in v:
            out[name] = {c: c for c in v["codes"]}
    return out


def greek_route(out: Path, stats: dict):
    sys_path = [str(HERE.parents[1] / "shoresh"), str(HERE.parent)]
    import sys
    sys.path[:0] = sys_path
    from macula import hebrew_nt_greek_carried as gc

    T = terms(REL["hebrew-nt-analysis"][2] / "clause-scheme.toml")
    sp = sqlite3.connect(f"file:{HERE / 'macula-spine.db'}?mode=ro", uri=True)
    W = {k: (lem, s or "", cls or "") for k, lem, s, cls in sp.execute("SELECT key, lemma, strong, class FROM macula_words WHERE lang='grc'")}
    lex = lambda k: f"lex:grc:{W[k][0]}:{W[k][1]}" if k in W and W[k][1] else None  # noqa: E731
    g = lambda name, tab: pq.read_table(REL[name][2] / "data" / f"{tab}.parquet").to_pylist()  # noqa: E731
    cc = {r["clause_key"]: r for r in g("clause-columns", "greek-nt")}
    ex = {r["clause_key"]: r for r in g("clause-extras", "greek-nt")}
    ta = {r["clause_key"]: r for r in g("time-aspect", "greek-nt")}
    cn = {r["clause_key"]: r for r in g("clause-connectives", "greek-nt")}
    ar = g("argument-roles", "greek-nt")
    rs = {(r["clause_key"], r["head"]): r for r in g("reference-status", "greek-nt")}
    lay = pq.read_table(REL["greek-nt-clause-layout"][2] / "data/clauses.parquet").to_pylist()
    first_of = {}
    for r in lay:
        if r["clause"]:
            first_of.setdefault(r["clause"], r["first"])
    p_role = {r["clause_key"] for r in ar if r["relation"] == "p"}
    unmapped = collections.Counter()

    def term(field, code):
        if code in (None, ""):
            return None
        code = str(code).replace("-", "_")
        m = T.get(field)
        if m is None:
            return code
        if code not in m:
            unmapped[(field, code)] += 1
            return code                    # a Greek-only value stays the layer's code (listed in the card)
        return m[code]

    ABS = {"past", "present", "future", "irrealis", "timeless"}
    rows = []
    for L in lay:
        k = L["first"]
        c, e, t, n = cc.get(k, {}), ex.get(k, {}), ta.get(k, {}), cn.get(k, {})
        time = t.get("time") or None
        tabs, x, seen = (time if time in ABS else None), L, set()
        while tabs is None and x and x.get("parent") and x["parent"] not in seen:     # rule D16: through the nearest ancestor
            seen.add(x["parent"])
            pk = first_of.get(x["parent"])
            pt = ta.get(pk, {}).get("time")
            if pt in ABS:
                tabs = pt
            x = next((y for y in (lay_by_first.get(pk),) if y), None) if pk else None
        neg = next((w for w in L["words"] if W.get(w, ("", "", ""))[1] in NEG), None) if e.get("polarity") == "negative" else None
        conn = []
        toks = (n.get("conn") or "").split()
        for w in L["words"]:
            if toks and W.get(w, ("",))[0] in toks and lex(w) and lex(w) not in conn:
                conn.append(lex(w))
        verb = c.get("verb")
        row = {"clause": f"cl:grc:{k}", "line_first": f"n1904:{k}", "book": L["book"], "chapter": L["chapter"], "verse": L["verse"],
               "seg": L["seg"], "layout_clause": L["clause"],
               "kind": (c.get("kind") or "").lower() or None, "rule": L["rule"], "pattern": None,
               "pred_kind": "v" if verb else ("p" if k in p_role else "none"),
               "force": term("force", c.get("force")), "polarity": e.get("polarity") or None, "mood": term("mood", e.get("mood")),
               "time": term("time", time), "time_abs": term("time_abs", tabs), "aspect": term("aspect", t.get("aspect")),
               "relation": term("relation", n.get("relation")), "voice": term("voice", c.get("voice")),
               "negator": lex(neg) if neg else None, "connective": conn or None, "line_kind": term("line_kind", t.get("band")),
               "fronted": term("fronted", c.get("front") or ("none" if c else None)), "subject_form": term("subject_form", c.get("subj_form")),
               "transitivity": None if c.get("m_trans") is None else str(c["m_trans"]), "neg_scope": c.get("neg_scope") or None,
               "subject_switch": c.get("subj_switch") or None, "wayyiqtol_pos": None, "depth": L["depth"]}
        for f in CLAUSE:
            row[f"{f}_basis"] = None if row[f] in (None, []) else ("given" if f in ("kind", "rule", "depth") else "derived")
        rows.append(row)
    lay_by_first.clear()
    (out / "grc").mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows), out / "grc/clauses.parquet", compression="zstd")

    REF_FORM = {"noun": "noun", "pron": "pronoun", "adj": "adjective", "num": "number"}
    crow, by_clause = [], collections.defaultdict(list)
    for r in ar:
        by_clause[r["clause_key"]].append(r)
    for k in cc:
        items = [(r["head"] or min(r["words"].split()), r) for r in by_clause.get(k, [])]   # a one-word adverb has no head
        if cc[k].get("verb"):
            items.append((cc[k]["verb"], None))
        for o, (h, r) in enumerate(sorted(items, key=lambda x: min(x[1]["words"].split()) if x[1] else x[0]), 1):
            ws = (r["words"].split() if r else [h])
            st = rs.get((k, h)) if r else None
            cls = W.get(h, ("", "", ""))[2]
            role = r["relation"] if r else "v"
            sem = r["role"].lower() if r and r["role"] else None
            crow.append({"clause": f"cl:grc:{k}", "ord": o, "role": role, "role_basis": "given", "head": f"n1904:{h}",
                         "first": f"n1904:{min(ws)}", "last": f"n1904:{max(ws)}", "class": cls or None,
                         "prep": lex(r["prep"]) if r and r["prep"] else None, "frame_role": None,
                         "sem_role": term("constituents.sem_role", sem), "sem_role_basis": (r["role_basis"] or None) if sem else None,
                         "ref_status": term("constituents.ref_status", st["status"]) if st else None,
                         "ref_status_basis": "derived" if st else None,
                         "ref_form": REF_FORM.get(cls) if st else None})
    pq.write_table(pa.Table.from_pylist(crow), out / "grc/constituents.parquet", compression="zstd")

    G = gc.greek()
    wrow = [{"word": f"n1904:{k}", "class": v["cls"] or None, "grc_tense": v["tense"], "grc_mood": v["mood"], "grc_voice": v["voice"],
             "grc_case": v["case"], "grc_article": v.get("article")} for k, v in sorted(G.items())]
    pq.write_table(pa.Table.from_pylist(wrow), out / "grc/words.parquet", compression="zstd")
    stats["grc"] = {"clauses (lines)": len(rows), "constituents": len(crow), "words": len(wrow),
                    "greek-only values kept as codes": {f"{a}={b}": n for (a, b), n in unmapped.most_common()}}


lay_by_first: dict = {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    for name, (_, _, p) in REL.items():
        if not (p / "SHA256SUMS").exists():
            raise SystemExit(f"{name}: no local copy at {p}")
    global lay_by_first
    lay_by_first = {r["first"]: r for r in pq.read_table(REL["greek-nt-clause-layout"][2] / "data/clauses.parquet",
                                                         columns=["first", "clause", "parent"]).to_pylist()}
    stats = {}
    greek_route(out, stats)

    V = {"routes": {"tanakh": "Hebrew Bible: MACULA Hebrew + clause layout (clause source: MACULA)",
                    "heb_scg": "Salkinson-Ginsburg Hebrew NT (clause source: the clause tagger, a model)",
                    "heb_mod": "Delitzsch (modern edition) Hebrew NT (clause source: the clause tagger, a model)",
                    "grc": "Greek NT, Nestle 1904 (MACULA Greek): clause source MACULA Greek + Greek clause layout"},
         "paths": {}, "pins": {n: {"version": v, "revision": r, "local_sha256sums": sha(p / "SHA256SUMS")} for n, (v, r, p) in REL.items()},
         "other_pins": [dict(zip(("role", "name", "where", "sha_or_revision", "note"), x)) for x in OTHER_PINS],
         "spine_sha256": sha(HERE / "macula-spine.db"), "trees_sha256": sha(HERE / "trees-macula.db"), "stats": stats}
    groups = [("clause", "clauses", {c: c for c in CLAUSE}), ("constituent", "constituents", {c: c for c in CONST}),
              ("unsaid", "added", {c: c for c in UNSAID}), ("pair", "noun_relations", PAIR), ("grc", "greek_carried", GRC)]
    gtab = {"clauses": out / "grc/clauses.parquet", "constituents": out / "grc/constituents.parquet",
            "greek_carried": out / "grc/words.parquet"}
    for pre, table, cols in groups:
        for pname, col in cols.items():
            path = f"{pre}.{pname}"
            e = {}
            for route in ("tanakh", "heb_scg", "heb_mod"):
                p, r = heb_src(route, table)
                e[route] = describe(p, r, col)
            if path in EMPTY_GRC:
                e["grc"] = None
            elif pre == "pair":
                e["grc"] = describe(REL["noun-relations"][2] / "data/greek-nt.parquet", "noun-relations", col)
            else:
                e["grc"] = describe(gtab[table], "greek-nt-clause-layout", col)
                if e["grc"]:
                    e["grc"]["release"] = "this pack, grc/ (from the Greek layers pinned above)"
            V["paths"][path] = {"table": table, "column": col, "routes": e}
    for pname, (nt_col, ad_col) in SPEECH.items():
        e = {"tanakh": describe(REL["addressees"][2] / "data/quotations.parquet", "addressees", ad_col, where="hbo"),
             "grc": describe(REL["addressees"][2] / "data/quotations.parquet", "addressees", ad_col, where="grc")}
        for route in ("heb_scg", "heb_mod"):
            e[route] = describe(REL["hebrew-nt-analysis"][2] / route / "speech.parquet", "hebrew-nt-analysis", nt_col) if nt_col else None
        V["paths"][f"speech.{pname}"] = {"table": "quotations / speech", "column": ad_col, "routes": {r: e[r] for r in ROUTES}}

    why = {}
    for path, d in V["paths"].items():
        for route in ROUTES:
            x = d["routes"][route]
            if x and x["with_value"]:
                b = x.get("basis") or {}
                basis = max(b, key=b.get) if b else ("given" if path.startswith(("pair.", "speech.")) else "")
                if route in ("heb_scg", "heb_mod") and path.split(".")[0] in ("clause", "constituent", "unsaid"):
                    note = "rests on the clause tagger's segments (a model)"
                elif route in ("heb_scg", "heb_mod") and path.startswith("grc."):
                    note = "carried from the linked Greek word (part links)"
                elif route == "tanakh" and path.startswith("grc."):
                    note = "carried through the Septuagint, partly (Septuagint verse pairs)"
                elif route == "tanakh" and path.startswith("pair.carried"):
                    note = "carried through the Septuagint"
                else:
                    note = ""
                why[(path, route)] = ("filled", basis, f"{x['with_value']:,} / {x['rows']:,}", note)
            else:
                reason = EMPTY_GRC.get(path) if route == "grc" else None
                if not reason and path == "clause.wayyiqtol_pos":
                    reason = "no wayyiqtol in this text"
                if not reason and path == "speech.addressee_relation":
                    reason = "the Hebrew NTs' speech table has no relation column"
                if not reason and path == "pair.carried" and route == "tanakh":
                    reason = "relation_carried is empty in tanakh-analysis v0.4; the Septuagint's carrying is told by carried_by / carried_p"
                if not reason and path == "constituent.frame_role":
                    reason = "frames looked up in the Tanakh: not on this route"
                why[(path, route)] = ("empty", "", "0" if x else "column absent", reason or "")
    with open(out / "routes.tsv", "w", encoding="utf-8") as fh:
        fh.write("path\troute\tstate\tbasis\twith_value/rows\tnote\n")
        for (path, route), v in why.items():
            fh.write("\t".join([path, route, *v]) + "\n")
    V["code_commit"] = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=HERE).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", str(Path(__file__).relative_to(HERE.parents[1]))],
                           capture_output=True, text=True, cwd=HERE.parents[1]).stdout.strip()
    V["code_dirty"] = bool(dirty)
    (out / "vocab.json").write_text(json.dumps(V, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    L = ["# Source-feature pack (lashon delivery, Part 1, not TBTA)", "",
         "Generated by geza `datasets/macula/source_feature_pack.py`. Research's rule-language paths, read from geza's released",
         "layers, per route: `tanakh`, `heb_scg`, `heb_mod` (the two Hebrew NTs, whose clause-level values rest on the clause",
         "tagger, a model) and `grc` (the Greek NT, from MACULA Greek and the Greek layers). Values are the scheme's",
         "(`clause-scheme.toml` of hebrew-nt-analysis v0.22); on `grc` a value the scheme has no term for stays the layer's code",
         "(listed below). `vocab.json` has every value count; `routes.tsv` says per path and route whether it is filled and why not.", "",
         "## Pins", "", "| release | version | revision |", "|---|---|---|"]
    L += [f"| {n} | {v} | {r} |" for n, (v, r, _) in REL.items()]
    L += ["", "Also: " + "; ".join(f"{x[0]}: {x[1]} {x[3]}".strip() for x in OTHER_PINS) + ".", "",
          "## The Greek route's tables (grc/)", "",
          f"- `grc/clauses.parquet`: {stats['grc']['clauses (lines)']:,} rows, one per Greek layout line (a clause segment); `clause` =",
          "  `cl:grc:` + the line's first MACULA word id, `layout_clause` = the layout's clause id (a clause may run over several lines).",
          "  Columns as the scheme's clauses table, each with `_basis` (`given`: MACULA's own; `derived`: from a layer by rule D9/D16).",
          f"- `grc/constituents.parquet`: {stats['grc']['constituents']:,} rows: argument-roles' constituents (`role` = their relation:",
          "  s, o, o2, io, p, adv; the Greek layers have no `pp` role, a prepositional phrase is `adv` with its `prep`) and the verb (`v`).",
          "  Word ids `n1904:` + MACULA id. `sem_role` from argument-roles (basis frame / ln), `ref_status` from reference-status.",
          f"- `grc/words.parquet`: {stats['grc']['words']:,} rows, MACULA Greek's own tense, mood, voice, case and article per word.",
          "- `pair.*` on `grc`: noun-relations v0.2 `data/greek-nt.parquet` as published.", "",
          "Greek-only values kept as the layer's codes: " +
          (", ".join(f"`{k}` ({v:,})" for k, v in stats["grc"]["greek-only values kept as codes"].items()) or "none") + ".", "",
          "## Paths per route", "", "| path | route | state | basis | with value / rows | note |", "|---|---|---|---|---|---|"]
    L += [f"| `{p}` | {r} | {v[0]} | {v[1]} | {v[2]} | {v[3]} |" for (p, r), v in why.items()]
    (out / "VOCAB.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    files = sorted(x for x in out.rglob("*") if x.is_file() and x.name != "SHA256SUMS")
    (out / "SHA256SUMS").write_text("".join(f"{sha(x)}  {x.relative_to(out)}\n" for x in files))
    print(f"{len(V['paths'])} paths; grc: {json.dumps(stats['grc'], ensure_ascii=False)}")


if __name__ == "__main__":
    main()

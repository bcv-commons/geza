"""Package bcv-commons/referent-counts: how many a referent is (one, two, three, a number, few, many) for every constituent and clause of
the Greek New Testament (rules of lashon_counts) and of the Tanakh (rules of tanakh_counts). Nothing is uploaded.

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.release_referent_counts --version v0.1 --out DIR [--allow-dirty]

The constituents are rebuilt from the published layers, as source_feature_pack.greek_route builds them (argument-roles' constituents
and the clause's verb, on the Greek clause layout's lines), so the release needs no private file. Ids are MACULA Greek's own
(`40001001001`); `clause_key` is the first word of the layout line. DIR gets data/constituents.parquet, data/clauses.parquet,
README.md (referent_counts_card.md filled in), build.json, SHA256SUMS. No Greek word is written.

The Tanakh tables (data/tanakh/constituents.parquet, clauses.parquet) are keyed as tanakh-clause-scheme is: clause ids
`cl:hbo:GEN.1.1.1`, word ids `wlc:01001001001`. No Hebrew word is written.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from macula import lashon_counts as lc
from macula import release_guard  # refuses TBTA and private inputs
from macula import source_feature_pack as sfp
from macula import tanakh_counts as tc

ROOT = Path(__file__).resolve().parents[2]
CARD = Path(__file__).with_name("referent_counts_card.md")
LAYERS = ("argument-roles", "clause-columns", "clause-extras", "time-aspect", "clause-connectives", "reference-status",
          "greek-nt-clause-layout")
TANAKH_LAYERS = {"tanakh-clause-scheme": ("v0.5", "9ade3f46"), "entity-mentions": ("v0.5", "f4974c5e")}   # what tanakh_counts reads


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--allow-dirty", action="store_true")
    a = ap.parse_args()
    release_guard.check(a)
    if a.out.exists():
        raise SystemExit(f"{a.out} exists")
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--", "datasets/macula"], cwd=ROOT, text=True).strip()
    if dirty and not a.allow_dirty:
        raise SystemExit(f"uncommitted changes in datasets/macula:\n{dirty}")
    code = subprocess.check_output(["git", "log", "-1", "--format=%h"], cwd=ROOT, text=True).strip() + ("+uncommitted" if dirty else "")

    with tempfile.TemporaryDirectory() as tmp:
        sfp.lay_by_first = {r["first"]: r for r in pq.read_table(sfp.REL["greek-nt-clause-layout"][2] / "data/clauses.parquet",
                                                                 columns=["first", "clause", "parent"]).to_pylist()}
        sfp.greek_route(Path(tmp), {})
        cons = pq.read_table(Path(tmp) / "grc/constituents.parquet").to_pylist()
        clauses = pq.read_table(Path(tmp) / "grc/clauses.parquet").to_pylist()
    g = lc.Greek()
    out, crow = lc.counts(g, cons, clauses)

    key = lambda x: x.split(":")[-1] if x else None                       # noqa: E731  'cl:grc:40001001001' / 'n1904:…' -> MACULA id
    ids = lambda x: " ".join(key(t) for t in x.split()) if x else None    # noqa: E731
    c_rows = [{"clause_key": key(c["clause"]), "ord": c["ord"], "role": c["role"], "head": key(c["head"]), "first": key(c["first"]),
               "last": key(c["last"]), "count": o["count"], "count_basis": o["count_basis"], "count_from": ids(o["count_from"])}
              for c, o in zip(cons, out)]
    where = {c["clause"]: c for c in clauses}
    k_rows = [{"clause_key": key(r["clause"]), "book": where[r["clause"]]["book"], "chapter": where[r["clause"]]["chapter"],
               "verse": where[r["clause"]]["verse"],
               **{f"{s}_{f}": (ids(r[f"{s}_{f}"]) if f == "count_from" else r[f"{s}_{f}"])
                  for s in ("subject", "object") for f in ("count", "count_basis", "count_from")}} for r in crow]

    d = a.out / "data"
    d.mkdir(parents=True)
    pq.write_table(pa.Table.from_pylist(c_rows), d / "constituents.parquet", compression="zstd")
    pq.write_table(pa.Table.from_pylist(k_rows), d / "clauses.parquet", compression="zstd")

    # the Tanakh
    t_cons, t_clauses, t_added = tc.load()
    h = tc.Hebrew()
    t_out, t_crow = tc.counts(h, t_cons, t_clauses, t_added)
    tc_rows = [{"clause": c["clause"], "ord": c["ord"], "role": c["role"], "head": c["head"], "first": c["first"], "last": c["last"],
                "count": o["count"], "count_basis": o["count_basis"], "count_from": o["count_from"]} for c, o in zip(t_cons, t_out)]
    t_where = {c["clause"]: c for c in t_clauses}
    tk_rows = [{"clause": r["clause"], "book": t_where[r["clause"]]["book"], "chapter": t_where[r["clause"]]["chapter"],
                "verse": t_where[r["clause"]]["verse"], **{k: v for k, v in r.items() if k != "clause"}} for r in t_crow]
    (d / "tanakh").mkdir()
    pq.write_table(pa.Table.from_pylist(tc_rows), d / "tanakh/constituents.parquet", compression="zstd")
    pq.write_table(pa.Table.from_pylist(tk_rows), d / "tanakh/clauses.parquet", compression="zstd")
    t_fig = tc.figures(t_cons, t_out, t_crow)
    t_plural = [o for c, o in zip(t_cons, t_out) if c["role"] != "v" and c["head"]
                and h.w.get(h.head_part(tc.bare(c["head"])) or "", {}).get("number") in ("plural", "dual")]
    t_fig["plural_heads"], t_fig["plural_with_count"] = len(t_plural), sum(1 for o in t_plural if o["count"])

    nonv = [r for r in c_rows if r["role"] != "v"]
    number = {k: n for k, n in g.w.items()}
    plural = [r for r in nonv if r["head"] and number.get(r["head"], {}).get("number") == "plural"]
    basis = collections.Counter(r["count_basis"] for r in nonv if r["count"])
    sb = collections.Counter(r["subject_count_basis"] for r in k_rows if r["subject_count"])
    pins = {n: {"version": sfp.REL[n][0], "revision": sfp.REL[n][1]} for n in LAYERS}
    fig = {"constituents": len(c_rows), "non-verb": len(nonv), "with count": sum(basis.values()), "by basis": dict(basis.most_common()),
           "plural heads": len(plural), "plural with count": sum(1 for r in plural if r["count"]),
           "clauses": len(k_rows), "subject count": sum(sb.values()), "subject by basis": dict(sb.most_common()),
           "object count": sum(1 for r in k_rows if r["object_count"])}
    build = {"dataset": "bcv-commons/referent-counts", "version": a.version, "built": datetime.date.today().isoformat(), "code": code,
             "inputs": {"layers": pins, "words": "github:bcv-commons/spine-releases macula-spine-2026-10-07",
                        "trees": "github:bcv-commons/spine-releases trees-macula-2026-10-08",
                        "tanakh layers": {n: {"version": v, "revision": r} for n, (v, r) in TANAKH_LAYERS.items()}},
             "figures": fig, "figures tanakh": t_fig}
    (a.out / "build.json").write_text(json.dumps(build, ensure_ascii=False, indent=1) + "\n")
    rows = "\n".join(f"| [{n}](https://huggingface.co/datasets/bcv-commons/{n}) | {p['version']} | `{p['revision']}` |" for n, p in pins.items())
    bt = "\n".join(f"| `{b}` | {n:,} |" for b, n in basis.most_common())
    t_rows = "\n".join(f"| [{n}](https://huggingface.co/datasets/bcv-commons/{n}) | {v} | `{r}` |" for n, (v, r) in TANAKH_LAYERS.items())
    t_bt = "\n".join(f"| `{b}` | {n:,} |" for b, n in t_fig["by_basis"].items())
    card = CARD.read_text()
    for k, v in {"@VERSION@": a.version, "@DATE@": build["built"], "@CODE@": code, "@PINS@": rows, "@BASIS@": bt,
                 "@CONS@": f"{len(c_rows):,}", "@NONV@": f"{len(nonv):,}", "@WITH@": f"{fig['with count']:,}",
                 "@PLURAL@": f"{len(plural):,}", "@PLURALC@": f"{fig['plural with count']:,}", "@CLAUSES@": f"{len(k_rows):,}",
                 "@SUBJ@": f"{fig['subject count']:,}", "@SUBJT@": f"{sb.get('tracked', 0):,}", "@OBJ@": f"{fig['object count']:,}",
                 "@T_PINS@": t_rows, "@T_BASIS@": t_bt, "@T_CONS@": f"{t_fig['constituents']:,}", "@T_NONV@": f"{t_fig['non_verb']:,}",
                 "@T_WITH@": f"{t_fig['with_count']:,}", "@T_PLURAL@": f"{t_fig['plural_heads']:,}",
                 "@T_PLURALC@": f"{t_fig['plural_with_count']:,}", "@T_CLAUSES@": f"{t_fig['clauses']:,}",
                 "@T_SUBJ@": f"{sum(t_fig['subject'].values()):,}", "@T_SUBJT@": f"{t_fig['subject'].get('tracked', 0):,}",
                 "@T_OBJ@": f"{sum(t_fig['object'].values()):,}"}.items():
        card = card.replace(k, v)
    assert "@" not in card.replace("@v", ""), [l for l in card.splitlines() if "@" in l][:3]
    (a.out / "README.md").write_text(card)
    files = sorted(p for p in a.out.rglob("*") if p.is_file())
    (a.out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(a.out)}\n" for p in files))
    print(json.dumps({"greek": fig, "tanakh": t_fig}, ensure_ascii=False))


if __name__ == "__main__":
    main()

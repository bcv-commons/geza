"""Package bcv-commons/numbered-trees: the Greek New Testament and the Tanakh as trees of numbers on the shared ids
(numbered_tree/), with the card, build.json and SHA256SUMS. Nothing is uploaded.

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.release_numbered_trees --version v0.1 --out DIR --shared-ids RELEASE [--allow-dirty]

RELEASE is a packaged shared-ids release (from v0.3: the names of several written words are in groups/tanakh_tree). The trees hold
numbers only; the one file with words of a language is numbers/names.en.tsv.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from macula import release_guard
from macula.numbered_tree import registry
from macula.numbered_tree import tree as nt

ROOT = Path(__file__).resolve().parents[2]
CARD = Path(__file__).with_name("numbered_trees_card.md")
FOLDER = {"greek": "greek-nt", "tanakh": "tanakh"}
BASES = {"greek": {"macula", "macula, by rule", "own, the clause line's", "own"}, "tanakh": {"macula", "macula, by rule", "macula, outermost"}}


def table(src: Path, dst: Path) -> list:
    """A table of numbers as parquet: one int64 column per field, named by the field's number. Gives the field numbers."""
    with open(src, encoding="utf-8") as f:
        rows = csv.reader(f, delimiter="\t")
        head = next(rows)
        cols = [[] for _ in head]
        for r in rows:
            for c, v in zip(cols, r):
                c.append(int(v))
    pq.write_table(pa.table({h: pa.array(c, pa.int64()) for h, c in zip(head, cols)}), dst, compression="zstd")
    return head


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--shared-ids", type=Path, required=True, help="a packaged shared-ids release (its build.json names the version)")
    ap.add_argument("--allow-dirty", action="store_true")
    a = ap.parse_args()
    release_guard.check(a)
    if a.out.exists():
        raise SystemExit(f"{a.out} exists")
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--", "datasets/macula"], cwd=ROOT, text=True).strip()
    if dirty and not a.allow_dirty:
        raise SystemExit(f"uncommitted changes in datasets/macula:\n{dirty}")
    code = subprocess.check_output(["git", "log", "-1", "--format=%h"], cwd=ROOT, text=True).strip() + ("+uncommitted" if dirty else "")
    shared = json.loads((a.shared_ids / "build.json").read_text())
    if shared.get("dataset") != "bcv-commons/shared-ids":
        raise SystemExit(f"{a.shared_ids} is not a shared-ids release")
    a.out.mkdir(parents=True)
    (a.out / "numbers").mkdir()
    fig, fields, names = {}, {}, None
    with tempfile.TemporaryDirectory() as tmp:
        for text, folder in FOLDER.items():
            work = Path(tmp) / text
            meta = nt.build(work, a.shared_ids, text)
            if not meta["report"]["whole"] or not meta["report"]["ids unique"]:
                raise SystemExit(f"{text}: the tree is not whole: {meta['report']['faults']}")
            if set(meta["id basis"]) - BASES[text]:
                raise SystemExit(f"{text}: an id basis the card does not explain: {set(meta['id basis']) - BASES[text]}")
            (a.out / folder).mkdir()
            fields[text] = {name: table(work / f"{name}.tsv", a.out / folder / f"{name}.parquet") for name in ("words", "groups")}
            (a.out / folder / "rules.tsv").write_text((work / "rules.tsv").read_text())
            said = (work / "names.en.tsv").read_text()
            if names not in (None, said):
                raise SystemExit("the two trees do not have the same number tables")
            names, fig[text] = said, meta
    (a.out / "numbers" / "names.en.tsv").write_text(names)
    rows = [l.split("\t")[:3] for l in names.splitlines()]
    (a.out / "numbers" / "numbers.tsv").write_text("".join("\t".join(r) + "\n" for r in rows))       # the numbers alone: no word of any language but the header
    kinds = "".join(f"{k}\t{kind}\n" for k, (_, kind, _) in sorted(registry.FIELD.items()))
    (a.out / "numbers" / "fields.tsv").write_text("field\ttable\n" + kinds)                          # a field's table; -1 an id, -2 a count, -3 other
    build = {"dataset": "bcv-commons/numbered-trees", "version": a.version, "built": datetime.date.today().isoformat(), "code": code,
             "inputs": {"shared-ids": shared["version"], "greek": fig["greek"]["source"], "tanakh": fig["tanakh"]["source"]},
             "fields": fields, "figures": fig}
    (a.out / "build.json").write_text(json.dumps(build, indent=1, ensure_ascii=False) + "\n")
    g, t = fig["greek"], fig["tanakh"]
    pair = lambda x: f"{x[0]:,} of {x[1]:,}"
    lead = lambda m, k: sum(v for name, v in m["who leads a run of joined parts"].items() if name.startswith(k))
    card = CARD.read_text()
    for k, v in {"VERSION": a.version, "DATE": build["built"], "CODE": code, "SHARED": shared["version"],
                 "GRC": g["source"].split()[-1][:8], "HEB": t["source"].split()[-1][:8],
                 "G_W": g["report"]["words"], "G_G": g["report"]["groups"], "T_W": t["report"]["words"], "T_G": t["report"]["groups"],
                 "G_S": g["groups by class"][300], "T_S": t["groups by class"][300],
                 "G_OWN": g["id basis"].get("own", 0) + g["id basis"].get("own, the clause line's", 0), "G_MAC": g["id basis"]["macula"] + g["id basis"]["macula, by rule"],
                 "T_MAC": sum(t["id basis"].values()), "G_IN": f"{g['report']['words inside a clause']:.1%}", "T_IN": f"{t['report']['words inside a clause']:.1%}",
                 "G_NOROLE": pair(g["report"]["clause parts without a role"]), "T_NOROLE": pair(t["report"]["clause parts without a role"]),
                 "G_NOREL": pair(g["report"]["group parts (not head) without a relation"]), "T_NOREL": pair(t["report"]["group parts (not head) without a relation"]),
                 "G_RUN_M": lead(g, "led by the part"), "G_RUN_F": lead(g, "no mark"), "T_RUN_M": lead(t, "led by the part"), "T_RUN_F": lead(t, "no one mark"),
                 "G_MEND": g["cells changed by the fuller files"], "T_NAMES": t["names of several written words (a group each)"],
                 "T_HIDDEN": t["articles hidden in a preposition (no word here)"], "T_MERGED": t["sentences whose one group without class or rule is the sentence itself"],
                 "T_HEAD_A": t["the source's head mark against ours"]["agree"], "T_HEAD_W": t["the source's head mark against ours"]["our head is a word"],
                 "T_HEAD_O": t["the source's head mark against ours"]["another group"], "T_OTHER": t["report"]["words with class 90 (other)"],
                 "G_WF": " ".join(fields["greek"]["words"]), "G_GF": " ".join(fields["greek"]["groups"]),
                 "T_WF": " ".join(fields["tanakh"]["words"]), "T_GF": " ".join(fields["tanakh"]["groups"])}.items():
        card = card.replace(f"@{k}@", f"{v:,}" if isinstance(v, int) else v)
    assert "@" not in card, [x for x in card.splitlines() if "@" in x][:3]
    (a.out / "README.md").write_text(card)
    files = sorted(p for p in a.out.rglob("*") if p.is_file())
    (a.out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(a.out)}\n" for p in files))
    print(json.dumps({k: {"report": v["report"], "id basis": v["id basis"], "who leads a run of joined parts": v["who leads a run of joined parts"]}
                      for k, v in fig.items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()

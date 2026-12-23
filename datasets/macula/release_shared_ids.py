"""Package bcv-commons/shared-ids (build_shared_ids.py) with its card, build.json and SHA256SUMS. Nothing is uploaded.

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.release_shared_ids --version v0.3 --out DIR --before LAST [--allow-dirty]
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import subprocess
from pathlib import Path

from macula import build_shared_ids as ids
from macula import release_guard

ROOT = Path(__file__).resolve().parents[2]
CARD = Path(__file__).with_name("shared_ids_card.md")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--before", type=Path, help="the last release: its numbers are kept")
    ap.add_argument("--allow-dirty", action="store_true")
    a = ap.parse_args()
    release_guard.check(a)
    if a.out.exists():
        raise SystemExit(f"{a.out} exists")
    if a.version != "v0.1" and not a.before:
        raise SystemExit("--before is needed: published numbers must not change")
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--", "datasets/macula"], cwd=ROOT, text=True).strip()
    if dirty and not a.allow_dirty:
        raise SystemExit(f"uncommitted changes in datasets/macula:\n{dirty}")
    code = subprocess.check_output(["git", "log", "-1", "--format=%h"], cwd=ROOT, text=True).strip() + ("+uncommitted" if dirty else "")
    commit = {k: subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ids.NODES[n], text=True).strip()
              for k, n in (("macula-hebrew", "hbo"), ("macula-greek", "grc"))}
    fig = ids.build(a.out, a.before)
    extra = set(fig["greek"]["tree"]["id basis"]) - {"macula", "macula, by rule", "own, the clause line's", "own"} | \
        set(fig["tanakh"]["tree"]["id basis"]) - {"macula", "macula, by rule", "macula, outermost"}
    if extra:
        raise SystemExit(f"an id basis the card does not explain: {extra}")
    (a.out / "figures.json").unlink()
    build = {"dataset": "bcv-commons/shared-ids", "version": a.version, "built": datetime.date.today().isoformat(), "code": code,
             "inputs": {**{f"github:Clear-Bible/{k}": v for k, v in commit.items()}, "tanakh-clause-scheme": "v0.5 9ade3f46",
                        "greek-nt-clause-layout": "v0.12", "referent-counts": "v0.3 9b49ab8a", "hebrew-nt-source": "v0.6 58c4a5a8",
                        "hebrew-nt-bridge": "v0.4 cdd106e1", "hebrew-nt-analysis": "v0.22"}, "figures": fig}
    (a.out / "build.json").write_text(json.dumps(build, indent=1, ensure_ascii=False) + "\n")
    t, g, n = fig["tanakh"], fig["greek"], fig["numbers"]
    card = CARD.read_text()
    for k, v in {"VERSION": a.version, "DATE": build["built"], "CODE": code, "HEB": commit["macula-hebrew"][:8], "GRC": commit["macula-greek"][:8],
                 "T_GROUPS": t["groups"], "G_GROUPS": g["groups"], "T_CL_M": t["clauses"]["macula"], "T_CL_O": t["clauses"]["own"],
                 "T_CO_M": t["constituents"]["macula"], "T_CO_O": t["constituents"]["own"], "T_AD": t["added"]["id"], "T_AD_NO": t["added"]["no role"],
                 "G_LI_M": g["lines"]["macula"], "G_LI_O": g["lines"]["own"], "G_CO_M": g["constituents"]["macula"], "G_CO_O": g["constituents"]["own"],
                 "HIDDEN": t["leaves"]["hidden article"], "REPEATED": t["MACULA ids used more than once"], "MISSING": t["against MACULA's id"]["none"],
                 "FORMS": n["written forms"], "WORDS": n["dictionary words"], "NAMES": n["kinds"]["name"], "UNSURE": n["kinds"]["unsure"],
                 "BOTH": n["words in both editions"], "PARTS": n["word parts"], "GT_S": g["tree"]["sentences"], "GT_G": g["tree"]["groups"],
                 "GT_M": g["tree"]["id basis"]["macula"] + g["tree"]["sentences"], "GT_R": g["tree"]["id basis"]["macula, by rule"],
                 "GT_L": g["tree"]["id basis"]["own, the clause line's"], "GT_O": g["tree"]["id basis"]["own"],
                 "TT_S": t["tree"]["sentences"], "TT_G": t["tree"]["groups"], "TT_M": t["tree"]["id basis"]["macula"] + t["tree"]["sentences"],
                 "TT_R": t["tree"]["id basis"]["macula, by rule"], "TT_X": t["tree"]["id basis"]["macula, outermost"],
                 "TT_N": t["tree"]["names of several written words"],
                 "LXX_W": n["septuagint"]["words"], "LXX_L": n["septuagint"]["dictionary words"], "LXX_OWN": n["septuagint"]["by number"].get("a number of its own", 0),
                 "LXX_NT": n["septuagint"]["by number"].get("MACULA Greek's own number (the same dictionary word, letter for letter)", 0),
                 "LXX_TAKEN": n["septuagint"]["by number"].get("a Greek word numbered here before", 0),
                 "LXX_BROKEN": n["septuagint"]["not made of Greek letters only, no number"]["dictionary words"],
                 "LXX_BROKEN_W": n["septuagint"]["not made of Greek letters only, no number"]["words"],
                 "LXX_NAMES": n["septuagint"]["names (written with a capital)"], "LXX_ONCE": n["septuagint"]["dictionary words that stand once only"]}.items():
        card = card.replace(f"@{k}@", f"{v:,}" if isinstance(v, int) else v)
    assert "@" not in card, [x for x in card.splitlines() if "@" in x][:3]
    (a.out / "README.md").write_text(card)
    files = sorted(p for p in a.out.rglob("*") if p.is_file())
    (a.out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(a.out)}\n" for p in files))
    print(json.dumps(fig, ensure_ascii=False))


if __name__ == "__main__":
    main()

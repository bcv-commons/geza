"""Package bcv-commons/hebrew-nt-numbered-trees-model: the two Hebrew New Testaments as numbered word parts with their heads. Nothing is uploaded.

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.release_hebrew_nt_numbered_trees --version v0.1 --out DIR --trees TREES --shared-ids IDS [--allow-dirty]

TREES is a packaged numbered-trees release (its Tanakh tree says which tie a slot of a MACULA rule is), IDS a packaged shared-ids release
(the numbers of the dictionary words that only the Hebrew New Testaments have). The words, their classes and dictionary words are those of
hebrew-nt-source; head, tie, person, number, gender, state, stem and verb form are a tagger's, from hebrew-nt-analysis. One row per word part,
on the shared ids of texts 4 (Salkinson-Ginsburg) and 5 (Delitzsch); numbers only. The analysis gives a word part its head and no word groups, so
a row says the word it hangs on (field 76). Its clauses are the groups (class 200): a word's field 3 is its clause, so that a reader of the
numbered trees runs on these texts too (lashon, 2026-12-23).
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime
import hashlib
import json
import re
import subprocess
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from macula import release_guard
from macula.numbered_tree import hebrew
from macula.numbered_tree import numbers as N
from macula.numbered_tree import profile
from macula.numbered_tree import registry

ROOT = Path(__file__).resolve().parents[2]
D = Path(__file__).resolve().parent / "data"
CARD = Path(__file__).with_name("hebrew_nt_numbered_trees_card.md")
SOURCE = ("v0.7", "d06b78ee", D / "releases-2026-12-22/hebrew-nt-source-v0.7")
ANALYSIS = ("v0.22", D / "releases-2026-12-10/hebrew-nt-analysis-v0.22")
TEXTS = {"salkinson": ("heb_scg", 4), "delitzsch": ("heb_mod", 5)}
GROUP_FIELDS = ("id", "parent", "class", "head", "first", "last", "kind", "sure of a thousand", "text")
KIND = {"vc": 1, "nc": 2}
FIELDS = ("id", "parent", "language", "lexeme", "sub", "class", "role", "relation", "person", "number", "gender", "state", "stem", "part of word", "verb form",
          "hangs on", "sure of a thousand", "role where it hangs", "relation where it hangs", "text")
ROLE = {"v": 1, "vc": 1, "s": 2, "o": 3, "o2": 4, "io": 5, "p": 6, "pp": 7, "adv": 7}
JOINING = 51                                                # the class of a joining word: in a run it is the joining word on its group, not a joined part
SLOT = 100                                                  # a slot of a rule gets a tie when the Tanakh tree has it at least this often, and 9 of 10 times the same


def slots(tree: Path) -> dict:
    """{'NPofNP:1': relation}: for a slot of a MACULA rule (the k-th part of a group made by the rule), the tie the Tanakh tree gives the part
    there, where it gives one tie in 9 of 10 places. The analysis names a part's tie by MACULA's rule and slot; the tree says what tie that is."""
    with open(tree / "rules.tsv", encoding="utf-8") as f:
        rule = {int(r[0]): r[1] for r in list(csv.reader(f, delimiter="\t"))[1:]}
    g = pq.read_table(tree / "groups.parquet", columns=["1", "3", "10", "22", "23", "26"]).to_pydict()
    w = pq.read_table(tree / "words.parquet", columns=["1", "3", "10"]).to_pydict()
    kids = collections.defaultdict(list)                    # group -> (first word, relation, is its head)
    head, made = dict(zip(g["1"], g["22"])), dict(zip(g["1"], g["26"]))
    for i, p, rel, h, first in zip(g["1"], g["3"], g["10"], g["22"], g["23"]):
        kids[p].append((first, rel, h))
    for i, p, rel in zip(w["1"], w["3"], w["10"]):
        kids[p].append((i, rel, i))
    seen = collections.defaultdict(collections.Counter)
    for grp, parts in kids.items():
        if grp and made.get(grp):
            for k, (_, rel, h) in enumerate(sorted(parts)):
                seen[f"{rule[made[grp]]}:{k}"][-1 if h == head[grp] else rel] += 1
    out = {}
    for label, c in seen.items():
        c.pop(-1, None)                                     # the head of its group has no tie inside it
        top, n = c.most_common(1)[0] if c else (0, 0)
        if top and sum(c.values()) >= SLOT and 10 * n >= 9 * sum(c.values()):
            out[label] = top
    return out


def cut_cycles(head: dict, sure: dict) -> int:
    """A head must lead to a word without one. Where the heads go round, the least sure tie of the round is cut. Gives how many were cut."""
    cut, state = 0, {}
    for start in sorted(head):
        path, x = [], start
        while x in head and state.get(x) is None:
            state[x] = 1
            path.append(x)
            x = head[x]
        if x in head and state.get(x) == 1 and x in path:   # a round: from x back to x
            ring = path[path.index(x):]
            weak = min(ring, key=lambda k: (sure[k], k))
            del head[weak]
            cut += 1
        for k in path:
            state[k] = 2
    return cut


def text(out: Path, name: str, ids: Path, slot: dict) -> dict:
    ed, number = TEXTS[name]
    A, S = ANALYSIS[1] / ed, SOURCE[2] / ed
    sid = lambda part_id: int(str(number) + part_id.split(":")[1])                                      # noqa: E731
    new = {int(r["id"]): int(r["number"]) for r in pq.read_table(ids / "numbers/hebrew_nt_words.parquet").to_pylist() if str(r["id"])[0] == str(number)}
    key = lambda r: (r["book"], r["chapter"], r["verse"], r["i"], r["part"])                              # noqa: E731
    words = [r for r in pq.read_table(A / "words.parquet").to_pylist() if r["class"] != "verse-number"]
    at = {key(r): sid(r["part_id"]) for r in words}
    marks = {key(r): r for r in pq.read_table(A / "features.parquet").to_pylist()}
    pieces = {key(r): r for r in pq.read_table(A / "pieces.parquet").to_pylist()}
    parts = {sid(r["part_id"]): r for r in pq.read_table(S / "parts.parquet").to_pylist() if r["level"] == 1}
    if set(at.values()) != set(parts):
        raise SystemExit(f"{name}: the analysis and the source do not have the same word parts")
    fig = collections.Counter()
    head, sure = {}, {}
    for k, i in at.items():
        p = pieces.get(k)
        if p is None:
            fig["parts the tagger gives no row (an article without letters of its own, a few others): no head"] += 1
        elif p["head_i"] is None:
            fig["parts at the top of their verse: no head"] += 1
        else:
            h = at[k[0], k[1], k[2], p["head_i"], p["head_part"]]
            if h == i:
                fig["parts named as their own head: no head"] += 1
            else:
                head[i], sure[i] = h, round(1000 * p["head_p"])
    fig["ties cut where the heads went round (the least sure of the round)"] = cut_cycles(head, sure)
    # the clauses, as groups: a clause's id is made by MACULA's rule (first part, number of parts, level 6: a cut of our own)
    seg = {(r["book"], r["chapter"], r["verse"], r["seg"]): r["clause"] for r in pq.read_table(A / "scheme/segments.parquet").to_pylist()}
    members = collections.defaultdict(list)
    for w in words:
        c = seg.get((w["book"], w["chapter"], w["verse"], w["seg"]))
        if c is None:                                       # a stretch of the tagger's that the clause tables keep no clause for
            fig["parts in no clause of the analysis: field 3 is 0"] += 1
        else:
            members[c].append(at[key(w)])
    cid = {c: int(f"{min(ps)}{len(ps):03d}6") for c, ps in members.items()}
    clause_of = {i: cid[c] for c, ps in members.items() for i in ps}
    stem_of = {i // 10: i for i, r in parts.items() if int(r["carrier"])}
    up, up_sure, groups = {}, {}, []
    scheme = pq.read_table(A / "scheme/clauses.parquet", columns=["clause", "parent", "parent_p", "pred", "kind"]).to_pylist()
    for r in scheme:
        if r["clause"] not in cid:
            fig["clauses without a word: no group"] += 1
        elif r["parent"] and r["parent"] in cid:
            up[cid[r["clause"]]], up_sure[cid[r["clause"]]] = cid[r["parent"]], round(1000 * (r["parent_p"] or 0))
    fig["clause parents cut where they went round (the least sure of the round)"] = cut_cycles(up, up_sure)
    for r in scheme:
        if r["clause"] in cid:
            g, ps = cid[r["clause"]], members[r["clause"]]
            pred = stem_of.get(sid(r["pred"]), 0) if r["pred"] else 0
            if pred and pred not in ps:
                fig["clauses whose predicate stands outside them: no head"] += 1
                pred = 0
            groups.append([g, up.get(g, 0), 200, pred, min(ps), max(ps), KIND.get(r["kind"], 0), up_sure.get(g, 0) if g in up else 0, number])
    if len({g[0] for g in groups}) != len(groups) or set(cid.values()) != {g[0] for g in groups} or {g[0] for g in groups} & set(parts):
        raise SystemExit(f"{name}: clause ids not unique, a clause of words without a row, or a clause id that is a word's")
    stem = {}                                               # a written word: the part the word stands on is its stem, the others stand before or after it
    by_word = collections.defaultdict(list)
    for i, r in parts.items():
        by_word[i // 10].append(i)
    for ps in by_word.values():
        on = [i for i in ps if int(parts[i]["carrier"])]
        if len(on) != 1:
            raise SystemExit(f"{name}: a written word without one part it stands on")
        stem.update({i: 1 if i == on[0] else 2 if i < on[0] else 3 for i in ps})
    rows, unknown = [], collections.Counter()
    for k, i in sorted(at.items(), key=lambda r: r[1]):
        r, m, p = parts[i], marks[k], pieces.get(k) or {}
        cls = hebrew.WORD.get(r["class"], 90)
        if cls == 10 and m["definite"] == "name":
            cls = 11
        s = re.fullmatch(r"(\d+)([a-z]?)", r["strong"] or "")
        if r["lexeme"].startswith("hbo:new-"):
            lexeme, sub = new[i], 0
            fig["parts with a dictionary word only the Hebrew New Testaments have"] += 1
        elif s:
            lexeme, sub = int(s[1]), ord(s[2]) - 96 if s[2] else 0
        else:
            lexeme, sub = 0, 0
            fig["parts without a dictionary number"] += 1
        own = {}
        for a, table in hebrew.MARKS.items():
            v = m[a] or ""
            own[a] = N.number(table, hebrew.NAMES.get(v, v))
            if v and v not in hebrew.NONE and not own[a]:
                unknown[a, v] += 1
        label = p.get("rel") or ""
        role = ROLE.get(label, 0)
        if label.startswith("run:"):
            rel = 7 if cls == JOINING else 4
        else:
            rel = slot.get(label, 0)
        if i not in head:
            rel = 0                                         # a tie is a tie to a head
        if not role and not rel and label not in ("", "root"):
            fig["parts with a head whose tie has no number here"] += i in head
        rows.append([i, clause_of.get(i, 0), 1, lexeme, sub, cls, role, rel, own["person"], own["number"], own["gender"], own["state"], own["stem"], stem[i], 0,
                     head.get(i, 0), sure.get(i, 0) if i in head else 0, number])
    forms = {at[key(w)]: N.number(N.VERB_FORM, w["form"]) for w in words if w["form"]}
    roles = {at[key(w)]: ROLE.get(w["role"], 0) for w in words if w["role"]}       # the clause tagger's own role of a word: the verb or predicate of its clause
    col = {f: n for n, f in enumerate(FIELDS)}
    for r in rows:
        r[col["verb form"]] = forms.get(r[0], 0)
        if not r[col["role"]] and roles.get(r[0]) in (1, 6):
            r[col["role"]] = roles[r[0]]
    for r in rows:                                          # one reading rule in every text (lashon, 2026-12-23): 76 with 84 and 85. There are no groups inside
        r[-1:-1] = [r[col["role"]], r[col["relation"]]]     # the clause here, so a word's role and relation are already toward field 76: the same values
    if unknown:
        raise SystemExit(f"{name}: a value without a number: {dict(unknown)}")
    ids_ = {r[0] for r in rows}
    if len(ids_) != len(rows) or not all(r[col["hangs on"]] in ids_ for r in rows if r[col["hangs on"]]):
        raise SystemExit(f"{name}: ids not unique, or a head that is no word of the text")
    for r in rows:                                          # every word reaches a word without a head
        seen, x = 0, r[0]
        while x in head:
            x, seen = head[x], seen + 1
            if seen > 500:
                raise SystemExit(f"{name}: heads still go round at {r[0]}")
    (out / name).mkdir(parents=True)
    for file, fields, table in (("words", FIELDS, rows), ("groups", GROUP_FIELDS, sorted(groups))):
        pq.write_table(pa.table({str(registry.BY_NAME[f]): pa.array([r[n] for r in table], pa.int64()) for n, f in enumerate(fields)}), out / name / f"{file}.parquet", compression="zstd")
    prof = profile.build(out / name, out / name)           # what each word class carries, as for the two trees; a word's head is its field 76
    filled = lambda f: sum(1 for r in rows if r[col[f]])                                                # noqa: E731
    return {"word parts": len(rows), "written words": len(by_word), "with a head": len(head), **dict(fig),
            "profile": prof, "clauses": len(groups), "clauses with a parent": len(up), "clauses with a head": sum(1 for g in groups if g[3]),
            "clauses by kind": dict(sorted(collections.Counter(g[6] for g in groups).items())),
            "filled": {f: filled(f) for f in ("role", "relation", "person", "number", "gender", "state", "stem", "verb form")},
            "by class": dict(sorted(collections.Counter(r[col["class"]] for r in rows).items())),
            "sure of the head, in tenths": dict(sorted(collections.Counter(min(r[col["sure of a thousand"]] // 100, 9) for r in rows if r[col["hangs on"]]).items()))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--trees", type=Path, required=True, help="a packaged numbered-trees release")
    ap.add_argument("--shared-ids", type=Path, required=True, help="a packaged shared-ids release")
    ap.add_argument("--allow-dirty", action="store_true")
    a = ap.parse_args()
    release_guard.check(a)
    if a.out.exists():
        raise SystemExit(f"{a.out} exists")
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--", "datasets/macula"], cwd=ROOT, text=True).strip()
    if dirty and not a.allow_dirty:
        raise SystemExit(f"uncommitted changes in datasets/macula:\n{dirty}")
    code = subprocess.check_output(["git", "log", "-1", "--format=%h"], cwd=ROOT, text=True).strip() + ("+uncommitted" if dirty else "")
    trees, shared = json.loads((a.trees / "build.json").read_text()), json.loads((a.shared_ids / "build.json").read_text())
    if trees.get("dataset") != "bcv-commons/numbered-trees" or shared.get("dataset") != "bcv-commons/shared-ids":
        raise SystemExit("--trees must be a numbered-trees release and --shared-ids a shared-ids release")
    slot = slots(a.trees / "tanakh")
    a.out.mkdir(parents=True)
    fig = {name: text(a.out, name, a.shared_ids, slot) for name in TEXTS}
    (a.out / "numbers").mkdir()
    registry.write_names(a.out / "numbers/names.en.tsv")
    names = (a.out / "numbers/names.en.tsv").read_text()
    (a.out / "numbers/numbers.tsv").write_text("".join("\t".join(l.split("\t")[:3]) + "\n" for l in names.splitlines()))
    (a.out / "numbers/fields.tsv").write_text("field\ttable\n" + "".join(f"{k}\t{kind}\n" for k, (_, kind, _) in sorted(registry.FIELD.items())))
    profile.ship(a.out)                                     # the written method and the plain values (v0.2)
    choices = {"J1 what a part is": "the cut of hebrew-nt-source: a written word's parts as MACULA Hebrew cuts the Tanakh's (a joining word, a preposition, an article, an object mark or a particle before the stem, a pronoun or a directional ending after it); each is a row with field 40",
               "J2 values the table does not write": "fields 14 to 18 are not of this language as analysed; a field a model was not sure of may be 0",
               "word classes, roles and heads": "a model's (hebrew-nt-analysis), not a source's analysis by hand; the head of a word is its field 76, with fields 84 and 85; field 77 says how sure"}
    record = {name: {**profile.record(code, f"bcv-commons/hebrew-nt-numbered-trees-model {a.version}, {name}/words.parquet and groups.parquet", choices),
                     "figures": fig[name]["profile"]["summary rows of every word (class 0), nouns (10) and verbs (20)"]} for name in TEXTS}
    for name in TEXTS:
        fig[name]["profile"] = {k: fig[name]["profile"][k] for k in ("profile", "agreement", "summary")}
    build = {"dataset": "bcv-commons/hebrew-nt-numbered-trees-model", "version": a.version, "built": datetime.date.today().isoformat(), "code": code,
             "inputs": {"hebrew-nt-source": f"{SOURCE[0]} {SOURCE[1]}", "hebrew-nt-analysis": ANALYSIS[0], "numbered-trees": trees["version"], "shared-ids": shared["version"]},
             "texts": {name: number for name, (_, number) in TEXTS.items()}, "ties by rule and slot": dict(sorted(slot.items())), "figures": fig, "profile record": record}
    (a.out / "build.json").write_text(json.dumps(build, indent=1, ensure_ascii=False) + "\n")
    card = CARD.read_text()
    marks = {"VERSION": a.version, "DATE": build["built"], "CODE": code, "TREES": trees["version"], "SHARED": shared["version"], "SOURCE": f"{SOURCE[0]} (`{SOURCE[1]}`)",
             "ANALYSIS": ANALYSIS[0], "SLOTS": len(slot), "FIELDS": " ".join(str(registry.BY_NAME[f]) for f in FIELDS),
             "GFIELDS": " ".join(str(registry.BY_NAME[f]) for f in GROUP_FIELDS)}
    for x, m in (("S", fig["salkinson"]), ("D", fig["delitzsch"])):
        marks |= {f"{x}_W": m["word parts"], f"{x}_WW": m["written words"], f"{x}_H": m["with a head"], f"{x}_TOP": m.get("parts at the top of their verse: no head", 0),
                  f"{x}_NOROW": m.get("parts the tagger gives no row (an article without letters of its own, a few others): no head", 0),
                  f"{x}_SELF": m.get("parts named as their own head: no head", 0), f"{x}_CUT": m["ties cut where the heads went round (the least sure of the round)"],
                  f"{x}_PROF": m["profile"]["profile"], f"{x}_AGREE": m["profile"]["agreement"], f"{x}_SUM": m["profile"]["summary"],
                  f"{x}_C": m["clauses"], f"{x}_CP": m["clauses with a parent"], f"{x}_CH": m["clauses with a head"],
                  f"{x}_NOCL": m.get("parts in no clause of the analysis: field 3 is 0", 0),
                  f"{x}_CCUT": m["clause parents cut where they went round (the least sure of the round)"],
                  f"{x}_NEW": m.get("parts with a dictionary word only the Hebrew New Testaments have", 0), f"{x}_NOTIE": m.get("parts with a head whose tie has no number here", 0),
                  f"{x}_SURE": sum(v for k, v in m["sure of the head, in tenths"].items() if k >= 9), f"{x}_UNSURE": sum(v for k, v in m["sure of the head, in tenths"].items() if k < 5),
                  **{f"{x}_{f.upper().replace(' ', '')}": n for f, n in m["filled"].items()}}
    for k, v in marks.items():
        card = card.replace(f"@{k}@", f"{v:,}" if isinstance(v, int) else v)
    assert "@" not in card, [x for x in card.splitlines() if "@" in x][:3]
    (a.out / "README.md").write_text(card)
    files = sorted(p for p in a.out.rglob("*") if p.is_file())
    (a.out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(a.out)}\n" for p in files))
    print(json.dumps(fig, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

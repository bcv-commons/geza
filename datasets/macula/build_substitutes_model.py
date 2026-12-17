"""hebrew-substitutes-model: can Hebrew word b stand in the place of word a in a verse? Verdicts of two models, no person's yet.

    cd datasets && ../shoresh/.venv/bin/python -m macula.build_substitutes_model judge --verdicts SUBSTITUTES.tsv --jev JEV.jsonl [--max-usd N] [--dry-run]
    cd datasets && ../shoresh/.venv/bin/python -m macula.build_substitutes_model build --verdicts SUBSTITUTES.tsv --jev JEV.jsonl --out DIR

SUBSTITUTES.tsv = research's list (make-tanakh-research, lab/rk/substitutes.py): pairs of exact words with a verse and the verdict of Claude Opus 5.5.
judge = the second judge, Jev (TypeSafe; key in shoresh/.env): the same question and letters, verse and word classes from MACULA, and 200 random wrong
hints as a control; resumable. build = substitutes.tsv (ids, references, letters and numbers only), the card and SHA256SUMS.
"""
import argparse
import collections
import csv
import hashlib
import json
import random
import re
import sqlite3
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from macula import release_guard
from macula.build_greek_neighbors import ROOT, SPINE
from macula.build_hebrew_neighbors import Words

USABLE = ("S", "G")
CONTROLS = 200
INSTRUCTIONS = ("Word A stands in this verse of the Hebrew Bible, marked « ». If Hebrew word B stood in A's place in this verse, in a fitting form, what would "
                "happen to the meaning of the verse? Judge A by its meaning in this verse and B by its usual meaning; ignore style and sound.")
LETTERS = {"S": "the same: the verse would say the same thing",
           "G": "more general: B names the wider kind or the plain action that A belongs to; the verse stays true but says less",
           "N": "more specific: B says something narrower that the verse does not say",
           "R": "related but different: the same scene or topic, but another thing, person, quality or action",
           "O": "opposite", "D": "nothing to do with A"}
HEAD = ["word_a", "word_b", "verse", "agreed", "opus_verdict", "jev_verdict", "jev_p_usable", "person_verdict", "same_class", "opus_model", "opus_effort",
        "opus_question", "jev_model", "date"]


def table(p):
    return list(csv.DictReader((x for x in open(p, encoding="utf-8") if x[0] != "#"), delimiter="\t"))


def key(r):
    return f"{r['word_a']}|{r['hint_b']}|{r['verse']}"


def questions(rows):
    w, verse, at = Words("word"), collections.defaultdict(list), collections.defaultdict(list)
    for k, b, c, v, n, t in sqlite3.connect(f"file:{SPINE}?mode=ro", uri=True).execute(
            "SELECT key, book, chapter, verse, word, text FROM macula_words WHERE lang='hbo' ORDER BY key"):
        verse[(b, c, v)].append((w.of[k], "".join(x for x in t or "" if not 0x591 <= ord(x) <= 0x5AF), n))     # vowels stay, accents go
        at[w.of[k]].append((b, c, v))

    def mark(ref, u):
        out, last, hit = [], None, False
        for x, t, n in verse[ref]:
            if last is not None and n != last:
                out.append(" ")
            last = n
            if x == u and not hit:
                hit, t = True, "«" + t + "»"
            out.append(t)
        assert hit, f"{u} is not in {ref}"
        return "".join(out).strip()

    def item(a, b, v, kind):
        m = re.match(r"(\S+) (\d+):(\d+)$", v)
        ref = (m[1], int(m[2]), int(m[3]))
        o = [x for x in at[b] if x != ref]
        return {"id": f"{a}|{b}|{v}", "kind": kind, "state": {
            "verse": mark(ref, a), "word_A": f"{w.lemma[a]} ({w.pos[a]})", "word_B": f"{w.lemma[b]} ({w.pos[b]})",
            "verse_with_B": mark(o[len(o) // 2], b) if o else "-"}}
    Q = [item(r["word_a"], r["hint_b"], r["verse"], "pair") for r in rows]
    rnd, pairs, hints = random.Random(4), {(r["word_a"], r["hint_b"]) for r in rows}, sorted({r["hint_b"] for r in rows})
    for r in rnd.sample(rows, CONTROLS):
        a = r["word_a"]
        Q.append(item(a, rnd.choice([x for x in rnd.sample(hints, 60) if w.pos[x] == w.pos[a] and x != a and (a, x) not in pairs] or hints[:1]), r["verse"], "control"))
    return Q


def judge(a):
    rows = table(a.verdicts)
    done = {json.loads(x)["id"] for x in open(a.jev, encoding="utf-8")} if a.jev.exists() else set()
    Q = questions(rows)
    todo = [q for q in Q if q["id"] not in done]
    print(f"{len(Q)} questions, {len(todo)} to ask")
    if a.dry_run or not todo:
        return
    api = next(x.split("=", 1)[1].strip().strip("\"'") for x in open(ROOT / "shoresh" / ".env") if x.startswith("TYPESAFE_API_KEY="))

    def ask(q):
        body = json.dumps({"model": "jev-latest", "state": q["state"], "questions": {"v": {"type": "choice", "criteria": LETTERS, "instructions": INSTRUCTIONS}}}).encode()
        for i in range(5):
            try:
                req = urllib.request.Request("https://api.typesafe.ai/v1/systemone", data=body, method="POST",
                                             headers={"Authorization": "Bearer " + api, "Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=120) as r:
                    return q, json.load(r)
            except Exception:  # noqa: BLE001
                if i == 4:
                    raise
                time.sleep(2 * (i + 1))
    usd = 0.0
    with ThreadPoolExecutor(8) as ex, open(a.jev, "a", encoding="utf-8") as f:
        for i in range(0, len(todo), 80):
            if usd >= a.max_usd:
                print("stopped at the cap")
                break
            for q, r in ex.map(ask, todo[i:i + 80]):
                u, v = r.get("usage", {}), r["answers"]["v"]
                usd += (u.get("input_tokens", 0) * .04 + u.get("output_tokens", 0) * .15) / 1e6
                f.write(json.dumps({"id": q["id"], "kind": q["kind"], "choice": v["choice"], "p": v["probabilities"], "model": r["model"]}) + "\n")
            f.flush()
    print(f"USD {usd:.3f}")


def build(a):
    J = {j["id"]: j for j in map(json.loads, open(a.jev, encoding="utf-8")) if j["kind"] == "pair"}
    K = [j for j in map(json.loads, open(a.jev, encoding="utf-8")) if j["kind"] == "control"]
    a.out.mkdir(parents=True, exist_ok=False)
    out = []
    for r in table(a.verdicts):
        j = J[key(r)]
        o, v = r["verdict"], j["choice"]
        agreed = "" if o == "U" else "disputed" if (o in USABLE) != (v in USABLE) else "usable" if o in USABLE else "not_usable"
        out.append([r["word_a"], r["hint_b"], r["verse"], agreed, o, v, f"{sum(j['p'].get(x, 0) for x in USABLE):.2f}", r["person_verdict"], r["same_class"],
                    r["judge"], r["effort"], r["question"], j["model"], r["date"]])
    out.sort()
    with open(a.out / "substitutes.tsv", "w", encoding="utf-8") as f:
        f.writelines("\t".join(x) + "\n" for x in [HEAD, *out])
    R = [dict(zip(HEAD, x)) for x in out]
    n, ag = len(R), collections.Counter(r["agreed"] for r in R)
    both = [r for r in R if r["agreed"]]
    po, pj = (sum(r[c] in USABLE for r in both) / len(both) for c in ("opus_verdict", "jev_verdict"))
    share = (ag["usable"] + ag["not_usable"]) / len(both)
    chance = po * pj + (1 - po) * (1 - pj)
    lo = collections.Counter(r["opus_verdict"] for r in R)
    lj = collections.Counter(r["jev_verdict"] for r in R)
    bands = []
    for x, y in ((0, .1), (.1, .3), (.3, .5), (.5, .7), (.7, .9), (.9, 1.01)):
        B = [r for r in both if x <= float(r["jev_p_usable"]) < y]
        bands.append(f"| {x:.1f} to {min(y, 1):.1f} | {len(B):,} | {sum(r['opus_verdict'] in USABLE for r in B) / len(B):.2f} |")
    f = {"n": f"{n:,}", "wa": f"{len({r['word_a'] for r in R}):,}", "wb": f"{len({r['word_b'] for r in R}):,}", "us": f"{ag['usable']:,}", "nu": f"{ag['not_usable']:,}",
         "di": f"{ag['disputed']:,}", "un": ag[""], "wu": f"{len({r['word_a'] for r in R if r['agreed'] == 'usable'}):,}", "sh": f"{share:.0%}",
         "ka": f"{(share - chance) / (1 - chance):.2f}", "ctl": len(K), "acc": sum(j["choice"] in USABLE for j in K), "sc": f"{sum(r['same_class'] == '0' for r in R):,}",
         "jm": ", ".join(sorted({r["jev_model"] for r in R})), "bands": "\n".join(bands), "per": sum(bool(r["person_verdict"]) for r in R),
         "letters": "\n".join(f"| `{x}` | {t} | {lo[x]:,} | {lj[x]:,} |" for x, t in [*LETTERS.items(), ("U", "cannot be decided (Jev was not given this choice)")])}
    card = CARD
    for k, v in f.items():
        card = card.replace("{" + k + "}", str(v))
    (a.out / "README.md").write_text(card, encoding="utf-8")
    (a.out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256((a.out / x).read_bytes()).hexdigest()}  {x}\n" for x in ("README.md", "substitutes.tsv")))
    print(n, dict(ag), "->", a.out)


CARD = """---
license: cc0-1.0
pretty_name: "Hebrew substitutes in a verse (model verdicts)"
language: [hbo]
task_categories: [text-classification]
tags: [biblical-hebrew, lexicography, lexical-substitution, model-generated]
configs:
- {config_name: default, data_files: substitutes.tsv, sep: "\\t"}
---
# Hebrew substitutes in a verse: verdicts of two models, v0.1

**Can Hebrew word b stand in the place of word a in this verse, with the meaning kept?** {n} pairs, each judged in one verse of the Tanakh by two language
models. Ids, verse references, letters and numbers only: no Hebrew words, no glosses.

> **Model-made, not checked by a person.** Every verdict comes from a language model. Two models that agree can share a mistake. `person_verdict` is there for a
> reader's own letter; {per} rows have one so far.

It goes with [semantic-neighbors](https://huggingface.co/datasets/bcv-commons/semantic-neighbors), which says whether two words are near in meaning in general.
This set is about one verse, and it has a **direction**: "snake" can stand for "cobra" and the verse stays true, not the other way round.

## Where to start

| `agreed` | rows | what |
|---|---|---|
| `usable` | {us} | both models say the meaning is kept (`S` or `G`): **take these first**; they give {wu} words a hint |
| `disputed` | {di} | one says so, the other not: order them by `jev_p_usable` |
| `not_usable` | {nu} | both say it is not kept |
| empty | {un} | the first model could not decide |

## Columns

| column | what |
|---|---|
| `word_a` | the word that stands in the verse: a MACULA lexeme, `hbo:6793a` (homonyms are kept apart) |
| `word_b` | the word put in its place |
| `verse` | the verse, MACULA's numbering |
| `agreed` | see above |
| `opus_verdict`, `jev_verdict` | the letter each model gave |
| `jev_p_usable` | Jev's own probability for `S` and `G` together |
| `person_verdict` | empty: for a person's letter |
| `same_class` | 1 = both are of one word class; 0 ({sc} rows) = a hint to the meaning, not a replacement in the sentence |
| `opus_model`, `opus_effort`, `opus_question`, `jev_model`, `date` | who judged; `opus_question` = the first 16 digits of a sha256 over the question as asked |

| letter | if b stood there | Opus | Jev |
|---|---|---|---|
{letters}

## How it was made

1. Pairs: `published_pairs.tsv` of semantic-neighbors, turned into exact words and looked at in both directions. Word a is a word for which our word links found no sure word in at least one of two
   present-day New Testaments (Swahili, Ganda), which does not prove that it has none; word b is known in at least one of them. So the words are a choice made for one use, not a sample of the
   Tanakh. {wa} words a, {wb} words b; no names; no Aramaic.
2. One verse for each word a, drawn at random from its places (17 words have more than one, by different pairs). A word with several senses is judged in the sense of that verse only.
3. First judge: Claude Opus 5.5 (Anthropic), shown the verse with a marked, b in its dictionary form and a verse with b.
4. Second judge: Jev ({jm}, TypeSafe), the same question and letters, without seeing the first verdict.

## How good is it

- The two models agree on usable or not in {sh} of the rows (kappa {ka}): moderate agreement.
- Random wrong pairs: Jev accepted {acc} of {ctl}; Opus 1 of 150 in an earlier round of this work.
- Where Jev is sure, Opus mostly agrees:

| `jev_p_usable` | rows | Opus says usable |
|---|---|---|
{bands}

Agreement is not correctness: how often the agreed rows are right is not known until a person has read a sample.

## Sources and licence

CC0. MACULA Hebrew (Clear Bible, CC BY 4.0) for text, word ids and classes; semantic-neighbors (CC0) for the pairs. The pairs were chosen and judged in
make-tanakh-research, the second judge and this set made in bcv-commons. Code: `datasets/macula/build_substitutes_model.py`.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["judge", "build"])
    ap.add_argument("--verdicts", type=Path, required=True)
    ap.add_argument("--jev", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--max-usd", type=float, default=1.0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    release_guard.check(a)
    if a.cmd == "build" and not a.out:
        ap.error("build needs --out")
    {"judge": judge, "build": build}[a.cmd](a)


if __name__ == "__main__":
    main()

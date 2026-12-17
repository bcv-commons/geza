"""greek-substitutes-model: can Greek word b stand in the place of word a in a verse of the New Testament? The Greek counterpart of
build_substitutes_model.py: same letters, judges, controls and columns; words are Strong's numbers, as in greek-semantic-neighbors.

    cd datasets && ../shoresh/.venv/bin/python -m macula.build_greek_substitutes_model opus  --task TASK.txt --store S.jsonl --out NEW.tsv [--limit N] [--dry-run]
    cd datasets && ../shoresh/.venv/bin/python -m macula.build_greek_substitutes_model judge --verdicts NEW.tsv --jev JEV.jsonl [--max-usd N] [--dry-run]
    cd datasets && ../shoresh/.venv/bin/python -m macula.build_greek_substitutes_model build --verdicts NEW.tsv --jev JEV.jsonl --out DIR

Pairs: the `llm` = yes pairs of --candidates (greek-semantic-neighbors), in both directions. One random verse for each word a. The text is MACULA's, without
punctuation.
"""
import argparse
import collections
import csv
import random
from pathlib import Path

from macula import build_substitutes_model as M
from macula.build_greek_neighbors import Words, gs

CANDIDATES = Path(__file__).parent / "data" / "greek-semantic-neighbors-v0.1-final" / "candidates.tsv"


class Text:
    def __init__(self):
        self.w, self.verse, self.at = Words(), collections.defaultdict(list), collections.defaultdict(list)
        for k, b, c, v, _lem, s, _g, t, _cl in self.w.rows:
            self.verse[(b, c, v)].append((k, t or ""))
            if gs(s):
                self.at[gs(s)].append((k, (b, c, v)))

    def mark(self, k, ref):
        return " ".join("«" + t + "»" if i == k else t for i, t in self.verse[ref])

    def name(self, x):
        return f"{self.w.lemma[x]} ({self.w.pos[x]})"

    def place(self, a):
        return random.Random("20261217|" + a).choice(self.at[a])

    def wrong(self, rng, a, hints, pairs):
        return rng.choice([b for b in hints if self.w.pos[b] == self.w.pos[a] and b != a and (a, b) not in pairs])


def opus(a):
    t, rng = Text(), random.Random(20261217)
    P = sorted({p for r in csv.DictReader(open(a.candidates, encoding="utf-8"), delimiter="\t") if r["llm"] == "yes"
                for p in ((r["strong_a"], r["strong_b"]), (r["strong_b"], r["strong_a"]))})
    pairs, hints, Q = set(P), sorted({b for _, b in P}), []

    def add(x, b, check):
        z, zb = t.place(x), rng.choice(t.at[b])
        Q.append({"a": x, "b": b, "ref": "{} {}:{}".format(*z[1]), "check": check, "text": f"Word A: {t.name(x)}\nVerse: {t.mark(*z)}\nWord B: {t.w.lemma[b]}\n"
                  f"B in a verse: {t.mark(*zb) if zb[1] != z[1] else '-'}"})
    for x, b in P:
        add(x, b, False)
    for x, _ in rng.sample(P, a.controls):
        add(x, t.wrong(rng, x, hints, pairs), True)
    rng.shuffle(Q)
    M.run_opus(Q, a, t.w.pos)


def judge(a):
    t, rows, rnd = Text(), M.table(a.verdicts), random.Random(4)
    pairs, hints = {(r["word_a"], r["hint_b"]) for r in rows}, sorted({r["hint_b"] for r in rows})

    def item(x, b, kind):
        z = t.place(x)
        o = [y for y in t.at[b] if y[1] != z[1]]
        return {"id": f"{x}|{b}|" + "{} {}:{}".format(*z[1]), "kind": kind, "state": {
            "verse": t.mark(*z), "word_A": t.name(x), "word_B": t.name(b), "verse_with_B": t.mark(*o[len(o) // 2]) if o else "-"}}
    Q = [item(r["word_a"], r["hint_b"], "pair") for r in rows]
    Q += [item(r["word_a"], t.wrong(rnd, r["word_a"], hints, pairs), "control") for r in rnd.sample(rows, M.CONTROLS)]
    M.run_jev(Q, a.jev, a, M.INSTRUCTIONS.replace("this verse of the Hebrew Bible", "this verse of the Greek New Testament").replace("Hebrew word B", "Greek word B"))


def build(a):
    uses = Words().n

    def more(R):
        ok = {(r["word_a"], r["word_b"]): r["agreed"] == "usable" for r in R}
        both = collections.Counter(v + ok[(y, x)] for (x, y), v in ok.items() if x < y)
        c = {}
        for nm, f in (("rare", lambda n: n <= 4), ("mid", lambda n: 5 <= n <= 9), ("freq", lambda n: n >= 10)):
            B = [r for r in R if f(uses[r["word_a"]])]
            u = [r for r in B if r["agreed"] == "usable"]
            c[nm] = f"{len(B):,} | {len(u):,} ({len(u) / len(B):.0%}) | {len({r['word_a'] for r in u}):,} of {len({r['word_a'] for r in B}):,}"
        return {"two": f"{both[2]:,}", "one": f"{both[1]:,}", "none": f"{both[0]:,}", "pairs": f"{sum(both.values()):,}", **c}
    a.verdicts, a.jev = [a.verdicts], [a.jev]
    M.write(a, CARD, (("all", lambda r: True),), more)


CARD = """---
license: cc0-1.0
pretty_name: "Greek substitutes in a verse (model verdicts)"
language: [grc]
task_categories: [text-classification]
tags: [koine-greek, new-testament, lexicography, lexical-substitution, strongs, model-generated]
configs:
- {config_name: default, data_files: substitutes.tsv, sep: "\\t"}
---
# Greek substitutes in a verse: verdicts of two models, v0.1

**Can Greek word b stand in the place of word a in this verse, with the meaning kept?** {n} rows: {pairs} pairs of New Testament words, each judged in both
directions, in one verse per word, by two language models. Numbers, verse references and letters only: no Greek words, no glosses.

> **Model-made, not checked by a person.** Every verdict comes from a language model. Two models that agree can share a mistake. `person_verdict` is there for a
> reader's own letter; {per} rows have one so far.

It goes with [greek-semantic-neighbors](https://huggingface.co/datasets/bcv-commons/greek-semantic-neighbors), which says whether two words are near in meaning
in general. This set is about one verse, and it has a **direction**: a wider word can often stand for a narrower one, not the other way round. The Hebrew
counterpart, with the same columns and letters, is [hebrew-substitutes-model](https://huggingface.co/datasets/bcv-commons/hebrew-substitutes-model).

## Where to start

| `agreed` | rows | what |
|---|---|---|
| `usable` | {us} | both models say the meaning is kept (`S` or `G`): **take these first**; they give {wu} of {wa} words a substitute |
| `disputed` | {di} | one says so, the other not: order them by `jev_p_usable` |
| `not_usable` | {nu} | both say it is not kept |
| empty | {un} | the first model could not decide |

## Columns

| column | what |
|---|---|
| `word_a` | the word that stands in the verse: a Strong's number, `G2217`. Words that share a number are one word here |
| `word_b` | the word put in its place |
| `verse` | the verse |
| `agreed` | see above |
| `opus_verdict`, `jev_verdict` | the letter each model gave |
| `jev_p_usable` | Jev's own probability for `S` and `G` together |
| `person_verdict` | empty: for a person's letter |
| `same_class` | 1 = both are of one word class; 0 ({sc} rows) = a hint to the meaning, not a replacement in the sentence |
| `opus_model`, `opus_effort`, `opus_question`, `jev_model`, `date` | who judged; `opus_question` = the first 16 digits of a sha256 over the question as asked |
| `batch` | 1 = the rows of v0.1 |

| letter | if b stood there | Opus | Jev |
|---|---|---|---|
{letters}

## How it was made

1. Pairs: all pairs of greek-semantic-neighbors v0.1 with `llm` = `yes`, in both directions. {wa} words; no names. A pair that set does not call near is not here,
   which does not mean it was judged wrong.
2. One verse for each word a, drawn at random from its places. A word with several senses is judged in the sense of that verse only. The text was shown without punctuation.
3. First judge: Claude Opus 5.5 (Anthropic), shown the verse with a marked, b in its dictionary form and a verse with b. The same model had called the pair near.
4. Second judge: Jev ({jm}, TypeSafe), the same question and letters, without seeing the first verdict.

## How good is it

| word a is used | rows | both usable | words with an agreed substitute |
|---|---|---|---|
| 1-4 times | {rare} |
| 5-9 times | {mid} |
| 10 times or more | {freq} |

- The two models agree on usable or not in {sh} of the rows (kappa {ka}): moderate agreement.
- Of the {pairs} pairs both models accept {two} in both directions, {one} in one direction only and {none} in neither. The two directions were judged in different verses,
  so a pair accepted one way only may work both ways elsewhere.
- Random wrong pairs: Jev accepted {acc} of {ctl}, Opus 1 of 200.
- Where Jev is sure, Opus mostly agrees:

| `jev_p_usable` | rows | Opus says usable |
|---|---|---|
{bands}

Agreement is not correctness: how often the agreed rows are right is not known until a person has read a sample.

## Sources and licence

CC0. MACULA Greek (Clear Bible, CC BY 4.0) for text, numbers and classes; greek-semantic-neighbors (CC0) for the pairs.
Code: `datasets/macula/build_greek_substitutes_model.py`.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["opus", "judge", "build"])
    ap.add_argument("--candidates", type=Path, default=CANDIDATES)
    for x in ("task", "store", "out", "verdicts", "jev"):
        ap.add_argument("--" + x, type=Path)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--controls", type=int, default=200)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--max-usd", type=float, default=1.0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"opus": opus, "judge": judge, "build": build}[a.cmd](a)


if __name__ == "__main__":
    main()

"""hebrew-substitutes-model: can Hebrew word b stand in the place of word a in a verse? Verdicts of two models, no person's yet.

    cd datasets && ../shoresh/.venv/bin/python -m macula.build_substitutes_model judge --verdicts SUBSTITUTES.tsv --jev JEV.jsonl [--max-usd N] [--dry-run]
    cd datasets && ../shoresh/.venv/bin/python -m macula.build_substitutes_model build --verdicts SUBSTITUTES.tsv [NEW.tsv ...] --jev JEV.jsonl [...] --out DIR

    cd datasets && ../shoresh/.venv/bin/python -m macula.build_substitutes_model opus --pairs PAIRS.tsv --task TASK.txt --closed CHAPTERS.tsv --store S.jsonl
                                                                                --out NEW.tsv [--limit N] [--dry-run]

SUBSTITUTES.tsv = research's list (make-tanakh-research, lab/rk/substitutes.py): pairs of exact words with a verse and the verdict of Claude Opus 5.5.
opus = the first judge on new pairs (word_a, hint_b, verse), in the form of research's program, so that old and new verdicts compare: Claude Opus 5.5, effort
medium, 10 items a request, through the `claude` command (the subscription), random wrong hints mixed in; resumable. A pair without a verse gets one
random open place of word a, the same for all pairs of that word. NEW.tsv has SUBSTITUTES.tsv's columns.
judge = the second judge, Jev (TypeSafe; key in shoresh/.env): the same question and letters, verse and word classes from MACULA, and 200 random wrong
hints as a control; resumable. build = substitutes.tsv (one batch per --verdicts file; ids, references, letters and numbers only), the card and SHA256SUMS.
"""
import argparse
import collections
import csv
import datetime
import hashlib
import json
import os
import random
import re
import sqlite3
import subprocess
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from macula import release_guard
from macula.build_greek_neighbors import ROOT, SPINE
from macula.build_hebrew_neighbors import Words

USABLE = ("S", "G")
CONTROLS = 200
OPUS = "claude-opus-5-5"
INSTRUCTIONS = ("Word A stands in this verse of the Hebrew Bible, marked « ». If Hebrew word B stood in A's place in this verse, in a fitting form, what would "
                "happen to the meaning of the verse? Judge A by its meaning in this verse and B by its usual meaning; ignore style and sound.")
LETTERS = {"S": "the same: the verse would say the same thing",
           "G": "more general: B names the wider kind or the plain action that A belongs to; the verse stays true but says less",
           "N": "more specific: B says something narrower that the verse does not say",
           "R": "related but different: the same scene or topic, but another thing, person, quality or action",
           "O": "opposite", "D": "nothing to do with A"}
HEAD = ["word_a", "word_b", "verse", "agreed", "opus_verdict", "jev_verdict", "jev_p_usable", "person_verdict", "same_class", "opus_model", "opus_effort",
        "opus_question", "jev_model", "date", "batch"]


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
    (verdicts,), (store,) = a.verdicts, a.jev
    run_jev(questions(table(verdicts)), store, a, INSTRUCTIONS)


def run_jev(Q, store, a, instructions):
    done = {json.loads(x)["id"] for x in open(store, encoding="utf-8")} if store.exists() else set()
    todo = [q for q in Q if q["id"] not in done]
    print(f"{len(Q)} questions, {len(todo)} to ask")
    if a.dry_run or not todo:
        return
    api = next(x.split("=", 1)[1].strip().strip("\"'") for x in open(ROOT / "shoresh" / ".env") if x.startswith("TYPESAFE_API_KEY="))

    def ask(q):
        body = json.dumps({"model": "jev-latest", "state": q["state"], "questions": {"v": {"type": "choice", "criteria": LETTERS, "instructions": instructions}}}).encode()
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
    with ThreadPoolExecutor(8) as ex, open(store, "a", encoding="utf-8") as f:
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


def opus(a):
    from macula import build_lxx_bridge_tiers as T
    w = Words("word")
    closed = {(r["book"], r["chapter"]) for r in table(a.closed)}
    verse, at = collections.defaultdict(list), collections.defaultdict(list)
    for r in csv.DictReader(open(T._src(T.HBO_URL, "MACULA_HBO_TSV"), encoding="utf-8"), delimiter="\t"):
        m = re.match(r"(\S+) (\d+):(\d+)", r["ref"])
        k, ref = r["xml:id"][1:], (m[1], int(m[2]), int(m[3]))
        verse[ref].append((k, r["text"] or "", r["after"] or ""))
        if (ref[0], str(ref[1])) not in closed and (ref[0], "all") not in closed and k in w.of:
            at[w.of[k]].append((k, ref))

    def mark(k, ref):
        return " ".join("".join(("«" + t + "»" if i == k else t) + s for i, t, s in verse[ref]).split())
    rng, rows, Q = random.Random(20261217), table(a.pairs), []
    pairs, hints = {(r["word_a"], r["hint_b"]) for r in rows}, sorted({r["hint_b"] for r in rows})

    def add(x, b, v, check):
        here = [z for z in at[x] if "{} {}:{}".format(*z[1]) == v]
        zb = rng.choice(at[b]) if at[b] else None
        Q.append({"a": x, "b": b, "ref": v, "check": check, "text": f"Word A: {w.lemma[x]} ({w.pos[x]})\nVerse: {mark(*here[0])}\nWord B: {w.lemma[b]}\n"
                  f"B in a verse: {mark(*zb) if zb and zb[1] != here[0][1] else '-'}"})
    for r in rows:
        if not r["verse"]:
            r["verse"] = "{} {}:{}".format(*random.Random("20261217|" + r["word_a"]).choice(at[r["word_a"]])[1])
        add(r["word_a"], r["hint_b"], r["verse"], False)
    for r in rng.sample(rows, a.controls):
        add(r["word_a"], rng.choice([b for b in hints if w.pos[b] == w.pos[r["word_a"]] and b != r["word_a"] and (r["word_a"], b) not in pairs]), r["verse"], True)
    rng.shuffle(Q)
    run_opus(Q, a, w.pos)


def run_opus(Q, a, pos):
    task = a.task.read_text(encoding="utf-8").rstrip("\n")
    done = {(x["a"], x["b"]) for x in map(json.loads, open(a.store, encoding="utf-8"))} if a.store.exists() else set()
    todo = [q for q in Q if (q["a"], q["b"]) not in done][:a.limit]
    print(f"{len(Q)} questions, {len(todo)} to ask")
    if a.dry_run:
        print(todo[0]["text"] if todo else "")
        return
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "CLAUDECODE", "CLAUDE_EFFORT", "CLAUDE_PID") and not k.startswith("CLAUDE_CODE_")}

    def one(b):
        prompt = "\n\n".join(f"Item {i}\n{q['text']}" for i, q in enumerate(b, 1))
        with tempfile.TemporaryDirectory() as d:
            p = subprocess.run(["claude", "-p", "--model", OPUS, "--effort", "medium", "--tools", "", "--strict-mcp-config", "--setting-sources", "",
                                "--no-session-persistence", "--system-prompt", task, "--output-format", "json"],
                               input=prompt, capture_output=True, text=True, cwd=d, env=env, timeout=1800)
        o = json.loads(p.stdout)
        if o.get("is_error"):
            raise RuntimeError(str(o.get("result"))[:300])
        return b, o["result"], sorted(o.get("modelUsage", {}))
    models = collections.Counter()
    jobs, t0 = [todo[i:i + 10] for i in range(0, len(todo), 10)], time.time()

    def keep(f, b, text):
        for ln in text.splitlines():
            x = re.match(r"\s*(?:Item )?(\d+)\t([^\t]*)\t([^\t]*)\t\s*([SGNRODU])\s*$", ln)
            if x and 1 <= int(x[1]) <= len(b):
                q = b[int(x[1]) - 1]
                f.write(json.dumps({"a": q["a"], "b": q["b"], "ref": q["ref"], "check": q["check"], "letter": x[4], "date": str(datetime.date.today()), "question":
                                    hashlib.sha256((task + "\n" + q["text"]).encode()).hexdigest()[:16], "note_a": x[2], "note_b": x[3]}, ensure_ascii=False) + "\n")
    stopped = None
    with ThreadPoolExecutor(a.workers) as ex, open(a.store, "a", encoding="utf-8") as f:
        for i in range(0, len(jobs), 4 * a.workers):                      # small rounds: an error or a usage limit ends the run, what is answered stays
            for fut in [ex.submit(one, b) for b in jobs[i:i + 4 * a.workers]]:
                try:
                    b, text, used = fut.result()
                except Exception as e:  # noqa: BLE001
                    stopped = str(e)[:300]
                    continue
                models.update(used)
                keep(f, b, text)
            f.flush()
            print(f"{min(i + 4 * a.workers, len(jobs))}/{len(jobs)} requests, {time.time() - t0:.0f} s", flush=True)
            if stopped:
                break
    S = [json.loads(x) for x in open(a.store, encoding="utf-8")]
    chk = [x for x in S if x["check"]]
    if stopped:
        print("STOPPED:", stopped)
    print("verdicts", len(S) - len(chk), "wrong hints accepted", sum(x["letter"] in USABLE for x in chk), "of", len(chk), "models", dict(models))
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("word_a\thint_b\tverse\tverdict\tsame_class\tjudge\teffort\tdate\tquestion\tperson_verdict\tv1_gate\n")
        for x in sorted((x for x in S if not x["check"]), key=lambda x: (x["a"], x["b"])):
            f.write("\t".join([x["a"], x["b"], x["ref"], x["letter"], str(int(pos[x["a"]] == pos[x["b"]])), OPUS, "medium", x["date"], x["question"], "", ""]) + "\n")


def build(a):
    write(a, CARD, (("batches 1-4", lambda r: r["batch"] != "5"), ("batch 5", lambda r: r["batch"] == "5")))


def kappa(B):
    """(share, kappa) of the two judges' agreement on usable or not"""
    B = [r for r in B if r["agreed"]]
    po, pj = (sum(r[c] in USABLE for r in B) / len(B) for c in ("opus_verdict", "jev_verdict"))
    share, chance = sum(r["agreed"] != "disputed" for r in B) / len(B), po * pj + (1 - po) * (1 - pj)
    return share, (share - chance) / (1 - chance)


def write(a, card, groups, more=lambda R: {}):
    """substitutes.tsv, the card and SHA256SUMS; groups = the columns of the table by Jev's probability; more = figures for the card of one language"""
    release_guard.check(a)
    A = [json.loads(x) for p in a.jev for x in open(p, encoding="utf-8")]
    J = {j["id"]: j for j in A if j["kind"] == "pair"}
    K = [j for j in A if j["kind"] == "control"]
    a.out.mkdir(parents=True, exist_ok=False)
    out = []
    for batch, r in ((str(i), r) for i, p in enumerate(a.verdicts, 1) for r in table(p)):
        j = J[key(r)]
        o, v = r["verdict"], j["choice"]
        agreed = "" if o == "U" else "disputed" if (o in USABLE) != (v in USABLE) else "usable" if o in USABLE else "not_usable"
        out.append([r["word_a"], r["hint_b"], r["verse"], agreed, o, v, f"{sum(j['p'].get(x, 0) for x in USABLE):.2f}", r["person_verdict"], r["same_class"],
                    r["judge"], r["effort"], r["question"], j["model"], r["date"], batch])
    out.sort()
    with open(a.out / "substitutes.tsv", "w", encoding="utf-8") as f:
        f.writelines("\t".join(x) + "\n" for x in [HEAD, *out])
    R = [dict(zip(HEAD, x)) for x in out]
    n, ag = len(R), collections.Counter(r["agreed"] for r in R)
    both = [r for r in R if r["agreed"]]
    share, kap = kappa(both)
    lo = collections.Counter(r["opus_verdict"] for r in R)
    lj = collections.Counter(r["jev_verdict"] for r in R)
    bands = []
    for x, y in ((0, .1), (.1, .3), (.3, .5), (.5, .7), (.7, .9), (.9, 1.01)):
        cells = []
        for _, f in groups:
            B = [r for r in both if f(r) and x <= float(r["jev_p_usable"]) < y]
            cells += [f"{len(B):,}", f"{sum(r['opus_verdict'] in USABLE for r in B) / len(B):.2f}" if B else "-"]
        bands.append(f"| {x:.1f} to {min(y, 1):.1f} | " + " | ".join(cells) + " |")
    batches = []
    for b in sorted({r["batch"] for r in R}):
        B = [r for r in R if r["batch"] == b]
        c = collections.Counter(r["agreed"] for r in B)
        batches.append(f"| {b} | {len(B):,} | {sum(r['opus_verdict'] in USABLE for r in B) / len(B):.0%} | {sum(r['jev_verdict'] in USABLE for r in B) / len(B):.0%} | {c['usable']:,} | "
                       f"{c['disputed']:,} | {c['not_usable']:,} | {kappa(B)[0]:.0%} | {kappa(B)[1]:.2f} | "
                       f"{len({r['word_a'] for r in B if r['agreed'] == 'usable'}):,} of {len({r['word_a'] for r in B}):,} |")
    places = collections.defaultdict(set)
    for r in R:
        places[r["word_a"]].add(r["verse"])
    f = {"batches": "\n".join(batches), "more": sum(len(x) > 1 for x in places.values()), "n": f"{n:,}", "wa": f"{len({r['word_a'] for r in R}):,}", "wb": f"{len({r['word_b'] for r in R}):,}", "us": f"{ag['usable']:,}", "nu": f"{ag['not_usable']:,}",
         "di": f"{ag['disputed']:,}", "un": ag[""], "wu": f"{len({r['word_a'] for r in R if r['agreed'] == 'usable'}):,}", "sh": f"{share:.0%}",
         "ka": f"{kap:.2f}", "ctl": len(K), "acc": sum(j["choice"] in USABLE for j in K), "sc": f"{sum(r['same_class'] == '0' for r in R):,}",
         "jm": ", ".join(sorted({r["jev_model"] for r in R})), "bands": "\n".join(bands), "per": sum(bool(r["person_verdict"]) for r in R),
         "letters": "\n".join(f"| `{x}` | {t} | {lo[x]:,} | {lj[x]:,} |" for x, t in [*LETTERS.items(), ("U", "cannot be decided (Jev was not given this choice)")])}
    f.update(more(R))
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
# Hebrew substitutes in a verse: verdicts of two models, v0.3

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
| `batch` | 1 = the rows of v0.1, 2 = those added in v0.2, 3 to 5 = new in v0.3 |

| letter | if b stood there | Opus | Jev |
|---|---|---|---|
{letters}

## How it was made

1. Pairs. Batch 1: `published_pairs.tsv` of semantic-neighbors, turned into exact words and looked at in both directions. Word a is a word for which our
   word links found no sure word in at least one of two present-day New Testaments (Swahili, Ganda), which does not prove that it has none; word b is known in
   at least one of them. Batch 2: the words a that got no usable hint from Opus in batch 1, with every other Hebrew word that semantic-neighbors v0.3 pairs with
   them (`llm` = `yes`), known in those New Testaments or not. Batches 3 to 5: word a is missing (in the sense above) and word b known in the same New Testament. Batch 3: pairs with
   `llm` = `yes`, word a had no agreed hint in v0.2. Batch 4: the same, for words that had one. **Batch 5: every other pair that semantic-neighbors looked at, where the
   model had said no or was never asked**, word a had no agreed hint in v0.2. So the words are a choice made for one use, not a sample of the Tanakh.
   {wa} words a, {wb} words b; no names; no Aramaic.
2. One verse for each word a, drawn at random from its places, a few chapters left out ({more} words have more than one, by different pairs). A word with several senses is judged in the sense of that verse only.
3. First judge: Claude Opus 5.5 (Anthropic), shown the verse with a marked, b in its dictionary form and a verse with b.
4. Second judge: Jev ({jm}, TypeSafe), the same question and letters, without seeing the first verdict.

## How good is it

- By batch (`agree` = both usable or both not; kappa = the same with chance taken out, 1 = full agreement):

| batch | rows | Opus: usable | Jev: usable | both usable | disputed | neither | agree | kappa | words a with an agreed hint |
|---|---|---|---|---|---|---|---|---|---|
{batches}

- Agreement is only fair to moderate. In batch 5 it looks high because most pairs there are plainly wrong.
- **Batch 5 is the weakest.** Good pairs are rare in it, so a mistake both models make weighs more among its `usable` rows. Leave it out where a wrong hint is costly.
- Batch 2 holds harder words: their first hints had all failed.
- Random wrong pairs: Jev accepted {acc} of {ctl}. Opus accepted 1 of 150 in an earlier round of batch 1, 1 of 60, 0 of 60 and 2 of 60 in batches 2 to 4, 5 of 300 in batch 5.
- Where Jev is sure, Opus mostly agrees:

| `jev_p_usable` | rows, batches 1-4 | Opus says usable | rows, batch 5 | Opus says usable |
|---|---|---|---|---|
{bands}

Agreement is not correctness: how often the agreed rows are right is not known until a person has read a sample.

## Sources and licence

CC0. MACULA Hebrew (Clear Bible, CC BY 4.0) for text, word ids and classes; semantic-neighbors (CC0) for the pairs. The pairs of batch 1 were chosen and judged
in make-tanakh-research; the other batches, the second judge and this set were made in bcv-commons. Code: `datasets/macula/build_substitutes_model.py`.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["opus", "judge", "build"])
    ap.add_argument("--verdicts", type=Path, nargs="+")
    ap.add_argument("--jev", type=Path, nargs="+")
    ap.add_argument("--out", type=Path)
    for x in ("pairs", "task", "closed", "store"):
        ap.add_argument("--" + x, type=Path)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--controls", type=int, default=60)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--max-usd", type=float, default=1.0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.cmd == "build" and not a.out:
        ap.error("build needs --out")
    {"opus": opus, "judge": judge, "build": build}[a.cmd](a)


if __name__ == "__main__":
    main()

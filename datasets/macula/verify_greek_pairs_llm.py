"""The llm column of the Greek and (--lang hbo) the Hebrew semantic neighbours: a Claude model judges candidate pairs (yes / no / unsure / opposite).

    cd datasets && ../shoresh/.venv/bin/python -m macula.verify_greek_pairs_llm --candidates DIR/candidates.tsv --out VERDICTS.tsv [--dry-run]

Asked: every pair at least one signal supports, every marked opposite, every pair of the first Hebrew file, and the three nearest neighbours of each word with under 10 uses.
The model sees the two Greek lemmas and their word classes, no English gloss and no signal, in an order that does not tell how the pair was found.
Paid: --dry-run counts and prints one request. --cap stops the run when the cost so far passes it. Resumable: pairs already in --out are skipped.
"""
from __future__ import annotations

import argparse
import collections
import csv
import os
import random
import re
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from macula.build_greek_neighbors import ROOT, SPINE, Words

PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}      # USD per million tokens, 2026-11
PER_CALL = 40
SYSTEM = """You are a lexicographer of Koine Greek. For each numbered pair of Greek words, judge their meaning as the New Testament uses them.
yes = synonyms, or close enough that a lexicon would treat them under one narrow concept
opposite = antonyms or a fixed contrast
no = anything else: merely the same topic, the same word family with another meaning, two members of a list (two numbers, two animals), or words that only occur together
unsure = you cannot tell
Be strict: many of the pairs are wrong. Answer with one line per pair and nothing else: the number, a space, the verdict."""


HEBREW = (SYSTEM.replace("of Koine Greek", "of Biblical Hebrew and Aramaic").replace("pair of Greek words", "pair of Hebrew or Aramaic words")
          .replace("the New Testament uses", "the Hebrew Bible uses").replace("the same word family", "the same root"))


BY_WORD = HEBREW.replace("Be strict:", "Words that share their letters with another word come with a phrase in which they stand, marked « ». Work out from the phrase which "
                         "word it is and what it means there, then judge that word. Never judge the better-known word with the same letters: if the phrase shows "
                         "another meaning, the pair is a no even when the better-known word would be a yes.\nBe strict:").replace(
    "Answer with one line per pair and nothing else: the number, a space, the verdict.",
    "Answer with one line per pair and nothing else: the number, a bar |, what the first word means (1-4 words, for a word with a phrase: in that phrase), "
    "a bar |, what the second word means, a bar |, the verdict.")                  # the meanings make it read the phrase; they are not kept
BY_WORD_CALL = 20


def phrases(w):
    """{word: a short Hebrew phrase with it}, for words whose Strong's number stands for more than one: its middle occurrence, 2 words on each side"""
    verse, at = collections.defaultdict(list), collections.defaultdict(list)
    for k, b, c, v, n, t, after in sqlite3.connect(f"file:{SPINE}?mode=ro", uri=True).execute(
            "SELECT key, book, chapter, verse, word, text, after FROM macula_words WHERE lang='hbo' ORDER BY key"):
        u = w.of[k]
        V = verse[(b, c, v)]
        if not V or V[-1][0] != n:
            V.append([n, "", set()])
        V[-1][1] += re.sub(r"[\u0591-\u05AF]", "", t or "")                     # vowels stay, accents go
        V[-1][2].add(u)
        if u in w.content and len(w.words_of[w.number[u]]) > 1:
            at[u].append(((b, c, v), len(V) - 1))
    out = {}
    for u, x in at.items():
        ref, i = x[len(x) // 2]
        V = verse[ref]
        out[u] = " ".join(("«" + t + "»") if j == i else t for j, (_n, t, _u) in enumerate(V) if abs(j - i) <= 2)
    return out


def item(i, a, b, w):
    def show(x):
        p = getattr(w, "phrase", {}).get(x)
        if not p:
            return f"{w.lemma[x]} ({w.pos[x]})"
        c = w.words_of[w.number[x]]
        return f"{w.lemma[x]} ({w.pos[x]}, " + ("NOT the usual word with these letters, but the one in: " if c[x] < .5 * sum(c.values()) else "as in: ") + p + ")"
    return f"{i}. {show(a)} - {show(b)}"


def ask(client, model, batch, w, system=SYSTEM):
    text = "\n".join(item(i, a, b, w) for i, (a, b) in enumerate(batch, 1))
    r = client.messages.create(model=model, max_tokens=16000, system=system, output_config={"effort": "low"}, messages=[{"role": "user", "content": text}])
    got = {}
    if r.stop_reason == "end_turn":
        for n, v in re.findall(r"^\s*(\d+)[.:]?\s*(?:\|.*\||\s)\s*(yes|no|unsure|opposite)\s*$", "".join(b.text for b in r.content if b.type == "text"), re.M):
            if 1 <= int(n) <= len(batch):
                got[batch[int(n) - 1]] = v
    pin, pout = PRICES[model]
    return got, (r.usage.input_tokens * pin + r.usage.output_tokens * pout) / 1e6


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--candidates", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model", default="claude-opus-5-5", choices=list(PRICES))
    ap.add_argument("--cap", type=float, default=0, help="USD")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--lang", default="grc", choices=["grc", "hbo"])
    ap.add_argument("--by-word", action="store_true", help="Hebrew by exact word: ask the pairs that have no verdict yet")
    ap.add_argument("--also", type=Path, help="a table word_a, hint_b: pairs to ask too, if they are candidates")
    a = ap.parse_args()
    system = BY_WORD if a.by_word else HEBREW if a.lang == "hbo" else SYSTEM
    if a.lang == "hbo":
        from macula.build_hebrew_neighbors import Words as HebrewWords
        w = HebrewWords("word" if a.by_word else "number")
        if a.by_word:
            w.phrase = phrases(w)
    else:
        w = Words()
    A, B = ("word_a", "word_b") if a.by_word else ("strong_a", "strong_b")
    done = set()
    if a.out.exists():
        done = {(r[A], r[B]) for r in csv.DictReader(open(a.out, encoding="utf-8"), delimiter="\t")}
    also = {tuple(sorted((r["word_a"], r["hint_b"]))) for r in csv.DictReader((x for x in open(a.also, encoding="utf-8") if x[0] != "#"), delimiter="\t")} if a.also else set()
    rows = list(csv.DictReader(open(a.candidates, encoding="utf-8"), delimiter="\t"))
    first = {(r[A], r[B]) for r in rows if int(r["voices"])} | also                # by word these go first, should the cap end the run
    P = [(r[A], r[B]) for r in rows
         if not (a.by_word and r["llm"]) and (
             int(r["voices"]) or r["opposite"] or (r.get("v1_gate") and not a.by_word) or (r[A], r[B]) in also
             or (int(r["uses_a"]) < 10 and int(r["order_a"]) <= 3) or (int(r["uses_b"]) < 10 and int(r["order_b"]) <= 3))]
    P = [p for p in P if p not in done]
    random.Random(1).shuffle(P)
    if a.by_word:
        P.sort(key=lambda p: p not in first)
    P = P[:a.limit] if a.limit else P
    size = BY_WORD_CALL if a.by_word else PER_CALL
    Q = [P[i:i + size] for i in range(0, len(P), size)]
    print(f"{len(P)} pairs to ask, {len(Q)} calls, {len(done)} done before")
    if a.dry_run:
        print(system, "\n---\n" + "\n".join(item(i, x, y, w) for i, (x, y) in enumerate(Q[0], 1)))
        return
    if not a.cap:
        sys.exit("give --cap (USD)")
    import anthropic
    env = ROOT / "shoresh" / ".env"
    if not os.environ.get("ANTHROPIC_API_KEY") and env.exists():
        for line in env.read_text().splitlines():
            if line.startswith("ANTHROPIC_API_KEY="):
                os.environ["ANTHROPIC_API_KEY"] = line.split("=", 1)[1].strip().strip("\"'")
    client, cost, n = anthropic.Anthropic(max_retries=5), 0.0, 0
    new = not a.out.exists()
    with open(a.out, "a", encoding="utf-8") as f, ThreadPoolExecutor(6) as ex:
        if new:
            f.write(f"{A}\t{B}\tverdict\tmodel\n")
        for i in range(0, len(Q), 12):
            if cost >= a.cap:
                print("cap reached")
                break
            for got, c in ex.map(lambda b: ask(client, a.model, b, w, system), Q[i:i + 12]):
                cost += c
                n += len(got)
                f.writelines(f"{x}\t{y}\t{v}\t{a.model}\n" for (x, y), v in got.items())
            f.flush()
            print(f"{n} verdicts, USD {cost:.2f}", flush=True)


if __name__ == "__main__":
    main()

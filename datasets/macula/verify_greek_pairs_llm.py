"""The llm column of the Greek and (--lang hbo) the Hebrew semantic neighbours: a Claude model judges candidate pairs (yes / no / unsure / opposite).

    cd datasets && ../shoresh/.venv/bin/python -m macula.verify_greek_pairs_llm --candidates DIR/candidates.tsv --out VERDICTS.tsv [--dry-run]

Asked: every pair at least one signal supports, every marked opposite, every pair of the first Hebrew file, and the three nearest neighbours of each word with under 10 uses.
The model sees the two Greek lemmas and their word classes, no English gloss and no signal, in an order that does not tell how the pair was found.
Paid: --dry-run counts and prints one request. --cap stops the run when the cost so far passes it. Resumable: pairs already in --out are skipped.
"""
from __future__ import annotations

import argparse
import csv
import os
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from macula.build_greek_neighbors import ROOT, Words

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


def ask(client, model, batch, w, system=SYSTEM):
    text = "\n".join(f"{i}. {w.lemma[a]} ({w.pos[a]}) - {w.lemma[b]} ({w.pos[b]})" for i, (a, b) in enumerate(batch, 1))
    r = client.messages.create(model=model, max_tokens=16000, system=system, output_config={"effort": "low"}, messages=[{"role": "user", "content": text}])
    got = {}
    if r.stop_reason == "end_turn":
        for n, v in re.findall(r"^\s*(\d+)[.:]?\s+(yes|no|unsure|opposite)\s*$", "".join(b.text for b in r.content if b.type == "text"), re.M):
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
    a = ap.parse_args()
    system = HEBREW if a.lang == "hbo" else SYSTEM
    if a.lang == "hbo":
        from macula.build_hebrew_neighbors import Words as HebrewWords
        w = HebrewWords()
    else:
        w = Words()
    done = set()
    if a.out.exists():
        done = {(r["strong_a"], r["strong_b"]) for r in csv.DictReader(open(a.out, encoding="utf-8"), delimiter="\t")}
    P = [(r["strong_a"], r["strong_b"]) for r in csv.DictReader(open(a.candidates, encoding="utf-8"), delimiter="\t")
         if int(r["voices"]) or r["opposite"] or r.get("v1_gate") or (int(r["uses_a"]) < 10 and int(r["order_a"]) <= 3) or (int(r["uses_b"]) < 10 and int(r["order_b"]) <= 3)]
    P = [p for p in P if p not in done]
    random.Random(1).shuffle(P)
    P = P[:a.limit] if a.limit else P
    B = [P[i:i + PER_CALL] for i in range(0, len(P), PER_CALL)]
    print(f"{len(P)} pairs to ask, {len(B)} calls, {len(done)} done before")
    if a.dry_run:
        print(system, "\n---\n" + "\n".join(f"{i}. {w.lemma[x]} ({w.pos[x]}) - {w.lemma[y]} ({w.pos[y]})" for i, (x, y) in enumerate(B[0], 1)))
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
            f.write("strong_a\tstrong_b\tverdict\tmodel\n")
        for i in range(0, len(B), 12):
            if cost >= a.cap:
                print("cap reached")
                break
            for got, c in ex.map(lambda b: ask(client, a.model, b, w, system), B[i:i + 12]):
                cost += c
                n += len(got)
                f.writelines(f"{x}\t{y}\t{v}\t{a.model}\n" for (x, y), v in got.items())
            f.flush()
            print(f"{n} verdicts, USD {cost:.2f}", flush=True)


if __name__ == "__main__":
    main()

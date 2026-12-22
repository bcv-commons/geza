# SPDX-License-Identifier: MIT
"""Our numbered Greek tree held against the source's fuller files, which mark the heads (greek_nodes.py).

    words    every word once in both, with the same marks
    groups   the same set of words is the same group; one that is only in one of the two fits inside the other's groups (finer) or crosses one
    heads    which PART is the head, not which word: so one custom low down is not counted again in every group above it. Where the
             source has more steps, its heads are followed down to the step of ours
    links    the pairs the loop uses (real.named_links), from our relations and from the source's heads
Nothing is corrected here; every difference is counted by the source's rule name and can be drawn by lot."""
from __future__ import annotations

import collections
import csv
from pathlib import Path

from . import greek as O, greek_nodes as S, numbers as N

MARKS = {"Person": ("person", None), "Number": ("number", N.NUMBER), "Gender": ("gender", N.GENDER), "Case": ("case", N.CASE), "Tense": ("tense", N.TENSE),
         "Voice": ("voice", N.VOICE), "Mood": ("mood", N.MOOD), "Degree": ("degree", N.DEGREE)}


class Ours:
    """A numbered tree read back from its folder."""

    def __init__(self, folder):
        rd = lambda f: [{k: int(v) for k, v in r.items()} for r in csv.DictReader(open(Path(folder) / f, encoding="utf-8"), delimiter="\t")]
        self.words, self.groups = {w["id"]: w for w in rd("words.tsv")}, {g["id"]: g for g in rd("groups.tsv")}
        self.rules = {int(r["number"]): r["source rule"] for r in csv.DictReader(open(Path(folder) / "rules.tsv", encoding="utf-8"), delimiter="\t")}
        self.index()

    @classmethod
    def of(cls, words, groups, rules):
        """The same from rows in memory."""
        one = cls.__new__(cls)
        one.words, one.groups, one.rules = {w["id"]: w for w in words}, {g["id"]: g for g in groups}, rules
        one.index()
        return one

    def index(self):
        self.cover, self.parts = collections.defaultdict(set), collections.defaultdict(list)
        for w in self.words.values():
            child, up = ("w", w["id"]), w["parent"]
            self.parts[up].append(child)
            while up in self.groups:
                self.cover[up].add(w["id"])
                up = self.groups[up]["parent"]
        for g in self.groups.values():
            if g["parent"] in self.groups:
                self.parts[g["parent"]].append(("g", g["id"]))
        self.by_words = collections.defaultdict(list)
        for i, ws in self.cover.items():
            if len(self.parts[i]) > 1:
                self.by_words[frozenset(ws)].append(i)

    def head_part(self, i) -> frozenset:
        """The words of the part of group i that holds its head."""
        h = self.groups[i]["head"]
        for kind, k in self.parts[i]:
            ws = {k} if kind == "w" else self.cover[k]
            if h in ws:
                return frozenset(ws)
        return frozenset()

    def their_head(self, i, group) -> tuple:
        """(rule, words) of the source's head part, followed down while it still holds more than one of our parts: where we have three parts side by side
        the source may have two, one inside the other. The rule is that of the group in which the choice falls."""
        mine = [{k} if kind == "w" else self.cover[k] for kind, k in self.parts[i]]
        while True:
            rule, group = group.rule, group.parts[group.head]
            ws = frozenset(group.words)
            if not group.parts or sum(bool(ws & m) for m in mine) < 2:
                return rule, ws


def words(ours, sentences) -> tuple:
    """(how many in both, differences: Counter of (mark, ours, theirs), words only in one)."""
    out, seen = collections.Counter(), collections.Counter()
    for s in sentences:
        for p in S.leaves(s):
            seen[p.word] += 1
            w = ours.words.get(p.word)
            if w is None:
                continue
            for theirs, (mark, table) in MARKS.items():
                v = p.marks.get(theirs)
                k = O.PERSONS.get((v or "").lower(), 0) if table is None else N.number(table, O.NAMES.get((v or "").lower(), (v or "").lower())) if v else 0
                if k != w[mark]:
                    out[mark, w[mark], v or "-"] += 1
            digits = "".join(c for c in p.marks.get("StrongNumber", "") if c.isdigit())
            if int(digits or 0) != w["lexeme"]:
                out["lexeme", w["lexeme"], p.marks.get("StrongNumber", "-")] += 1
    once = sum(n == 1 for n in seen.values())
    return {"in both": len(seen.keys() & ours.words.keys()), "once": once, "only ours": sorted(ours.words.keys() - seen.keys()), "only theirs": sorted(seen.keys() - ours.words.keys())}, out


def crosses(ws, others) -> bool:
    return any(ws & o and not ws <= o and not o <= ws for o in others)


def groups(ours, sentences):
    """One row per group of the source and per group only in ours: {"rule", "state": same head | other head | finer | crosses, "words", "ours", "theirs"}."""
    theirs, at = collections.defaultdict(list), collections.defaultdict(list)
    for s in sentences:
        for g in S.groups(s):
            theirs[frozenset(g.words)].append(g)
    ours_at = collections.defaultdict(list)
    for ws in ours.by_words:
        for w in ws:
            ours_at[w].append(ws)
    for ws in theirs:
        for w in ws:
            at[w].append(ws)
    for ws, them in theirs.items():
        mine = ours.by_words.get(ws)
        if not mine:
            near = {o for w in ws for o in ours_at[w]}
            yield {"rule": them[0].rule, "state": "crosses" if crosses(ws, near) else "finer", "words": ws, "ours": None, "theirs": frozenset(them[0].parts[them[0].head].words), "cat": them[0].cats[0]}
            continue
        a, (rule, b) = ours.head_part(mine[-1]), ours.their_head(mine[-1], them[0])
        yield {"rule": rule, "state": "same head" if b <= a else "other head", "words": ws, "ours": a, "theirs": b, "cat": them[0].cats[0]}
    for ws, mine in ours.by_words.items():
        if ws not in theirs:
            near = {o for w in ws for o in at[w]}
            yield {"rule": ours.rules.get(ours.groups[mine[-1]]["rule"], ""), "state": "only ours, crosses" if crosses(ws, near) else "only ours, finer", "words": ws, "ours": ours.head_part(mine[-1]), "theirs": None, "cat": ""}

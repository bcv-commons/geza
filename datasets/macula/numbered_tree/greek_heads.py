# SPDX-License-Identifier: MIT
"""The numbered Greek tree with its heads mended by the source's fuller files (greek_nodes.py).

Settled with the owner on 2026-12-18. Where our head part and the source's differ, the source's is taken, except where it is only another habit:
    a joining word and its clause      ours: the clause
    a clause with a linking verb       ours: the verb              (what is said is kept as `content`)
An article that repeats a noun's article before something said of that noun ("the Father, the in heaven"; "James, the of Zebedee") does not stand for a
noun: it hangs on its group like every other article, and the group describes the noun or, with "of", is its owner (2026-12-19). Where no noun stands
beside it ("those in the house", "the things of God") the article is the head.
In "not X but Y" the head is Y, and "not" goes into a group of its own with X, so that it hangs on X.
Every cell that changes is returned with its old value and the reason; nothing else changes. Three columns are new in the groups: `content` (the word of
meaning), `article` (the group has an article), `clause` (its kind by the source, numbers.CLAUSE_TYPE)."""
from __future__ import annotations

import re

from . import against, greek, greek_nodes as S, numbers as N

NODE_COLUMNS = greek.NODE_COLUMNS + ("content", "article", "clause")
CHANGE_COLUMNS = ("what", "id", "column", "old", "new", "source rule", "why")
AGAIN = {"NpPp": 2, "NPofNP": 1}          # source rule: what the group is to the noun beside it
BY_WORD = ("PrepNp", "NP-Prep")
JOINING = ("Conj-CL", "sub-CL", "that-VP")
LINKING = re.compile(r"(^|-)VC(-|$)|^BeVerb$")
NOT_BUT = re.compile(r"^not.*but")
CLAUSE, RUN = 200, 210
TYPES = {"VerbElided": "verb left out", "Verbless": "never had a verb", "Minor": "minor"}


def habit(rule) -> str:
    return "joining word" if rule in JOINING else "linking verb" if LINKING.search(rule) else ""


def mend(tree, sentences) -> list:
    """Changes `tree` (greek.build) in place; gives the rows of changes."""
    ours = against.Ours.of(tree.words, tree.nodes, {n: name for name, n in tree.rules.items()})
    words, groups, parts, cover = ours.words, ours.groups, ours.parts, ours.cover
    theirs = {}
    for s in sentences:
        for g in S.groups(s):
            theirs.setdefault(frozenset(g.words), g)
    changes = []
    row = lambda part: (words if part[0] == "w" else groups)[part[1]]
    of = lambda part: {part[1]} if part[0] == "w" else cover[part[1]]
    kind = lambda part: words[part[1]]["class"] if part[0] == "w" else groups[part[1]]["class"]

    def put(part, column, new, rule, why):
        r = row(part)
        if r[column] != new:
            changes.append({"what": "word" if part[0] == "w" else "group", "id": part[1], "column": column, "old": r[column], "new": new, "source rule": rule, "why": why})
            r[column] = new

    chosen, meant = {}, {}
    for i, g in groups.items():
        if not parts[i]:
            continue
        chosen[i] = next(p for p in parts[i] if g["head"] in of(p))
        g.update(content=0, article=int(any(p[0] == "w" and words[p[1]]["class"] == 40 for p in parts[i])), clause=0)
    for ws, ids in ours.by_words.items():
        g = theirs.get(ws)
        if g is None:
            continue
        i = ids[-1]
        rule, want = ours.their_head(i, g)
        if g.article:
            groups[i]["article"] = 1
        if g.clause:
            groups[i]["clause"] = N.number(N.CLAUSE_TYPE, TYPES[g.clause])
        if not groups[i]["rule"] and g.rule:
            put(("g", i), "rule", tree._rule(g.rule), g.rule, "name from the fuller files")
        old = chosen[i]
        if want <= of(old):
            continue
        new = next(p for p in parts[i] if want & of(p))
        mine = habit(rule)
        if mine:
            if mine != "joining word":
                meant[i] = new
            continue
        chosen[i] = new
        put(new, "relation", 0, rule, "now the head")
        if groups[i]["class"] == CLAUSE:
            continue                                    # the parts of a clause have roles, not relations
        c = kind(old)
        if groups[i]["class"] == RUN and not NOT_BUT.search(rule):
            put(old, "relation", 7 if c in (51, 52) else 4, rule, "no longer the head")     # the parts of a run stay joined whichever leads
        elif groups[i]["class"] == RUN:
            if c == 31 and old[0] == "w":
                after = [p for p in parts[i] if min(of(p)) > old[1] and row(p)["relation"] == 4]
                if after and min(after, key=lambda p: min(of(p))) != new:
                    with_not(tree, ours, i, old, min(after, key=lambda p: min(of(p))), rule, put, chosen, changes)
                    continue
            put(old, "relation", 7 if c in (51, 52) else 2 if c == 31 else 4, rule, "no longer the head")
        else:
            put(old, "relation", 3 if c == 40 else 7 if c in (51, 52) else 9 if c == 50 and old[0] == "w" else 2, rule, "no longer the head")

    for i, part in list(chosen.items()):
        rule, g = tree_rule(tree, groups[i]["rule"]), groups[i]
        if rule in AGAIN and g["relation"] == 5 and part[0] == "w" and words[part[1]]["class"] == 40 and len(parts[i]) == 2:
            new = next(p for p in parts[i] if p != part)
            chosen[i] = new
            put(new, "relation", 0, rule, "an article again beside its noun: not the head")
            put(part, "relation", 3, rule, "an article again beside its noun: not the head")
            put(("g", i), "relation", AGAIN[rule], rule, "an article again beside its noun: what is said of the noun")

    # head words, from the bottom up
    done = {}

    def top(i) -> tuple:
        """(head word, word of meaning)."""
        if i not in done:
            part = chosen[i]
            h, c = (part[1],) * 2 if part[0] == "w" else top(part[1])
            m = meant.get(i)
            if m:
                c = m[1] if m[0] == "w" else top(m[1])[1]
            done[i] = h, c
        return done[i]

    for i in list(chosen):
        g, (h, c) = groups[i], top(i)
        if g["head"] != h:
            put(("g", i), "head", h, tree_rule(tree, g["rule"]), "the source's head" if chosen[i] and h not in of_old(ours, chosen, i, g["head"]) else "follows a part inside it")
            if 100 < g["class"] < CLAUSE and i not in tree.fixed and tree.cats.get(i):
                put(("g", i), "class", 100 + words[h]["class"], tree_rule(tree, g["rule"]), "class of its head")
        g["content"] = c

    def stands_on(i) -> tuple:
        """(class, kind, preposition) of a group; one without a category of its own has those of the part it stands on"""
        g = groups[i]
        part = chosen.get(i)
        if tree.cats.get(i) or g["class"] in (RUN, 300) or part is None:
            return g["class"], g["kind"], g.get("prep", 0)
        return (100 + words[part[1]]["class"], 0, 0) if part[0] == "w" else stands_on(part[1])

    for i, g in groups.items():
        if not tree.cats.get(i) and g["class"] not in (RUN, 300) and i in chosen:
            k, kind, prep = stands_on(i)
            put(("g", i), "class", k, tree_rule(tree, g["rule"]), "class of the part it stands on")
            g["kind"], g["prep"] = (kind or 2 if k == CLAUSE else 0), (prep if k == 150 else 0)
    for g in groups.values():
        g.setdefault("content", 0), g.setdefault("article", 0), g.setdefault("clause", 0)
    # who leads a run: the part the source marks (its head in the fuller files); the first in the text only where the source has no such group
    tree.runs = {"led by the part the source marks": 0, "no mark: led by the first in the text": 0, "no mark: led by another part": 0}
    for i, g in groups.items():
        if g["class"] == RUN and i in chosen:
            first = min((p for p in parts[i] if row(p)["relation"] in (0, 4)), key=lambda p: min(of(p)))
            tree.runs["led by the part the source marks" if frozenset(cover[i]) in theirs and ours.by_words[frozenset(cover[i])][-1] == i else
                      "no mark: led by the first in the text" if chosen[i] == first else "no mark: led by another part"] += 1
    return changes


def of_old(ours, chosen, i, old) -> set:
    """Words of the chosen part when the old head is in it too (then the change comes from below), else none."""
    part = chosen[i]
    ws = {part[1]} if part[0] == "w" else ours.cover[part[1]]
    return ws if old in ws else set()


def tree_rule(tree, number) -> str:
    return next((name for name, n in tree.rules.items() if n == number), "") if number else ""


def with_not(tree, ours, i, no, x, rule, put, chosen, changes):
    """A group of its own for "not" and the X it denies, in the place X had."""
    ws = {no[1]} | ({x[1]} if x[0] == "w" else ours.cover[x[1]])
    new = len(tree.nodes) + 1
    g = dict(ours.groups[i], id=new, prep=0, parent=i, role=0, relation=4, head=x[1] if x[0] == "w" else ours.groups[x[1]]["head"], first=min(ws), last=max(ws), kind=0, rule=0,
             content=0, article=0, clause=0)
    g["class"] = 100 + ours.words[g["head"]]["class"]
    tree.nodes.append(g)
    ours.groups[new], ours.cover[new], ours.parts[new], chosen[new] = g, ws, [no, x], x
    ours.parts[i] = [p for p in ours.parts[i] if p not in (no, x)] + [("g", new)]
    changes.append({"what": "group", "id": new, "column": "id", "old": 0, "new": new, "source rule": rule, "why": "new: not + what it denies"})
    for p, r in ((no, 2), (x, 0)):
        put(p, "parent", new, rule, "not + what it denies")
        put(p, "relation", r, rule, "not + what it denies")

# SPDX-License-Identifier: MIT
"""Is a numbered tree whole? The same report for every source tree."""
import collections


def report(words: list, nodes: list) -> dict:
    node = {n["id"]: n for n in nodes}
    out, bad = {}, collections.Counter()
    out["words"], out["groups"] = len(words), len(nodes)
    out["ids unique"] = len({w["id"] for w in words}) == len(words) and len(node) == len(nodes)
    # every word and group hangs on a group, and every chain ends at a sentence
    def root(i):
        seen = set()
        while i in node and node[i]["parent"]:
            if i in seen:
                return None
            seen.add(i)
            i = node[i]["parent"]
        return i if i in node and node[i]["class"] == 300 else None
    bad["word without its group"] = sum(w["parent"] not in node for w in words)
    bad["group not under a sentence"] = sum(root(n["id"]) is None for n in nodes)
    bad["word in another sentence than its group"] = sum(w["parent"] in node and node[w["parent"]]["sentence"] != w["sentence"] for w in words)
    # heads: inside the group's own words
    under = collections.defaultdict(set)
    for w in words:
        i, seen = w["parent"], set()
        while i in node and i not in seen:
            seen.add(i)
            under[i].add(w["id"])
            i = node[i]["parent"]
    bad["group without a head among its words"] = sum(n["head"] not in under[n["id"]] for n in nodes if n["class"] != 300 or under[n["id"]])
    bad["group with no class"] = sum(not n["class"] for n in nodes)
    bad["clause without a kind"] = sum(n["class"] == 200 and not n["kind"] for n in nodes)
    in_clause = 0
    for w in words:
        i, seen = w["parent"], set()
        while i in node and node[i]["class"] != 200 and i not in seen:
            seen.add(i)
            i = node[i]["parent"]
        in_clause += i in node and node[i]["class"] == 200
    out["words inside a clause"] = round(in_clause / len(words), 4)
    out["words with lexeme 0"] = sum(not w["lexeme"] for w in words)
    out["words with class 90 (other)"] = sum(w["class"] == 90 for w in words)
    # what is not named: a part of a clause without a role, a part of another group that is not its head and has no relation
    heads = {(n["id"], n["head"]) for n in nodes}
    parts = [(p, node[p["parent"]], "word" if "lexeme" in p else "group") for p in words + nodes if p["parent"] in node]
    clause_parts = [(p, g, k) for p, g, k in parts if g["class"] == 200]
    roles = collections.Counter(g["id"] for p, g, _ in clause_parts if p["role"])
    # a clause none of whose parts has a role wraps another clause (a joining word, an article or a particle before it): the clause
    # inside is its head and needs no role (geza and lashon, 2026-12-22)
    wrapped = lambda p, g, k: not roles[g["id"]] and (_is_head(p, g, k) or p["relation"])
    out["clause parts without a role"] = (sum(not p["role"] and not _marker(p) and not wrapped(p, g, k) for p, g, k in clause_parts), len(clause_parts))
    group_parts = [p for p, g, k in parts if g["class"] not in (200, 300) and not _is_head(p, g, k)]
    out["group parts (not head) without a relation"] = (sum(not p["relation"] for p in group_parts), len(group_parts))
    out["faults"] = {k: v for k, v in bad.items()}
    out["whole"] = out["ids unique"] and not any(bad.values())
    return out


def _marker(p) -> bool:
    return p.get("relation") in (3, 7)          # a joining word; an article before a clause


def _is_head(p, g, kind) -> bool:
    return (kind == "word" and p["id"] == g["head"]) or (kind == "group" and p["head"] == g["head"])

# SPDX-License-Identifier: MIT
"""The Greek New Testament as a numbered tree, from MACULA Greek's lowfat files (Nestle 1904, CC BY 4.0).

Words keep MACULA's id as a number (n40001001001 -> 40001001001). Groups get numbers of their own. The files mark no heads:
the head of a group and the relation of each other part are read from the group's class, its rule and the classes of its
parts (see `_decide`). What no rule here decides stays 0 and is counted by `check`.
"""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from . import numbers as N

XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
WORD = {"noun": 10, "verb": 20, "pron": 12, "num": 13, "adj": 30, "adv": 31, "det": 40, "prep": 50, "conj": 51, "ptcl": 52, "intj": 53}
ROLE = {"v": 1, "vc": 1, "s": 2, "o": 3, "o2": 4, "io": 5, "p": 6, "adv": 7, "aux": 8}
MARKS = {"person": N.PERSON, "number": N.NUMBER, "gender": N.GENDER, "case": N.CASE, "tense": N.TENSE, "voice": N.VOICE,
         "mood": N.MOOD, "degree": N.DEGREE}
NAMES = {"middlepassive": "middle or passive", "first": "first", "second": "second", "third": "third"}
PERSONS = {"first": 1, "second": 2, "third": 3}
_ONE = r"(?:CL|Cl|cl|NP|Np|np|PP|Pp|pp|VP|Vp|Relp|Adjp|AdjP|Advp|ADV|Nump|V)"
# the source's rules for runs of joined parts ("Peter and John"). At 8423afe such a group has a class of its own (np, vp, pp ...);
# it is still a run (210) and its parts are joined (4), as when the files gave it no class
JOINED = re.compile(rf"(?:\d?a?and)?(?:Conj\d+{_ONE}x?|a?\d*{_ONE}(?:(?:and|a)\d?{_ONE}\d?)+|(?P<same>{_ONE})\d+(?P=same)|2(?:Np|Pp)|(?:Np|Relp){{3,}}|RelpRelp"
                    rf"|(?:Cl|CL){{2,}}\d?|EitherOr\d*{_ONE})")
NOUNISH = {"noun", "np", "pron", "num", "nump"}
MARKER = {"conj", "ptcl"}
WORD_COLUMNS = ("id", "sentence", "parent", "position", "language", "lexeme", "sub", "class", "role", "relation") + tuple(MARKS) + ("pronoun kind",)   # the last from 2026-12-23
NODE_COLUMNS = ("id", "sentence", "parent", "class", "role", "relation", "head", "first", "last", "kind", "rule", "prep")


class Tree:
    """Words and groups as rows of numbers; `rules` lists the source's rule names (the row's `rule` is the place in it, + 1)."""

    def __init__(self):
        self.words, self.nodes, self.rules, self.unknown, self.by_id = [], [], {}, {}, {}
        self.pronoun_persons = 0
        self.cats = {}              # group: MACULA's category
        self.fixed = set()          # groups whose class is MACULA's category, not that of the head (preposition groups)

    def _rule(self, name) -> int:
        if not name:
            return 0
        return self.rules.setdefault(name, len(self.rules) + 1)

    def _note(self, what, value):
        if value:
            self.unknown[(what, value)] = self.unknown.get((what, value), 0) + 1

    def book(self, path):
        for sentence in ET.parse(path).getroot().iter("sentence"):
            sid = len(self.nodes) + 1
            self.nodes.append(dict(id=sid, sentence=sid, parent=0, **{"class": 300}, role=0, relation=0, head=0, first=0, last=0, kind=0, rule=0, prep=0))
            parts = [self._visit(k, sid, sid) for k in sentence if k.tag in ("w", "wg")]
            parts = [p for p in parts if p]
            row = self.nodes[sid - 1]
            if parts:
                row.update(head=parts[0]["head"], first=min(p["first"] for p in parts), last=max(p["last"] for p in parts))
        return self

    def _visit(self, el, parent, sentence):
        role = ROLE.get(el.get("role") or "", 0)
        self._note("role", el.get("role") if el.get("role") and not role else None)
        if el.tag == "w":
            wid = int(el.get(XML_ID)[1:])
            kind = el.get("class")
            cls = WORD.get(kind, 90)
            if cls == 10 and el.get("type") == "proper":
                cls = 11
            self._note("word class", kind if kind not in WORD else None)
            strong = el.get("strong") or ""
            m = re.fullmatch(r"(\d+)([a-z]?)", strong)
            self._note("lexeme", strong if not m else None)
            marks = {}
            for a, table in MARKS.items():
                v = el.get(a)
                k = PERSONS.get(v, 0) if a == "person" else N.number(table, NAMES.get(v, v))
                self._note(a, v if v and not k else None)
                marks[a] = k
            said = re.match(r"[A-Z]-([123])", el.get("morph") or "") if cls == 12 and not marks["person"] else None
            if said:            # the source says a pronoun's person only in its form code (P-1GS: first person), 2026-12-23
                marks["person"] = int(said[1])
                self.pronoun_persons += 1
            marks["pronoun kind"] = N.number(N.PRONOUN_KIND, el.get("type")) if cls == 12 else 0
            self.words.append(dict(id=wid, sentence=sentence, parent=parent, position=len(self.words) + 1, language=3,
                                   lexeme=int(m[1]) if m else 0, sub=(ord(m[2]) - 96) if m and m[2] else 0,
                                   **{"class": cls}, role=role, relation=0, **marks))
            self.by_id[wid] = self.words[-1]
            return {"word": len(self.words) - 1, "cat": kind, "hc": cls, "head": wid, "first": wid, "last": wid, "role": el.get("role"), "kind": 0}
        nid = len(self.nodes) + 1
        row = dict(id=nid, sentence=sentence, parent=parent, **{"class": 0}, role=role, relation=0, head=0, first=0, last=0,
                   kind=0, rule=self._rule(el.get("rule")), prep=0)
        self.nodes.append(row)
        parts = [p for p in (self._visit(k, nid, sentence) for k in el if k.tag in ("w", "wg")) if p]
        if not parts:
            return None
        rule = el.get("rule") or ""
        head, relations, cat, joined = _decide(None if JOINED.fullmatch(rule) and len(parts) > 1 else el.get("class"), rule, parts)
        for p, r in zip(parts, relations):
            (self.words[p["word"]] if "word" in p else self.nodes[p["node"] - 1])["relation"] = r
        hw = parts[head]["head"]
        cls = 210 if joined else 200 if el.get("class") == "cl" else 150 if el.get("class") == "pp" else own_class(el.get("class"), parts[head], self._class_of(hw))
        kind = 0
        if cls == 200:          # a wrapper (no part has a role) is the kind of the clause it wraps
            kind = 1 if any(p["role"] in ("v", "vc") for p in parts) else 2 if any(p["role"] for p in parts) else parts[head]["kind"] or 2
        self.cats[nid] = el.get("class") or ""
        if cls == 150:
            if el.get("class") == "pp":
                self.fixed.add(nid)
            row["prep"] = next((p["head"] for p in parts if p["cat"] == "prep"), 0) or parts[head].get("prep", 0)
        row.update(**{"class": cls}, head=hw, first=min(p["first"] for p in parts), last=max(p["last"] for p in parts), kind=kind)
        return {"node": nid, "cat": cat, "hc": self._class_of(hw), "head": hw, "first": row["first"], "last": row["last"], "role": el.get("role"),
                "kind": kind, "gc": cls, "prep": row["prep"]}

    def _class_of(self, wid) -> int:
        return self.by_id[wid]["class"]


def own_class(category, head_part, head_word_class) -> int:
    """The class of a group that is no clause, run or preposition group: 100 + the class of its head word. A group without a category
    of its own (a joining word or an adverb before a group) has the class of the part it stands on (lashon, 2026-12-22)."""
    return head_part.get("gc") or 100 + head_word_class if not category else 100 + head_word_class


def _decide(cls, rule, parts, wrappers=True, text_first=False):
    """(index of the head, relation of each part, category of the group, whether it is a run of joined parts)."""
    cats = [p["cat"] for p in parts]
    rel = [0] * len(parts)
    if wrappers and cls == "cl" and not any(p["role"] for p in parts):
        cls = None              # a wrapper: a joining word, article or particle before a clause, or clauses side by side
    if cls == "cl":
        order = [i for i, p in enumerate(parts) if p["role"] in ("v", "vc")] or [i for i, p in enumerate(parts) if p["role"] == "p"] \
            or [i for i, p in enumerate(parts) if p["role"] == "s"] or [i for i, c in enumerate(cats) if c not in MARKER] or [0]
        for i, (p, c) in enumerate(zip(parts, cats)):
            if c in MARKER and not p["role"]:
                rel[i] = 7
        return order[0], rel, "cl", False
    if cls is None or cls == "conj":
        # no class: a joining word before a part, an article before a clause, or a run of joined parts
        marks = [i for i, c in enumerate(cats) if c in MARKER]
        dets = [i for i, c in enumerate(cats) if c == "det"]
        rest = [i for i in range(len(parts)) if i not in marks and i not in dets]
        for i in marks:
            rel[i] = 7
        for i in dets:
            rel[i] = 3
        if not rest:
            return (marks or dets or [0])[0], rel, cats[0], False
        if len(rest) == 1:
            return rest[0], rel, cats[rest[0]], False
        lead = min(rest, key=lambda i: parts[i]["first"]) if text_first else rest[0]     # Hebrew: the first in the text leads a run
        for i in rest:
            if i != lead:
                rel[i] = 4
        return lead, rel, cats[lead], True
    if cls == "pp":
        if rule == "AdvPp":
            h = next((i for i, c in enumerate(cats) if c == "pp"), 0)
            rel = [0 if i == h else 2 for i in range(len(parts))]
            return h, rel, "pp", False
        # the head is the preposition's word, as MACULA has it; the preposition hangs on it (owner 2026-12-22)
        h = next((i for i, c in enumerate(cats) if c not in ("prep", "det") and c not in MARKER), next((i for i, c in enumerate(cats) if c != "prep"), 0))
        rel = [0 if i == h else 9 if c == "prep" else 7 if c in MARKER else 3 if c == "det" else 2 for i, c in enumerate(cats)]
        return h, rel, "pp", False
    # a noun group and the smaller groups (vp, adjp, advp, nump)
    if rule == "NPofNP" and len(parts) == 2:
        return 0, [0, 1], cls, False
    if rule == "ofNPNP" and len(parts) == 2:
        return 1, [1, 0], cls, False
    if rule == "Np-Appos":
        return 0, [0] + [5] * (len(parts) - 1), cls, False
    want = {"np": NOUNISH, "vp": {"verb", "vp"}, "adjp": {"adj", "adjp"}, "advp": {"adv", "advp"}, "nump": {"num", "nump"}}.get(cls, NOUNISH)
    cand = [i for i, c in enumerate(cats) if c in want and c != "det"]
    if cls == "np":         # a noun before a pronoun before a number or a describing word: "these three days" has "days" as head
        rank = lambda i: (0 if parts[i]["hc"] in (10, 11) else 1 if parts[i]["hc"] == 12 else 2, i)
        cand = sorted(cand, key=rank)
    h = cand[0] if cand else next((i for i, c in enumerate(cats) if c != "det" and c not in MARKER), 0)
    for i, c in enumerate(cats):
        if i == h:
            continue
        rel[i] = 3 if c == "det" else 7 if c in MARKER else 2 if c in ("adj", "adjp", "num", "nump", "pron", "cl", "pp", "adv", "advp") \
            or parts[i]["hc"] in (12, 13, 30, 31) else 0
    return h, rel, cls, False


def build(folder, files="*.xml") -> Tree:
    t = Tree()
    for f in sorted(Path(folder).glob(files)):
        t.book(f)
    return t

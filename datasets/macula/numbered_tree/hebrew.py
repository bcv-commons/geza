# SPDX-License-Identifier: MIT
"""The Tanakh (Hebrew, with its Aramaic) as a numbered tree, from MACULA Hebrew's lowfat files alone (WLC, CC BY 4.0).

The rules are lashon's (lashon/trees/hebrew.py at 4e1f5212, which read the same trees through hebrew-greek-cf), with the
owner's decisions of 2026-12-22 as in greek.py. A word is a word part as MACULA cuts it; it keeps MACULA's id as a number
(o010010010011 -> 10010010011). An article hidden in a preposition is no word here: its group has `article` 1. The files wrap most sentences in one group
without class or rule: that group is the sentence itself here (the sentence's parts are its parts), so that every group has a
node of MACULA's fuller tree.
Heads are decided by the rules of greek.py; where the source names a head itself, `against_source` counts how often the two agree.
"""
import collections
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from . import greek, numbers as N

XML_ID = greek.XML_ID
WORD = {"noun": 10, "verb": 20, "pron": 12, "num": 13, "adj": 30, "adv": 31, "art": 40, "prep": 50, "cj": 51, "rel": 51, "om": 52, "ptcl": 52, "ij": 53, "x": 90}
CAT = {"art": "det", "cj": "conj", "rel": "conj", "om": "ptcl", "ij": "intj", "x": "ptcl"}          # the words as greek._decide calls them
GROUP = {"relp": "cl", "cjp": "conj", "ijp": "np"}
ROLE = {"v": 1, "s": 2, "o": 3, "o2": 4, "p": 6, "pp": 7, "adv": 7}
IN_RULE = {"V": "v", "S": "s", "O": "o", "O2": "o2", "P": "p", "PP": "pp", "ADV": "adv"}
_ONE = r"(?:CL|Cl|cl|NP|Np|np|PP|Pp|pp|VP|Relp|Adjp|AdjP|Advp|Nump|V)"
JOINED = re.compile(rf"(?:\d?a?and)?(?:Conj\d{_ONE}x?|a?\d?{_ONE}(?:(?:and|a)\d?{_ONE}\d?)+|(?P<same>{_ONE})\d+(?P=same)|2(?:Np|Pp)|(?:Np|Relp){{3,}}|RelpRelp|(?:Cl|CL){{2,}}\d?)")      # the source's rules for runs of joined parts
LANGUAGE = {"H": 1, "A": 2}
MARKS = {"person": N.PERSON, "number": N.NUMBER, "gender": N.GENDER, "state": N.STATE, "stem": N.STEM}
NAMES = {"both": "common"}
NONE = ("unknown: x", "unknown: v")
WORD_COLUMNS = greek.WORD_COLUMNS[:10] + tuple(MARKS) + ("part of word", "verb form", "pronoun kind")         # the last three from 2026-12-23
NODE_COLUMNS = greek.NODE_COLUMNS + ("article",)


def _kids(el) -> list:
    """the words and groups of a group; a `c` is a name of several written words"""
    return [k for k in el if k.tag in ("w", "wg", "c")]


def build(folder, files="*-lowfat.xml", numbers=None) -> greek.Tree:
    """numbers: {first part of a name of several written words: its dictionary number} (tree.hebrew_numbers); the lowfat files do not say it"""
    t = greek.Tree()
    t.agree, t.hidden, t.starts, t.suffix = collections.Counter(), 0, {}, set()
    t.maqaf = set()                                        # the word parts after which the source writes a maqaf
    t.greek, t.greek_only = [], 0                          # (word, the old Greek translation's dictionary number, its form), as the source gives them; words with a Greek form and no number

    def word(el, parent, sentence, r):
        wid = int(el.get(XML_ID)[1:])
        kind = el.get("class") or ""
        c = WORD.get(kind, 90)
        t._note("word class", kind if kind not in WORD else None)
        if c == 10 and el.get("type") == "proper":
            c = 11
        m = re.fullmatch(r"(\d+)([a-z]?)", el.get("strongnumberx") or "")
        own = {}
        for a, table in MARKS.items():
            v = el.get(a) or ""
            own[a] = N.number(table, NAMES.get(v, v))
            t._note(a, v if v and v not in NONE and not own[a] else None)
        form = el.get("type") if el.get("pos") == "verb" else ""
        own["verb form"] = N.number(N.VERB_FORM, form)
        t._note("verb form", form if form and not own["verb form"] else None)
        own["pronoun kind"] = N.number(N.PRONOUN_KIND, {"pronominal": "personal"}.get(el.get("type"), el.get("type"))) if c == 12 else 0      # a suffix is a personal pronoun
        if el.get("pos") == "suffix":
            t.suffix.add(wid)
        if "\u05be" in (el.get("after") or ""):
            t.maqaf.add(wid)
        t.greek += [(wid, int(g), el.get("greek") or "") for g in (el.get("greekstrong") or "").split("|") if g.isdigit()]
        t.greek_only += bool(el.get("greek")) and not el.get("greekstrong")
        t.words.append(dict(id=wid, sentence=sentence, parent=parent, position=0, language=LANGUAGE[el.get("lang")], lexeme=int(m[1]) if m else 0,
                            sub=ord(m[2]) - 96 if m and m[2] else 0, **{"class": c}, role=ROLE.get(r, 0), relation=0, **own))
        t.by_id[wid] = t.words[-1]
        return {"word": len(t.words) - 1, "cat": CAT.get(kind, kind or "ptcl"), "hc": c, "head": wid, "first": wid, "last": wid, "role": r, "om": kind == "om"}

    def name(el, parent, sentence, r):
        """A name of several written words (MACULA's `c`; one leaf of its fuller tree): a group of its own. The first word leads,
        the others hang on the group as further words of the name (relation 10)."""
        nid = len(t.nodes) + 1
        row = dict(id=nid, sentence=sentence, parent=parent, **{"class": 0}, role=ROLE.get(r, 0), relation=0, head=0, first=0, last=0, kind=0, rule=0, prep=0, article=0)
        t.nodes.append(row)
        ws = [word(w, nid, sentence, "") for w in el.iter("w")]
        for p in ws[1:]:
            t.words[p["word"]]["relation"] = 10
        hw, k = ws[0]["head"], 100 + ws[0]["hc"]
        row.update(**{"class": k}, head=hw, first=min(p["first"] for p in ws), last=max(p["last"] for p in ws))
        t.cats[nid], t.starts[nid], t.sizes[nid] = "name", hw, 1
        t.names += 1
        return {"node": nid, "cat": ws[0]["cat"], "hc": ws[0]["hc"], "head": hw, "first": row["first"], "last": row["last"], "role": r, "kind": 0, "gc": k, "prep": 0}

    visit = lambda k, *a: (word if k.tag == "w" else name if k.tag == "c" else group)(k, *a)

    def group(el, parent, sentence, r, top=False):
        """top: the group is the sentence itself (the files wrap every sentence in one group without class or rule): its parts are the sentence's"""
        if not any(w.get(XML_ID)[1:].isdigit() for w in el.iter("w")):      # a group of a hidden article alone: no group here
            t.hidden += sum(1 for _ in el.iter("w"))
            t.dropped += 1
            return None
        rule = el.get("rule") or ""
        if top:
            nid, row = sentence, t.nodes[sentence - 1]
            t.merged += 1
        else:
            nid = len(t.nodes) + 1
            row = dict(id=nid, sentence=sentence, parent=parent, **{"class": 0}, role=ROLE.get(r, 0), relation=0, head=0, first=0, last=0, kind=0, rule=t._rule(rule),
                       prep=0, article=0)
            t.nodes.append(row)
        t._note("role", r if r and r not in ROLE else None)
        every = _kids(el)
        hidden = [k for k in every if not any(w.get(XML_ID)[1:].isdigit() for w in ([k] if k.tag == "w" else k.iter("w")))]
        t.hidden += sum(k.tag == "w" for k in hidden)
        own, c = [k for k in every if k not in hidden], GROUP.get(el.get("class"), el.get("class"))
        t.starts[nid] = next(int(re.sub(r"\D", "", w.get(XML_ID))) for w in el.iter("w"))
        t.sizes[nid] = sum(1 for _ in el.iter("w")) - sum(len(list(c.iter("w"))) - 1 for c in el.iter("c"))     # as MACULA counts: a name of several words is one
        said = [IN_RULE.get(x.upper(), "") for x in re.sub(r"2(CL|Cl|cl)$", "", rule).split("-")]
        told = said if c == "cl" and len(said) == len(own) and all(said) else [""] * len(own)
        parts = [visit(k, nid, sentence, k.get("role") or r2) for k, r2 in zip(own, told)]
        if c == "cl" and not any(told):
            for p in parts:
                if p["cat"] == "verb" and "word" in p and not any(q["role"] == "v" for q in parts):
                    p["role"], t.words[p["word"]]["role"] = "v", 1
        head, relations, cat, joined = greek._decide(None if c == "conj" or JOINED.fullmatch(rule) and len(parts) > 1 else c, rule, parts, wrappers=False, text_first=True)
        if rule == "QuanNP" and len(parts) == 2:           # "all the land": the noun leads, as the source has it and as with a number
            head, relations, cat, joined = 1, [2, 0], c, False
        led = [i for i, k in enumerate(own) if k.tag == "wg" and k.get("head") == "true"]
        if joined:          # who leads a run: the part the source marks; the first in the text only where it marks none (or several)
            mark = led[0] if len(led) == 1 and (led[0] == head or relations[led[0]] == 4) else None
            if mark is not None and mark != head:
                relations[head], relations[mark] = 4, 0
                head, cat = mark, parts[mark]["cat"]
            t.runs[("sentences: " if top else "") + ("led by the part the source marks" if mark is not None else "no one mark: led by the first in the text")] += 1
        relations = [8 if x and p.get("om") else x for p, x in zip(parts, relations)]
        for p, rel in zip(parts, relations):
            (t.words[p["word"]] if "word" in p else t.nodes[p["node"] - 1])["relation"] = rel
        if head >= len(parts):
            raise SystemExit(f"no head: class {c}, rule {rule}, parts {[p['cat'] for p in parts]}, head {head}, at {t.starts[nid]}")
        hw = parts[head]["head"]
        if len(led) == 1 and len(own) > 1:
            t.agree[rule, led[0] == head] += 1
            t.named["agree" if led[0] == head else "our head is a word" if "word" in parts[head] else "another group"] += 1
            if led[0] != head and "word" not in parts[head]:
                t.other[rule, joined] += 1
        k = 210 if joined else 200 if c == "cl" else 150 if c == "pp" else greek.own_class(None if c == "conj" else el.get("class"), parts[head], t.by_id[hw]["class"])
        t.cats[nid] = el.get("class") or ""
        if k == 150:
            row["prep"] = next((p["head"] for p in parts if p["cat"] == "prep"), 0) or parts[head].get("prep", 0)
        if top:
            row.update(head=hw, first=min(p["first"] for p in parts), last=max(p["last"] for p in parts))
            return None
        row.update(**{"class": k}, head=hw, first=min(p["first"] for p in parts), last=max(p["last"] for p in parts),
                   article=int(bool(hidden) or any(p["cat"] == "det" and "word" in p for p in parts)),
                   kind=0 if k != 200 else 1 if any(p["role"] == "v" or p.get("kind") == 1 and len(parts) == 1 for p in parts) else 2)
        return {"node": nid, "cat": cat, "hc": t.by_id[hw]["class"], "head": hw, "first": row["first"], "last": row["last"], "role": r, "kind": row["kind"],
                "gc": k, "prep": row["prep"]}

    t.sizes, t.dropped, t.merged, t.names, t.named, t.other, t.runs = {}, 0, 0, 0, collections.Counter(), collections.Counter(), collections.Counter()
    for f in sorted(Path(folder).glob(files)):
        root = ET.parse(f).getroot()
        for c in root.iter("c"):                            # a name of several written words: each word has the name's number
            ws = list(c.iter("w"))
            n = (numbers or {}).get(ws[0].get(XML_ID)[1:], "")
            for w in ws:
                if n and not w.get("strongnumberx"):
                    w.set("strongnumberx", n)
        for s in root.iter("sentence"):
            sid = len(t.nodes) + 1
            t.nodes.append(dict(id=sid, sentence=sid, parent=0, **{"class": 300}, role=0, relation=0, head=0, first=0, last=0, kind=0, rule=0, prep=0, article=0))
            kids = _kids(s)
            if len(kids) == 1 and kids[0].tag == "wg" and not kids[0].get("class") and not kids[0].get("rule"):
                group(kids[0], 0, sid, "", top=True)
                continue
            parts = [visit(k, sid, sid, k.get("role") or "") for k in kids]
            t.nodes[sid - 1].update(head=parts[0]["head"], first=min(p["first"] for p in parts), last=max(p["last"] for p in parts))
    written = collections.defaultdict(list)
    for n, w in enumerate(sorted(t.words, key=lambda w: w["id"]), 1):          # a part's id is its place in the text
        w["position"] = n
        written[w["id"] // 10].append(w)
    t.stems, joined = collections.Counter(), False
    for parts in written.values():      # the stem of a written word: its last part that the source does not call a suffix, and that is no article
        own = [i for i, w in enumerate(parts) if w["id"] not in t.suffix]               # (the Aramaic article stands after its noun); the parts before and after it
        stem = next((i for i in reversed(own) if parts[i]["class"] != 40), own[-1] if own else 0)
        for i, w in enumerate(parts):
            w["part of word"] = 1 if i == stem else 2 if i < stem else 3
            w["joined to the word before"] = int(joined and i == 0)          # on the first part: the place where the maqaf stands
        joined = parts[-1]["id"] in t.maqaf
        t.stems["written words"] += 1
        t.stems["of suffixes alone" if parts[stem]["id"] in t.suffix else "a suffix before the stem" if any(w["id"] in t.suffix for w in parts[:stem]) else
                "an article after the stem" if any(w["class"] == 40 for w in parts[stem + 1:]) else "plain"] += 1
    return t


def against_source(t) -> dict:
    """{rule of the source: (heads that agree, heads the source names)}."""
    return {c: (t.agree[c, True], t.agree[c, True] + t.agree[c, False]) for c in sorted({c for c, _ in t.agree}, key=str)}

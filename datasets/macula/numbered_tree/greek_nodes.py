# SPDX-License-Identifier: MIT
"""MACULA Greek's nodes files (Nestle 1904, CC BY 4.0): the fuller tree, in which every group says which of its parts is the head.

The same words and word numbers as the lowfat files that greek.py reads. Steps of a single part (a noun, as a noun group, as the
subject) are folded into the group or word they name. A head that points outside its group stops the reading."""
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


@dataclass
class Part:
    """A word (no parts) or a group of two or more parts. cats: its kinds, the outermost first; head: the place of the head part."""
    words: tuple
    cats: list
    word: int = 0
    rule: str = ""
    head: int = 0
    parts: list = field(default_factory=list)
    article: bool = False
    clause: str = ""
    marks: dict = field(default_factory=dict)

    @property
    def top(self) -> int:
        """The word its heads lead to."""
        p = self
        while p.parts:
            p = p.parts[p.head]
        return p.word


def read(node) -> Part:
    kids = [k for k in node if k.tag == "Node"]
    cat = node.get("Cat") or ""
    if not kids:
        i = int(node.get(XML_ID)[1:])
        return Part((i,), [cat], word=i, marks={k: node.get(k) for k in ("Person", "Number", "Gender", "Case", "Tense", "Voice", "Mood", "Degree", "StrongNumber", "Unicode") if node.get(k)})
    head = int(node.get("Head") or 0)
    if not 0 <= head < len(kids):
        raise ValueError(f"{node.get('nodeId')}: head {head} of {len(kids)} parts")
    parts = [read(k) for k in kids]
    if len(parts) == 1:
        parts[0].cats.insert(0, cat)
        parts[0].article |= node.get("HasDet") == "True"
        parts[0].clause = node.get("ClType") or parts[0].clause
        return parts[0]
    return Part(tuple(sorted(w for p in parts for w in p.words)), [cat], rule=node.get("Rule") or "", head=head, parts=parts,
                article=node.get("HasDet") == "True", clause=node.get("ClType") or "")


def groups(part):
    """Every group of a tree, the outer ones first."""
    if part.parts:
        yield part
        for p in part.parts:
            yield from groups(p)


def leaves(part):
    if not part.parts:
        yield part
    for p in part.parts:
        yield from leaves(p)


def book(path) -> list:
    """One Part per sentence."""
    return [read(n) for t in ET.parse(path).getroot().iter("Tree") for n in t if n.tag == "Node"]


def sentences(folder) -> list:
    return [s for f in sorted(Path(folder).glob("*.xml")) for s in book(f)]

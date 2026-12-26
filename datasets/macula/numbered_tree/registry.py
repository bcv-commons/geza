# SPDX-License-Identifier: MIT
"""Numbers for the tables and the fields themselves, so that no file of a tree needs a word of any language (owner 2026-12-22).

Three kinds of numbers: a TABLE has a number, a FIELD (a column of a file) has a number, a value has a number (numbers.py). Numbers are never reused and
never renumbered; new ones are only added. Names are a layer beside them: names(language) gives rows (kind, table, number, name), English from this file and
numbers.py, any other language from a names file that translates the English one and changes no number.

A field's kind: a table number (its values come from that table), or ID (the number of a word, group or rule), COUNT, or OTHER."""
from __future__ import annotations

import csv
from pathlib import Path

from . import numbers

TABLE = {1: "language", 2: "word class", 3: "group class", 4: "role", 5: "relation", 6: "clause kind", 7: "clause type", 8: "person", 9: "number", 10: "gender",
         11: "case", 12: "tense", 13: "voice", 14: "mood", 15: "degree", 16: "state", 17: "stem",
         18: "clause mood", 19: "count kind", 20: "count basis",          # 18 to 20 added 2026-12-22 (geza), for the layers beside the trees
         21: "part of word", 22: "verb form", 23: "form group", 24: "how carried", 25: "whose", 26: "side",      # 21 to 26 added 2026-12-23 (geza): what a word carries
         27: "own kind", 28: "of whom", 29: "basis", 30: "shape", 31: "next subject",        # 27 to 31 added 2026-12-23 (geza): the trees of translations (lashon)
         32: "pronoun kind",                                                                  # added 2026-12-23 (geza)
         33: "text", 34: "elsewhere in the tree", 35: "book", 36: "source's tie", 37: "head found",
         40: "word of its own in the source", 41: "word of its own in the translation", 42: "inclusive we",
         43: "meaning role", 44: "frame place", 45: "polarity", 46: "clause force", 47: "clause relation", 48: "clause link", 49: "clause time",
         50: "clause aspect", 51: "subject form",      # 43 to 51: the values of our layers for a phrase and a clause; added 2026-12-24 (geza), on lashon's request
         39: "link class",                                                                    # added 2026-12-24 (geza), ties between texts
         38: "where it is"}                                                                   # added 2026-12-24 (geza), rows inside a word (lashon)
# Reserved for what only translations have (the owner through lashon, 2026-12-24): lashon gives the numbers inside these ranges and reports each one with its
# name before it is published; geza never uses them for anything else. RESERVED_VALUES holds in the tables of RESERVED_IN only.
RESERVED_FIELDS, RESERVED_TABLES, RESERVED_VALUES = range(500, 600), range(500, 550), range(500, 600)
RESERVED_IN = (8, 9, 10, 11, 12, 13, 14, 27, 28)                                                                          # added 2026-12-23 (geza): the owner's decision, a row says its text
ID, COUNT, OTHER, A_FIELD = -1, -2, -3, -4
KIND = {ID: "the number of a word, a group or a rule", COUNT: "a count or a place", OTHER: "other", A_FIELD: "the number of a field"}      # -4 added 2026-12-23

# field number: (English name, kind, what it is)
FIELD = {
    1: ("id", ID, "the number of this word or group"), 2: ("sentence", ID, "the sentence it stands in"), 3: ("parent", ID, "the group it hangs on"),
    4: ("position", COUNT, "its place in the sentence"), 5: ("language", 1, "from 1000: a language local to the file (its build.json names it), as for field 71; a translation's language has no number in table 1"), 6: ("lexeme", ID, "the number of the dictionary word"),
    7: ("sub", COUNT, "the letter after a dictionary number: none 0, a 1, b 2 ..."), 8: ("class", 2, "word class; for a group: group class (table 3)"),
    9: ("role", 4, "its part in the clause"), 10: ("relation", 5, "its tie inside a group"), 11: ("person", 8, ""), 12: ("number", 9, ""), 13: ("gender", 10, ""),
    14: ("case", 11, ""), 15: ("tense", 12, ""), 16: ("voice", 13, ""), 17: ("mood", 14, ""), 18: ("degree", 15, ""), 19: ("state", 16, ""), 20: ("stem", 17, ""),
    21: ("force", OTHER, "the clause's force, as the source numbers it"), 22: ("head", ID, "the word a group stands on"), 23: ("first", ID, "its first word"),
    24: ("last", ID, "its last word"), 25: ("kind", 6, "clause kind"), 26: ("rule", ID, "the source's rule that made the group (rules file)"),
    27: ("content", ID, "the word that carries the group's meaning"), 28: ("article", COUNT, "1: the group has an article"), 29: ("clause", 7, "clause type"),
    30: ("prep", ID, "the preposition of a preposition group"),         # added 2026-12-22 (geza)
    # 31 to 39: the layers beside the trees, added 2026-12-22 (geza); 31, 32 and 34 are for clause parts of our own tables
    31: ("of clause", ID, "the clause of our own clause tables that a row belongs to or is read from"), 32: ("ord", COUNT, "its place among the parts of its clause"),
    33: ("clause mood", 18, ""), 34: ("tree", ID, "the word or group of the tree that has exactly these words"),
    35: ("how many", COUNT, "how many a word refers to: the number itself (read field 36 first)"), 36: ("count kind", 19, ""), 37: ("count basis", 20, ""),
    38: ("counted from", ID, "a word whose referents were counted for this one"),
    39: ("at most", COUNT, "how many at most, where a range is said (field 35 has the least)"),
    # 40, 41: two more fields of a word; 42 to 59: the profile of a tree (what each word class carries), added 2026-12-23 (geza) on lashon's request
    40: ("part of word", 21, "where a written word is several rows: its stem, or a part before or after the stem"),
    41: ("verb form", 22, "the form of a Hebrew or Aramaic verb, as the source names it"),
    42: ("form group", 23, "of a verb: with person, participle or infinitive; 0: every word of the class"),
    43: ("of part", 2, "the word class of the part or word that carries it; 0: the stem itself"),
    44: ("field", A_FIELD, "the field a row is about; 0: the part or word itself"),
    45: ("words", COUNT, "how many words the row is about"), 46: ("carrying", COUNT, "how many of them carry it"),
    47: ("how carried", 24, ""), 48: ("whose", 25, ""), 49: ("from role", 4, "the role of the word it is copied from"),
    50: ("from relation", 5, "the relation by which the word hangs on the word it is copied from"), 51: ("place", 21, "the place of what carries it"),
    52: ("pairs", COUNT, "pairs of words that both carry the field"), 53: ("same", COUNT, "pairs with the same value"), 54: ("side", 26, ""),
    55: ("fields in all", COUNT, "fields carried, summed over the words"), 56: ("most fields", COUNT, "the most fields one word carries"),
    57: ("parts in all", COUNT, "parts written into the words, summed"), 58: ("most parts", COUNT, "the most parts written into one word"),
    59: ("same by chance", COUNT, "pairs that would have the same value if the two words' values had nothing to do with each other"),
    # 60 to 69: the trees of translations, added 2026-12-23 (geza) on lashon's request. Such a tree also uses 6 (the dictionary word's number in the
    # text's own list), 12 (number: with trial and paucal), 35, 36 and 39 (how many) and 40 (part of word).
    60: ("leans on", ID, "the word or group of the source that a part or group of a translation stands for"), 61: ("also leans on", ID, "a second one"),
    62: ("own kind", 27, "what a part is that the source has no word for"), 63: ("of whom", 28, "whose person and number a part says"),
    64: ("sure", COUNT, "how sure, 0 to 3"), 65: ("basis", 29, "what a row's tie to the source rests on"), 66: ("shape", 30, "a group against its source group"),
    67: ("written form", ID, "the number of the form in the text's own list of forms"), 68: ("next subject", 31, ""),
    69: ("negation", COUNT, "1: the part says not"),
    70: ("pronoun kind", 32, "of a pronoun, as the source names it; in a profile 0: every pronoun"),     # added 2026-12-23 (geza), a further key of the profile (lashon)
    # 71: every row says which text it belongs to (the owner's decision of 2026-12-23). The ids of a row (fields 1, 2, 3, 22, 23, 24, 27, 30, 31, 38, 76) are ids
    # of that text; fields 60 and 61 are ids of a source text. A source text: table 33. From 1000: a text local to the file, named in its build.json.
    71: ("text", 33, "the text a row belongs to; from 1000: a text local to the file (its build.json names it)"),
    72: ("elsewhere in the tree", 34, "where the tree itself has the value of a row; 0: nowhere near"),      # added 2026-12-23 (geza), the layers' roles table
    # 73, 74: asked by lashon 2026-12-23 (10:40), so that a row of a translation's tree names the source text of each source id it holds
    # 75: the old Greek translation's dictionary word beside the Tanakh tree (lashon, 2026-12-23): field 6 is in the Greek tree's numbering
    75: ("source's number", OTHER, "the number the source itself gives, where field 6 is not that number; 0: field 6 is the source's"),
    # 76, 77: a text whose analysis gives each word part its head and no groups (the two Hebrew New Testaments), added 2026-12-23 (geza)
    76: ("hangs on", ID, "the word a word hangs on; fields 9 and 10 name the tie"), 77: ("sure of a thousand", COUNT, "how sure a model is of what a row hangs on (field 76 of a word, field 3 of a group), 0 to 1000; where a rule gave the head (fields 76, 86): the share of same heads in the row's kind of case on the text the rule was measured on; in a table of ties between texts: of the tie to the word in field 60, the share found right in a judged sample of its kind, 0 where there is no figure"),
    # 78 to 83: a text whose ids do not say a word's place, and whose source draws its tree in its own way (the Septuagint, GLAUx), added 2026-12-23 (geza)
    78: ("book", 35, "the book a row stands in"), 79: ("chapter", COUNT, "in the text's own numbering"), 80: ("verse", COUNT, "in the text's own numbering"),
    81: ("place in verse", COUNT, "its place among the words of its verse, from 1"),
    82: ("source's head", ID, "the word the source itself hangs a word on, in the source's own way of drawing a tree"), 83: ("source's tie", 36, "that tie, as the source names it"),
    # 84, 85: with field 76 in a tree that has groups (lashon, 2026-12-23): a word that leads its group has its role and relation on the group, not on itself
    84: ("role where it hangs", 4, "a word's role toward the word in field 76: that of the highest group the word leads; its own (field 9) where it leads none"),
    85: ("relation where it hangs", 5, "its relation there, likewise (field 10)"),
    # 86, 87: a head found by a rule from a source that draws its tree in another way (the Septuagint), added 2026-12-23 (geza, on lashon's word)
    86: ("rule's head, not settled", ID, "the head a rule gives where its kind of case did not reach the line for field 76; an id of the row's own text"),
    87: ("how the head was found", 37, "the part of the rule that gave the head in field 76 or 86, or left the word without one"),
    # 88 to 96: the indices of synthesis on a summary row, added 2026-12-23 (geza, on lashon's request); the method is numbered_tree/profile_method.md
    88: ("stem's fields in all", COUNT, "fields carried by the stems alone, summed over the words (field 55 without the parts written into the words)"),
    89: ("marked fields in all", COUNT, "field 55 without the fields that have their plain value (numbers/plain.tsv)"),
    90: ("stem's marked fields in all", COUNT, "field 88 without the fields that have their plain value"),
    91: ("fields per word", COUNT, "of a thousand: 1000 x field 55 / field 45"), 92: ("parts per word", COUNT, "of a thousand: 1000 x field 57 / field 45 (less fields 103 and 104, where the row has them)"),
    93: ("fields per part", COUNT, "of a thousand: 1000 x field 55 / field 57 (field 105 for 55, where the row has it)"), 94: ("marked fields per word", COUNT, "of a thousand: 1000 x field 89 / field 45"),
    95: ("marked fields per part", COUNT, "of a thousand: 1000 x field 89 / field 57 (field 106 for 89, where the row has it)"),
    96: ("text of the class", 33, "the text whose word classes a summary row's classes are: its own text, or the source text that the words of a text without word classes are tied to"),
    # 97 to 101: rows inside a word whose place may not be known (translations), added 2026-12-24 (geza, on lashon's request)
    97: ("where it is", 38, "whether a row inside a word has letters of its own; 0: the table does not say (every part of the Tanakh has its own)"),
    98: ("written word", ID, "the written word a row is in; the rows of one word share it"),
    99: ("place in the word", COUNT, "its place among the pieces of its written word, from 1 in the order of reading; rows fused in the same letters share it; 0: not known, or no letters"),
    100: ("first letter", COUNT, "the first of its letters in the written word, from 1 (a letter is a base character with its marks); 0: not known, or no letters"),
    101: ("last letter", COUNT, "the last of them, itself counted"),
    # 102: ties between two texts (fields 1, 60, 73, 65, 77, 102, 71), added 2026-12-24 (geza, on lashon's request)
    102: ("link class", 39, "the outside aligner's own class of the link; 0: the tie is not the aligner's as it stood"),
    # 103 to 106: what the indices of synthesis leave out where a text's rows are not complete (method 2), added 2026-12-24 (geza, on lashon's request)
    103: ("words with parts not known", COUNT, "of the words of a summary row: those with a row of field 97 = 4 or 5, so that the number of their parts is not known; not in fields 57 and 58"),
    104: ("words without a row", COUNT, "of the words of a summary row: those of which the table says nothing; not in fields 57 and 58"),
    105: ("fields where parts are known", COUNT, "field 55 over the words that fields 103 and 104 do not count: what field 93 divides by field 57"),
    106: ("marked fields where parts are known", COUNT, "field 89 over the same words: what field 95 divides by field 57"),
    # 107 to 110: added 2026-12-24 (geza, on lashon's request)
    107: ("word of its own in the source", 40, "on a row of a translation: it has none, and why; a judgement. 0: it has one, or nobody has judged it (having no tie is not enough)"),
    108: ("word of its own in the translation", 41, "on a row about a source word (field 60): it has none in the translation, and why; 0 as in field 107"),
    109: ("inclusive we", 42, "of a first person plural, in a source text or a translation"),
    110: ("joined to the word before", COUNT, "1: the text's own writing joins this word to the one before it (a hyphen, the Hebrew maqaf)"),
    # 111 to 119: what our layers say of a phrase (111, 112) and of a clause (113 to 119), added 2026-12-24 (geza, on lashon's request). On a row of the phrase or
    # clause itself it is its own value; on a row of a translation's word it is the value of the phrase or clause in field 60 that the word answers to.
    111: ("meaning role", 43, "the part a phrase has in what happens (argument-roles, role)"), 112: ("frame place", 44, "its place in the verb's frame, as MACULA names it (argument-roles, macrorole)"),
    113: ("polarity", 45, "of a clause (clause-extras, polarity)"), 114: ("clause force", 46, "of a clause (clause-columns, force); field 21 is the tree's own number for it"),
    115: ("clause relation", 47, "a clause's relation to the clause it goes with, as the clause layouts name it (clause-connectives, relation)"),
    116: ("clause link", 48, "the kind of link its opening word makes (clause-connectives, link)"),
    117: ("clause time", 49, "of a clause: 1 to 3 against the moment of speech or the story, 4 to 6 against the clause it goes with (time-aspect, time)"),
    118: ("clause aspect", 50, "of a clause (time-aspect, aspect)"), 119: ("subject form", 51, "how a clause's subject is said (clause-columns, subj_form)"),
    73: ("text of leans on", 33, "the source text that the id in field 60 belongs to"), 74: ("text of also leans on", 33, "the source text that the id in field 61 belongs to"),
}
# What lashon has numbered inside its block, as reported (2026-12-24). For the record: not in the datasets made here. 501 (table) and 511, 513 (fields) were
# taken over into the shared numbers 42, 109 and 110 the same day; no number of the block is ever used again for something else.
REPORTED = {
    "field": {500: "the sureness (64) of a row as it first came in", 501: "the row's sureness was changed afterwards (table 500)", 502: "how often such a row is right, of a thousand",
              503: "vote of Delitzsch's Hebrew New Testament on a tie", 504: "vote of Salkinson-Ginsburg's on a tie", 505: "vote of the spelling of a name",
              506: "vote of a related language", 507: "vote of the language's own Tanakh books, through the Septuagint's dictionary word", 508: "Delitzsch's vote on a value of the word",
              509: "Salkinson-Ginsburg's vote on a value of the word", 510: "vote of a published word table on a value", 511: "inclusive or exclusive we (table 501); now 109 (moved 2026-12-25)",
              512: "a Hebrew New Testament adds a word of this meaning in this verse: 1 one of the two, 2 both", 513: "joined by a hyphen to the word before; now 110 (moved 2026-12-25)",
              514: "quote margin, on a word of the translation: 1 it opens quoted speech, 2 it closes quoted speech",
              515: "whose person and number a row gives (table 502); withdrawn 2026-12-25 before any use: field 63 says it",
              516: "tied to no word of the source: 1 yes", 517: "causative: 1 yes", 518: "kit rule: the name of the kit line that made the row",
              # 520 to 534 (reported 2026-12-25) stand on source words, in lashon's own tables, read from hebrew-greek-cf v0.9
              520: "the clause the word stands in, by its id", 521: "person of the clause's subject", 522: "subject compared with the clause before: 1 the same, 2 another, 3 the first",
              523: "depth of quoted speech", 524: "number of the one spoken to: 1 singular, 2 plural", 525: "the clause's subject, what it refers to",
              530: "Hebrew verb stem, both Hebrew New Testaments agree: 1 causative, 2 middle or passive, 3 intensive, 4 plain", 531: "before its 'of', both agree",
              526: "the next verb's subject; never used in a published row: field 68 says it", 532: "carries its owner, both agree", 533: "gender, both agree: 1 masculine, 2 feminine", 534: "Hebrew verb form, both agree: 1 to 7"},
    "table": {500: {1: "raised", 2: "lowered"}, 501: {1: "inclusive", 2: "exclusive"},
              502: {1: "the subject", 2: "the object", 3: "the possessor", 4: "the one something is given to or done for"}},
    "value": {11: {500: "allative: to, towards", 501: "elative: from, out of", 502: "ergative: the marked subject of a verb with an object"},
              12: {500: "non-past"}, 14: {500: "realis", 501: "irrealis"}, 28: {500: "the owner; now 4"}},
}
GROUP_FIELDS = {8: 3}           # in a file of groups, field 8 takes its values from table 3
BY_NAME = {name: k for k, (name, _, _) in FIELD.items()}
assert len(BY_NAME) == len(FIELD) and not set(FIELD) & set(RESERVED_FIELDS) and not set(TABLE) & set(RESERVED_TABLES)
assert not any(set(numbers.TABLES[TABLE[t]]) & set(RESERVED_VALUES) for t in RESERVED_IN)
assert set(REPORTED["field"]) <= set(RESERVED_FIELDS) and set(REPORTED["table"]) <= set(RESERVED_TABLES) and all(set(v) <= set(RESERVED_VALUES) for v in REPORTED["value"].values())


def names(language: str = "en", file: Path | None = None) -> list:
    """Rows (kind, table, number, name): kind "table", "field" or "value"; table 0 for the first two. Another language: from its names file; a number it lacks
    falls back to English with a mark, so that nothing is ever shown without a name."""
    rows = [("table", 0, k, name) for k, name in sorted(TABLE.items())] + [("field", 0, k, name) for k, (name, _, _) in sorted(FIELD.items())]
    rows += [("value", t, k, name) for t, title in sorted(TABLE.items()) for k, (name, _) in sorted(numbers.TABLES[title].items())]
    if language == "en":
        return rows
    with open(file, encoding="utf-8", newline="") as f:
        other = {(r["kind"], int(r["table"]), int(r["number"])): r["name"] for r in csv.DictReader(f, delimiter="\t")}
    return [(kind, t, k, other.get((kind, t, k)) or f"{name} [en]") for kind, t, k, name in rows]


def missing(file: Path) -> list:
    """The numbers a names file of another language does not cover."""
    return [r[:3] for r in names("x", file) if r[3].endswith(" [en]")]


def write_names(path: Path, language: str = "en", file: Path | None = None) -> None:
    with open(path, "x", encoding="utf-8") as f:
        f.write("kind\ttable\tnumber\tname\n")
        f.writelines(f"{kind}\t{t}\t{k}\t{name}\n" for kind, t, k, name in names(language, file))


def to_numbers(header: list) -> list:
    """A header of English field names as field numbers; a name without a number is an error (it gets a number here first)."""
    return [str(BY_NAME[h]) for h in header]


def numbered(src: Path, dst: Path) -> None:
    """A copy of a table whose first row holds field numbers in place of English names."""
    with open(src, encoding="utf-8") as f, open(dst, "x", encoding="utf-8") as g:
        g.write("\t".join(to_numbers(next(f).rstrip("\n").split("\t"))) + "\n")
        g.writelines(f)


def view(src: Path, language: str = "en", file: Path | None = None, rows: int = 20, groups: bool | None = None) -> str:
    """The first rows of a table for a person: field names and value names in the chosen language. The header may hold numbers or English names."""
    said = {(kind, t, k): name for kind, t, k, name in names(language, file)}
    groups = "group" in src.name if groups is None else groups
    with open(src, encoding="utf-8") as f:
        head = next(f).rstrip("\n").split("\t")
        fields = [int(h) if h.isdigit() else BY_NAME[h] for h in head]
        out = ["\t".join(said["field", 0, k] for k in fields)]
        for n, line in enumerate(f):
            if n >= rows:
                break
            cells = []
            for k, v in zip(fields, line.rstrip("\n").split("\t")):
                t = (GROUP_FIELDS.get(k) if groups else None) or FIELD[k][1]
                cells.append(said.get(("value", t, int(v)), v) if t > 0 and v != "0" else ("-" if t > 0 else v))
            out.append("\t".join(cells))
    return "\n".join(out)

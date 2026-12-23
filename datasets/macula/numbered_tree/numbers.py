# SPDX-License-Identifier: MIT
"""The standard numbers of the fixed source trees (approved by the owner 2026-12-18).

Every table: number -> (English name, Universal Dependencies name or ""). 0 is "not known / none" in every table. A number is
never reused and never renumbered; new numbers are only added. The English names are the reference: a table in another
language translates the names and keeps the numbers.
"""

LANGUAGE = {1: ("Hebrew", "hbo"), 2: ("Aramaic", "arc"), 3: ("Greek", "grc")}

WORD_CLASS = {
    10: ("noun", "NOUN"), 11: ("name", "PROPN"), 12: ("pronoun", "PRON"), 13: ("number word", "NUM"),
    20: ("verb", "VERB AUX"),
    30: ("describing word", "ADJ"), 31: ("adverb", "ADV"),
    40: ("article / determiner", "DET"),
    50: ("preposition", "ADP"), 51: ("joining word", "CCONJ SCONJ"), 52: ("particle", "PART"), 53: ("call word", "INTJ"),
    90: ("other", "X"),
}

# A group above words: 100 + the class of its head word; then clause, a run of joined parts, and the sentence.
GROUP_CLASS = {**{100 + k: (f"{name} group", "") for k, (name, _) in WORD_CLASS.items()},
               200: ("clause", ""), 210: ("run of joined parts", ""), 300: ("sentence", "")}     # 300 added 2026-12-18

ROLE = {
    1: ("verb", "root"), 2: ("subject", "nsubj"), 3: ("object", "obj"), 4: ("second object", "obj"), 5: ("receiver", "iobj"),
    6: ("predicate without verb", "root"), 7: ("circumstance", "obl advmod advcl"),
    8: ("set beside the clause (address, behold)", "vocative discourse"),       # added 2026-12-18
}

RELATION = {
    1: ("owner (of)", "nmod:poss nmod"), 2: ("describing", "amod det:dem nummod acl"), 3: ("article", "det"),
    4: ("joined (and)", "conj"), 5: ("apposition", "appos"), 6: ("preposition's word", "case"),
    7: ("joining word on its group", "cc mark"),            # added 2026-12-18
    8: ("object mark on its group", "case"),                # added 2026-12-19, Hebrew and Aramaic
    9: ("preposition on its group", "case"),                # added 2026-12-22 (geza): the head of a preposition group is the noun
    10: ("further word of a name", "flat"),                 # added 2026-12-22 (geza): a name of several written words is one group
}

CLAUSE_KIND = {1: ("with verb", ""), 2: ("without verb", "")}

# The source's own note on a clause (added 2026-12-18, third version of the Greek tree)
CLAUSE_TYPE = {1: ("verb left out", ""), 2: ("never had a verb", ""), 3: ("minor", "")}

# Form marks of a word
PERSON = {1: ("first", "1"), 2: ("second", "2"), 3: ("third", "3")}
NUMBER = {1: ("singular", "Sing"), 2: ("plural", "Plur"), 3: ("dual", "Dual")}
GENDER = {1: ("masculine", "Masc"), 2: ("feminine", "Fem"), 3: ("neuter", "Neut"), 4: ("common", "")}
CASE = {1: ("nominative", "Nom"), 2: ("genitive", "Gen"), 3: ("dative", "Dat"), 4: ("accusative", "Acc"), 5: ("vocative", "Voc")}
TENSE = {1: ("present", "Pres"), 2: ("imperfect", "Imp"), 3: ("future", "Fut"), 4: ("aorist", "Past"), 5: ("perfect", "Perf"),
         6: ("pluperfect", "Pqp")}
VOICE = {1: ("active", "Act"), 2: ("middle", "Mid"), 3: ("passive", "Pass"), 4: ("middle or passive", "")}
MOOD = {1: ("indicative", "Ind"), 2: ("subjunctive", "Sub"), 3: ("optative", "Opt"), 4: ("imperative", "Imp"),
        5: ("infinitive", "Inf"), 6: ("participle", "Part")}
DEGREE = {1: ("comparative", "Cmp"), 2: ("superlative", "Sup")}
# Hebrew and Aramaic (added 2026-12-19)
STATE = {1: ("absolute", "Abs"), 2: ("construct", "Cons"), 3: ("determined", "Def")}
STEM = {k: (name, "") for k, name in enumerate(("qal", "niphal", "piel", "pual", "hiphil", "hophal", "hithpael", "polel", "polal", "hithpolel", "poel", "poal", "pilpel", "polpal",
                                                "hithpalpel", "pulal", "qal passive", "hishtaphel", "nithpael", "palel", "pealal", "pilel", "tiphil", "hothpaal",
                                                "peal", "peil", "hithpeel", "pael", "hithpaal", "haphel", "aphel", "shaphel", "ithpeel", "ithpaal", "ithpoel", "hophal (Aramaic)", "eshtaphel"), 1)}

# The mood of a whole clause, for the layers beside the trees (added 2026-12-22, geza)
CLAUSE_MOOD = {1: ("declarative", ""), 2: ("directive", ""), 3: ("interrogative", ""), 4: ("conditional", ""), 5: ("irrealis", "")}
# How many a word refers to (bcv-commons/referent-counts), added 2026-12-22 (geza)
COUNT_KIND = {1: ("a number", ""), 2: ("a few", ""), 3: ("many", ""), 4: ("a range", "")}
COUNT_BASIS = {1: ("singular", ""), 2: ("numeral", ""), 3: ("quantifier", ""), 4: ("coordination", ""), 5: ("group", ""), 6: ("tracked", ""), 7: ("collective", ""),
               8: ("negative", ""), 9: ("dual", ""), 10: ("majesty", "")}

# What a word carries (the profile of a tree, profile.py), added 2026-12-23 (geza) on lashon's request
PART_OF_WORD = {1: ("the stem (the word's main part)", ""), 2: ("before the stem", ""), 3: ("after the stem", ""), 4: ("inside the stem", "")}
VERB_FORM = {k: (name, "") for k, name in enumerate(("qatal", "yiqtol", "wayyiqtol", "weqatal", "imperative", "jussive", "cohortative", "infinitive construct",
                                                     "infinitive absolute", "participle active", "participle passive"), 1)}      # Hebrew and Aramaic, as the source names them
FORM_GROUP = {1: ("with person (finite)", "Fin"), 2: ("participle", "Part"), 3: ("infinitive", "Inf")}
HOW_CARRIED = {1: ("a part of its own in the written word (a row of the tree)", ""), 2: ("in the word's own form, together with other fields", ""),
               3: ("in the word's own form, alone", ""), 4: ("by the choice of stem or pattern", ""), 5: ("on a word beside it", ""),
               6: ("in the word's own form (together with others or alone: not told)", ""), 7: ("inside another part of the written word, without letters of its own", "")}
WHOSE = {1: ("the word's own", ""), 2: ("copied from another word", "")}
SIDE = {1: ("the word hangs on the other", ""), 2: ("the other hangs on the word", "")}

TABLES = {"language": LANGUAGE, "word class": WORD_CLASS, "group class": GROUP_CLASS, "role": ROLE, "relation": RELATION,
          "clause kind": CLAUSE_KIND, "clause type": CLAUSE_TYPE, "person": PERSON, "number": NUMBER, "gender": GENDER, "case": CASE, "tense": TENSE,
          "voice": VOICE, "mood": MOOD, "degree": DEGREE, "state": STATE, "stem": STEM, "clause mood": CLAUSE_MOOD,
          "count kind": COUNT_KIND, "count basis": COUNT_BASIS, "part of word": PART_OF_WORD, "verb form": VERB_FORM, "form group": FORM_GROUP,
          "how carried": HOW_CARRIED, "whose": WHOSE, "side": SIDE}


def number(table: dict, name) -> int:
    """The number of an English name in a table; 0 when the name is empty or not in it."""
    if not name:
        return 0
    for k, (english, _) in table.items():
        if english == name:
            return k
    return 0


def markdown() -> str:
    """All tables as one page in English."""
    out = ["# The numbers of the source trees", "",
           "0 is \"not known / none\" in every table. Numbers are never reused or renumbered; new ones are only added.", ""]
    for title, table in TABLES.items():
        out += [f"## {title}", "", "| number | English | Universal Dependencies |", "|---|---|---|"]
        out += [f"| {k} | {name} | {ud} |" for k, (name, ud) in sorted(table.items())] + [""]
    return "\n".join(out)

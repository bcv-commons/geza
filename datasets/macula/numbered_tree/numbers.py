# SPDX-License-Identifier: MIT
"""The standard numbers of the fixed source trees (approved by the owner 2026-12-18).

Every table: number -> (English name, Universal Dependencies name or ""). 0 is "not known / none" in every table. A number is
never reused and never renumbered; new numbers are only added. The English names are the reference: a table in another
language translates the names and keeps the numbers.
"""

# The languages of the source texts. A translation's language gets no number here: in its files field 5 is a value from LOCAL (1000) on, local to the
# file and named in its build.json (lashon and the owner, 2026-12-23).
LANGUAGE = {1: ("Hebrew", "hbo"), 2: ("Aramaic", "arc"), 3: ("Greek", "grc")}

WORD_CLASS = {
    10: ("noun", "NOUN"), 11: ("name", "PROPN"), 12: ("pronoun", "PRON"), 13: ("number word", "NUM"),
    20: ("verb", "VERB AUX"),
    30: ("describing word", "ADJ"), 31: ("adverb", "ADV"),
    40: ("article / determiner", "DET"),
    50: ("preposition", "ADP"), 51: ("joining word", "CCONJ SCONJ"), 52: ("particle", "PART"), 53: ("call word", "INTJ"),
    90: ("other", "X"),
    91: ("tied to no word of the source", ""),      # added 2026-12-23 (geza, lashon): in the summary of a text without word classes of its own
    92: ("piece of a word", ""),                    # added 2026-12-24 (geza, lashon): a row inside a word that is neither a stem nor a pronoun, in the tree of a translation
}

# A group above words: 100 + the class of its head word; then clause, a run of joined parts, and the sentence.
GROUP_CLASS = {**{100 + k: (f"{name} group", "") for k, (name, _) in WORD_CLASS.items() if k != 92},     # a piece of a word leads no group
               200: ("clause", ""), 210: ("run of joined parts", ""), 300: ("sentence", ""),     # 300 added 2026-12-18
               220: ("chain of verbs with one last verb", ""), 230: ("fixed phrase for one source word", "")}      # added 2026-12-23, for trees of translations (lashon)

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
NUMBER = {1: ("singular", "Sing"), 2: ("plural", "Plur"), 3: ("dual", "Dual"), 4: ("trial", "Tri"), 5: ("paucal (a few)", "Pauc")}      # 4, 5 added 2026-12-23
GENDER = {1: ("masculine", "Masc"), 2: ("feminine", "Fem"), 3: ("neuter", "Neut"), 4: ("common", "")}
CASE = {1: ("nominative", "Nom"), 2: ("genitive", "Gen"), 3: ("dative", "Dat"), 4: ("accusative", "Acc"), 5: ("vocative", "Voc")}
TENSE = {1: ("present", "Pres"), 2: ("imperfect", "Imp"), 3: ("future", "Fut"), 4: ("aorist", "Past"), 5: ("perfect", "Perf"),
         6: ("pluperfect", "Pqp"), 7: ("future perfect", ""),          # 7 added 2026-12-23, the Septuagint
         8: ("past", "Past")}          # 8 added 2026-12-24, for translations: past and no more said (4 is the Greek aorist, a form of that language)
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
PART_OF_WORD = {1: ("the stem (the word's main part)", ""), 2: ("before the stem", ""), 3: ("after the stem", ""), 4: ("inside the stem", ""),
                5: ("a mark over the letters (tone, stress)", ""), 6: ("the word before", ""), 7: ("the word after", ""), 8: ("the second word after", "")}
VERB_FORM = {k: (name, "") for k, name in enumerate(("qatal", "yiqtol", "wayyiqtol", "weqatal", "imperative", "jussive", "cohortative", "infinitive construct",
                                                     "infinitive absolute", "participle active", "participle passive"), 1)}      # Hebrew and Aramaic, as the source names them
FORM_GROUP = {1: ("with person (finite)", "Fin"), 2: ("participle", "Part"), 3: ("infinitive", "Inf")}
HOW_CARRIED = {1: ("a part of its own in the written word (a row of the tree)", ""), 2: ("in the word's own form, together with other fields", ""),
               3: ("in the word's own form, alone", ""), 4: ("by the choice of stem or pattern", ""), 5: ("on a word beside it", ""),
               6: ("in the word's own form (together with others or alone: not told)", ""), 7: ("inside another part of the written word, without letters of its own", "")}
WHOSE = {1: ("the word's own", ""), 2: ("copied from another word", "")}
SIDE = {1: ("the word hangs on the other", ""), 2: ("the other hangs on the word", "")}
# For the trees of translations (lashon's request of 2026-12-23): what a part of a translation says beyond the fields of a source word
OWN_KIND = {1: ("between a noun and its owner", ""), 2: ("mark of a noun class or of agreement", ""), 3: ("the next verb has the same subject", ""),
            4: ("the next verb has another subject", ""), 5: ("topic or focus", ""), 6: ("question", ""), 7: ("quote", ""), 8: ("filler of a fixed phrase", ""),
            90: ("other", "")}
# 1 and 2 go by the verb's form, not by who acts (settled with lashon, 2026-12-25; the names said "the one who acts", "the one acted on" before)
OF_WHOM = {1: ("the subject, also of a passive verb", ""), 2: ("the object", ""), 3: ("the receiver", ""), 4: ("the owner", "")}       # 4 added 2026-12-24 (geza); lashon's 500 until then
BASIS = {1: ("an outside aligner", ""), 2: ("the tokenizer", ""), 3: ("a kit", ""), 4: ("a rule of the grammar", ""), 5: ("the source's shape", ""),
         6: ("the source's analysis, made by hand", ""), 7: ("the source's analysis, made by machine", ""),       # 6, 7 added 2026-12-23, the Septuagint (lashon)
         # 8 to 11: a tie that a source gives as a written form, not as a place (MACULA Hebrew's Greek form of a word part), placed in the verse
         8: ("the form the source gives stands once in the verse", ""), 9: ("the form stands several times and as many claim it: in order", ""),
         10: ("the form stands several times: the one nearest to where the neighbouring ties point", ""),
         11: ("the form is not in the verse, a word with the same dictionary number is: the nearest", ""),
         # 12, 13 added 2026-12-24: the ties of the Hebrew New Testaments to the Greek (hebrew-nt-bridge)
         12: ("an outside aligner, narrowed to a part of the word by a rule", ""), 13: ("an outside aligner, to the whole written word: the row names its stem", "")}
# The outside aligner's own class of a link (hebrew-nt-bridge, column `link`): `kept` is its safest. Added 2026-12-24 (geza).
LINK_CLASS = {1: ("kept", ""), 2: ("inside", ""), 3: ("part", ""), 4: ("edited", ""), 5: ("edited-wide", "")}
# A word or row of a translation with no word of its own in the source (field 107), and a source word with none in the translation (field 108): a judgement
# somebody made. A word that merely has no tie is 0. INCLUSIVE: field 109. Added 2026-12-24 (geza, on lashon's request).
ADDED = {1: ("none: it makes explicit what the source leaves unsaid", ""), 2: ("none: the translation's own grammar asks for it", ""), 3: ("none: why is not said", "")}
NOT_RENDERED = {1: ("none: it is said inside another word or by a form", ""), 2: ("none: it is not said", ""), 3: ("none: which of the two is not known", "")}
INCLUSIVE = {1: ("inclusive: with the one spoken to", ""), 2: ("exclusive: without the one spoken to", ""), 3: ("the witnesses are divided", "")}
# Values of our own layers for a phrase and a clause (argument-roles, clause-columns, clause-extras, clause-connectives, time-aspect), in the layers' own words.
# Added 2026-12-24 (geza, on lashon's request): fields 111 to 119. A clause's mood is table 18, its person, number and gender tables 8 to 10.
_named = lambda text: {k: (name, "") for k, name in enumerate(text.split(), 1)}  # noqa: E731
MEANING_ROLE = _named("actor undergoer A2 recipient addressee beneficiary experiencer agent goal source location time accompaniment instrument means manner standard "
                      "source_event separation content specification state reason reason_participant result purpose opposition circumstance origin partitive path "
                      "viewpoint distribution guarantor basis responsibility")
FRAME_PLACE = _named("A0 A1 A2 AA AA2")
POLARITY = _named("affirmative negative")
CLAUSE_FORCE = _named("declarative interrogative imperative prohibitive jussive cohortative hortatory")
CLAUSE_RELATION = _named("continuation asyndetic coordination relative speech complement causal purpose circumstantial embedded temporal conditional parallel vocative "
                         "consequence subject comparison inquit adversative place concession")
CLAUSE_LINK = _named("asyndetic sequence coordination relative circumstantial disjunctive content reason development condition other purpose time look result contrast "
                     "comparison episode and_now")
CLAUSE_TIME = _named("past present future simultaneous anterior posterior timeless irrealis")
CLAUSE_ASPECT = _named("perfective imperfective progressive resultative stative")
SUBJECT_FORM = {1: ("zero: said by the verb alone", ""), 2: ("pronoun", ""), 3: ("noun", ""), 4: ("none: the clause has no subject", "")}
SHAPE = {1: ("as the source group", ""), 2: ("the same members in another order", ""), 3: ("other members", "")}
NEXT_SUBJECT = {1: ("the same", ""), 2: ("another", "")}
# The texts, as bcv-commons/shared-ids numbers them (its texts.tsv); further source texts go on from 6. Values from LOCAL are no text of this table:
# they are local to one file and named in its build.json (a translation), so that a source text and a local value are never mistaken for each other.
TEXT = {1: ("Tanakh (Westminster Leningrad Codex)", ""), 2: ("Greek New Testament (Nestle 1904)", ""), 3: ("Septuagint", ""),
        4: ("Hebrew New Testament, Salkinson-Ginsburg", ""), 5: ("Hebrew New Testament, Delitzsch", "")}
LOCAL = 1000
ELSEWHERE = {1: ("on another group with the same words", ""), 2: ("on the group above", "")}       # added 2026-12-23, the layers' roles table
# The books, by their usual three-letter codes (codes, not words of a language). 1 to 66 as MACULA numbers them in its ids; from 67 the books the
# Septuagint has beyond them, and DNT, the second Greek Daniel (Theodotion's). Added 2026-12-23; fixed once, further books go on at the end.
# 83 to 85 are kept free (the second Greek versions of Tobit, Susanna and Bel, should they come in). 86 ESB: the Septuagint's Esdras II (Esdras B),
# which is Ezra and Nehemiah as one book of 23 chapters; in the Septuagint (text 3) EZR 15 and NEH 16 have no rows (the owner, 2026-12-23).
BOOK = {n: (code, "") for n, code in enumerate(
    "GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL "
    "MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV "
    "TOB JDT WIS SIR BAR LJE SUS BEL 1MA 2MA 3MA 4MA 1ES ODA PSS DNT".split(), 1)}
BOOK[86] = ("ESB", "")
# A tie as a source itself names it, in the source's own way of drawing a tree (the Ancient Greek Dependency Treebank's labels, which GLAUx uses).
SOURCE_TIE = {n: (code, "") for n, code in enumerate(
    "PRED SBJ OBJ ATR ADV PNOM OCOMP APOS COORD AuxP AuxC AuxY AuxZ AuxX AuxG AuxK ExD MWE MWE2 CO GAP UNLINKED "
    "PRED_CO SBJ_CO OBJ_CO ATR_CO ADV_CO PNOM_CO OCOMP_CO APOS_CO ExD_CO MWE_CO AuxY_CO UNLINKED_CO".split(), 1)}
# The plain value of a field (field: values): the one a language most often leaves without a piece of its own. A field with its plain value is carried
# (fields 55, 88) but not marked (fields 89, 90). A convention, not a finding: profile_method.md, J3. Not in it: tense, degree, verb form (no value of
# them is plain in every text; the positive degree is not written at all). Added 2026-12-23 (geza, on lashon's request).
PLAIN = {11: (3,), 12: (1,), 13: (1,), 14: (1,), 16: (1,), 17: (1,), 19: (1,), 20: (1, 25)}
# How a rule found a word's head in a source that draws its tree in another way (numbered_tree/glaux_heads.py). Added 2026-12-23 (lashon).
HEAD_FOUND = {1: ("the source's own head, kept", ""), 2: ("a preposition: on what it introduces", ""), 3: ("what a preposition introduces: in the preposition's place", ""),
              4: ("beside what a preposition introduces: on it", ""), 5: ("a subordinating word: on what it introduces", ""),
              6: ("what a subordinating word introduces: in its place", ""), 7: ("beside what a subordinating word introduces: on it", ""),
              8: ("a joining word: on the joined part after it", ""), 9: ("the first joined part: in the place of the whole run", ""),
              10: ("a later joined part: on the first", ""), 11: ("a word shared by joined parts: on the first", ""),
              12: ("the predicate or subject of a word the source supplies: in its place", ""), 13: ("beside a word the source supplies: on what took its place", ""),
              14: ("outside the source's tree: on the sentence's verb", "")}
# Where the letters of a row inside a word are (field 97). Added 2026-12-24 (geza, on lashon's request).
WHERE = {1: ("located: letters or marks of its own", ""), 2: ("fused: the same letters say another row too", ""), 3: ("no letters: said by nothing standing there", ""),
         4: ("in the word, place not known", ""),
         5: ("the word stands for a source word that has this value; whether the word itself says it is not known", "")}       # 5: 2026-12-24 (geza)
PRONOUN_KIND = {1: ("personal", "Prs"), 2: ("demonstrative", "Dem"), 3: ("relative", "Rel"), 4: ("interrogative", "Int"), 5: ("indefinite", "Ind")}      # as the source names them

TABLES = {"language": LANGUAGE, "word class": WORD_CLASS, "group class": GROUP_CLASS, "role": ROLE, "relation": RELATION,
          "clause kind": CLAUSE_KIND, "clause type": CLAUSE_TYPE, "person": PERSON, "number": NUMBER, "gender": GENDER, "case": CASE, "tense": TENSE,
          "voice": VOICE, "mood": MOOD, "degree": DEGREE, "state": STATE, "stem": STEM, "clause mood": CLAUSE_MOOD,
          "count kind": COUNT_KIND, "count basis": COUNT_BASIS, "part of word": PART_OF_WORD, "verb form": VERB_FORM, "form group": FORM_GROUP,
          "how carried": HOW_CARRIED, "whose": WHOSE, "side": SIDE, "own kind": OWN_KIND, "of whom": OF_WHOM, "basis": BASIS, "shape": SHAPE,
          "next subject": NEXT_SUBJECT, "pronoun kind": PRONOUN_KIND, "text": TEXT, "elsewhere in the tree": ELSEWHERE, "book": BOOK, "source's tie": SOURCE_TIE, "head found": HEAD_FOUND, "where it is": WHERE, "link class": LINK_CLASS,
          "word of its own in the source": ADDED, "word of its own in the translation": NOT_RENDERED, "inclusive we": INCLUSIVE,
          "meaning role": MEANING_ROLE, "frame place": FRAME_PLACE, "polarity": POLARITY, "clause force": CLAUSE_FORCE, "clause relation": CLAUSE_RELATION,
          "clause link": CLAUSE_LINK, "clause time": CLAUSE_TIME, "clause aspect": CLAUSE_ASPECT, "subject form": SUBJECT_FORM}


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

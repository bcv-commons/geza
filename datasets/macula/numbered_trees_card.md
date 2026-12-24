---
license: cc-by-4.0
language:
  - hbo
  - arc
  - grc
pretty_name: The Greek New Testament and the Tanakh as numbered trees
tags:
  - bible
  - hebrew
  - greek
  - syntax
  - treebank
configs:
  - config_name: greek_nt_words
    default: true
    data_files: greek-nt/words.parquet
  - config_name: greek_nt_groups
    data_files: greek-nt/groups.parquet
  - config_name: tanakh_words
    data_files: tanakh/words.parquet
  - config_name: tanakh_groups
    data_files: tanakh/groups.parquet
  - config_name: greek_nt_profile
    data_files: greek-nt/profile.parquet
  - config_name: tanakh_profile
    data_files: tanakh/profile.parquet
  - config_name: tanakh_old_greek
    data_files: tanakh/old_greek.parquet
---

# The Greek New Testament and the Tanakh as numbered trees

Every word and every word group of the Greek New Testament and of the Tanakh, as rows of numbers. A row says what the word or group is, what it hangs on and which word it stands on. No word of the texts is in it, and no word of any other language: names for the numbers are in a file of their own, so the same tables can be read in any language.

| | |
|---|---|
| Version | @VERSION@, built @DATE@ by geza `datasets/macula/release_numbered_trees.py` (geza `@CODE@`) |
| Greek New Testament | Clear-Bible/macula-greek `@GRC@` (Nestle 1904; its `lowfat` trees, heads mended by its `nodes` trees) |
| Tanakh | Clear-Bible/macula-hebrew `@HEB@` (Westminster Leningrad Codex; its `lowfat` trees) |
| Ids | bcv-commons/shared-ids @SHARED@ |
| Licence | CC BY 4.0. The trees are MACULA's (Clear Bible, CC BY 4.0) |

Made by rules from MACULA's trees. No person has checked it. It holds only what MACULA gives: other layers (clause force, referents, speech) are datasets of their own on the same ids.

## Files

| File | Rows | |
|---|---|---|
| `greek-nt/words.parquet` | @G_W@ | one row per word |
| `greek-nt/groups.parquet` | @G_G@ | one row per sentence (@G_S@) and word group |
| `tanakh/words.parquet` | @T_W@ | one row per word part (a Hebrew word is cut into its parts: "and", "the", a suffix) |
| `tanakh/groups.parquet` | @T_G@ | one row per sentence (@T_S@; a sentence is a verse, as in MACULA) and word group |
| `greek-nt/rules.tsv`, `tanakh/rules.tsv` | | the number of each of MACULA's rule names (field 26) |
| `greek-nt/profile.parquet`, `tanakh/profile.parquet` | @G_PROF@, @T_PROF@ | what each word class carries (below) |
| `greek-nt/agreement.parquet`, `tanakh/agreement.parquet` | @G_AGREE@, @T_AGREE@ | the counts behind "whose" in the profile |
| `greek-nt/summary.parquet`, `tanakh/summary.parquet` | @G_SUM@, @T_SUM@ | words, fields and parts for each word class |
| `tanakh/old_greek.parquet` | @OG_ROWS@ | the old Greek translation's dictionary word for a word part of the Tanakh (below; new in v0.3) |
| `profile-method.md` | | how the profile, the summary and the indices of synthesis are measured: the method, apart from the program (new in v0.5) |
| `numbers/plain.tsv` | | the plain value of a field (field, value): carried, but not marked (new in v0.5) |
| `numbers/names.ud.tsv`, `numbers/names.unimorph.tsv` | | the tag Universal Dependencies and UniMorph use for a number, where they have one (`fit` 1 the same, 2 near) |
| `numbers/numbers.tsv` | | every table, field and value number, without names |
| `numbers/fields.tsv` | | for each field the table its values come from (`-1` an id, `-2` a count, `-3` other, `-4` the number of a field) |
| `numbers/names.en.tsv` | | the English name of every number. The only file with words of a language |

All columns are whole numbers. A column's name is its field number. `0` means "none" or "does not apply".

```python
import pandas as pd
words = pd.read_parquet("greek-nt/words.parquet")
names = pd.read_csv("numbers/names.en.tsv", sep="\t")
field = names[names.kind == "field"].set_index("number").name
words.columns = [field[int(c)] for c in words.columns]      # id, sentence, parent, position, language, lexeme, ...
```

## The fields

| Field | Name | |
|---|---|---|
| 1 | id | the shared id of the word, word part, group or sentence |
| 2 | sentence | the sentence it stands in |
| 3 | parent | the group (or sentence) it hangs on; `0` for a sentence |
| 4 | position | a word's place in the text's order, counted through the whole text |
| 5 | language | table 1: Hebrew, Aramaic, Greek |
| 6, 7 | lexeme, sub | the dictionary word: its Strong's number as MACULA gives it, and the letter after it (none 0, a 1, b 2 ...). Hebrew and Greek numbers overlap: read it with field 5 |
| 8 | class | a word: word class (table 2). A group: group class (table 3) |
| 9 | role | its part in its clause (table 4): verb, subject, object ... |
| 10 | relation | its tie inside a group that is not a clause (table 5); `0` on the part that leads |
| 11-20 | person, number, gender, case, tense, voice, mood, degree, state, stem | a word's grammar (tables 8 to 17), where the language has it |
| 22 | head | the word a group stands on |
| 23, 24 | first, last | a group's first and last word in the text |
| 25 | kind | a clause: with a verb or without (table 6) |
| 26 | rule | MACULA's rule that made the group (`rules.tsv`) |
| 27 | content | Greek: the word that carries the group's meaning where that is not the head (a clause with a linking verb) |
| 28 | article | `1`: the group has an article |
| 29 | clause | Greek: MACULA's clause type (table 7) |
| 30 | prep | a preposition group: its preposition |
| 40 | part of word | Tanakh (table 21): `1` the stem of a written word, `2` a part before it, `3` a part after it |
| 41 | verb form | Tanakh (table 22): qatal, yiqtol, wayyiqtol ... as MACULA names them |
| 70 | pronoun kind | a pronoun (table 32): personal, demonstrative, relative, interrogative, indefinite, as MACULA names them |
| 110 | joined to the word before | Tanakh `words` only: `1` where a maqaf joins this written word to the one before it; it stands on the first part of the word |
| 76 | hangs on | `words` only: the word a word hangs on; `0` at the top of a sentence |
| 84, 85 | role, relation where it hangs | `words` only: its role and relation toward the word in field 76 (tables 4 and 5) |
| 71 | text | the text the row belongs to (table 33): `1` Tanakh, `2` Greek New Testament. Every id in a row is an id of that text |

- Greek words have fields @G_WF@; Greek groups @G_GF@.
- Tanakh words have fields @T_WF@; Tanakh groups @T_GF@.
- Numbers are never changed or used again; new ones are only added.
- `numbers/` holds the whole registry: also the fields of the layers beside the trees (31 to 39) and of trees of translations (60 to 69), which no file here uses.

**New in v0.6.** Field 110 on the Tanakh's `words`: the maqaf, the stroke by which the Hebrew text joins a word to the next. No row is added and no cell of v0.5 is changed.

- **Where it stands.** MACULA writes the maqaf after the first of the two words; here the mark is on the second, on the first of its parts: @T_JOINED@ places. To take a joined run as one unit, read on as long as the next written word has the mark.
- **The words stay several.** The profile and the indices count each of the joined words as a written word, as before (`profile-method.md`, J7).
- **Greek** has no such sign, so no field.
- `numbers/` has the numbers given since v0.5: fields 97 to 119 and tables 38 to 51. Apart from 110 no file here uses them. `profile-method.md` has a new part C, for texts whose rows can lie inside each other (field 98); these two are not such texts, and parts A and B hold for them as before.

**New in v0.5.** The indices of synthesis as defined, stored figures, and the method written apart from the program (lashon's request of 2026-12-23). No cell of v0.4 is changed; `words`, `groups`, `profile`, `agreement` and `old_greek` are the same files.

- **`summary` gains fields 88 to 96** (below).
- **`profile-method.md`** is the method: what is counted, which fields count, how "how carried" and "whose" are decided, the order of the steps, each index as one field over another, and every place where a judgement enters (J1 to J5). It is written in the registry's numbers and is free of any one language, so that a table made by another program for another text can be checked against it.
- **`numbers/plain.tsv`** lists the plain value of a field (the third person, the singular, the active ...): a field with its plain value is carried but not marked.
- **`build.json`, "profile record"** says how each of the two texts was measured: the method's number, the program and commit, the tree, and the choices the method leaves open as taken here.

**New in v0.4.** Fields 76, 84 and 85 on `words`: the word a word hangs on, on the word's own row. No row is added and no cell of v0.3 is changed.

- **Hangs on (field 76)** says nothing the groups do not say. It is the head (field 22) of the group above the highest group the word leads; a word that leads no group hangs on the head of its own group. So a reader that wants each word's head needs no climbing, and reads this tree as it reads a text that has no groups.
- **Its role and relation there (fields 84 and 85)** are those of that highest group, since a word that leads a group has its role and relation on the group and not on itself (its own fields 9 and 10 are then mostly `0`). Where a word leads no group they are its own 9 and 10.
- The profile files are made by reading exactly these three fields and are the same as in v0.3.

**New in v0.3.** `tanakh/old_greek.parquet` (below). No cell of v0.2 is changed.

**New in v0.2.** Fields 40, 41, 70 and 71, and the profile files. A Greek pronoun's person (field 11) is now read from MACULA's form code (`P-1GS`: first person), since MACULA says it nowhere else: @G_PRON@ pronouns. Every other cell of v0.1 is unchanged, and no row is added or gone.

- **The stem of a written word (field 40).** A Hebrew written word is several rows. Its stem is the last part that MACULA does not call a suffix and that is no article (the Aramaic article stands after its noun: @T_ARTAFTER@ words). @T_WRITTEN@ written words.
- **Verb form (field 41)** is on @T_VFORM@ word parts: nearly every verb, and the other words that MACULA reads as a form of a verb (a participle used as a noun, an infinitive used as an adverb).
- **Text (field 71)** is on every row of every file here. It says openly what an id's first digit says, and goes on where one digit ends: a file may hold rows of several texts, and in a tree of a translation the value is from 1000 and local to the file (its `build.json` names it).
- **Pronoun kind (field 70)** is on @G_KIND@ Greek and @T_KIND@ Tanakh pronouns. A Hebrew suffix is a personal pronoun. Hebrew "this" and "that" are describing words in MACULA (class 30) and have no kind.

## The old Greek translation's dictionary word (`tanakh/old_greek.parquet`)

New in v0.3. For a word part of the Tanakh, the dictionary word of the old Greek translation (the Septuagint) that MACULA Hebrew ties to it, as the number that word has in the Greek tree (field 6 of `greek-nt/words`). It follows from MACULA alone. No Greek word is written here, and the Septuagint is not a text of this dataset: there are no ids and no grammar of its words.

| Field | Name | |
|---|---|---|
| 1 | id | the word part of the Tanakh tree (field 1 of `tanakh/words`) |
| 5 | language | always `3`, Greek: the language of the number in field 6 |
| 6 | lexeme | the Greek dictionary word, in the Greek tree's numbering; `0`: not known (see field 75) |
| 75 | source's number | the number MACULA Hebrew gives, where field 6 is not that number; `0`: field 6 is MACULA Hebrew's own |
| 71 | text | always `1`, the Tanakh: the text of the id |

- **One row per word part**, as MACULA Hebrew ties them: "and", "in", "the" and a suffix have their own Greek word where the translation has one. @OG_WORDS@ of the tree's word parts have a row, @OG_ROWS@ rows in all (a part with two Greek numbers has two rows).
- **No row** where MACULA Hebrew ties no Greek word, and where it ties a Greek word that has no number (a word the New Testament does not have: @OG_NOROW@ word parts). So a word without a row is not a word without a Greek word.
- **The numbering.** MACULA Hebrew numbers some forms as older lists do: a form of "I", "you", "this", "be" or "say" with a number of its own (@OG_NUMBERS@ such numbers). MACULA Greek has no such word. On these rows field 6 is the number MACULA Greek gives the same written form in the New Testament, where it gives that form one number in 9 of 10 places (@OG_FORM@ rows), and field 75 keeps MACULA Hebrew's number. Where the form does not settle it, field 6 is `0` (@OG_NONE@ rows). On the other @OG_SAME@ rows field 6 is MACULA Hebrew's number as it stands.
- The tie between a Hebrew word and its Greek word is MACULA Hebrew's, made by machine alignment; it is not checked here.

## How the tree is built

Each group has one part that leads it. The group's head (field 22) is the head of that part, down to a word.

- **A clause** (class 200) is led by its verb; without a verb by what is said, then by the subject. Its parts have a role.
- **A preposition group** (class 150) is led by the noun, not by the preposition. The preposition hangs on the group with relation 9, and field 30 names it. So "in the house" stands on "house".
- **A run of joined parts** (class 210, "Moses and Aaron") is led by the part MACULA marks as its head; by the first in the text only where MACULA marks none. Every other part has relation 4, whichever part leads. Greek: @G_RUN_M@ runs led by the marked part, @G_RUN_F@ without a mark. Tanakh: @T_RUN_M@ and @T_RUN_F@.
- **A joining word before a clause** ("and" + clause) makes a group that is a clause too, with the kind of the clause inside. In general a group without a category of its own has the class of the part it stands on.
- **A name of several written words** (Tanakh, @T_NAMES@) is a group; its first word leads and the others hang on it with relation 10.
- **Greek heads** are MACULA's own where its fuller trees name one (@G_MEND@ cells mended from them). Kept apart from MACULA: a clause with a linking verb stands on the verb (field 27 has what is said), and "not X but Y" stands on Y.
- **Hebrew articles hidden in a preposition** ("in-the house" written as one sign) are no word of the tree (@T_HIDDEN@); the group has `article` 1.
- **Tanakh sentences:** MACULA's files wrap most sentences in one more group without class or rule; here that group is the sentence itself (@T_MERGED@).

## What each word class carries (the profile)

How much is packed into one word, stated for every word class. The three profile files follow from `words` and `groups` alone, by one program (`numbered_tree/profile.py`), so the same program gives the same tables for any tree in this form.

A written word is a stem with the parts before and after it; in the Greek tree every row is a written word. Its language and class are its stem's. Two finer keys: **form group** (field 42, table 23) for verbs: with person, participle, infinitive; **pronoun kind** (field 70) for pronouns. Rows with both keys `0` are every word of the class; the finer rows repeat some of them, so do not add them up.

**`profile`**: one row for a text (71), language (5), class (8), form group (42), pronoun kind (70) and one way a word of it carries something.

| Field | Name | |
|---|---|---|
| 43 | of part | the class of the part or word that carries it; `0`: the stem itself |
| 44 | field | the field carried; `0`: the part or word itself ("and", "the", a preposition) |
| 45, 46 | words, carrying | words of the class, and how many of them carry it |
| 47 | how carried | table 24: `1` a part of its own in the written word (a row of the tree); `4` by the choice of stem or pattern (field 20); `5` on a word beside it: an article, preposition, joining word or particle that is a written word of its own and hangs on this word; `6` in the word's own form; `7` inside another part, without letters of its own (the Hebrew article in a preposition) |
| 51 | place | table 21: before or after the stem; `0` not told |
| 48 | whose | table 25: `1` the word's own, `2` copied from another word; `0` not told |
| 49, 50 | from role, from relation | where copied: the other word is its subject (role 2), or it describes the other or is its article (relation 2, 3) |
| 52, 53, 59 | pairs, same, same by chance | the count behind field 48 |

- **Not told by MACULA:** whether an ending carries several fields together or one alone (values `2` and `3` of table 24 are never given; `6` stands instead), and where in a word's own form a field sits (place `0`).
- **Whose.** The tree is read as words hanging on words. A pair is two such words that both carry the field. `same by chance` is what the two words' own values would give if they had nothing to do with each other. A field counts as copied where, of at least 100 pairs, `same` lies at least half of the way from chance to all; as the word's own where there are 100 pairs and it does not; `0` with fewer. A gender pair with "common" on either side is no pair.
- **`agreement`** has these counts for every role and relation, not only the three read for copying; field 54 says which of the two words hangs on the other.
- **`summary`**: fields 55 and 56 are the fields carried in the written word, summed and the most in one word (the stem's and those of the parts written into it; words beside it are not counted); 57 and 58 the same for parts. The row with class `0` is any word of the language.
  - **What belongs to the class and what attaches to any word**: 88 is the fields of the stems alone. So on every row the parts that attach are 57 − 45 and the fields they bring 55 − 88; on the row of class `0` that is what attaches to a word of the language whatever its class (in Hebrew "and", "the", a preposition, the pronoun at the end).
  - **Carried and marked**: 89 and 90 are 55 and 88 without the fields that have their plain value (`numbers/plain.tsv`: third person, singular, masculine, nominative, active, indicative, absolute state, the plain stem). Greek writes every one of these into the ending; many languages write only the other value. Compare two texts on the same count.
  - **The indices** (of a thousand, a half rounded up, so that nobody rounds differently): 91 fields per word (55 / 45): how much is said in a word; 92 parts per word (57 / 45): in how many pieces; 93 fields per part (55 / 57): how much is fused into one piece; 94 and 95 are 91 and 93 on marked fields. Read 91, 92 and 93 together. Here: any word, Greek @G_I91@ / @G_I92@ / @G_I93@, Tanakh @T_I91@ / @T_I92@ / @T_I93@; verbs @G_V91@ and @T_V91@ fields per word; nouns @G_N91@ and @T_N91@. On marked fields per word: any word @G_I94@ and @T_I94@.
  - **96** is the text whose word classes the row's classes are: here always the row's own text. A text without word classes of its own (a translation) fills the same form with the classes of the source words its words are tied to (`profile-method.md`, A7).
- Greek words have one part each: MACULA does not cut a Greek word. The hidden Hebrew article is no part.

## Ids

**What we promise about ids.** An id is never given to another word or group. If a word or group must change its id or goes away in a later version, that version has a table with the old id, the new one (`0`: none) and why. Until now this has not happened: every id of every published version still names the same row.

Every id is a shared id (bcv-commons/shared-ids): a digit for the text (`1` Tanakh, `2` Greek New Testament) and MACULA's own id of the word or tree node.

- **Tanakh:** every one of the @T_MAC@ groups has a node in MACULA's fuller tree, and takes its id.
- **Greek:** @G_MAC@ groups take a MACULA node id. @G_OWN@ have no node (a joining word with what it introduces, "not" with what it denies) and have an id made by MACULA's own rule: first word + number of words + a level from 6. If MACULA gives these groups ids, theirs replace ours.

## What to know before using it

| | Greek | Tanakh |
|---|---|---|
| words inside a clause | @G_IN@ | @T_IN@ |
| clause parts without a role | @G_NOROLE@ | @T_NOROLE@ |
| group parts (not the leading one) without a relation | @G_NOREL@ | @T_NOREL@ |

- Every word has a group, every group a head among its words, every group lies under a sentence, and all ids are unique: the build stops otherwise.
- **Tanakh heads against MACULA's mark.** Where MACULA's simpler files mark one group part as head, ours is the same part in @T_HEAD_A@ groups. In @T_HEAD_W@ our head is a word, which the mark cannot name (in "verb + preposition group" the verb leads here). In @T_HEAD_O@ it is another group: mostly inside preposition groups, where the mark stands on a group our rule passes through to reach the noun.
- @T_OTHER@ Tanakh word parts have class 90 (other): MACULA's own class `x`.
- The Tanakh has no field 27 and 29, and no case, tense, voice, mood or degree; the Greek has no state or stem.
- A change of MACULA's trees changes this dataset; the version pins both.

## Made with

The tree builder began as lashon's `lashon/trees` (MIT) and was changed by geza; the rules above were settled between the two. Code: geza `datasets/macula/numbered_tree/`.

## Licence and credit

CC BY 4.0. Credit: MACULA Greek and MACULA Hebrew, Clear Bible (CC BY 4.0), from which every value comes; bcv-commons for the numbered form.

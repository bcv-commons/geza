---
license: cc-by-sa-4.0
language:
  - grc
pretty_name: The Septuagint as numbered words (first step of its numbered tree)
tags:
  - bible
  - greek
  - septuagint
  - syntax
configs:
  - config_name: words
    default: true
    data_files: words.parquet
  - config_name: groups
    data_files: groups.parquet
  - config_name: ties
    data_files: ties.parquet
---

# The Septuagint as numbered words

Every word of the Septuagint as a row of numbers, in the style of bcv-commons/numbered-trees: its place, its dictionary word, its class and grammar, and the word its source hangs it on. This is the first step of a numbered tree of the Septuagint (text 3 of bcv-commons/shared-ids). No Greek word is written here.

| | |
|---|---|
| Version | @VERSION@, built @DATE@ by geza `datasets/macula/release_septuagint_numbered_trees.py` (geza `@CODE@`) |
| Source | GLAUx (KU Leuven, A. Keersmaekers), documents 0527-*: words, dictionary words, grammar and trees. Its text is el.wikisource's |
| Licence | CC BY-SA 4.0 (GLAUx's) |

## Files

| File | Rows | One row per |
|---|---|---|
| `words.parquet` | @W@ | word, in @BOOKS@ books |
| `groups.parquet` | @S@ | sentence (the only groups in this step) |
| `ties.parquet` | @T@ | tie of a Septuagint word to a word part of the Tanakh |

`numbers/numbers.tsv`, `numbers/fields.tsv` and `numbers/names.en.tsv` are the number tables of numbered-trees. English is only in `names.en.tsv`; a book's name there is its usual three-letter code.

All columns are whole numbers; a column's name is its field number; `0` means "none" or "not known". Fields of `words`: @FIELDS@. Of `groups`: @GFIELDS@. Of `ties`: @TFIELDS@.

## The fields of a word

| Field | Name | |
|---|---|---|
| 1 | id | `3` and GLAUx's own id of the word. It says nothing of the word's place: read fields 78 to 81 |
| 2, 3 | sentence, parent | the sentence (`3` and GLAUx's id of it); in this step a word's group is its sentence |
| 4 | position | its place in the sentence, from 1 |
| 78 | book | table 35: `1` to `39` the books of the Tanakh as MACULA numbers them, from `67` the books the Septuagint has beyond them, `82` the second Daniel, `86` Esdras II |
| 79, 80 | chapter, verse | in the Septuagint's own numbering, as GLAUx has it |
| 81 | place in verse | from 1 |
| 5 | language | always `3`, Greek |
| 6, 7 | lexeme, sub | the dictionary word: its number in the Greek tree of numbered-trees, or from `950001` a number of bcv-commons/shared-ids for a word the New Testament does not have; `0`: no number (see below) |
| 75 | source's number | the New Testament number our word store gives, where field 6 is not that number; `0`: field 6 is the store's |
| 8 | class | word class (table 2); a noun whose dictionary word GLAUx writes with a capital is `11`, a name |
| 11 to 18 | person, number, gender, case, tense, voice, mood, degree | GLAUx's |
| 70 | pronoun kind | table 32 |
| 82 | source's head | the word GLAUx hangs this word on, in GLAUx's own way of drawing a tree; `0`: none |
| 83 | source's tie | that tie as GLAUx names it (table 36: the labels of the Ancient Greek Dependency Treebank) |
| 65 | basis | table 29: `6` the word's sentence was analysed by hand, `7` by machine |
| 71 | text | always `3` |

`groups`: 1 (id), 3 (always 0), 8 (always 300, a sentence), 22 (its one top word; 0 where it has several or none), 23, 24 (first, last word), 65, 71.

## The ties to the Tanakh

One row per tie: field 1 the Septuagint word, field 60 the word part of the Tanakh it stands for (an id of the Tanakh tree of numbered-trees), field 73 that id's text (always `1`), field 65 how the tie was placed, field 71 (always `3`).

The ties are MACULA Hebrew's. It gives a word part of the Tanakh the Greek form it was aligned to, but not which word of which verse that is; here the form is found in the Septuagint's verse, and field 65 (table 29) says how:

| 65 | | Ties |
|---|---|---|
| 8 | the form stands once in the verse | @T_8@ |
| 9 | it stands several times and as many word parts claim it: in order | @T_9@ |
| 10 | it stands several times: the one nearest to where the neighbouring ties point | @T_10@ |
| 11 | the form is not in the verse, but a word with the same dictionary number is: the nearest | @T_11@ |

@T_FORMS@ word parts of the Tanakh have a Greek form in MACULA Hebrew; @T@ are placed, on @T_WORDS@ Septuagint words, and @T_NOT@ are not (neither the form nor its number is in the verse, or the Septuagint has no such verse). A word part has at most one tie; a Septuagint word can have several. Values 9 to 11 are a rule's choice among candidates and can be wrong. Only the Old Greek is tied, since MACULA's forms are its: no tie goes to the second Daniel, nor to Daniel 3:24-90. The file `tanakh/old_greek` of numbered-trees has the Greek dictionary word of the same word parts.

## What to know before using it

- **Most of the analysis is a machine's.** GLAUx marks each sentence: @S_HAND@ of @S@ sentences were analysed by hand (@W_HAND@ words), the others by a parser (@W_AUTO@ words). Field 65 says which on every row. Nothing is checked here.
- **The tree is GLAUx's, in GLAUx's way, and that is not the way of numbered-trees.** In GLAUx a preposition leads its noun and a joining word leads what it joins; in the numbered trees the noun and the first joined part lead. So the head and tie are fields 82 and 83 here, not 76, 9 and 10. Those, and word groups, come in a later version, made by rule and published with a figure of how often the rule gives MACULA's tree on the New Testament (which GLAUx also has).
- **Where GLAUx hangs a word on a mark or on a word it supplies itself** (a comma that joins, a verb that is left out), field 82 is the nearest word above: @W_CLIMB@ words. @W_TOP@ words have no head; @S_TOP@ sentences have one top word.
- **Dictionary numbers.** @W_NUM@ words have the Greek New Testament's number, so a word of the New Testament and of the Septuagint has one number. @W_OWN@ words are of @L_OWN@ dictionary words the New Testament does not have; their numbers are from bcv-commons/shared-ids (`numbers/dictionary_words.tsv` there writes the word). They rest on GLAUx's dictionary word, which a machine gave for most of the text: more than half of these dictionary words stand once only, and some are a misreading of a form. @W_NONUM@ words have no number. A few numbers of our store are ones MACULA Greek has no word for (it counts the word as a form of another): there field 6 is the number MACULA Greek gives the same written form in the New Testament, where it gives one in 9 of 10 places (@W_FORM@ words), else `0` (@W_UNSETTLED@), and field 75 keeps the store's number.
- **Books and numbering.** All books GLAUx has, each once. Ezra and Nehemiah are one book, as in the Septuagint: Esdras II (`ESB`, book 86, 23 chapters; Nehemiah is its chapters 11 to 23), so books 15 and 16 have no rows here. Daniel is there twice: `DAN` is the Old Greek (@W_DAN@ words), `DNT` Theodotion's (@W_DNT@). Where GLAUx has two versions of Tobit, Susanna or Bel, one is here. Chapters and verses are the Septuagint's own and differ from the Hebrew in known places; nothing is renumbered to fit.
- **What of GLAUx is not here.** Its second versions of Tobit (7,239 words), Susanna (1,136) and Bel (890), and 140 words that stand under no verse in its files (headings of the Odes and of the Psalms of Solomon, and two single words).

## Licence and credit

CC BY-SA 4.0. Built from GLAUx: Keersmaekers, A., GLAUx corpus (KU Leuven), with Pedalion Trees; text from el.wikisource (CC BY-SA 3.0). Dictionary numbers from unfoldingWord's Greek New Testament (CC BY-SA 4.0) and MACULA Greek (Clear Bible, CC BY 4.0).

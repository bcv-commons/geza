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
  - config_name: profile
    data_files: profile.parquet
  - config_name: agreement
    data_files: agreement.parquet
  - config_name: summary
    data_files: summary.parquet
---

# The Septuagint as numbered words

Every word of the Septuagint as a row of numbers, in the style of bcv-commons/numbered-trees: its place, its dictionary word, its class and grammar, and the word its source hangs it on. This is the first step of a numbered tree of the Septuagint (text 3 of bcv-commons/shared-ids). No word of the text is written here; the only Greek is the list of dictionary words in `numbers/dictionary_words.tsv`.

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
| `profile.parquet`, `agreement.parquet`, `summary.parquet` | @PROF@, @AGREE@, @SUM@ | what each word class carries, and the indices of synthesis (new in v0.3; below) |
| `profile-method.md` | | how these three are measured: the method, apart from the program |
| `numbers/plain.tsv` | | the plain value of a field (field, value): carried, but not marked |
| `numbers/names.ud.tsv`, `numbers/names.unimorph.tsv` | | the tag Universal Dependencies and UniMorph use for a number, where they have one (`fit` 1 the same, 2 near) |

**New in v0.4:** `numbers/dictionary_words.tsv`, the dictionary words the New Testament does not have, with their numbers. It was part of bcv-commons/shared-ids up to that dataset's v0.4; it rests on GLAUx, which is share-alike, so it is published here and shared-ids can be CC BY 4.0. No number is changed, and no cell of `words`, `groups` or `ties`. The other files of `numbers/` and `profile-method.md` are now those of numbered-trees v0.6: numbers are added, none is changed, two names in `names.en.tsv` are worded more exactly, and `names.ud.tsv` and `names.unimorph.tsv` are here for the first time.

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
| 6, 7 | lexeme, sub | the dictionary word: its number in the Greek tree of numbered-trees, or from `950001` a number of our own for a word the New Testament does not have (`numbers/dictionary_words.tsv`); `0`: no number (see below) |
| 75 | source's number | the New Testament number our word store gives, where field 6 is not that number; `0`: field 6 is the store's |
| 8 | class | word class (table 2); a noun whose dictionary word GLAUx writes with a capital is `11`, a name |
| 11 to 18 | person, number, gender, case, tense, voice, mood, degree | GLAUx's |
| 70 | pronoun kind | table 32 |
| 82 | source's head | the word GLAUx hangs this word on, in GLAUx's own way of drawing a tree; `0`: none |
| 83 | source's tie | that tie as GLAUx names it (table 36: the labels of the Ancient Greek Dependency Treebank) |
| 65 | basis | table 29: `6` the word's sentence was analysed by hand, `7` by machine |
| 76 | hangs on | the word this word hangs on, in the numbered trees' way, where the rule's kind of case is settled (below); else `0` |
| 84, 85 | role, relation where it hangs | its role and relation toward the word in field 76 (tables 4 and 5), where they are settled too; else `0` |
| 86 | rule's head, not settled | the rule's head where its kind of case is not settled; `0` where field 76 has the head, or there is none |
| 87 | how the head was found | table 37: the part of the rule that gave the head (or left the word without one) |
| 77 | sure of a thousand | the share of same heads in the row's kind of case on the New Testament, of a thousand; `0`: too rare there to be measured |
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

## The head in the numbered trees' way (new in v0.2)

GLAUx draws a tree in another way than numbered-trees: a preposition leads its noun, a subordinating word leads its clause, a joining word leads what it joins, and a word that is left out is supplied as a node. A rule (geza `datasets/macula/numbered_tree/glaux_heads.py`) turns these: the noun leads and the preposition hangs on it; the first joined part leads, the others hang on it, and a joining word hangs on the part after it; the place of a supplied word is taken by its predicate, else its subject; a word GLAUx leaves outside the tree hangs on the sentence's verb. Field 87 says for every word which of these gave its head.

**How good the rule is can be measured, on the New Testament.** GLAUx has the New Testament too, and MACULA's tree of it is in numbered-trees. On @NT_N@ words that both have:

| | The same head as MACULA's tree (field 76 there) |
|---|---|
| GLAUx's head as it stands | @NT_ASIS@ % |
| the rule's head | @NT_RULE@ % |
| the rule's head, without @NT_CUT@ words that differ only because the two sources cut sentences differently, or a head is a word only one text has | @NT_NOCUT@ % |

**A head is written as a fact (field 76) only where its kind of case is settled.** A kind of case is how the head was found (field 87) together with GLAUx's own tie (field 83). It is settled if the rule gives MACULA's head for 9 words of 10 or more in it, on 50 words or more. The settled kinds hold @NT_KEEP@ % of the New Testament's words, and the rule's head is MACULA's for @NT_KEEP_SAME@ % of them. For the other kinds the rule's head is in field 86, so that it is not lost and not taken for a fact. Field 77 gives the kind's own figure on every row, so a reader can draw another line.

| | Words |
|---|---|
| a head as a fact (field 76) | @H76@ |
| of them with role and relation (fields 84, 85) | @H8485@ |
| no head, in a settled kind (the top of a sentence) | @HTOP@ |
| the rule's head, not settled (field 86) | @H86@ |
| no head, in a kind that is not settled | @HNONE@ |

Of the unsettled, @HRARE@ words are in a kind too rare on the New Testament to be measured (field 77 is `0`).

The kinds of case with 5,000 words or more here:

| How (field 87) | GLAUx's tie (83) | Words on the New Testament | Same head | Field | Words here |
|---|---|---|---|---|---|
@KINDS@

**Role and relation (fields 84, 85)** are turned from GLAUx's tie, the word's class and its case, by a table read off the New Testament: the role and relation MACULA's tree mostly gives such a word. They are written only where that is so for 9 words of 10 or more (on 50 or more): for @ROLE_GIVEN@ % of the New Testament's words with a settled head, and the same as MACULA's for @ROLE_SAME@ % of those. GLAUx's `ATR` covers an article, a describing word and a genitive, which are three relations here; class and case tell most of them apart. All tables are in `build.json` ("head rule").

**Read the figures as a best case.** They are from text GLAUx analysed by hand, on rows a machine analysed: GLAUx's New Testament is nearly all by hand, its Septuagint nearly all by machine (field 65). In the New Testament's few machine-analysed sentences (@NT_MACH@ words) the rule's head is MACULA's for @NT_MACH_SAME@ %. A count that needs no judge: Genesis is the one book GLAUx analysed partly by hand (@GEN_HAND@ words) and partly by machine (@GEN_MACH@). The settled kinds hold @GEN_HAND_KEEP@ % of the words in the first and @GEN_MACH_KEEP@ % in the second, and the two spreads over all kinds are @GEN_APART@ apart (0 the same, 1 nothing shared). The rule is not bent toward MACULA where the two sources read a sentence differently (MACULA hangs a noun on the participle that says something of it, GLAUx on the main verb; a "for" at the head of a sentence): those stay as differences in the figure.

## What each word class carries (new in v0.3)

`profile`, `agreement` and `summary` are made by the program of bcv-commons/numbered-trees, in its form and by its method (`profile-method.md` here; the columns are described in that dataset's card). So the Septuagint stands beside the Greek New Testament and the Tanakh column for column. No cell of `words`, `groups` or `ties` is changed.

- **`summary`** needs nothing but the words. Fields carried per word (field 91): @I91@ for any word, @V91@ for a verb, @N91@ for a noun; on marked fields (94, plain values such as the singular or the third person left out) @I94@ for any word. Every word is one part here (parts per word 1.00): no source cuts a Greek word.
- **`profile` and `agreement`** also read the word a word hangs on. That is field 76, which is written only where the head rule is settled (above); the unsettled head of field 86 is not read. So the pairs behind "whose" are the pairs of settled heads, and a word beside (an article, a preposition) is counted on its noun only where its head is settled. The kinds that are settled are the ones these tables read most: an article and a describing word on their noun, a subject on its verb.
- `build.json`, "profile record", says how the text was measured: the method's number, the program and commit, the choices the method leaves open as taken here.

## What to know before using it

- **Most of the analysis is a machine's.** GLAUx marks each sentence: @S_HAND@ of @S@ sentences were analysed by hand (@W_HAND@ words), the others by a parser (@W_AUTO@ words). Field 65 says which on every row. Nothing is checked here.
- **Two heads.** Fields 82 and 83 are GLAUx's own head and tie, in GLAUx's way of drawing a tree. Fields 76, 84 and 85 are the head, role and relation in the way of numbered-trees, by rule, where the rule is settled; field 86 where it is not (above). Read every text by one rule: field 76 with 84 and 85. There are no word groups, and fields 9 and 10 are not used.
- **Where GLAUx hangs a word on a mark or on a word it supplies itself** (a comma that joins, a verb that is left out), field 82 is the nearest word above: @W_CLIMB@ words. @W_TOP@ words have no head; @S_TOP@ sentences have one top word.
- **Dictionary numbers.** @W_NUM@ words have the Greek New Testament's number, so a word of the New Testament and of the Septuagint has one number. @W_OWN@ words are of @L_OWN@ dictionary words the New Testament does not have; their numbers are in `numbers/dictionary_words.tsv` (below). They rest on GLAUx's dictionary word, which a machine gave for most of the text: more than half of these dictionary words stand once only, and some are a misreading of a form. @W_NONUM@ words have no number. A few numbers of our store are ones MACULA Greek has no word for (it counts the word as a form of another): there field 6 is the number MACULA Greek gives the same written form in the New Testament, where it gives one in 9 of 10 places (@W_FORM@ words), else `0` (@W_UNSETTLED@), and field 75 keeps the store's number.
- **Books and numbering.** All books GLAUx has, each once. Ezra and Nehemiah are one book, as in the Septuagint: Esdras II (`ESB`, book 86, 23 chapters; Nehemiah is its chapters 11 to 23), so books 15 and 16 have no rows here. Daniel is there twice: `DAN` is the Old Greek (@W_DAN@ words), `DNT` Theodotion's (@W_DNT@). Where GLAUx has two versions of Tobit, Susanna or Bel, one is here. Chapters and verses are the Septuagint's own and differ from the Hebrew in known places; nothing is renumbered to fit.
- **What of GLAUx is not here.** Its second versions of Tobit (7,239 words), Susanna (1,136) and Bel (890), and 140 words that stand under no verse in its files (headings of the Odes and of the Psalms of Solomon, and two single words).

## Dictionary words the New Testament does not have

`numbers/dictionary_words.tsv`: `number` (field 6 of `words`), `language`, `word`, `kind` (`name` if written with a capital, else `other`), `joined` (always `not joined`), `forms` (how many written forms). `scg`, `del` and `greek` belong to the Hebrew New Testaments' rows in shared-ids and are empty here.

The dictionary word is GLAUx's (its `lemma`), which a machine gave for most of the text. @LXX_L@ dictionary words made of Greek letters have no New Testament number in our store (@LXX_BROKEN@ more, on @LXX_BROKEN_W@ words, are a misreading with a loose accent, a hyphen or a numeral sign, and get no number). @LXX_NT@ of them are, letter for letter, a dictionary word of MACULA Greek with one number and take that number, and @LXX_TAKEN@ is one of the seven Greek words shared-ids numbers (950001 to 950007); the other @LXX_OWN@ have a number of their own from 950008 on, in the order of the Greek letters' code points, never changed after. @LXX_NAMES@ of these are written with a capital. @LXX_ONCE@ stand once only, and some of those are a misreading of a form, not a word: nothing is joined or mended here.

## Ids

- **An id does not say where a word stands.** It is `3` and GLAUx's own number of the word. For the order of the text, sort by fields 78, 79, 80 and 81 (book, chapter, verse, place in verse); `words.parquet` is in that order. Those four fields also name one word each. The ids mostly rise with the text, but not everywhere, so never use them for order or for a range.
- **Words and sentences have ids.** There are no word parts (no source cuts a Greek word) and no groups inside the sentence yet.

**What we promise about ids.** An id is never given to another word or group. If a word or group must change its id or goes away in a later version, that version has a table with the old id, the new one (`0`: none) and why. Until now this has not happened: every id of every published version still names the same row.

## Licence and credit

CC BY-SA 4.0. Built from GLAUx: Keersmaekers, A., GLAUx corpus (KU Leuven), with Pedalion Trees; text from el.wikisource (CC BY-SA 3.0). Dictionary numbers from unfoldingWord's Greek New Testament (CC BY-SA 4.0) and MACULA Greek (Clear Bible, CC BY 4.0).

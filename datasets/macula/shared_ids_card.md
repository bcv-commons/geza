---
license: cc-by-sa-4.0
language:
  - hbo
  - arc
  - grc
pretty_name: Shared ids and numbers for the source texts
tags:
  - bible
  - hebrew
  - greek
  - identifiers
configs:
  - config_name: tanakh_nodes
    data_files: groups/tanakh_nodes.parquet
  - config_name: greek_nodes
    data_files: groups/greek_nodes.parquet
  - config_name: greek_tree
    data_files: groups/greek_tree.parquet
  - config_name: tanakh_tree
    data_files: groups/tanakh_tree.parquet
  - config_name: hebrew_nt_words
    default: true
    data_files: numbers/hebrew_nt_words.parquet
  - config_name: septuagint_words
    data_files: numbers/septuagint_words.parquet
---

# Shared ids and numbers for the source texts

One number for one thing, for the Tanakh, the Greek New Testament and two Hebrew New Testaments: words, word parts, word groups, clauses, and dictionary words that have no Strong's number.

| | |
|---|---|
| Version | @VERSION@, built @DATE@ by geza `datasets/macula/build_shared_ids.py` (geza `@CODE@`) |
| Trees | Clear-Bible/macula-hebrew `@HEB@`, Clear-Bible/macula-greek `@GRC@` (`nodes` files; from v0.2 the `lowfat` files too) |
| Licence | CC BY-SA 4.0 (MACULA: CC BY 4.0) |

Made by rules. No person has checked it.

**v0.2** adds `groups/greek_tree.parquet` and `groups/tanakh_tree.parquet`: the ids of the sentences and groups of the numbered trees. Every table of v0.1 is unchanged, row for row; the build stops if one is not.

**v0.3** adds @TT_N@ rows to `groups/tanakh_tree.parquet`: a name of several written words is a group of the Tanakh tree. Every row of v0.2 is unchanged; the build stops if one is changed or gone.

**v0.4** gives the Septuagint its text number in earnest (a word's id is `3` + GLAUx's own id of the word) and numbers for its dictionary words that the Greek New Testament does not have: @LXX_OWN@ rows more in `numbers/dictionary_words.tsv`, and the new `numbers/septuagint_words.parquet`. Every other file of v0.3 is unchanged, and so is every row of v0.3's `dictionary_words.tsv`.

## The id

**text number + the id inside the text.** Digits only. Without its text number, an id is MACULA's own id (or the `scg:` / `del:` id of hebrew-nt-source).

| Text number | Text | Prefix elsewhere |
|---|---|---|
| 1 | Tanakh (Hebrew and Aramaic) | `wlc:` |
| 2 | Greek New Testament (Nestle 1904) | `n1904:` |
| 3 | Septuagint (GLAUx). A word's id is `3` + GLAUx's own id of the word, 9 digits, which says nothing of the word's place; no part or group ids | `lxx:` |
| 4 | Hebrew New Testament, Salkinson-Ginsburg | `scg:` |
| 5 | Hebrew New Testament, Delitzsch | `del:` |
| 6-9 | free | |

The text number is always one digit. Only source texts have one. Translations have no number: name them by language (ISO 639-3) or by the edition code of their catalogue.

| Thing | Digits inside the text | Example with text number |
|---|---|---|
| word | 11: book 2, chapter 3, verse 3, word 3 | `240001001001` |
| Hebrew word part | 12: the word + part | `1010010010011` |
| Greek group | 15: first word + size 3 + level 1 | `2400010010010083` |
| Hebrew group | 16: first word part + size 3 + level 1 | `10100100100110110` |

- **First** is the first in the tree's order, not always the earliest in the text.
- **Size** is a count of words (Hebrew: parts, a hidden article counted). It is not a span: do not compute the last word from the id. The tables have `first` and `last`.
- **Level** tells apart groups with the same first and size.
- Store ids as text or 64-bit integers, never as floating point: they have up to 17 digits.

| Level | Means |
|---|---|
| 0-5 | MACULA's levels; the word itself is size `001`, level 0 |
| 6-9 | a cut of our own that MACULA has no node for, counted upward from 6 |
| size `000`, level 6 / 7 / 8 | a subject / object / receiver without a word, on its verb |
| size `000`, level 9 | a hidden article, on its preposition |

An id is as stable as the tree it comes from. If MACULA corrects a tree, sizes and levels there can change: pin the version.

## `groups/`

- `tanakh_nodes.parquet` (@T_GROUPS@ groups), `greek_nodes.parquet` (@G_GROUPS@): every branching node of MACULA's trees. `id`, `parent`, `cat`, `rule`, `first`, `last`, `size`, `level`; `macula` says how the id stands to MACULA's `nodeId` (`same`, `repeated`, `none`, `other`), and `macula_id` gives MACULA's where it is not the same.
- The other tables give the group id of each row of our published tables, with `id_basis` `macula` or `own`:

| Table | Joins to | MACULA's id | Own id |
|---|---|---|---|
| `tanakh_clauses` | tanakh-clause-scheme v0.5 `clause` | @T_CL_M@ | @T_CL_O@ |
| `tanakh_constituents` | the same, `clause` + `ord` | @T_CO_M@ | @T_CO_O@ |
| `greek_lines` | greek-nt-clause-layout v0.12, first word of the line | @G_LI_M@ | @G_LI_O@ |
| `greek_constituents` | referent-counts v0.3, `clause_key` + `ord` | @G_CO_M@ | @G_CO_O@ |

- `tanakh_added` gives ids to @T_AD@ subjects and objects inside the verb; @T_AD_NO@ rows whose role is not known have none.

**Which node, where several cover the same words:** for a clause part, the highest node whose category is the part's role (`S`, `O`, `PP` and so on), else the highest phrase node. For a clause, the highest clause node. A node that two rows would claim goes to neither; both get an id of our own.

## `groups/greek_tree.parquet`, `groups/tanakh_tree.parquet` (from v0.2)

MACULA has a second, simpler tree for each text (its `lowfat` files), where groups have no id. These tables give one to every sentence and group of the numbered trees built from them (geza `datasets/macula/numbered_tree`).

| Column | |
|---|---|
| `what` | `sentence` or `group` |
| `first`, `last`, `size` | first and last word in the text's order, and the number of words (Hebrew: word parts; a hidden article is no word of the tree) |
| `depth` | the place, from the outermost, among rows with the same `what`, `first`, `last` and `size`. These five name one row |
| `start` | the first word in the tree's order, with which an id begins. It differs from `first` where the tree puts another word first |
| `parts` | the size the id says: Greek the number of words; Hebrew as MACULA counts, with hidden articles and a name of several written words as one |
| `cat`, `rule` | the group's class and rule in the simpler tree |
| `id` | the shared id |
| `id_basis` | where the id comes from (below) |
| `macula_nodes` | how many nodes of the full tree hold exactly these words |

| `id_basis` | Greek | Tanakh | |
|---|---|---|---|
| `macula` | @GT_M@ | @TT_M@ | the only node of the full tree on these words (a sentence: its root node) |
| `macula, by rule` | @GT_R@ | @TT_R@ | of several nodes on these words, the one with the group's rule |
| `macula, outermost` | 0 | @TT_X@ | of several nodes, none with the group's rule or class: the outermost |
| `own, the clause line's` | @GT_L@ | 0 | no node; a clause line of ours has exactly these words and an id of its own: the same id |
| `own` | @GT_O@ | 0 | no node: `start` + `parts` + a level from 6 that no other table uses |

- **Greek:** @GT_S@ sentences, @GT_G@ groups. The groups without a node are a joining word with what it introduces ("and" + clause), and "not" with what it denies.
- **Tanakh:** @TT_S@ sentences (a sentence is a verse, as in MACULA), @TT_G@ groups. Every group has a node. @TT_N@ of the groups are names of several written words (`cat` is `name`): MACULA's full tree has one leaf for the whole name, and that leaf's id is the group's (`parts` is 1, as MACULA counts a name). The simpler files wrap most sentences in one more group without class or rule; in the tree that group is the sentence itself.

An id of our own is made by MACULA's rule and can be computed again from the table's `start` and `parts`; if MACULA gives these groups ids, theirs replace ours. The rule was checked on every group with a node: each has a node whose id is `start` + `parts`.

## `numbers/`

Strong's numbers overlap between Hebrew and Greek, so the language must stand beside a number.

| Range | What |
|---|---|
| 900001- | **written forms** of the Hebrew New Testaments (hebrew-nt-source's `strong`, and the n of its `lexeme` `hbo:new-<n>` + 900000), unchanged |
| 920001- | **dictionary words** of the Hebrew New Testaments outside the lexicon |
| 950001- | Greek words without a Strong's number of their own: 7 of the New Testament, then the Septuagint's dictionary words that the New Testament does not have |

- `dictionary_words.tsv`: `number`, `language`, `word`, `kind` (`name`, `other`, `unsure`), `joined` (how its forms were joined), `forms`, how many word parts carry it in each edition (`scg`, `del`), and the Greek word it mostly stands for (`greek`).
- `written_forms.tsv`: each written form with its dictionary number, and `joined`: `by lemma`, `by the Greek word`, `not joined`.
- `hebrew_nt_words.parquet`: `id`, `number`, `form_number` for the @PARTS@ word parts outside the lexicon, both editions.
- `septuagint_words.parquet`: `id`, `number` for the @LXX_W@ words of the Septuagint whose dictionary word has no New Testament number in our word store and gets a number here.
- `macula_number_fixes.tsv`: the 13 words where MACULA has `0` or a compound number, with the number to use.

**The Septuagint's dictionary words.** The dictionary word is GLAUx's (its `lemma`), which a machine gave for most of the text. @LXX_L@ dictionary words made of Greek letters have no New Testament number in our store (@LXX_BROKEN@ more, on @LXX_BROKEN_W@ words, are a misreading with a loose accent, a hyphen or a numeral sign, and get no number). @LXX_NT@ of them are, letter for letter, a dictionary word of MACULA Greek with one number and take that number, and @LXX_TAKEN@ is a Greek word numbered here before; the other @LXX_OWN@ get a number of their own, in the order of the Greek letters' code points, never changed after. @LXX_NAMES@ of these are written with a capital (`kind` `name`). @LXX_ONCE@ stand once only in the Septuagint, and some of those are a misreading of a form, not a word: nothing is joined or mended here. For these rows `forms` counts the written forms, and `scg`, `del` and `greek` are empty.

**How forms are joined.** @FORMS@ written forms make @WORDS@ dictionary words (@NAMES@ names); @BOTH@ words stand in both editions. Two forms are joined only if at least half of the links of each go to the same Greek word, and
- they have the same letters (`by lemma`), or
- they are names spelled alike, or differ only in an ending (`by the Greek word`).

An open join is preferred to a wrong one, so:
- forms of one verb that differ inside the word are not joined;
- some forms are inflected forms of words the lexicon has, which no rule has placed yet;
- `unsure` marks forms linked to a Greek name that do not look like it: a translated name, a title, or a piece of a word.

A number is never changed or reused. If two words are joined later, the lower number stays.

## `macula-hebrew-node-ids/repeated_or_missing.tsv`

In MACULA Hebrew @REPEATED@ node ids are used more than once and @MISSING@ nodes have none. Nearly all repeats have one cause: an article hidden in a preposition (@HIDDEN@ of them) has no part number, and gets the id of the preposition. The list gives each node, the cause where known, and the id used here.

The `morphId` in those files is not the published word-part number: it counts the hidden article, and takes a name of two written words as one word.

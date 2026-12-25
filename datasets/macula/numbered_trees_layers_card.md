---
license: cc-by-sa-4.0
language:
  - hbo
  - arc
  - grc
pretty_name: Layers on the numbered trees (clause mood, how many a word refers to, roles, inclusive we)
tags:
  - bible
  - hebrew
  - greek
  - syntax
configs:
  - config_name: greek_nt_clause_mood
    default: true
    data_files: greek-nt/clause_mood.parquet
  - config_name: greek_nt_counts
    data_files: greek-nt/counts.parquet
  - config_name: greek_nt_counted_from
    data_files: greek-nt/counted_from.parquet
  - config_name: tanakh_clause_mood
    data_files: tanakh/clause_mood.parquet
  - config_name: tanakh_counts
    data_files: tanakh/counts.parquet
  - config_name: tanakh_counted_from
    data_files: tanakh/counted_from.parquet
  - config_name: greek_nt_roles
    data_files: greek-nt/roles.parquet
  - config_name: tanakh_roles
    data_files: tanakh/roles.parquet
  - config_name: greek_nt_inclusive_we
    data_files: greek-nt/inclusive_we.parquet
  - config_name: tanakh_inclusive_we
    data_files: tanakh/inclusive_we.parquet
  - config_name: greek_constituents
    data_files: shared-ids/greek_constituents.parquet
  - config_name: tanakh_added
    data_files: shared-ids/tanakh_added.parquet
---

# Layers on the numbered trees

What our own layers add to the numbered trees of the Greek New Testament and the Tanakh (bcv-commons/numbered-trees), as rows of numbers on the trees' own ids. It has the mood of a clause (statement, command, question ...), how many a word refers to (one, two, twelve, a few, many), the role of a clause part where the tree gives none, and whether a "we" includes the one spoken to.

The trees hold only what MACULA gives and are CC BY. These layers come from our share-alike datasets, so they are a dataset of their own. What the tree already says (a part's role, head, preposition, clause) is not repeated here.

| | |
|---|---|
| Version | @VERSION@, built @DATE@ by geza `datasets/macula/release_numbered_trees_layers.py` (geza `@CODE@`) |
| Trees and ids | bcv-commons/numbered-trees @TREES@, bcv-commons/shared-ids @SHARED@ |
| From | @PINS@ |
| Licence | CC BY-SA 4.0 |

Made by rules. No person has checked it.

## Files

| File | Greek NT (`greek-nt/`) | Tanakh (`tanakh/`) | One row per |
|---|---|---|---|
| `clause_mood.parquet` | @G_M@ | @T_M@ | clause of the tree with a mood |
| `counts.parquet` | @G_ROWS@ | @T_ROWS@ | word with a count |
| `counted_from.parquet` | @G_FROM@ | @T_FROM@ | word a count was followed from |
| `roles.parquet` | @G_R@ | @T_R@ | word or group of the tree that has no role there but is a clause part of ours |
| `inclusive_we.parquet` | @G_WE@ | @T_WE@ | word that says "we", with a value (new in v0.3) |

`numbers/numbers.tsv`, `numbers/fields.tsv` and `numbers/names.en.tsv` are the number tables of numbered-trees with those added here. English is only in `names.en.tsv`.

All columns of these files are whole numbers; a column's name is its field number; `0` means "none". Field 1 is always an id of the tree: join it to field 1 of the tree's `groups` (clause mood), `words` (counts, inclusive we) or both (roles).

**New in v0.4:** the folder `shared-ids/`, two tables that were in bcv-commons/shared-ids up to its v0.4 (below). Every other file is that of v0.3.

**New in v0.3:** `inclusive_we`. The rows of the other files are those of v0.2.

**New in v0.2:** `roles`, and field 71 (text: `2` Greek New Testament, `1` Tanakh) as the last column of every file, so that every row says which text its ids belong to. The rows and the other columns of `clause_mood`, `counts` and `counted_from` are those of v0.1.

## Clause mood

| Field | Name | |
|---|---|---|
| 1 | id | the clause of the tree (a group of class 200) |
| 33 | clause mood | table 18: declarative 1, directive 2, interrogative 3, conditional 4, irrealis 5 |
| 31 | of clause | the clause of our own tables the value is read from (a shared id; Greek: a clause line) |

- **How our clause finds the tree's.** Our clause is the clause of the tree in which its verb or predicate stands; without one, the clause of the tree that has most of its words. So a clause of the tree inside ours (a participle's, an infinitive's) gets no row, and it should not be read as having its parent's mood.
- **Coverage.** The Greek tree has @G_CL@ clauses, @G_M@ with a row; the Tanakh tree @T_CL@, @T_M@ with a row. The others are clauses inside one of ours, or clauses of ours without a value (Greek @G_M0@, Tanakh @T_M0@ clauses of the tree).
- **Left out:** clauses of the tree in which two of our clauses with different moods meet (Greek @G_M2@, Tanakh @T_M2@).
- **Directive** (a command, wish or request): Greek @G_DIR@ clauses, Tanakh @T_DIR@.
- The Tanakh value is clause-extras' as tanakh-clause-scheme carries it, which leaves most irrealis clauses without a value.

## How many a word refers to

| Field | Name | |
|---|---|---|
| 1 | id | the word of the tree (Tanakh: the word part the word stands on) |
| 9 | role | `0`: the count is of what this word names. `2`: this word is a verb and the count is of its subject. `3`: of its object |
| 36 | count kind | table 19: a number 1, a few 2, many 3, a range 4. Read this first |
| 35 | how many | the number (kind 1; `0` is "no one"), or the least of a range (kind 4) |
| 39 | at most | the most of a range (kind 4) |
| 37 | count basis | table 20: singular 1, numeral 2, quantifier 3, coordination 4, group 5, tracked 6, collective 7, negative 8, dual 9, majesty 10 |

`counted_from` (fields 1, 9, 38): for a count that was followed from other words ("they" after "two of his disciples"), the words it was followed from, one row each.

- **No row means not known.** A plain plural with nothing more said has no row, so "few" or "many" is never a guess.
- **Rows on verbs** (role 2 and 3) are there so that a verb's parts can be tested directly: Greek @G_VS@ verbs with their subject's count and @G_VO@ with their object's, Tanakh @T_VS@ and @T_VO@. Where the subject is only in the verb's ending, this is the only place its count is. Where the subject is a word, the same count is also on that word (role 0).
- **Rows on the words themselves:** Greek @G_OWN@, Tanakh @T_OWN@. Most rows, those on verbs included, are grammatical singulars (basis 1: Greek @G_ONE@, Tanakh @T_ONE@). "Many": Greek @G_MANY@, Tanakh @T_MANY@; "a few": @G_FEW@ and @T_FEW@; a range ("two or three"): @G_RANGE@ and @T_RANGE@.
- The rules behind each basis are in the card of bcv-commons/referent-counts. lashon's check of the Greek rules read 93 of 100 right before six rules were mended; the Tanakh rules have had no such check.
- A Tanakh word that is two clause parts at once (a word with a pronoun ending) has one row; the count is of the word.

## Roles where the tree has none

| Field | Name | |
|---|---|---|
| 1 | id | the word or group of the tree that has exactly the words of a clause part of ours, and no role in the tree |
| 9 | role | the role of our clause part (table 4): verb 1, subject 2, object 3, second object 4, receiver 5, predicate without verb 6, circumstance 7 |
| 31 | of clause | the clause of our own tables it is a part of (a shared id; Greek: a clause line) |
| 72 | elsewhere in the tree | table 34: `1` the tree has this same role on another group with the same words; `2` on the group above; `0` on neither |

Read the tree's own role first; this file only fills where it has none.

- Of our clause parts (Greek @G_RP@, Tanakh @T_RP@), @G_RSAME@ and @T_RSAME@ have the same role on the tree's word or group with exactly their words, and are not here. @G_ROTHER@ and @T_ROTHER@ have another role there: the tree's stands, and they are not here either. @G_RNONE@ and @T_RNONE@ have no word or group of the tree with exactly their words.
- **Rows:** Greek @G_R@, Tanakh @T_R@. For many of them the tree does say the role, only not on that node: on another group with the same words (Greek @G_R1@, Tanakh @T_R1@) or on the group above (Greek @G_R2@, Tanakh @T_R2@). Field 72 says so, so that a role is not read twice. On neither: Greek @G_R0@, Tanakh @T_R0@.
- Our clause is not always the tree's: field 31 names ours. A word or group can have a row in two clauses of ours.

## Inclusive we

Hebrew and Greek say "we" without saying whether the one spoken to is meant too. Many languages must choose.

| Field | Name | |
|---|---|---|
| 1 | id | the word of the tree: a verb, a pronoun, or in the Tanakh a pronoun written into another word |
| 109 | inclusive we | table 42: `1` inclusive, with the one spoken to; `2` exclusive, without; `3` the translators differ |

- **Values:** Greek @G_WI@ inclusive, @G_WX@ exclusive, @G_WD@ divided; Tanakh @T_WI@, @T_WX@ and @T_WD@.
- **Where they come from:** bcv-commons/inclusive-we, which counts how translators into Philippine, Dravidian and Polynesian languages and Vietnamese decided each verse, with two rules from the source text. It has the votes, the reason for each value and the other reading where one is attested: its `key` is field 1 here without the first digit. A language that voted there must not be tested on these values; that dataset says how to leave a vote out.
- **The value is the verse's.** Several words for "we" in one verse share it.
- **No row means not known:** @G_WU@ Greek and @T_WU@ Tanakh words that inclusive-we has without a value, and @G_WN@ Greek reflexives ("ourselves") that it does not have.
- @G_WP@ Greek rows stand on "our" as a describing word, which has no person in the tree.

## `shared-ids/`: ids of clause parts (new in v0.4)

Two tables that give an id, by the rule of bcv-commons/shared-ids, to parts of our share-alike layers. They were in shared-ids itself up to v0.4; they moved here so that shared-ids can be CC BY 4.0. Rows, ids and column names are unchanged (the columns have names, not field numbers).

| Table | One row per | Columns |
|---|---|---|
| `greek_constituents` | clause part of referent-counts v0.3 (its `clause_key` + `ord`) | `line`, `ord`, `id`, `id_basis`: `macula` (a node of MACULA's tree, @G_CO_M@) or `own` (@G_CO_O@) |
| `tanakh_added` | subject or object inside the verb, of tanakh-clause-scheme v0.5 `added` | `clause`, `verb`, `role`, `id`, `no_id`: @T_AD@ have an id; @T_AD_NO@ whose role is not known have none |

No id of our own here is given to anything else in shared-ids @SHARED@; the build stops if one is.

## Not in this version

The links from a Tanakh word to the word of the old Greek translation, the two Hebrew New Testaments, clause force, time and aspect, reference status, speech. They are in datasets of their own on other keys.

## Licence and credit

CC BY-SA 4.0. Built from bcv-commons' referent-counts, inclusive-we, clause-extras, tanakh-clause-scheme, greek-nt-clause-layout, argument-roles and clause-columns (see their cards for sources), on MACULA Greek and MACULA Hebrew (Clear Bible, CC BY 4.0).

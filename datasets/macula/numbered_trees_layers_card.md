---
license: cc-by-sa-4.0
language:
  - hbo
  - arc
  - grc
pretty_name: Layers on the numbered trees (clause parts and clause mood)
tags:
  - bible
  - hebrew
  - greek
  - syntax
configs:
  - config_name: greek_nt_clause_parts
    default: true
    data_files: greek-nt/clause_parts.parquet
  - config_name: greek_nt_clauses
    data_files: greek-nt/clauses.parquet
  - config_name: tanakh_clause_parts
    data_files: tanakh/clause_parts.parquet
  - config_name: tanakh_clauses
    data_files: tanakh/clauses.parquet
---

# Layers on the numbered trees

What our own layers add to the numbered trees of the Greek New Testament and the Tanakh (bcv-commons/numbered-trees), as rows of numbers on the same ids. This first version has the parts of each clause (subject, object, circumstance ...) with their head word and preposition, and the mood of each clause.

The trees hold only what MACULA gives and are CC BY. These layers come from our share-alike datasets, so they are a dataset of their own.

| | |
|---|---|
| Version | @VERSION@, built @DATE@ by geza `datasets/macula/release_numbered_trees_layers.py` (geza `@CODE@`) |
| Trees and ids | bcv-commons/numbered-trees @TREES@, bcv-commons/shared-ids @SHARED@ |
| From | @PINS@ |
| Licence | CC BY-SA 4.0 |

Made by rules. No person has checked it.

## Files

| File | Rows | |
|---|---|---|
| `greek-nt/clause_parts.parquet` | @G_P@ | one row per part of a clause |
| `greek-nt/clauses.parquet` | @G_C@ | one row per clause line (a clause, or a stretch of one where another clause cuts in) |
| `tanakh/clause_parts.parquet` | @T_P@ | one row per part of a clause |
| `tanakh/clauses.parquet` | @T_C@ | one row per clause |
| `numbers/numbers.tsv`, `numbers/fields.tsv`, `numbers/names.en.tsv` | | the numbers, as in numbered-trees, with those added here |

All columns are whole numbers; a column's name is its field number; `0` means "none". Words are the trees' words (Tanakh: word parts).

## The fields

**Clause parts**

| Field | Name | |
|---|---|---|
| 1 | id | the shared id of the clause part |
| 31 | of clause | the clause it belongs to (field 1 of `clauses`) |
| 32 | ord | its place among the parts of its clause, from 1 |
| 9 | role | table 4: verb 1, subject 2, object 3, second object 4, receiver 5, predicate without verb 6, circumstance 7 |
| 22 | head | the word it stands on. A part with a preposition stands on the noun |
| 23, 24 | first, last | its first and last word in the text |
| 30 | prep | its preposition, where it has one |
| 8 | class | the word class of the head (table 2), as the tree has it |
| 34 | tree | the word or group of the tree that has exactly these words |

**Clauses**

| Field | Name | |
|---|---|---|
| 1 | id | the shared id of the clause (Greek: of the clause line) |
| 23, 24 | first, last | its first and last word |
| 33 | clause mood | table 18: declarative 1, directive 2, interrogative 3, conditional 4, irrealis 5 |
| 34 | tree | the group of the tree that has exactly these words |

Fields 31 to 34 and table 18 are new with this dataset. Numbers are never changed or used again.

## How it meets the tree

- **A clause part's id is not a tree id.** MACULA's fuller tree has a node of its own for "the subject of this clause" above the noun group; the numbered trees fold that node into the group and keep the role on it. The part's id is that node's; field 34 gives the tree's group or word with the same words.
- **Clause parts with a place in the tree:** Greek @G_PT@ of @G_P@, Tanakh @T_PT@ of @T_P@. The others (@G_PN@ and @T_PN@) have words that no single group of the tree holds: a part split by other words, or a cut our clause tables make differently.
- **Clauses with a group of the tree:** Greek @G_CT@ of @G_C@ lines; @G_CN@ are lines of our own layout (a clause cut where another clause or a quotation starts). Tanakh @T_CT@ of @T_C@; @T_CN@ are clauses of our own.
- **The role here and the role in the tree** (field 9 there) are two readings: the tree's is MACULA's own mark on the group, this one is our clause tables'. Of the parts with a place in the tree:

| | Greek | Tanakh |
|---|---|---|
| the tree has the same role there | @G_R_SAME@ | @T_R_SAME@ |
| the tree has no role there (it sits on another group with the same words, or MACULA marks none) | @G_R_NONE@ | @T_R_NONE@ |
| the tree has another role | @G_R_OTHER@ | @T_R_OTHER@ |
| the tree has the same head word | @G_H_SAME@ | @T_H_SAME@ |
| the tree has another head word | @G_H_OTHER@ | @T_H_OTHER@ |

## What to know before using it

- **Greek clause parts** are those of argument-roles, with the verb added from clause-columns: @G_PREP@ have a preposition. A phrase with a preposition has role 7 (circumstance).
- **Tanakh clause parts** are those of tanakh-clause-scheme. Their words are the words of MACULA's node; for @T_OWN@ parts with an id of our own, the words from the first to the last word.
- **The Tanakh head** is given as a word part: of the head word's parts, the first that is not an article, preposition, joining word or particle.
- **The Tanakh preposition** is found by its dictionary number among the part's words: @T_PREP@ found, @T_NOPREP@ named by the source table but not found as a word part of its own.
- **Mood** is clause-extras' value; for the Tanakh as tanakh-clause-scheme carries it, which leaves most irrealis clauses without a value. Directive: Greek @G_DIR@ clauses, Tanakh @T_DIR@. Without a value: Greek @G_NOMOOD@, Tanakh @T_NOMOOD@.
- Not in this version: clause force, time and aspect, referents and counts, speech. They are in their own datasets on other keys; ask for the ones you need on these ids.

## Licence and credit

CC BY-SA 4.0. Built from bcv-commons' argument-roles, clause-columns, clause-extras, tanakh-clause-scheme and greek-nt-clause-layout (see their cards for sources), on MACULA Greek and MACULA Hebrew (Clear Bible, CC BY 4.0).

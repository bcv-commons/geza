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
| `numbers/numbers.tsv` | | every table, field and value number, without names |
| `numbers/fields.tsv` | | for each field the table its values come from (`-1` an id, `-2` a count, `-3` other) |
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

- Greek words have fields @G_WF@; Greek groups @G_GF@.
- Tanakh words have fields @T_WF@; Tanakh groups @T_GF@.
- Numbers are never changed or used again; new ones are only added.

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

## Ids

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

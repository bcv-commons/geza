---
license: cc-by-sa-4.0
language:
  - he
pretty_name: The two Hebrew New Testaments as numbered word parts with their heads (model)
tags:
  - bible
  - hebrew
  - new-testament
  - syntax
configs:
  - config_name: salkinson_words
    default: true
    data_files: salkinson/words.parquet
  - config_name: delitzsch_words
    data_files: delitzsch/words.parquet
  - config_name: salkinson_groups
    data_files: salkinson/groups.parquet
  - config_name: delitzsch_groups
    data_files: delitzsch/groups.parquet
---

# The two Hebrew New Testaments as numbered word parts with their heads

Salkinson and Ginsburg's and Delitzsch's Hebrew New Testaments, one row per word part, as numbers on the shared ids (bcv-commons/shared-ids, texts 4 and 5), in the style of bcv-commons/numbered-trees: each part's dictionary word and class, the word it hangs on and by what tie, and its person, number, gender, state, stem and verb form.

**A tagger made this, not a person.** The heads, ties and marks come from a model trained on MACULA Hebrew's Tanakh. No word of the two translations is written here.

| | |
|---|---|
| Version | @VERSION@, built @DATE@ by geza `datasets/macula/release_hebrew_nt_numbered_trees.py` (geza `@CODE@`) |
| From | bcv-commons/hebrew-nt-source @SOURCE@ (the word parts, classes, dictionary words), bcv-commons/hebrew-nt-analysis @ANALYSIS@ (heads, ties, marks) |
| Numbers and ids | bcv-commons/numbered-trees @TREES@, bcv-commons/shared-ids @SHARED@ |
| Licence | CC BY-SA 4.0 |

## Files

| File | Salkinson-Ginsburg (`salkinson/`, text 4) | Delitzsch (`delitzsch/`, text 5) | One row per |
|---|---|---|---|
| `words.parquet` | @S_W@ | @D_W@ | word part (a Hebrew word is cut into its parts: "and", "the", a suffix) |
| `groups.parquet` | @S_C@ | @D_C@ | clause (the only groups here) |
| `profile.parquet`, `agreement.parquet`, `summary.parquet` | @S_PROF@, @S_AGREE@, @S_SUM@ | @D_PROF@, @D_AGREE@, @D_SUM@ | what each word class carries, made by the program of bcv-commons/numbered-trees and described in its card. Here "the word it hangs on" is field 76 |

**New in v0.2.** `summary` gains fields 88 to 96, the indices of synthesis as numbered-trees v0.5 defines them (its card, and `profile-method.md` here: the method, written apart from the program). `numbers/plain.tsv` lists the plain value of a field. `build.json`, "profile record", says how each of the two texts was measured. No cell of v0.1 is changed; `words`, `groups`, `profile` and `agreement` are the same files.

`profile-method.md` is the method of the profile and of the indices of synthesis; `numbers/plain.tsv` the plain values it uses. `numbers/names.ud.tsv` and `numbers/names.unimorph.tsv` give the tag Universal Dependencies and UniMorph use for a number, where they have one (`fit` 1 the same, 2 near). `numbers/numbers.tsv`, `numbers/fields.tsv` and `numbers/names.en.tsv` are the number tables of numbered-trees. English is only in `names.en.tsv`.

All columns are whole numbers; a column's name is its field number; `0` means "none" or "not known". Fields of `words`: @FIELDS@. Of `groups`: @GFIELDS@.

## The fields

| Field | Name | |
|---|---|---|
| 1 | id | the word part: the text's number (4 or 5) and hebrew-nt-source's part id |
| 3 | parent | the clause the part stands in (field 1 of `groups`) |
| 5 | language | always `1`, Hebrew |
| 6, 7 | lexeme, sub | the dictionary word, numbered as in the Tanakh tree (a number and its letter). A dictionary word that only the Hebrew New Testaments have has shared-ids' number (from 920001; Salkinson @S_NEW@ parts, Delitzsch @D_NEW@) |
| 8 | class | word class (table 2); a noun that the analysis marks as a name is `11` |
| 76 | hangs on | the word part this part hangs on (an id of the same text); `0`: none |
| 77 | sure of a thousand | how sure the model is of field 76, 0 to 1000 |
| 9 | role | where the part leads a clause part: its part in the clause (table 4). On a verb or a predicate without verb: `1` or `6` |
| 10 | relation | where the part hangs inside a word group: its tie (table 5) |
| 84, 85 | role, relation where it hangs | the same values as fields 9 and 10. In numbered-trees a word that leads a group has them on the group, so there they differ; here there are no groups inside the clause. Read every text by one rule: field 76 with 84 and 85 |
| 11, 12, 13 | person, number, gender | |
| 19, 20 | state, stem | |
| 40 | part of word | `1` the part the written word stands on (its stem), `2` a part before it, `3` a part after it |
| 41 | verb form | table 22 |
| 71 | text | `4` or `5`: the text of the row's ids |

`groups`: one row per clause, so that a reader of the numbered trees runs on these texts too.

| Field | Name | |
|---|---|---|
| 1 | id | the clause: its first word part, the number of its parts (3 digits) and `6`, by MACULA's rule for ids (a cut of our own has level 6) |
| 3 | parent | the clause it hangs in; `0`: none |
| 8 | class | always `200`, clause |
| 22 | head | the part its verb, or its predicate without verb, stands on; `0`: the analysis names none |
| 23, 24 | first, last | its first and last word part |
| 25 | kind | `1` with verb, `2` without |
| 77 | sure of a thousand | how sure the model is of field 3 |
| 71 | text | `4` or `5` |

## What to know before using it

- **The only groups are clauses.** The analysis gives every word part a head and no word groups between a word and its clause. So a part's field 3 is its clause, and what it hangs on inside the clause is a word (field 76), where in the numbered trees it is a group. There is no sentence (field 2) and no place in it (field 4). A clause's parts need not be one stretch of the text.
- **Clauses.** Salkinson @S_C@, Delitzsch @D_C@; with a parent clause @S_CP@ and @D_CP@ (a parent that went round was cut: @S_CCUT@ and @D_CCUT@); with a head @S_CH@ and @D_CH@. Parts in no clause of the analysis (field 3 is `0`): @S_NOCL@ and @D_NOCL@. The clause tagger and its figures are described in the card of bcv-commons/hebrew-nt-analysis.
- **Heads.** Salkinson: @S_H@ of @S_W@ parts have a head, Delitzsch @D_H@ of @D_W@. Without one: the top part of each verse (@S_TOP@ and @D_TOP@), parts the tagger gives no row, mostly an article that has no letters of its own (@S_NOROW@ and @D_NOROW@), and parts the model named as their own head (@S_SELF@ and @D_SELF@).
- **Rounds are cut.** The model decides each head by itself, so heads can go round (a hangs on b, b on a). The least sure tie of each round is cut: @S_CUT@ in Salkinson, @D_CUT@ in Delitzsch. After that every part leads up to a part without a head.
- **How sure.** The model's own figure, not checked against a hand-made tree of these texts. At 900 or more: @S_SURE@ and @D_SURE@ heads. Under 500: @S_UNSURE@ and @D_UNSURE@.
- **Role and relation.** The analysis names a tie as MACULA does: a clause role, or a rule and the slot in it (`NPofNP:1`). A clause role is field 9. A rule and slot is the tie that the Tanakh tree of numbered-trees gives that slot of that rule, where it gives one tie in 9 of 10 places (@SLOTS@ slots; listed in `build.json`). A part of a run of joined parts is `4` (joined), a joining word in it `7`. Other ties have no number: @S_NOTIE@ and @D_NOTIE@ parts with a head have neither role nor relation.
- **Filled:** person @S_PERSON@ and @D_PERSON@ parts, number @S_NUMBER@ and @D_NUMBER@, gender @S_GENDER@ and @D_GENDER@, state @S_STATE@ and @D_STATE@, stem @S_STEM@ and @D_STEM@, verb form @S_VERBFORM@ and @D_VERBFORM@, role @S_ROLE@ and @D_ROLE@, relation @S_RELATION@ and @D_RELATION@.
- A written word is the parts that share all but the last digit of their id: @S_WW@ and @D_WW@ written words.

## Ids

**What we promise about ids.** An id is never given to another word or group. If a word or group must change its id or goes away in a later version, that version has a table with the old id, the new one (`0`: none) and why. Until now this has not happened: every id of every published version still names the same row.

## Licence and credit

CC BY-SA 4.0. Built from bcv-commons/hebrew-nt-source and bcv-commons/hebrew-nt-analysis (see their cards for sources; the heads and ties are share-alike there). The model was trained on MACULA Hebrew (Clear Bible, CC BY 4.0). The two translations are in the public domain.

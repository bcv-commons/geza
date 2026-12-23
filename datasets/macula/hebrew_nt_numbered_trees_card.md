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

`numbers/numbers.tsv`, `numbers/fields.tsv` and `numbers/names.en.tsv` are the number tables of numbered-trees. English is only in `names.en.tsv`.

All columns are whole numbers; a column's name is its field number; `0` means "none" or "not known". Fields: @FIELDS@.

## The fields

| Field | Name | |
|---|---|---|
| 1 | id | the word part: the text's number (4 or 5) and hebrew-nt-source's part id |
| 5 | language | always `1`, Hebrew |
| 6, 7 | lexeme, sub | the dictionary word, numbered as in the Tanakh tree (a number and its letter). A dictionary word that only the Hebrew New Testaments have has shared-ids' number (from 920001; Salkinson @S_NEW@ parts, Delitzsch @D_NEW@) |
| 8 | class | word class (table 2); a noun that the analysis marks as a name is `11` |
| 76 | hangs on | the word part this part hangs on (an id of the same text); `0`: none |
| 77 | sure of a thousand | how sure the model is of field 76, 0 to 1000 |
| 9 | role | where the part leads a clause part: its part in the clause (table 4). On a verb or a predicate without verb: `1` or `6` |
| 10 | relation | where the part hangs inside a word group: its tie (table 5) |
| 11, 12, 13 | person, number, gender | |
| 19, 20 | state, stem | |
| 40 | part of word | `1` the part the written word stands on (its stem), `2` a part before it, `3` a part after it |
| 41 | verb form | table 22 |
| 71 | text | `4` or `5`: the text of the row's ids |

## What to know before using it

- **No groups.** The analysis gives every word part a head and no word groups, so there is no `groups` file, and no field 2, 3 or 4. A part hangs on a word (field 76), where in the numbered trees it hangs on a group (field 3). The clauses of the two texts are in bcv-commons/hebrew-nt-analysis, on its own keys.
- **Heads.** Salkinson: @S_H@ of @S_W@ parts have a head, Delitzsch @D_H@ of @D_W@. Without one: the top part of each verse (@S_TOP@ and @D_TOP@), parts the tagger gives no row, mostly an article that has no letters of its own (@S_NOROW@ and @D_NOROW@), and parts the model named as their own head (@S_SELF@ and @D_SELF@).
- **Rounds are cut.** The model decides each head by itself, so heads can go round (a hangs on b, b on a). The least sure tie of each round is cut: @S_CUT@ in Salkinson, @D_CUT@ in Delitzsch. After that every part leads up to a part without a head.
- **How sure.** The model's own figure, not checked against a hand-made tree of these texts. At 900 or more: @S_SURE@ and @D_SURE@ heads. Under 500: @S_UNSURE@ and @D_UNSURE@.
- **Role and relation.** The analysis names a tie as MACULA does: a clause role, or a rule and the slot in it (`NPofNP:1`). A clause role is field 9. A rule and slot is the tie that the Tanakh tree of numbered-trees gives that slot of that rule, where it gives one tie in 9 of 10 places (@SLOTS@ slots; listed in `build.json`). A part of a run of joined parts is `4` (joined), a joining word in it `7`. Other ties have no number: @S_NOTIE@ and @D_NOTIE@ parts with a head have neither role nor relation.
- **Filled:** person @S_PERSON@ and @D_PERSON@ parts, number @S_NUMBER@ and @D_NUMBER@, gender @S_GENDER@ and @D_GENDER@, state @S_STATE@ and @D_STATE@, stem @S_STEM@ and @D_STEM@, verb form @S_VERBFORM@ and @D_VERBFORM@, role @S_ROLE@ and @D_ROLE@, relation @S_RELATION@ and @D_RELATION@.
- A written word is the parts that share all but the last digit of their id: @S_WW@ and @D_WW@ written words.

## Licence and credit

CC BY-SA 4.0. Built from bcv-commons/hebrew-nt-source and bcv-commons/hebrew-nt-analysis (see their cards for sources; the heads and ties are share-alike there). The model was trained on MACULA Hebrew (Clear Bible, CC BY 4.0). The two translations are in the public domain.

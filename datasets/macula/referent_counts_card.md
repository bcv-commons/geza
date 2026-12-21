---
license: cc-by-sa-4.0
language:
  - grc
pretty_name: Referent counts (Greek New Testament)
tags:
  - bible
  - greek
  - new-testament
  - number
  - reference
configs:
  - config_name: constituents
    default: true
    data_files: data/constituents.parquet
  - config_name: clauses
    data_files: data/clauses.parquet
---

# Referent counts: Greek New Testament

How many a referent is (one, two, three, a given number, a few, many) for every constituent and every clause of the Greek New Testament.
- Greek marks only singular and plural, so the count comes from the passage: number words, words like "few" and "many", names joined by "and", and MACULA's own links from a pronoun or a verb to the persons it means.
- Many languages mark more than that: a dual (two), a trial (three), a paucal (a few). This table gives the source fact such a language needs.
- Where the passage does not say how many, the value is empty, not a guess.

| | |
|---|---|
| Version | @VERSION@, built @DATE@ by geza `datasets/macula/release_referent_counts.py` and `lashon_counts.py` (geza `@CODE@`) |
| Text | MACULA Greek (Nestle 1904); ids are MACULA's word ids (`40001001001` = Matthew 1:1, word 1) |
| Rows | @CONS@ constituents, @CLAUSES@ clauses |
| Licence | CC BY-SA 4.0 |

Machine-made by rules; no person has checked it. The rules were checked on samples read against the Greek by a language model, not by a person (see *Checks*).

## Files

### `data/constituents.parquet`

One row per constituent: argument-roles' constituents, plus the clause's verb as `v`.

| Column | |
|---|---|
| `clause_key` | the clause line: the first word of its line in [greek-nt-clause-layout](https://huggingface.co/datasets/bcv-commons/greek-nt-clause-layout) |
| `ord` | the constituent's place in the clause |
| `role` | `s`, `o`, `o2`, `io`, `p`, `adv`, `v` (argument-roles' relation) |
| `head`, `first`, `last` | word ids |
| `count` | `0`, `1`, `2`, `3`, a larger number as the number itself (`12`, `5000`), a range for numbers joined by "or" (`2-3`, `25-30`), `few`, `many`, or empty |
| `count_basis` | why (see below) |
| `count_from` | for `tracked`: the word ids of the referents, or the head of the constituent whose count was taken |

### `data/clauses.parquet`

One row per clause line.

| Column | |
|---|---|
| `clause_key`, `book`, `chapter`, `verse` | the line |
| `subject_count`, `subject_count_basis`, `subject_count_from` | the count of the subject constituent. Where the subject is only in the verb's ending: `1` for a singular finite verb, or the verb's subject followed through MACULA's `subjref` links (`tracked`). |
| `object_count`, `object_count_basis`, `object_count_from` | the count of the first object constituent |

## The rules

The count describes the constituent's head referent. Each constituent takes the first basis that gives a value:

| Basis | Rule |
|---|---|
| `negative` | The head is "no one" / "nothing" (οὐδείς, μηδείς): `0`. |
| `numeral` | A cardinal number word under the head's own node in MACULA's tree ("two disciples"), or number words joined there (153). A number inside a dependent phrase does not count: "one of the twelve" gives 1. A genitive head beside a number word ("one of you") takes that number. Numbers joined by "or" give a range ("two or three witnesses": `2-3`; the same number twice gives that number). |
| `group` | The head is itself a number word with the article ("the twelve", "the five thousand"). |
| `quantifier` | "few" gives `few`; "many", "more" and "most" give `many`; "both" gives `2`. Only on a plural head ("much peace" is one referent), and not a neuter quantifier standing alone as an adverbial (πολλὰ παρεκάλεσα, "I urged him greatly": no referent). |
| `coordination` | Only names, articles and "and", with the head one of the names: the number of names. Not "and" after an article (Σαῦλος, ὁ καὶ Παῦλος, "Saul, also called Paul": one man). |
| `tracked` | A plural pronoun followed through MACULA's `referent` links: two or more referent words, each singular, give their number ("we" = Paul, Silvanus, Timothy: 3); or one referent word whose own constituent has a count ("you" = "the seventy"). Not where "or" stands between referents close together ("a brother or a sister": one or the other). |
| `collective` | A singular noun for a crowd or a people ("crowd", "multitude", "people", "army", "nation", "the assembled people" δῆμος): `many`. |
| `singular` | The head is grammatically singular: `1`. |

- Number words, quantifiers and groups are not used where the constituent joins words with "and" ("the eleven and all the others" stays empty).
- A plural with nothing more said stays empty.
- Not followed: a noun phrase that names a group again ("the disciples" after "two of his disciples").

## Figures

| Basis | Constituents |
|---|---|
@BASIS@

- Of @NONV@ constituents other than the verb, @WITH@ have a count.
- Of @PLURAL@ with a plural head, @PLURALC@ have a count.
- Clauses with a subject count: @SUBJ@, of which @SUBJT@ come from following the verb's subject. Clauses with an object count: @OBJ@.

## Checks

The rules were read against the Greek on samples of every basis (about 45 rows) by the builder, a language model (Claude), not by a person. Five rules were mended after those reads:
- "much" is not "many";
- a number in a phrase joined by "and" is not the whole;
- a phrase about named persons is not their number;
- a tracked group with a plural member stays open;
- "one of you" takes the number word.

Where MACULA's own referent links are debatable, the value follows MACULA.

## Versions

- **v0.2** (@DATE@): six rules mended on lashon's check of v0.1. A fresh session, a language model, read 100 constituents against the Greek: 93 right, 6 wrong, 1 unsure.
  - The six wrong ones led to: ranges for numbers joined by "or"; no count for referents joined by "or"; no count for an adverbial πολλά; Saul "also called" Paul is one; the negative basis (`0`); δῆμος among the collectives.
  - Changed against v0.1: 315 heads `singular` -> `negative`; 10 quantifiers left empty; 10 numerals new or mended; 4 tracked groups left empty; 4 singular -> collective; 1 coordination -> singular.
- v0.1 (2026-12-21): the first release.

## Inputs

| Layer | Version | Revision |
|---|---|---|
@PINS@

Plus MACULA Greek's words, morphology and referent links (`referent`, `subjref`) and its syntax trees (Clear Bible, CC BY 4.0), from bcv-commons/spine-releases (`macula-spine-2026-10-07`, `trees-macula-2026-10-08`).

The constituents are those of argument-roles (CC BY-SA 4.0), so the whole is CC BY-SA 4.0. No UBS or Louw-Nida data is used, and the dataset holds no English content and no Greek word.

## Related

- Inclusive / exclusive "we", which Greek does not mark, is in [inclusive-we](https://huggingface.co/datasets/bcv-commons/inclusive-we). It is counted from translations, not from the source.
- First made for lashon (2026-12-21) on the same rules.

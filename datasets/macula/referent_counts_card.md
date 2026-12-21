---
license: cc-by-sa-4.0
language:
  - grc
  - hbo
  - arc
pretty_name: Referent counts (Greek New Testament and Tanakh)
tags:
  - bible
  - greek
  - hebrew
  - new-testament
  - tanakh
  - number
  - reference
configs:
  - config_name: constituents
    default: true
    data_files: data/constituents.parquet
  - config_name: clauses
    data_files: data/clauses.parquet
  - config_name: tanakh_constituents
    data_files: data/tanakh/constituents.parquet
  - config_name: tanakh_clauses
    data_files: data/tanakh/clauses.parquet
---

# Referent counts: Greek New Testament and Tanakh

How many a referent is (one, two, three, a given number, a few, many) for every constituent and every clause of the Greek New Testament and of the Tanakh (Hebrew and Aramaic).
- Greek marks only singular and plural, and Hebrew a dual on a few nouns, so the count comes from the passage: number words, words like "few" and "many", names joined by "and", and MACULA's own links from a pronoun or a verb to the persons it means.
- Many languages mark more than that: a dual (two), a trial (three), a paucal (a few). This table gives the source fact such a language needs.
- Where the passage does not say how many, the value is empty, not a guess.

| | |
|---|---|
| Version | @VERSION@, built @DATE@ by geza `datasets/macula/release_referent_counts.py`, `lashon_counts.py` (Greek) and `tanakh_counts.py` (Tanakh) (geza `@CODE@`) |
| Greek text | MACULA Greek (Nestle 1904); ids are MACULA's word ids (`40001001001` = Matthew 1:1, word 1) |
| Hebrew text | MACULA Hebrew (Westminster Leningrad Codex); ids as in [tanakh-clause-scheme](https://huggingface.co/datasets/bcv-commons/tanakh-clause-scheme) (`wlc:01001001001` = Genesis 1:1, word 1) |
| Rows | Greek: @CONS@ constituents, @CLAUSES@ clauses. Tanakh: @T_CONS@ constituents, @T_CLAUSES@ clauses |
| Licence | CC BY-SA 4.0 |

Machine-made by rules; no person has checked it. The rules were checked on samples read against the Greek and the Hebrew by a language model, not by a person (see *Checks*).

The Greek New Testament comes first below; the Tanakh has its own part after it.

## Files (Greek New Testament)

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

## The rules (Greek New Testament)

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

## Figures (Greek New Testament)

| Basis | Constituents |
|---|---|
@BASIS@

- Of @NONV@ constituents other than the verb, @WITH@ have a count.
- Of @PLURAL@ with a plural head, @PLURALC@ have a count.
- Clauses with a subject count: @SUBJ@, of which @SUBJT@ come from following the verb's subject. Clauses with an object count: @OBJ@.

## Checks (Greek New Testament)

The rules were read against the Greek on samples of every basis (about 45 rows) by the builder, a language model (Claude), not by a person. Five rules were mended after those reads:
- "much" is not "many";
- a number in a phrase joined by "and" is not the whole;
- a phrase about named persons is not their number;
- a tracked group with a plural member stays open;
- "one of you" takes the number word.

Where MACULA's own referent links are debatable, the value follows MACULA.

## The Tanakh

### Files

`data/tanakh/constituents.parquet`: one row per constituent of tanakh-clause-scheme (the verb included, as `v`, without a count).

| Column | |
|---|---|
| `clause`, `ord` | the constituent's key in tanakh-clause-scheme (`cl:hbo:GEN.1.1.1`, its place in the clause) |
| `role` | `s`, `o`, `o2`, `p`, `pp`, `adv`, `v` |
| `head`, `first`, `last` | word ids (`wlc:` + MACULA's word id) |
| `count`, `count_basis` | as for the Greek; the bases are below |
| `count_from` | for `tracked`: the word ids of the referents |

`data/tanakh/clauses.parquet`: one row per clause, with `book`, `chapter`, `verse` and the same six subject and object columns as the Greek table. Where the subject is only in the verb's ending: `1` for a singular finite verb (`many` where MACULA's `subjref` link leads to a collective), or the subject followed through `subjref` and the scheme's own antecedent (`tracked`).

### The rules

Each constituent takes the first basis that gives a value. The count describes the head referent; where the constituent joins phrases with וְ, it describes the whole.

| Basis | Rule |
|---|---|
| `negative` | The subject of a clause negated by אַיִן, where it is a singular indefinite noun or a participle (אֵין מַצִּיל, "there is none to deliver"): `0`. |
| `numeral` | A cardinal number beside the head in MACULA's tree (its rules `NumpNP`, `NpNump`, `Nump2NP`). Compound numbers are spelled out: tens and units joined by וְ add up, a plural "hundreds" or "thousands" multiplies the number before it, מָאתַיִם and אַלְפַּיִם are 200 and 2,000. Two units side by side without וְ give a range ("two or three": `2-3`). Not a number that is an ordinal in use: after a singular construct noun (שְׁנַת עֶשְׂרִים, "year twenty") or as a date ("on the seventeenth day of the month"). "-fold" words give no count. |
| `group` | A number word that is itself the head, with the article or a pronoun suffix (שְׁנֵיהֶם "the two of them", הַשְּׁלֹשִׁים "the Thirty"). |
| `dual` | A dual form that means two: nouns of time and measure in their own dual ending (שְׁנָתַיִם "two years", יוֹמַיִם, סָאתַיִם), and paired body parts with a singular owner (עֵינָיו "his eyes"). The eyes or hands of many owners stay empty, and so do words that only look dual (מַיִם, שָׁמַיִם, מִצְרַיִם). |
| `quantifier` | A plural head with רַבִּים gives `many`; with מְעַט, or with the plural of "one" (יָמִים אֲחָדִים), `few`. After כֹּל the count is that of what it is "all" of. |
| `coordination` | Phrases joined by וְ under one node: their counts added up, where each is known (two names: `2`; "he and two men": `3`); `many` where one of them is a collective. Empty where one part is an open plural, where אוֹ joins, in "from ... to ..." pairs, and where the same noun is said twice. |
| `majesty` | אֱלֹהִים, אֲדֹנָי and אָדוֹן in the plural where the entity layer names the God of Israel: `1`. Not "other gods", "the gods of the peoples", or "their gods". |
| `tracked` | A plural pronoun or pronoun suffix followed through MACULA's `participantref` links: two or more referent words, each one person (or named side by side), give their number; `many` where one is a collective; one referent word gives the count of its own constituent. A link to a referent that is no word of the text gives no count. |
| `collective` | A singular noun for a people or a herd (עַם, גּוֹי, קָהָל, עֵדָה, צֹאן, בָּקָר and the like), a people's name (a gentilic with the article, a name the entity layer types as a group, "Israel" outside Genesis, "the man of Israel"): `many`. |
| `singular` | The head is grammatically singular: `1`. |

Left empty on purpose, besides plurals with nothing more said:
- singular nouns that may be one or a kind (בְּהֵמָה, זֶרַע, עֵץ, אָדָם, שֵׁבֶט, צָבָא and others);
- "each one's own" (לִבָּם "their heart", נַפְשָׁם): one each, of many;
- בֵּית with a proper name (a family or a people), "Jacob" outside Genesis to Kings, and a place name as the subject (the land or its people);
- a singular subject with a plural verb.

### Figures

| Basis | Constituents |
|---|---|
@T_BASIS@

- Of @T_NONV@ constituents other than the verb, @T_WITH@ have a count.
- Of @T_PLURAL@ with a plural or dual head, @T_PLURALC@ have a count.
- Clauses with a subject count: @T_SUBJ@, of which @T_SUBJT@ come from following the verb's subject. Clauses with an object count: @T_OBJ@.

### Checks

- **Read against the Hebrew.** The builder, a language model (Claude), read samples of every basis in three rounds (about 400 rows) and mended the rules after each. No person has read them.
- **Compared with a hand-made number annotation** of 29 books (TBTA, used as a yardstick only; none of its values is in this dataset). On about 15,600 counted heads that it also marks, the count agrees on 93.9% of `singular` (13,568 heads), 95.6% of `majesty` (249), 87.5% of `numeral` (583), 73% of `dual` (100) and 12 of 13 `quantifier` heads. `collective` and `coordination` are not comparable (it marks "people" as singular, and each joined name by itself).
  - Most disagreements on `singular` are singular nouns it reads as a kind or as many (דָּבָר, יָד, אִישׁ in "each man"); this table follows the Hebrew form.
  - Most on `dual` are a singular "you" that addresses the people ("your eyes").
- **Compared with unfoldingWord's Translation Notes** (CC BY-SA 4.0), whose notes on collective nouns, numbers and a dual "you" are anchored on MACULA words: nothing there called for a further rule. Most of their collective-noun notes are "each one's own" hearts and voices, which stay empty here.

Known limits: a name the entity layer types as a group is `many` even where the man is meant (עֵשָׂו in Joshua 24:4); a plural verb with אֱלֹהִים still gives `1` where the entity layer names God; groups named again by a noun ("the men" after "two men") are not followed.

## Versions

- **v0.3** (@DATE@): the Tanakh added (`data/tanakh/`). The Greek tables are unchanged from v0.2.
- v0.2 (2026-12-21): six rules mended on lashon's check of v0.1. A fresh session, a language model, read 100 constituents against the Greek: 93 right, 6 wrong, 1 unsure.
  - The six wrong ones led to: ranges for numbers joined by "or"; no count for referents joined by "or"; no count for an adverbial πολλά; Saul "also called" Paul is one; the negative basis (`0`); δῆμος among the collectives.
  - Changed against v0.1: 315 heads `singular` -> `negative`; 10 quantifiers left empty; 10 numerals new or mended; 4 tracked groups left empty; 4 singular -> collective; 1 coordination -> singular.
- v0.1 (2026-12-21): the first release.

## Inputs

Greek New Testament:

| Layer | Version | Revision |
|---|---|---|
@PINS@

Tanakh:

| Layer | Version | Revision |
|---|---|---|
@T_PINS@

Plus MACULA Greek's and MACULA Hebrew's words, morphology and referent links (`referent`, `subjref`, `participantref`) and their syntax trees (Clear Bible, CC BY 4.0), from bcv-commons/spine-releases (`macula-spine-2026-10-07`, `trees-macula-2026-10-08`).

The constituents are those of argument-roles and tanakh-clause-scheme (CC BY-SA 4.0), so the whole is CC BY-SA 4.0. No UBS or Louw-Nida data is used, and the dataset holds no English content and no Greek or Hebrew word.

## Related

- Inclusive / exclusive "we", which Greek does not mark, is in [inclusive-we](https://huggingface.co/datasets/bcv-commons/inclusive-we). It is counted from translations, not from the source.
- First made for lashon (2026-12-21) on the same rules.

# Overview: the bcv-commons datasets on Hugging Face

All 94 datasets under [huggingface.co/bcv-commons](https://huggingface.co/bcv-commons), grouped by what they are for. Each card on
Hugging Face is the authority for its columns, sources and licence; this page is the map. State: 2026-12-22.

Conventions across the set:

- **Keys.** Hebrew and Greek words are keyed by MACULA word ids (Hebrew 12 digits `BBCCCVVVWWWP`, Greek 11 digits
  `BBCCCVVVWWW`, often with an `n` prefix); clauses by the clause keys of the two clause layouts; lexemes by Strong's numbers.
  Anything can be joined to anything else through these keys, and to a translation through the word alignments (last group).
- **Pins.** A dataset with tags is versioned: pin a tag or a commit, not `main`. Untagged datasets are published once or updated
  in place.
- **Names.** `-model` = written by a language model, no human check (the card names the model and the run). `-similar` =
  computed from encoder vectors. `-sa` = the share-alike part of a dataset that also has a CC BY or CC0 part.
- **No English content.** Values are Hebrew, Greek, ids or codes; English appears only as code names and in the cards.

## 1. The Hebrew and Greek text, laid out

| Dataset | Latest | Licence | What it is |
|---|---|---|---|
| [hebrew-clause-layout](https://huggingface.co/datasets/bcv-commons/hebrew-clause-layout) | v0.38 | CC BY-SA 4.0 | The Hebrew Bible (with its Aramaic) one clause segment per line, with indentation, clause dependency across verses, quotations and speakers, and MACULA clause columns |
| [greek-nt-clause-layout](https://huggingface.co/datasets/bcv-commons/greek-nt-clause-layout) | v0.12 | CC BY 4.0 | The same for the Greek New Testament (Nestle 1904) |
| [hebrew-clause-lines](https://huggingface.co/datasets/bcv-commons/hebrew-clause-lines) | v0.3 | CC BY-SA 4.0 | The Hebrew layout cut at poetic lines (Miqra according to the Masorah, else the ULT's lines), with share-alike facts per line |
| [greek-nt-clause-lines](https://huggingface.co/datasets/bcv-commons/greek-nt-clause-lines) | v0.6 | CC BY-SA 4.0 | The same for the Greek New Testament |
| [bsb-poetry-lines](https://huggingface.co/datasets/bcv-commons/bsb-poetry-lines) | v0.1 | CC BY 4.0 | The poetry lines of the Berean Standard Bible as ranges of source words, for laying out poetry in any aligned translation |
| [tanakh-hebrew-clauses](https://huggingface.co/datasets/bcv-commons/tanakh-hebrew-clauses) | untagged | CC BY 4.0 | The Hebrew words of every clause segment, one JSON file per chapter, for showing Hebrew beside each clause |
| [greek-nt-clauses](https://huggingface.co/datasets/bcv-commons/greek-nt-clauses) | untagged | CC BY 4.0 | The same for the Greek New Testament |
| [hebrew-speaker-layer](https://huggingface.co/datasets/bcv-commons/hebrew-speaker-layer) | v0.18 | CC BY 4.0 | Every quotation of the Hebrew Bible: its speaker (named in Hebrew, with a person id), its edges on the words, nested quotations; from v0.18 also the voices of the Song of Songs and Kohelet |
| [passage-facts](https://huggingface.co/datasets/bcv-commons/passage-facts) | v0.3.9 | CC BY-SA 4.0 (CC BY subset included) | Who is heard, what kind of speech, how the text is set (song, poetic lines and verse halves, prose, acrostics, refrains, psalm headings and selah), psalm types, sections and purpose, moods and register cues for the whole Bible, Greek paragraphs; each fact on exact words with its source |
| [word-parts](https://huggingface.co/datasets/bcv-commons/word-parts) | v1.1 | CC BY 4.0 | One part id standard keyed to MACULA: every Greek word cut by grammar-book stems (preverb, augment, reduplication, stem, ending); every MACULA Hebrew part cut once more (imperfect prefix, verb and noun endings), the Aramaic parts by their own tables since v1.1; id maps from the release before. [word-parts-sa](https://huggingface.co/datasets/bcv-commons/word-parts-sa) (v0.1, CC BY-SA 4.0) is retired |
| [tanakh-analysis](https://huggingface.co/datasets/bcv-commons/tanakh-analysis) | v0.4 | CC BY 4.0 / CC BY-SA 4.0 by file | The Tanakh word part by word part in the tables of hebrew-nt-analysis, so that one rule reads both; with grammar carried over from the Septuagint |
| [hebrew-greek-cf](https://huggingface.co/datasets/bcv-commons/hebrew-greek-cf) | v0.9 | CC BY-SA 4.0 | One searchable Context Fabric corpus: Tanakh, Greek NT, Septuagint and two Hebrew NTs on shared keys, linked both ways, with the layers below as features; words and tree groups carry their id in the numbered trees |

## 2. Clause and phrase grammar (one row per clause or constituent)

All keyed by the clause keys of the two layouts; all built by rule from MACULA and other open sources.

| Dataset | Latest | Licence | What it is |
|---|---|---|---|
| [clause-columns](https://huggingface.co/datasets/bcv-commons/clause-columns) | v1.7 | CC BY-SA 4.0 | Main verb and its form, voice, stem, person; negation and scope; force; quotation and speaker; narrative line; subject and subject switch |
| [tanakh-clause-scheme](https://huggingface.co/datasets/bcv-commons/tanakh-clause-scheme) | v0.5 | CC BY-SA 4.0 | Every Tanakh clause with its constituents, marks and unsaid arguments, in the same tables as the `scheme/` folders of hebrew-nt-analysis |
| [argument-roles](https://huggingface.co/datasets/bcv-commons/argument-roles) | v0.6 | CC BY-SA 4.0 | Every constituent with its relation, the verb frame's macrorole and a semantic role (actor, recipient, goal, source, location …) |
| [hebrew-verb-frame-labels](https://huggingface.co/datasets/bcv-commons/hebrew-verb-frame-labels) | v0.1 | CC BY-SA 4.0 | Which frame label (`A0`, `A1` …) the subject and the object of each Hebrew verb carry, counted in the Tanakh |
| [clause-connectives](https://huggingface.co/datasets/bcv-commons/clause-connectives) | v0.4 | CC BY-SA 4.0 | The connective that opens each clause and the kind of link it makes |
| [clause-extras](https://huggingface.co/datasets/bcv-commons/clause-extras) | v0.3 | CC BY-SA 4.0 | Polarity, mood, reflexivity and degree per clause |
| [time-aspect](https://huggingface.co/datasets/bcv-commons/time-aspect) | v0.5 | CC BY-SA 4.0 | Time, aspect and salience band per clause |
| [reference-status](https://huggingface.co/datasets/bcv-commons/reference-status) | v0.5 | CC BY-SA 4.0 | For every noun-phrase head: its referent and its status in the episode (new, given, restaged, known), the basis of "a" / "the" / "this" / a pronoun |
| [noun-relations](https://huggingface.co/datasets/bcv-commons/noun-relations) | v0.2 | CC BY-SA 4.0 | The relation of each noun joined to a noun (construct, suffix, genitive): kin, part, member, ruler, material, origin, possessor … with the dependent's animacy |
| [hebrew-function-parts](https://huggingface.co/datasets/bcv-commons/hebrew-function-parts) | v0.3 | CC BY-SA 4.0 | Every conjunction, preposition, pronoun, article and other function part of the Tanakh and the two Hebrew NTs: its clause, its level, its role and what it hangs on |
| [inclusive-we](https://huggingface.co/datasets/bcv-commons/inclusive-we) | v0.3 | CC BY-SA 4.0 | Whether each "we" includes the person spoken to, with the value recounted without any one language that voted |
| [referent-counts](https://huggingface.co/datasets/bcv-commons/referent-counts) | v0.3 | CC BY-SA 4.0 | How many each referent is in the Greek NT and the Tanakh (1, 2, 3, a number, few, many), with why |
| [shared-ids](https://huggingface.co/datasets/bcv-commons/shared-ids) | v0.5 | CC BY 4.0 | One id per word, word part, group, clause and clause part of the source texts (from v0.2 also the groups of the numbered trees), and numbers for words outside the lexicon (the share-alike parts of v0.1 to v0.4 are in septuagint-numbered-trees and numbered-trees-layers) |
| [numbered-trees](https://huggingface.co/datasets/bcv-commons/numbered-trees) | v0.6 | CC BY 4.0 | The Greek NT and the Tanakh as trees of numbers on the shared ids: every word and word group, what it hangs on and the word it stands on, from MACULA alone; no word of the text or of any other language, names of the numbers in a file of their own. From v0.2 also what each word class carries (how much is packed into one word), and every row says its text. From v0.3 the Septuagint's dictionary word for a word part of the Tanakh, as its number in the Greek tree. From v0.4 each word's row also names the word it hangs on, with its role and relation there. From v0.5 the indices of synthesis as stored figures (fields per word, parts per word, fields per part), with the method written apart from the program |
| [numbered-trees-layers](https://huggingface.co/datasets/bcv-commons/numbered-trees-layers) | v0.4 | CC BY-SA 4.0 | Our share-alike layers as numbers on the numbered trees' own ids (from v0.4 also the ids of the Greek clause parts and of the subjects and objects inside the Hebrew verb): the mood of a clause (statement, command, question ...), how many a word refers to, and (from v0.2) the role of a clause part where the tree gives none, and (from v0.3) whether a "we" includes the person spoken to, for the Greek NT and the Tanakh |
| [septuagint-numbered-trees](https://huggingface.co/datasets/bcv-commons/septuagint-numbered-trees) | v0.4 | CC BY-SA 4.0 | The Septuagint (GLAUx) as rows of numbers (from v0.4 also the list of its dictionary words that the Greek NT does not have), first step of its numbered tree: every word with its place, dictionary word, grammar and GLAUx's own head and tie, the sentences, and the ties of its words to the word parts of the Tanakh (MACULA Hebrew's, with how each was placed); no Greek word written. From v0.2 the head in the numbered trees' way, by a rule measured on the New Testament: as a fact where its kind of case reaches 9 of 10, kept apart elsewhere, with how each was found. From v0.3 what each word class carries and the indices of synthesis, in the form of numbered-trees |
| [hebrew-nt-numbered-trees-model](https://huggingface.co/datasets/bcv-commons/hebrew-nt-numbered-trees-model) | v0.2 | CC BY-SA 4.0 | The two Hebrew New Testaments (Salkinson-Ginsburg, Delitzsch) as rows of numbers in the numbered trees' fields: every word part with its dictionary word, grammar, the part it hangs on (a model's, with how sure) and its clause; the clauses as groups; what each word class carries, from v0.2 with the indices of synthesis and their method. No word of the text |
| [entity-mentions](https://huggingface.co/datasets/bcv-commons/entity-mentions) | v0.5 | CC BY-SA 4.0 | Which person, place, group, deity, object, plant or animal each Tanakh and Greek NT word refers to (names, pronouns, implied subjects), from ACAI and MACULA's reference chain side by side; 5,243 entities with kinship |
| [addressees](https://huggingface.co/datasets/bcv-commons/addressees) | v0.10 | CC BY-SA 4.0 | Who each quotation is spoken to where the text shows it, how that was found, and the speaker-to-hearer relation |

## 3. Words and meanings

| Dataset | Latest | Licence | What it is |
|---|---|---|---|
| [word-senses](https://huggingface.co/datasets/bcv-commons/word-senses) | v0.1 | CC BY-SA 4.0 | The UBS dictionaries' sense and domains on 366,562 Hebrew, Aramaic and Greek words |
| [lexical-domains](https://huggingface.co/datasets/bcv-commons/lexical-domains) | v0.1 | CC BY-SA 4.0 | The UBS domain trees (SDBH for Hebrew, Louw-Nida for Greek) as codes, with each MACULA word's domains and the lemmas in each domain |
| [source-ontology](https://huggingface.co/datasets/bcv-commons/source-ontology) | v0.1 | CC BY-SA 4.0 | One id space for lexemes, senses, domains, concepts, entities and propositions (one per clause), joining the bcv-commons datasets; model rows marked by `method` |
| [hebrew-word-senses](https://huggingface.co/datasets/bcv-commons/hebrew-word-senses) | untagged | CC BY 4.0 | Hebrew lexemes split into senses by how translations render them |
| [hebrew-lexical-references](https://huggingface.co/datasets/bcv-commons/hebrew-lexical-references) | untagged | CC0 / CC BY 4.0 by file | Strong's-linked transcriptions of outside references: BDB roots, Hebrew WordNet synsets, T'OMIM parallelism, the Septuagint bridge |
| [semantic-neighbors](https://huggingface.co/datasets/bcv-commons/semantic-neighbors) | v0.3 | CC0 | The ten nearest words of all 6,236 content words of the Tanakh by exact word (`word_*.tsv`, homonyms kept apart), rare ones included, with an order and one column per signal. The v0.2 files by Strong's number (same columns as the Greek set) and `published_pairs.tsv` (first release) stay beside them |
| [hebrew-substitutes-model](https://huggingface.co/datasets/bcv-commons/hebrew-substitutes-model) | v0.3 | CC0 | Can Hebrew word b stand in the place of word a in this verse? 21,863 pairs, each judged in one verse by two language models (2,059 usable for both; batch 5 is the weakest). Model-made, not checked by a person |
| [greek-substitutes-model](https://huggingface.co/datasets/bcv-commons/greek-substitutes-model) | v0.1 | CC0 | The Greek NT counterpart, by Strong's number: 4,714 pairs judged in both directions (3,839 of 9,428 rows usable for both models). Model-made, not checked by a person |
| [greek-semantic-neighbors](https://huggingface.co/datasets/bcv-commons/greek-semantic-neighbors) | v0.1 | CC0 | The Greek NT counterpart: the ten nearest words of all 4,612 content words, rare ones included, with an order and one column per signal; glosses and LLM verdicts can be left out |
| [scripture-quotations](https://huggingface.co/datasets/bcv-commons/scripture-quotations) | v0.1 | CC0 | Where the NT quotes the Tanakh, Tanakh clause to NT word span (plus the parts of both Hebrew NTs), graded, with a flag where the NT follows a Septuagint that may differ in meaning; Tanakh-Tanakh repeated wording clause to clause. Free of share-alike sources |
| [scripture-quotations-sa](https://huggingface.co/datasets/bcv-commons/scripture-quotations-sa) | v0.1 | CC BY-SA | Its companion: the UBS Parallel Passage Database on MACULA word ids (Tanakh, NT and quotation groups), and share-alike evidence on the same keys (GLAUx Septuagint, clause similarity, commentators' citations, HOTTP text problems) |
| [scripture-echoes](https://huggingface.co/datasets/bcv-commons/scripture-echoes) | v0.1 | CC0 | Pairs of passages that say related things in the same order (Tanakh-Tanakh, Tanakh-NT, NT-NT), with an order test against shuffled clauses and a shared-wording share that tells echoes from quotations. Computed through near words that include model verdicts; not checked by a person |
| [scripture-links](https://huggingface.co/datasets/bcv-commons/scripture-links) | v0.1 | CC0 | One graded table of links between passages: quotation, allusion (a rare shared word with near words around it), echo, topic; joins scripture-quotations and scripture-echoes; Treasury of Scripture Knowledge as a column. Not checked by a person |
| [scripture-links-sa](https://huggingface.co/datasets/bcv-commons/scripture-links-sa) | v0.1 | CC BY-SA | Its companion on the same link ids: UBS parallel groups, the classical commentators' citations, clause similarity, OpenBible.info votes (CC BY 4.0) |
| [strongs](https://huggingface.co/datasets/bcv-commons/strongs) | untagged | CC BY-SA 4.0 | Per Strong's number, the words each language uses for it, with how each was obtained |
| [prior-pack](https://huggingface.co/datasets/bcv-commons/prior-pack) | untagged | CC BY-SA 4.0 | Language-independent lexeme priors for the aligner |
| [senses-attested](https://huggingface.co/datasets/bcv-commons/senses-attested) | untagged | CC BY-SA 4.0 | For each UBS Hebrew sense, the target-language words that render it, from the alignments |
| [senses-attested-bhsa](https://huggingface.co/datasets/bcv-commons/senses-attested-bhsa) | untagged | CC BY-NC-SA 4.0 | Legacy: the same on BHSA-numbered senses; retired, non-commercial |

## 4. Hebrew–Greek bridges

| Dataset | Latest | Licence | What it is |
|---|---|---|---|
| [hebrew-greek-bridge](https://huggingface.co/datasets/bcv-commons/hebrew-greek-bridge) | v0.1 | CC BY-SA 4.0 | Which Greek lexemes render a Hebrew lexeme in the Septuagint, and which Greek tense, voice and mood a Hebrew verb form corresponds to |
| [hebrew-nt-analysis](https://huggingface.co/datasets/bcv-commons/hebrew-nt-analysis) | v0.22 | CC BY 4.0 / CC BY-SA 4.0 by file | The Hebrew NTs of Salkinson–Ginsburg and Delitzsch analysed word by word as MACULA analyses the Tanakh: words and parts, grammar, tense, clauses in the clause scheme, speech, referents and noun relations |
| [hebrew-nt-bridge](https://huggingface.co/datasets/bcv-commons/hebrew-nt-bridge) | v0.4 | CC BY 4.0 | Which Hebrew word renders which Greek NT word, in those two Hebrew NTs; from v0.3 also the Hebrew article, preposition, pronoun or conjunction (word part) that renders each Greek one, by rule |
| [hebrew-nt-source](https://huggingface.co/datasets/bcv-commons/hebrew-nt-source) | v0.7 | CC BY 4.0 | The two Hebrew NTs as an alignment source: words and parts with stable ids, lexemes, dictionary numbers and the verse map to the Greek |
| [tanakh-lxx-part-links](https://huggingface.co/datasets/bcv-commons/tanakh-lxx-part-links) | v0.2 | CC BY-SA 4.0 | Tanakh word parts linked to Septuagint word parts (pre-release) |
| [nt-tree-join](https://huggingface.co/datasets/bcv-commons/nt-tree-join) | v0.2 | CC BY 4.0 | Every node of MACULA's Greek NT trees with the words it maps to in the two Hebrew NTs, and every Hebrew clause segment with its Greek (pre-release) |
| [nt-tree-join-sa](https://huggingface.co/datasets/bcv-commons/nt-tree-join-sa) | v0.2 | CC BY-SA 4.0 | The same for the GLAUx dependency trees of the Greek NT (pre-release) |
| [hebrew-nt-probe-sets](https://huggingface.co/datasets/bcv-commons/hebrew-nt-probe-sets) | v0.4 | CC BY-SA 4.0 | Short Hebrew NT clauses with one thing changed, to ask a translation model how a target language marks that thing; places and changes only, no Hebrew text |
| [aramaic-hebrew-equivalents](https://huggingface.co/datasets/bcv-commons/aramaic-hebrew-equivalents) | v0.1.1 | CC BY-SA 4.0 | The Hebrew equivalent of each Aramaic lexeme, so Hebrew data reaches the Aramaic parts |

## 5. Model-made layers (`-model`: no human check)

| Dataset | Latest | Licence | What it is |
|---|---|---|---|
| [hebrew-word-concepts-model](https://huggingface.co/datasets/bcv-commons/hebrew-word-concepts-model) | v0.6 | CC BY-SA 4.0 | Finer concepts for contested Hebrew content words, per occurrence |
| [greek-nt-concepts-model](https://huggingface.co/datasets/bcv-commons/greek-nt-concepts-model) | v0.1 | CC BY-SA 4.0 | Which of those Hebrew concepts each Greek NT content word expresses |
| [hebrew-greek-lexeme-bridge-model](https://huggingface.co/datasets/bcv-commons/hebrew-greek-lexeme-bridge-model) | v0.3 | CC BY-SA 4.0 | A partner lexeme on the other side for lexemes the Septuagint bridge leaves without one |
| [hebrew-nt-review-model](https://huggingface.co/datasets/bcv-commons/hebrew-nt-review-model) | v0.1.1 | CC BY 4.0 | A model's review of the Greek–Hebrew NT word links |
| [hebrew-nt-pieces-model](https://huggingface.co/datasets/bcv-commons/hebrew-nt-pieces-model) | v0.3 | CC BY 4.0 | The words of the two Hebrew NTs cut into parts and inflection pieces, the units anaf links (pre-release) |
| [hebrew-nt-verb-stems-model](https://huggingface.co/datasets/bcv-commons/hebrew-nt-verb-stems-model) | v0.1 | CC BY 4.0 | The stem (binyan) of Hebrew NT verbs that hebrew-nt-analysis leaves open, read by a model for the verbs whose arguments need it |
| [hebrew-phrase-types-model](https://huggingface.co/datasets/bcv-commons/hebrew-phrase-types-model) | v0.1 | CC BY 4.0 | Semantic types for the 50,829 clause-level prepositional phrases of the Hebrew Bible |
| [clause-subjects-model](https://huggingface.co/datasets/bcv-commons/clause-subjects-model) | v0.2 | CC BY 4.0 | Who or what the subject is, for clauses the rule layers leave without one |
| [passage-moods-model](https://huggingface.co/datasets/bcv-commons/passage-moods-model) | v0.1 | CC BY-SA 4.0 | Which feelings the Hebrew or Greek of a passage marks, and by which words, for 598 passages the mood rules leave open; read by a model, no human check |
| [passage-mood-spans-model](https://huggingface.co/datasets/bcv-commons/passage-mood-spans-model) | v0.1 | CC BY-SA 4.0 | The mood of every chapter of the Bible and of the spans inside it, from a fixed list of thirteen, read by two models in two passes |
| [entity-mentions-model](https://huggingface.co/datasets/bcv-commons/entity-mentions-model) | v0.1 | CC BY-SA 4.0 | For 1,612 pronouns that entity-mentions leaves unresolved, the entity a model reads them as referring to (238), or why none (a statement or event, an entity not listed, unclear); no human check |
| [hebrew-commentary-terms](https://huggingface.co/datasets/bcv-commons/hebrew-commentary-terms) | v0.2 | CC BY-SA 4.0 | What the classical Hebrew commentators say about words and psalms, in their own Hebrew terms, on MACULA word keys: 24,761 statements from fixed formulas (Metzudat Zion, Radak, Meiri, Ibn Ezra, Rashi, Malbim), including 9,666 citations of other verses, with the sages' word lists |
| [hebrew-commentary-terms-model](https://huggingface.co/datasets/bcv-commons/hebrew-commentary-terms-model) | v0.2 | CC BY-SA 4.0 | The same commentators' openings on all 150 psalms (with Midrash Tehillim from v0.2) read by a model (kind, voice, occasion, turn), terms copied from the text; no human check |

## 6. Vector tables (`-similar`)

| Dataset | Latest | Licence | What it is |
|---|---|---|---|
| [clauses-similar](https://huggingface.co/datasets/bcv-commons/clauses-similar) | v0.1 | CC BY-SA 4.0 | Per clause, the 10 most similar clauses of the same text (Tanakh; Greek NT) outside its own verse |
| [tanakh-nt-clauses-similar](https://huggingface.co/datasets/bcv-commons/tanakh-nt-clauses-similar) | v0.1 | CC BY-SA 4.0 | Per Tanakh clause, the 10 most similar Greek NT clauses |

How they are made: [vector-store.md](vector-store.md).

## 7. Alignments and target languages (built by anaf, formerly lexeme-aligner)

These connect the Hebrew and Greek keys above to translations. They carry no running text of any translation.

| Dataset | Latest | Licence | What it is |
|---|---|---|---|
| [lexeme-alignments](https://huggingface.co/datasets/bcv-commons/lexeme-alignments) | untagged | CC0 | Per language: target word forms and the lexemes they render, with counts and confidence |
| [part-alignments](https://huggingface.co/datasets/bcv-commons/part-alignments) | untagged | CC BY 4.0 | Per edition and book, verse by verse: every Greek and Hebrew word part linked to the words of the translation (positions only); 2,392 editions, 17 of them still on whole words. [-extra](https://huggingface.co/datasets/bcv-commons/part-alignments-extra) and [-meta](https://huggingface.co/datasets/bcv-commons/part-alignments-meta) are optional layers |
| [compact-alignments](https://huggingface.co/datasets/bcv-commons/compact-alignments) | untagged | CC0 | Per edition and book, verse by verse: which Hebrew/Greek content word aligned to which target token (positions only); [-extra](https://huggingface.co/datasets/bcv-commons/compact-alignments-extra) and [-meta](https://huggingface.co/datasets/bcv-commons/compact-alignments-meta) are optional layers. **Frozen since 2026-11-23, replaced by part-alignments**, which has a script to write this format |
| [alignments-by-id](https://huggingface.co/datasets/bcv-commons/alignments-by-id) | v1.2 | CC0 | NT translations aligned to MACULA Greek word ids |
| [alignments-tr](https://huggingface.co/datasets/bcv-commons/alignments-tr) | untagged | CC0 | Translations made from the Textus Receptus, aligned to its words |
| [aligned-mwe](https://huggingface.co/datasets/bcv-commons/aligned-mwe) | untagged | CC0 | Lexemes rendered by a multi-word phrase |
| [full-alignments-llm](https://huggingface.co/datasets/bcv-commons/full-alignments-llm) | v1.4 | CC0 | Every word of a verse aligned, function words included, checked by a model |
| [full-alignments-manual](https://huggingface.co/datasets/bcv-commons/full-alignments-manual) / [-sa](https://huggingface.co/datasets/bcv-commons/full-alignments-manual-sa) | v1.1 / untagged | CC BY 4.0 / CC BY-SA 4.0 | Full alignments made by people (gold) |
| [alignment-conventions](https://huggingface.co/datasets/bcv-commons/alignment-conventions) | untagged | CC BY 4.0 | Per-language rules given to the model that checks alignments |
| [cross-lingual-span-profile](https://huggingface.co/datasets/bcv-commons/cross-lingual-span-profile) | untagged | CC0 | Per lexeme, whether languages tend to need one word or a phrase for it |
| [constituent-order-profile](https://huggingface.co/datasets/bcv-commons/constituent-order-profile) | untagged | CC0 | Per language, how it reorders Hebrew clause constituents |
| [target-morphology](https://huggingface.co/datasets/bcv-commons/target-morphology) | untagged | CC0 | Learned prefixes, suffixes and stems per language |
| [split-engine](https://huggingface.co/datasets/bcv-commons/split-engine) | v1.0.0 | MIT | The program that splits a written word into its parts from a language's bundle of facts; one file, no dependencies |
| [bantu-noun-classes](https://huggingface.co/datasets/bcv-commons/bantu-noun-classes) | untagged | CC0 / CC BY 4.0 by file | The noun classes that 122 Bible editions in 102 Bantu languages show: agreement forms, nouns and how each noun is cut |
| [target-stopwords](https://huggingface.co/datasets/bcv-commons/target-stopwords) | untagged | CC0 | Induced function-word lists per language |
| [gram-struct](https://huggingface.co/datasets/bcv-commons/gram-struct) | untagged | per partition | Per language, grammar facts fused from the aligner's sources, split by licence |
| [language-analysis](https://huggingface.co/datasets/bcv-commons/language-analysis) | untagged | CC0 | What the bsb-add-books drafting projects learned about each target language |

## Licences in short

CC0 and CC BY 4.0 need attribution at most; CC BY-SA 4.0 (most of the grammar layers, because of share-alike sources such as GLAUx
and unfoldingWord) passes share-alike on to what is built from it; CC BY-NC-SA appears only on the retired `senses-attested-bhsa`.
Where a dataset has a CC BY part beside a CC BY-SA one (passage-facts `data-cc-by/`, full-alignments-manual), the card
says which files are which.

# How much a word carries: the method of the profile and of the indices of synthesis

Method 1, 2026-12-23 (parts A and B); method 2, 2026-12-24 (part C: what changes where a table has field 98). Written apart from any program, so that a table made by another hand can be checked against the method and not only against its maker. Numbers are field numbers and table numbers of the registry (`numbers/fields.tsv`, `numbers/numbers.tsv`; names in `numbers/names.en.tsv`); nothing here depends on a name in any language.

Part A is the method, free of any one language. Part B says what the maker of a text's tables must put on record. Where a step needs a judgement and not a count it is marked **J**; those are the places where two makers can differ.

## Part A: the method

### A1. What is counted
- A **row** is a row of a text's `words` table.
- A **written word** is one row with field 40 = 1 (the stem), with the rows of field 40 = 2 directly before it and the rows of field 40 = 3 directly after it, in the order of field 1. In a text without field 40 every row is a written word. A written word with no stem, or with two, is a fault of the table: the method stops.
- A **part** is a row of a written word; the stem is one of the parts. **J1**: where a written word is cut into rows is the choice of whoever made the text's table.
- The word's class (8), language (5) and pronoun kind (70) are its stem's.

### A2. The fields that count
- The fields counted are 11, 12, 13, 14, 15, 16, 17, 18, 19, 20 and 41, the same list for every word class. Which of them a class has is not laid down: it is what the text's table gives. Fields that are not said in a word's own form do not count (6, 9, 10 and every other).
- A row **carries** a field when its value there is not 0. The value 0 means that the table does not say; it is never a value of the language. **J2**: a table may leave a value unwritten (the positive degree is 0 in every text so far), and then it is not carried.
- A field is **marked** when it is carried and its value is not the plain one. The plain values are listed in `numbers/plain.tsv` (field, value): 11: 3; 12: 1; 13: 1; 14: 1; 16: 1; 17: 1; 19: 1; 20: 1 and 25. Fields 15, 18 and 41 have no plain value. **J3**: the list is a convention (the value a language most often leaves without a piece of its own), not a finding about any one text. The count with plain values (carried) fits a text that writes every value into the form; the count without them (marked) fits a text that writes only the other values; both are stored, so that two texts are compared on the same count.

### A3. The counts of one written word W
- f(W): the pairs (row of W, field of A2) that are carried.
- s(W): the same over the stem alone.
- m(W), sm(W): f(W) and s(W) over marked pairs only.
- p(W): the rows of W.

A field counts in the same way whether the word chooses its value or not: the gender of a noun, which is the dictionary word's own and never chosen, is counted like the number, which is. (It is one reason why a noun stands near 3 in Greek and Hebrew; a text of a language without gender has one field less to carry there.)

A word that stands beside W as a written word of its own (an article, a preposition) is not counted in W: it is a word of its own class and is counted there. The profile names it (A6).

### A4. The rows of `summary`
A row's key is fields 71, 5, 8, 42, 70. Every written word is counted in:
1. the row of its class (42 = 0, 70 = 0);
2. the row of its class and form group, if its form group is not 0. The form group (42) of a word of class 20: 2 if field 17 is 6 or field 41 is 10 or 11; else 3 if field 17 is 5 or field 41 is 8 or 9; else 1 if field 17 or field 41 is not 0; else 0. Of every other class 0;
3. the row of its class and pronoun kind, if its class is 12 and field 70 is not 0;
4. the row of **any word** (8 = 0, 42 = 0, 70 = 0): every written word of that language in the text.

A row's counts: 45 = the written words; 55 = the sum of f; 56 = the greatest f; 57 = the sum of p; 58 = the greatest p; 88 = the sum of s; 89 = the sum of m; 90 = the sum of sm. Field 96 is the text whose word classes the row's classes are: in a text with classes of its own, its own text (A7 for the others).

What belongs to the class and what attaches to a word whatever its class are told apart on every row: 88 is the stems' share; the parts that attach are 57 − 45, and the fields they bring 55 − 88 (marked: 89 − 90). On the row of any word these are the figures of what attaches to a word of the language as such.

### A5. The indices
Each is one count over another, of a thousand, as a whole number: floor((2000 × a + b) / (2 × b)), which rounds a half up; 0 where b is 0.

| Field | Index | a over b | What it tells |
|---|---|---|---|
| 91 | fields per word | 55 / 45 | how much is said in a word |
| 92 | parts per word | 57 / 45 | in how many pieces it is said |
| 93 | fields per part | 55 / 57 | how much is fused into one piece |
| 94 | marked fields per word | 89 / 45 | as 91, plain values left out |
| 95 | marked fields per part | 89 / 57 | as 93, plain values left out |

The three of 91, 92 and 93 are read together: much in long words (91 and 92 high), much by small attached words (92 high, 93 low), much by fusing (93 high). An index over other counts of a row (the stems alone: 88 / 45) is made by the same formula.

### A6. The profile: how a field is carried, and whose it is
One row of `profile` for each way a written word of a row of A4 carries something (key of A4, then 43 the class of what carries it or 0 for the stem, 44 the field or 0 for the part itself, 47 how, 51 the place). 45 is the words of the key's row, 46 those that carry it.
1. A field of the stem (43 = 0): how 4 if the field is 20, else how 6. The table does not tell where in the form, nor whether fused with others: place 0.
2. A part that is not the stem (how 1), with its class in 43 and its place (field 40) in 51, and one more row for each field of A2 it carries.
3. An article that the word's group has (a group with field 28 not 0, of a class under 200, whose head is this word) though no row of class 40 hangs on the head and the head is not of class 40: how 7, class 40, place 2. Only in a text with groups.
4. A word beside (how 5): a written word of class 40, 50, 51 or 52 that hangs on this word by relation 3, 7, 8 or 9 and is not the same written word; with its class, its place (2 before, 3 after, by field 1) and one more row for each field it carries.

**The word a word hangs on.** In a text with field 76 on its rows: the row named there, with the role and relation of fields 84 and 85 (where the table has no 84 and 85: 9 and 10); 0 in 76 is the top of a sentence. In a text with groups and no field 76: go up from the word through the groups it leads (the group in field 3 whose field 22 is the word, then that group's field 3, and so on); the word hangs on the head (22) of the first group it does not lead, by the role (9) and relation (10) of the last group it leads, or its own if it leads none.

**Whose a stem's field is** (field 48, with the counts in `agreement`). A pair is a word and the word it hangs on, both carrying the field; a pair of field 13 with the value 4 on either side is no pair. Pairs are counted from both ends: side 1, the word is the one that hangs; side 2, the word is the one hung on (only when it is its written word's stem). For each key of A4, field, side, role and relation: 52 the pairs, 53 those with the same value, 59 the pairs that would have the same value by chance (the sum over the values of: pairs with the value on this side × pairs with it on the other side / pairs; rounded). Read for copying are side 1 with relation 2 or 3, and side 2 with role 2. A field is copied (48 = 2) where, of at least 100 such pairs, 2 × (53 − 59) ≥ 52 − 59; the row gives the way with the most pairs, its role (49, side 2) or relation (50, side 1). It is the word's own (48 = 1) where there are 100 pairs and no such way; 0 with fewer pairs. **J4**: the 100 pairs and the half-way line are a convention.

### A7. A text without word classes of its own
A translation has no word classes: only the class of the source word a word is tied to is known. Its tables are made by the same steps with these readings:
- the class (8) of a written word is the class of the source row that its stem's field 60 names; field 96 on the summary row is that source row's text (the stem's field 73); the form group and pronoun kind are read from that source row in the same way;
- a written word whose stem's field 60 is 0 has class 91, and field 96 = 0;
- so a row of class 20 means "the words tied to a verb of the source", and the key of a row is fields 71, 96, 5, 8, 42, 70;
- the language (field 5) of a translation's rows is a number from 1000 on, local to the file (one translation: 1000 throughout), with the language's code (ISO 639-3) and the edition named in the file's `build.json`, as for field 71. A translation's language gets no number in table 1;
- the fields of A2 are the translation's own, as its table gives them, never the source word's;
- **set a translation beside a source text on the marked indices (94, 95), not on 91 and 93.** A translation's table knows a value only where a piece says it: what no piece marks is 0 there, not the plain value. So what a translation carries is already near what a source text marks, and its 91 beside a source's 91 would make every translation look poorer than it is.

**J5**: where a word leans on two source rows (60 and 61) the first decides its class; which of two is put first is the choice of whoever made the ties.

### A8. The order of the steps
1. Sort the rows by field 1; cut them into written words (A1).
2. For each written word: its key (A4), its counts (A3), what it carries (A6, 1 and 2).
3. For each group: the article of A6, 3.
4. For each stem: the word it hangs on; what stands beside (A6, 4); the pairs.
5. Sum over the rows of A4; make the indices (A5); decide whose (A6).
6. Where a file holds more than one text (field 71), each text is taken by itself.

### A9. What is left out, and why
- Words beside a word are not in its counts (A3): otherwise an article written apart would be counted twice, once as a word and once in its noun.
- What a word says by its place in the clause, by its choice of dictionary word, or by tone is not counted: the tables do not hold it.
- A field the table leaves at 0 (J2).

## Part B: the record of a text

Whoever makes a text's tables says, in the release's `build.json` under "profile record":
1. the number of the method (1; or 2, where part C is used);
2. the program and its commit;
3. the tree: which table of words and groups, at which version;
4. the fields counted and the plain values, as used (they are the method's; said again so that a change shows);
5. each choice the method leaves open, as taken for the text: J1 (what a part is), J2 (values the table does not write), J3 (if another list than the method's was used: not allowed under this method's number), J4 (as the method), J5 (a translation only), and how the word classes and the heads were come by (a source's analysis, a rule, a model);
6. the figures that came out: the summary rows of any word, of class 10 and of class 20 for each text and language.

With the record, the tree at its version and this method, another hand gets the same tables; where it does not, the difference is in a J.

## Part C: method 2, for a text whose rows may lie inside each other

In a text with field 98 a row need not be a piece of the word cut off from the others: a row over the whole word and a row for its ending can stand side by side, two rows can say the same letters, and a row's place may not be known. Method 2 is method 1 with the steps below in place of A1 and A3 (p) and with additions to A4 and A5. A text without field 98 has the same figures under both methods.

### C1. The written word and its stem
- A **written word** is the rows that share field 98. A written word without any row is counted too: it has class 91 and carries no field.
- Its **stem** (for the key of A4 and A7) is the row over the whole word that names a source word in field 60; of several the one with the greatest sureness (64), then the smaller id in 60. If there is none, the row with 97 = 4 or 5 that names a source word, chosen in the same way. If there is none either, the word has class 91. (This settles J5 for such a text.)

- A word judged to have no word of its own in the source (field 107 not 0) has class 91. It has a row, so it is not in 104.
- **J7**: where the writing joins words (field 110: a hyphen, the Hebrew maqaf), the record says whether a joined run is counted as one written word or as several. The maqaf joins whole words: several. An edition that writes endings with a hyphen joins the pieces of one word: count the run as one, or its words come out with too few parts and the text with too many words.

### C2. Which rows carry a field
A row with field 97 = 1, 2, 3 or 4: a piece of the word says the value (or its absence does), even where the place is not known (4). A row with 97 = 5 does **not** carry: the word stands for a source word that has the value, and nobody has yet seen that the word says it. A value said by two rows of one word is counted for each, as in A3.

### C3. The parts of a word
Take the rows with 97 = 1 or 2.
1. A **piece** is a pair of first and last letter (100, 101); rows with the same pair are one piece.
2. A piece whose letters are exactly those of smaller pieces inside it, taken together, is no part of its own.
3. The parts are the pieces left, and one more if any letter of the word lies in no piece at all (one, in however many stretches those letters stand: a stem around a piece in its middle is one stem).

| Rows of the word | Parts |
|---|---|
| whole word; ending | 2 |
| only the ending | 2 |
| whole word; a piece in the middle | 2 |
| only the piece in the middle | 2 |
| whole word; a tone mark on one letter | 2 |
| whole word; two pieces that fill it | 2 |
| whole word; two endings; the two endings together | 3 |
| only a row with 97 = 3 | 1 |

It is a least number: a stretch in which more could be found counts as one. The stretches between all borders are not used, because they cut a stem in two around a piece in its middle or a mark on one of its letters.

### C4. Words whose parts are not known
- 103 = the words with a row of 97 = 4 or 5 (or 0, not said); 104 = the words without any row. No word is in both.
- 57 and 58 are taken over the other words only; so are 105 (as 55) and 106 (as 89). 45, 55, 56, 88, 89 and 90 stay over all words.

### C5. The indices
| Field | a over b |
|---|---|
| 91, 94 | 55 / 45, 89 / 45, as before |
| 92 | 57 / (45 − 103 − 104) |
| 93, 95 | 105 / 57, 106 / 57 |

So both sides of an index are counts over the same words, and each index can be made again from its row.
**An index is set to 0 (not given) on a row where 103 + 104 is more than a tenth of 45**, all five of them. The words left out are not like the others: they are those with the most in them, or those nobody has reached yet. The counts stay, and 55 and 89 are then the least that is said. **J6**: the tenth is a convention.

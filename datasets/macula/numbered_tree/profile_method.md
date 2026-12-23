# How much a word carries: the method of the profile and of the indices of synthesis

Method 1, 2026-12-23. Written apart from any program, so that a table made by another hand can be checked against the method and not only against its maker. Numbers are field numbers and table numbers of the registry (`numbers/fields.tsv`, `numbers/numbers.tsv`; names in `numbers/names.en.tsv`); nothing here depends on a name in any language.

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
1. the number of the method (this is 1);
2. the program and its commit;
3. the tree: which table of words and groups, at which version;
4. the fields counted and the plain values, as used (they are the method's; said again so that a change shows);
5. each choice the method leaves open, as taken for the text: J1 (what a part is), J2 (values the table does not write), J3 (if another list than the method's was used: not allowed under this method's number), J4 (as the method), J5 (a translation only), and how the word classes and the heads were come by (a source's analysis, a rule, a model);
6. the figures that came out: the summary rows of any word, of class 10 and of class 20 for each text and language.

With the record, the tree at its version and this method, another hand gets the same tables; where it does not, the difference is in a J.

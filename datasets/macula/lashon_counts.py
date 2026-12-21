"""How many a referent is (one, two, three, a few, many), for lashon's request of 2026-12-21, on the Greek tables of geza's lashon
delivery of 2026-12-15 (part1/grc: constituents, clauses; ids as there).

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.lashon_counts --delivery DIR --out DIR

Reads MACULA Greek (macula-spine.db: lemma, class, number, case, person; refs: `referent` of pronouns, `subjref` of verbs) and its
trees (trees-macula.db: the node a word stands under, `wtype` proper). Writes grc/constituent_counts.parquet, grc/clause_counts.parquet,
grc/we_kind.parquet (inclusive-we v0.2, votes of translations: a file of its own, counted without the Tagalog edition's vote).
README.md and SHA256SUMS are written by hand / sha256sum. No Greek word is written.

count on a constituent, from its head word, by the first basis that gives one:
  negative     the head is οὐδείς / μηδείς (no one): 0
  numeral      a cardinal number word that stands under the same node as the head (δύο μαθητάς), or numbers joined there
               (ἑκατὸν πεντήκοντα τρεῖς = 153); not a number in a dependent phrase (εἷς τῶν δώδεκα gives 1, from εἷς); where the
               head is a genitive beside a number word in another case (ἐξ ὑμῶν εἷς), that number; numbers joined by ἤ give a range
               (δυσὶν ἢ τρισίν: 2-3)
  group        the head is itself a number word with the article (οἱ δώδεκα, οἱ ἕνδεκα)
  quantifier   ὀλίγος few; πολύς, πλείων, πλεῖστος many; ἀμφότεροι 2 (under the head's node, as numerals; on a plural head only:
               πολλὴ εἰρήνη is "much", one referent; not a neuter quantifier alone as an adverbial: πολλὰ παρεκάλεσα)
               numeral, group and quantifier are not used where the constituent joins words with καί / τε (οἱ ἕνδεκα καὶ πάντες οἱ λοιποί)
  coordination the constituent holds only names (wtype proper), articles and καί / τε, its head one of the names: the number of
               names (2 or more); not καί after an article (Σαῦλος, ὁ καὶ Παῦλος: also called)
  tracked      a plural pronoun whose MACULA referents are 2 or more words, each singular (the count of them), or one word
               whose own constituent has a count; count_from = the referents' word ids; not where ἤ stands between referents
               close together (ἀδελφὸς ἢ ἀδελφή)
  collective   a singular head of a closed list of nouns for a crowd or a people (ὄχλος, πλῆθος, λαός, στρατιά, ἔθνος, δῆμος): many
  singular     the head is grammatically singular: 1
A plural with none of these stays empty. Number words above 3 are given as the number itself ("12"); few / many only from the
quantifiers and collectives. clause counts: the subject constituent's count, or where the subject is only in the verb's ending,
the verb's (singular: 1; plural: its `subjref` referents as for `tracked`); the first object constituent's count.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
NUMBERS = {"εἷς": 1, "δύο": 2, "τρεῖς": 3, "τέσσαρες": 4, "πέντε": 5, "ἕξ": 6, "ἑπτά": 7, "ὀκτώ": 8, "ἐννέα": 9, "δέκα": 10, "ἕνδεκα": 11,
           "δώδεκα": 12, "δεκατέσσαρες": 14, "δεκαπέντε": 15, "δεκαοκτώ": 18, "εἴκοσι": 20, "τριάκοντα": 30, "τεσσεράκοντα": 40,
           "πεντήκοντα": 50, "ἑξήκοντα": 60, "ἑβδομήκοντα": 70, "ὀγδοήκοντα": 80, "ἐνενήκοντα": 90, "ἑκατόν": 100, "διακόσιοι": 200,
           "τριακόσιοι": 300, "τετρακόσιοι": 400, "πεντακόσιοι": 500, "ἑξακόσιοι": 600, "χίλιοι": 1000, "δισχίλιοι": 2000,
           "τρισχίλιοι": 3000, "τετρακισχίλιοι": 4000, "πεντακισχίλιοι": 5000, "ἑπτακισχίλιοι": 7000, "μύριοι": 10000}
QUANT = {"ὀλίγος": "few", "πολύς": "many", "πλείων": "many", "πλεῖστος": "many", "ἀμφότεροι": "2"}
COLLECTIVE = {"ὄχλος", "πλῆθος", "λαός", "στρατιά", "ἔθνος", "δῆμος"}
NEGATIVE = {"οὐδείς", "μηδείς"}                                      # no one: 0
OR = "ἤ"
JOIN = {"καί", "τε"}
WITHOUT = "tgl_ulb"                                                  # a sealed language of lashon's votes in inclusive-we: left out
NOMINAL = {"noun", "pron", "adj", "num", "det"}


def value(n: int) -> str:
    return str(n)


def bare(x):
    return x.split(":", 1)[1] if x else None


class Greek:
    def __init__(self):
        sp = sqlite3.connect(HERE / "macula-spine.db")
        self.w = {k: dict(lemma=l, cls=c, number=n, case=cs, person=p, gender=gd) for k, l, c, n, cs, p, gd in
                  sp.execute("select key,lemma,class,number,case_,person,gender from macula_words where lang='grc'")}
        self.refs = collections.defaultdict(list)
        for s, t, k in sp.execute("select src_key,tgt_key,kind from refs where kind in ('referent','subjref')"):
            if s in self.w:
                self.refs[(s, k)].append(t)
        tr = sqlite3.connect(HERE / "trees-macula.db")
        self.parent, self.wtype, self.seq = {}, {}, {}
        for seq, key, par, wt in tr.execute("select seq,key,parent,wtype from words where corpus='grc'"):
            self.parent[key], self.wtype[key], self.seq[key] = par, wt, seq
        self.by_seq = {s: k for k, s in self.seq.items()}
        self.node_parent = dict(tr.execute("select id,parent from nodes where corpus='grc'"))
        kids = collections.defaultdict(list)
        for k, p in self.parent.items():
            kids[p].append(k)
        self.node_words = kids

    def span(self, first: str, last: str) -> list[str]:
        a, b = self.seq.get(first), self.seq.get(last)
        return [self.by_seq[s] for s in range(a, b + 1) if s in self.by_seq] if a and b else []

    def under_head(self, head: str, k: str) -> bool:
        """k stands under the head's own node, or under a node of number words only whose parent is the head's node"""
        hp, kp = self.parent.get(head), self.parent.get(k)
        if kp == hp:
            return True
        if self.node_parent.get(kp) == hp and all(self.w[x]["lemma"] in NUMBERS for x in self.node_words[kp] if x in self.w):
            return True
        return False


def direct(g: Greek, head: str, words: list[str], role: str | None = None) -> tuple[str, str] | None:
    h = g.w.get(head)
    if not h:
        return None
    if h["lemma"] in NEGATIVE:                                        # οὐδείς, μηδείς: no one
        return "0", "negative"
    if any(g.w[k]["lemma"] == OR for k in words):                     # δυσὶν ἢ τρισίν: two or three; εἴκοσι πέντε ἢ τριάκοντα: 25-30
        runs, cur = [], 0
        for k in words:
            if g.w[k]["lemma"] in NUMBERS:
                cur += NUMBERS[g.w[k]["lemma"]]
            elif g.w[k]["lemma"] == OR and cur:
                runs.append(cur)
                cur = 0
        runs += [cur] if cur else []
        if len(runs) >= 2:
            lo, hi = min(runs), max(runs)
            return (value(lo) if lo == hi else f"{lo}-{hi}"), "numeral"
    joined = any(g.w[k]["lemma"] in JOIN for k in words)          # "the eleven and all the others": the number is not the whole
    nums = [k for k in words if g.w[k]["lemma"] in NUMBERS and (k == head or g.under_head(head, k))]
    if nums and not joined:
        n = sum(NUMBERS[g.w[k]["lemma"]] for k in nums)
        art = any(g.w[k]["cls"] == "det" and g.parent.get(k) == g.parent.get(head) for k in words)
        return value(n), ("group" if h["lemma"] in NUMBERS and art and n >= 2 else "numeral")
    part = [k for k in words if g.w[k]["lemma"] in NUMBERS and g.w[k]["case"] != h["case"]]
    if h["case"] == "genitive" and part and not joined:              # ἐξ ὑμῶν εἷς: the head is the partitive, the referent the number
        return value(sum(NUMBERS[g.w[k]["lemma"]] for k in part)), "numeral"
    qs = [k for k in words if g.w[k]["lemma"] in QUANT and (k == head or g.under_head(head, k))]
    if qs and role == "adv" and words == [head] and h["gender"] == "neuter" and h["lemma"] != "ἀμφότεροι":
        # πολλὰ παρεκάλεσα: a neuter quantifier standing alone as an adverbial is an adverb ("greatly"), no referent
        qs = []
    if qs and not joined and (h["number"] == "plural" or g.w[qs[0]]["lemma"] == "ἀμφότεροι"):   # πολλὴ εἰρήνη is much, not many
        return QUANT[g.w[qs[0]]["lemma"]], "quantifier"
    names = [k for k in words if g.wtype.get(k) == "proper"]
    if len(names) >= 2 and head in names and all(k in names or g.w[k]["cls"] == "det" or g.w[k]["lemma"] in JOIN for k in words) \
            and len({g.w[k]["case"] for k in names}) == 1 and any(g.w[k]["lemma"] in JOIN for k in words) \
            and not any(g.w[k]["lemma"] in JOIN and i and g.w[words[i - 1]]["cls"] == "det" for i, k in enumerate(words)):
        # Σαῦλος, ὁ καὶ Παῦλος: "who is also called", one man
        return value(len(names)), "coordination"
    return None


def counts(g: Greek, cons: list[dict], clauses: list[dict]) -> tuple[list[dict], list[dict]]:
    """cons, clauses: the feature pack's Greek tables (source_feature_pack.greek_route: `n1904:` ids, `cl:grc:` clause keys) -> one count
    row per constituent and one per clause"""
    of_word = {}                                                    # word -> constituent index (heads first, then spans)
    for i, r in enumerate(cons):
        if r["role"] != "v":
            for k in g.span(bare(r["first"]), bare(r["last"])):
                of_word.setdefault(k, i)
    for i, r in enumerate(cons):
        if r["role"] != "v" and r["head"]:
            of_word[bare(r["head"])] = i
    out = [dict(clause=r["clause"], ord=r["ord"], head=r["head"], count=None, count_basis=None, count_from=None) for r in cons]
    for i, r in enumerate(cons):                                    # pass 1: what the phrase itself says
        if r["role"] == "v" or not r["head"]:
            continue
        head = bare(r["head"])
        d = direct(g, head, g.span(bare(r["first"]), bare(r["last"])), r["role"])
        if d:
            out[i]["count"], out[i]["count_basis"] = d

    def tracked(src: str, kind: str) -> tuple[str, str] | None:
        ts = [t for t in dict.fromkeys(g.refs.get((src, kind), [])) if t in g.w and g.w[t]["cls"] in NOMINAL]
        if not ts:
            return None
        order = sorted(g.seq[t] for t in ts)
        between = [g.by_seq.get(q) for a, b in zip(order, order[1:]) if b - a <= 4 for q in range(a + 1, b)]
        if any(k and g.w.get(k, {}).get("lemma") == OR for k in between):           # ἀδελφὸς ἢ ἀδελφή: one or the other, not two
            return None
        if len(ts) >= 2 and all(g.w[t]["number"] == "singular" for t in ts):     # a plural among them (Κορίνθιοι) leaves it open
            return value(len(ts)), " ".join("n1904:" + t for t in ts)
        if len(ts) == 1:
            t = ts[0]
            if g.w[t]["lemma"] in NUMBERS:
                return value(NUMBERS[g.w[t]["lemma"]]), "n1904:" + t
            j = of_word.get(t)
            if j is not None and out[j]["count"] and out[j]["count_basis"] != "singular":
                return out[j]["count"], out[j]["head"]
        return None

    for _ in range(3):                                              # pass 2: plural pronouns followed to their referents (chains)
        for i, r in enumerate(cons):
            if r["role"] == "v" or not r["head"] or out[i]["count"]:
                continue
            head = bare(r["head"])
            if g.w.get(head, {}).get("number") == "plural" and g.w[head]["cls"] == "pron":
                t = tracked(head, "referent")
                if t:
                    out[i]["count"], out[i]["count_basis"], out[i]["count_from"] = t[0], "tracked", t[1]
    for i, r in enumerate(cons):                                    # pass 3: collectives and singulars
        if r["role"] == "v" or not r["head"] or out[i]["count"]:
            continue
        h = g.w.get(bare(r["head"]))
        if h and h["number"] == "singular":
            out[i]["count"], out[i]["count_basis"] = ("many", "collective") if h["lemma"] in COLLECTIVE else ("1", "singular")

    by_clause = collections.defaultdict(list)
    for i, r in enumerate(cons):
        by_clause[r["clause"]].append(i)
    crow = []
    for cl in clauses:
        ix = by_clause.get(cl["clause"], [])
        row = dict(clause=cl["clause"], subject_count=None, subject_count_basis=None, subject_count_from=None,
                   object_count=None, object_count_basis=None, object_count_from=None)
        s = next((i for i in ix if cons[i]["role"] == "s"), None)
        o = next((i for i in ix if cons[i]["role"] == "o"), None)
        v = next((i for i in ix if cons[i]["role"] == "v"), None)
        if s is not None:
            row["subject_count"], row["subject_count_basis"], row["subject_count_from"] = out[s]["count"], out[s]["count_basis"], out[s]["count_from"]
        elif v is not None and cons[v]["head"]:
            vh = bare(cons[v]["head"])
            num = g.w.get(vh, {}).get("number")
            if num == "singular" and g.w[vh]["person"]:
                row["subject_count"], row["subject_count_basis"] = "1", "singular"
            elif num == "plural":
                t = tracked(vh, "subjref")
                if t:
                    row["subject_count"], row["subject_count_basis"], row["subject_count_from"] = t[0], "tracked", t[1]
        if o is not None:
            row["object_count"], row["object_count_basis"], row["object_count_from"] = out[o]["count"], out[o]["count_basis"], out[o]["count_from"]
        crow.append(row)

    return out, crow


def main() -> None:
    import pyarrow as pa
    import pyarrow.parquet as pq
    ap = argparse.ArgumentParser()
    ap.add_argument("--delivery", type=Path, required=True, help="the 2026-12-15 delivery's part1 folder")
    ap.add_argument("--inclusive-we", type=Path, required=True, help="inclusive-we v0.2 data/words.parquet (without.parquet beside it)")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if a.out.exists():
        raise SystemExit(f"{a.out} exists")
    cons = pq.read_table(a.delivery / "grc" / "constituents.parquet").to_pylist()
    clauses = pq.read_table(a.delivery / "grc" / "clauses.parquet").to_pylist()
    g = Greek()
    out, crow = counts(g, cons, clauses)
    heads = {bare(r["head"]): r for r in cons if r["head"]}
    folder = a.inclusive_we.parent
    without = {r["key"]: r for r in pq.read_table(folder / "without.parquet").to_pylist() if r["without"] == WITHOUT}
    we = []
    for r in pq.read_table(folder / "words.parquet").to_pylist():
        if r["lang"] != "grc" or r["key"] not in heads:
            continue
        r = without.get(r["key"], r)                                # the value counted without Tagalog's vote, where it voted
        c = heads[r["key"]]
        we.append(dict(clause=c["clause"], ord=c["ord"], head=c["head"], we_kind={"i": "incl", "e": "excl"}.get(r["value"]),
                       we_kind_basis=r["basis"], value=r["value"]))

    grc = a.out / "grc"
    grc.mkdir(parents=True)
    pq.write_table(pa.Table.from_pylist(out), grc / "constituent_counts.parquet")
    pq.write_table(pa.Table.from_pylist(crow), grc / "clause_counts.parquet")
    pq.write_table(pa.Table.from_pylist(we), grc / "we_kind.parquet")
    nonv = [o for o, r in zip(out, cons) if r["role"] != "v"]
    stats = dict(constituents=len(nonv), with_count=sum(1 for o in nonv if o["count"]),
                 by_basis=collections.Counter(o["count_basis"] for o in nonv if o["count"]),
                 by_count=collections.Counter(o["count"] for o in nonv if o["count"] and o["count_basis"] != "singular"),
                 plural_empty=sum(1 for o, r in zip(out, cons) if r["role"] != "v" and not o["count"]),
                 clauses=len(crow), subject_count=collections.Counter(r["subject_count_basis"] for r in crow),
                 object_count=collections.Counter(r["object_count_basis"] for r in crow if r["object_count_basis"]),
                 we_rows=len(we), we=collections.Counter(w["we_kind"] for w in we))
    print(stats)
    return stats


if __name__ == "__main__":
    main()

"""How many a referent is (one, two, three, a number, few, many) for the Hebrew Bible, on the constituents and clauses of
tanakh-clause-scheme (ids as there: `cl:hbo:` clauses, `wlc:` words). The Hebrew side of lashon's request of 2026-12-21; the Greek
side is lashon_counts.py, and the values and bases are the same where the languages allow.

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.tanakh_counts --out DIR

Reads MACULA Hebrew (macula-spine.db: lemma, Strong's number, class, number, state; refs `subjref` of verbs, `participantref` of
pronouns), its trees (trees-macula.db: the node a word part stands under, the nodes' rules, `wtype`), tanakh-clause-scheme
(constituents, clauses, added) and entity-mentions (which person, group or deity a word names). No Hebrew word is written.

count on a constituent, from its head word, by the first basis that gives one:
  negative     the subject of a clause negated by אַיִן, a singular common noun without article or suffix (אֵין אִישׁ): 0
  coordination the head stands in a phrase that joins parts with וְ: the sum of the parts, where each part has a number of its
               own (a number phrase, a person's name, a singular pronoun, a singular noun for a person); `many` where a part is a
               collective; empty where a part is an open plural, where אוֹ joins, or where the parts repeat one noun without numbers
               (אֱלֹהֵי אַבְרָהָם וֵאלֹהֵי יִצְחָק). Parts that are all the same noun with numbers give a `numeral`
               (מֵאָה שָׁנָה וְעֶשְׂרִים שָׁנָה וְשֶׁבַע שָׁנִים = 127)
  numeral      cardinal number words that MACULA's tree joins to the head as its number (NumpNP, NpNump, Nump2NP), read as one
               number: units, tens, teens, hundreds and thousands, with וְ inside (שְׁלֹשִׁים וּשְׁתַּיִם = 32; שֵׁשׁ מֵאוֹת אֶלֶף =
               600000); two unit words side by side are a range (שְׁנַיִם שְׁלֹשָׁה = 2-3). Not a number in another phrase
               (בֶּן מֵאָה שָׁנָה: the son is 1). Where the head is itself a number word (אֶחָד מֵהֶם), that number
  group        the head is a number word of 2 or more with the article or a pronoun suffix (הַשְּׁלֹשָׁה, שְׁנֵיהֶם)
  dual         a dual form that means two: nouns of time and measure (שְׁנָתַיִם, יוֹמַיִם, פַּעֲמַיִם, אַמָּתַיִם); a body pair (eyes, hands,
               feet, ears, knees ...) with a singular suffix (יָדָיו: 2). A body pair without one owner, and dual-looking words that
               are no pair (מׇתְנַיִם, מֹאזְנַיִם, שָׁמַיִם), stay empty
  quantifier   a plural head with רַב: many; with מְעַט or אֲחָדִים: few
  majesty      אֱלֹהִים, אֲדֹנָי, אָדוֹן in the plural where the entity layer says the word names God: 1
  tracked      a plural pronoun (also a suffix) whose MACULA referents are 2 or more words, each one person (their number), or one
               word that heads a constituent with a count; count_from = the referents' word ids
  collective   a singular head of a closed list of nouns for a people, a crowd, a herd (עַם, גּוֹי, קָהָל, עֵדָה, צֹאן ...); a
               singular people's name with the article (הַכְּנַעֲנִי); a singular word or a name that the entity layer says names a
               group (יִשְׂרָאֵל the people): many
  singular     the head is grammatically singular, or a name of one person or place: 1
A plural with none of these stays empty; so does a singular of a few nouns that mean one or many alike (בְּהֵמָה, זֶרַע, עֵץ), a name
the entity layer does not know, and כֹּל before an indefinite singular (כָּל־אִישׁ, every man).
clause counts: the subject constituent's count (empty where a singular subject stands with a plural verb), or where the subject is
only in the verb's ending, the verb's (singular: 1, or `many` where its subject word is a collective; plural: its `subjref`
referents as for `tracked`); the first object constituent's count.
"""
from __future__ import annotations

import argparse
import collections
import re
import sqlite3
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE / "data"
SCHEME = D / "releases-2026-12-02/tanakh-clause-scheme-v0.5/data"
ENTITIES = D / "releases-2026-12-14-voices/entity-mentions-v0.5/data"

# number words by Strong's number (MACULA's lemma beside it)
UNIT = {"0259": 1, "8147": 2, "7969": 3, "7969a": 3, "0702": 4, "2568": 5, "8337": 6, "7651": 7, "8083": 8, "8672": 9, "6249": 1,
        "2298": 1, "2297": 1, "8648": 2, "8532": 3, "0703": 4, "8353": 6, "7655": 7}            # אֶחָד ... תֵּשַׁע, עַשְׁתֵּי; Aramaic
TENS = {"6235": 10, "6236": 10, "6242": 20, "6243": 20, "7970": 30, "8533": 30, "0705": 40, "2572": 50, "8346": 60, "8361": 60,
        "7657": 70, "8084": 80, "8673": 90}
TEEN = {"6240"}                                                      # עָשָׂר, עֶשְׂרֵה after a unit
HUNDRED, THOUSAND, MYRIAD = {"3967", "3969"}, {"0505", "0506"}, {"7233", "7239", "7240"}
FOLD = {"7659", "0706"}                                              # שִׁבְעָתַיִם, אַרְבַּעְתָּיִם: -fold, no count
CARDINAL = set(UNIT) | set(TENS) | TEEN | HUNDRED | THOUSAND | MYRIAD | FOLD
ONE = {"0259", "2298", "2297"}

nfd = lambda s: unicodedata.normalize("NFD", s)                      # noqa: E731
L = lambda *xs: {nfd(x) for x in xs}                                 # noqa: E731
ALL = nfd("כֹּל")
MANY, FEW = L("רַב"), L("מְעַט")
MAJESTY = L("אֱלֹהִים", "אֲדֹנָי", "אָדוֹן", "אָדֹון")
COLLECTIVE = L("עַם", "גּוֹי", "קָהָל", "עֵדָה", "הָמוֹן", "לְאֹם", "אֻמָּה", "צֹאן", "בָּקָר", "מִקְנֶה", "עֵדֶר",
               "טַף", "רֶכֶב", "שְׁאֵרִית", "פְּלֵיטָה", "גּוֹלָה", "עוֹף", "רֶמֶשׂ", "שֶׁרֶץ", "דָּגָה", "אַרְבֶּה", "עָרֹב")
EITHER = L("בְּהֵמָה", "חַיָּה", "זֶרַע", "עֵץ", "סוּס", "עֵשֶׂב", "פְּרִי", "אָדָם", "שְׁבִי", "יֶתֶר", "שְׁאָר", "מִשְׁפָּחָה", "שֵׁבֶט", "מַטֶּה", "צָבָא", "חַיִל", "רֹב", "דּוֹר")
PLURAL_ONLY = L("מַיִם", "שָׁמַיִם", "פָּנִים", "חַיִּים", "דָּם", "נְעוּרִים", "זְקֻנִים", "רַחֲמִים", "בְּתוּלִים")   # no few / many of these
EACH_OWN = L("לֵב", "לֵבָב", "נֶפֶשׁ", "יָד", "רֹאשׁ", "פֶּה", "עֹרֶף", "קוֹל", "עַיִן", "אֹזֶן", "לָשׁוֹן", "צַוָּאר", "בֶּטֶן", "רוּחַ", "שֵׁם", "דֶּרֶךְ",
             "חֶרֶב", "בַּיִת", "אֹהֶל", "מָקוֹם", "נַחֲלָה")              # לִבָּם: one each, of many
MAN, FATHER, HEAVEN, DATED = nfd("אִישׁ"), nfd("אָב"), nfd("שָׁמַיִם"), L("יוֹם", "שָׁנָה", "חֹדֶשׁ")
HOUSE = nfd("בַּיִת")
PERSON = L("אִישׁ", "אִשָּׁה", "בֵּן", "בַּת", "אָב", "אֵם", "אָח", "אָחוֹת", "עֶבֶד", "אָמָה", "שִׁפְחָה", "נַעַר", "נַעֲרָה", "יֶלֶד", "מֶלֶךְ",
           "מַלְכָּה", "כֹּהֵן", "נָבִיא", "חָתָן", "כַּלָּה", "חָם", "חָמוֹת", "חֹתֵן", "פִּילֶגֶשׁ", "דּוֹד", "אָדוֹן", "שַׂר", "מַלְאָךְ", "רֵעַ",
           "גְּבִירָה", "אַלְמָנָה", "זָקֵן")
FINITE = {"wayyiqtol", "qatal", "yiqtol", "weqatal", "imperative", "jussive", "cohortative"}
PARTICIPLE = {"participle active", "participle passive"}
UNTIL, OR = {"5704"}, {"0176", "0176a"}
ISRAEL, JACOB = "3478", "3290"
TORAH_FORMER = {"01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12"}
DUAL_TWO = L("שָׁנָה", "יוֹם", "פַּעַם", "אַמָּה", "סְאָה", "כִּכָּר", "שָׁבוּעַ", "דֶּלֶת", "חוֹמָה", "לוּחַ", "דֶּרֶךְ", "רַחֲמָה", "רִקְמָה", "חֹמֶר",
             "דְּלִי", "כֶּפֶל")
DUAL_BODY = L("עַיִן", "יָד", "רֶגֶל", "אֹזֶן", "שָׂפָה", "כַּף", "כָּנָף", "בֶּרֶךְ", "שַׁד", "קֶרֶן", "לְחִי", "חֹפֶן", "עַפְעַפִּים", "כָּתֵף", "דַּד",
              "שׁוֹק", "יָרֵךְ", "קַרְסֹל", "נַעַל", "רְגַל", "יַד", "נְחִירַיִם")
SKIP = {"cj", "prep", "art", "om", "rel", "ptcl", "ij", "adv"}
NOMINAL = {"noun", "pron", "adj", "num", "verb"}
ACCENTS = re.compile("[\u0591-\u05af\u05bd\u05bf\u05c0\u05c3\u05c6]")
DUAL_END = re.compile("[\u05b7\u05b8]\u05d9\u05b4\u05dd$")              # -ayim


def value(n: int) -> str:
    return str(n)


def bare(x):
    return x.split(":", 1)[1] if x else None


class Hebrew:
    def __init__(self):
        import pyarrow.parquet as pq
        sp = sqlite3.connect(HERE / "macula-spine.db")
        self.w = {k: dict(lemma=nfd(l or ""), strong=s, cls=c, number=n, state=st, person=p, text=t) for k, l, s, c, n, st, p, t in
                  sp.execute("select key,lemma,strong,class,number,state,person,text from macula_words where lang='hbo'")}
        self.refs = collections.defaultdict(list)
        for s, t, k in sp.execute("select src_key,tgt_key,kind from refs where kind in ('participantref','subjref')"):
            if s in self.w:
                self.refs[(s, k)].append(t)
        tr = sqlite3.connect(HERE / "trees-macula.db")
        self.parent, self.wtype, self.seq, self.sfx = {}, {}, {}, {}
        for seq, key, par, wt, sfx in tr.execute("select seq,key,parent,wtype,sfx from words where corpus='hbo'"):
            self.parent[key], self.wtype[key], self.seq[key], self.sfx[key] = par, wt, seq, sfx
        self.by_seq = {s: k for k, s in self.seq.items()}
        self.node = {i: dict(parent=p, rule=r or "", cls=c, lo=lo, hi=hi) for i, p, r, c, lo, hi in
                     tr.execute("select id,parent,rule,cls,lo,hi from nodes where corpus='hbo'")}
        kids = collections.defaultdict(list)                         # node -> [(first seq, "w" | "n", id)]
        for k, p in self.parent.items():
            kids[p].append((self.seq[k], "w", k))
        for i, n in self.node.items():
            kids[n["parent"]].append((n["lo"], "n", i))
        self.kids = {p: sorted(v) for p, v in kids.items()}
        self.parts = collections.defaultdict(list)                   # word id (11 digits) -> its parts
        for k in sorted(self.seq, key=self.seq.get):
            self.parts[k[:11]].append(k)
        types = {r["entity"]: r["type"] for r in pq.read_table(ENTITIES / "entities.parquet", columns=["entity", "type"]).to_pylist()}
        self.ent = {}
        for r in pq.read_table(ENTITIES / "mentions.parquet").to_pylist():
            if r["lang"] == "hbo" and r["kind"] == "explicit":
                self.ent[r["key"]] = (r["entity"], types.get(r["entity"]))
        god = collections.Counter(self.ent[k][0] for k, x in self.w.items() if x["strong"] == "3068" and k in self.ent)
        self.god = god.most_common(1)[0][0] if god else None

    # words and nodes
    def span(self, first: str, last: str) -> list[str]:
        a, b = self.seq.get(self.parts[first][0]) if self.parts.get(first) else None, self.seq.get(self.parts[last][-1]) if self.parts.get(last) else None
        return [self.by_seq[s] for s in range(a, b + 1) if s in self.by_seq] if a and b else []

    def node_words(self, n: int) -> list[str]:
        x = self.node[n]
        return [self.by_seq[s] for s in range(x["lo"], x["hi"] + 1) if s in self.by_seq]

    def head_part(self, word: str) -> str | None:
        """the part of a word that carries it: the first that is no prefix (וְ, בְּ, הַ)"""
        ps = self.parts.get(word, [])
        k = next((k for k in ps if self.w[k]["cls"] not in SKIP), ps[-1] if ps else None)
        if k and self.w[k]["cls"] == "verb" and self.wtype.get(k) in FINITE and self.suffix(k):
            return self.suffix(k)                                     # יְבַלְּעֵם as an object: the suffix is the referent
        return k

    def cardinal(self, k: str) -> bool:
        return self.w[k]["cls"] == "num" and self.w[k]["strong"] in CARDINAL and self.wtype.get(k) in ("cardinal number", "common")

    def prev(self, k: str) -> str | None:
        return self.by_seq.get(self.seq[k] - 1)

    def suffix(self, k: str) -> str | None:
        """the pronoun suffix on this part, if any"""
        n = self.by_seq.get(self.seq[k] + 1)
        return n if n and n[:11] == k[:11] and self.w[n]["cls"] == "pron" and self.wtype.get(n) == "pronominal" else None

    def article(self, k: str) -> bool:
        p = self.prev(k)
        return bool(p and p[:11] == k[:11] and self.w[p]["cls"] == "art")

    def number_group(self, k: str) -> tuple[list[str], int | None]:
        """the number words that make one number with k, and the node that number stands under"""
        top, par = None, self.parent.get(k)
        while par in self.node and (self.node[par]["cls"] == "nump" or self.node[par]["rule"] == "DetNump"):
            top, par = par, self.node[par]["parent"]
        ks = [x for x in self.node_words(top) if self.cardinal(x)] if top is not None else [k]
        return ks, par

    def counted(self, k: str) -> str | None:
        """the noun a number word counts: the first noun of the phrase that MACULA's tree puts beside the number"""
        ks, par = self.number_group(k)
        if par not in self.node or self.node[par]["rule"] not in ("NumpNP", "NpNump", "Nump2NP"):
            return None
        b = self.prev(min(ks, key=self.seq.get))
        if b and self.w[b]["cls"] == "noun" and self.w[b]["state"] == "construct" and self.w[b]["number"] == "singular":
            return None                                               # שְׁנַת עֶשְׂרִים: year twenty
        c = next((x for x in self.node_words(par) if x not in ks and self.w[x]["cls"] in ("noun", "adj", "pron") and not self.cardinal(x)
                  and self.wtype.get(x) != "pronominal"), None)
        if c and self.w[c]["lemma"] in DATED and self.w[c]["number"] == "singular":
            first, after = min(ks, key=self.seq.get), self.by_seq.get(self.seq[c] + 1)
            a2 = self.by_seq.get(self.seq[c] + 2)
            if (b and self.w[b]["cls"] == "prep" and b[:11] == first[:11]) or \
                    (after and a2 and self.w[after]["cls"] == "prep" and self.w[a2]["lemma"] in DATED):
                return None                                           # בְּשִׁבְעָה־עָשָׂר יוֹם לַחֹדֶשׁ: the seventeenth day
        return c

    def number(self, ks: list[str]):
        """the number that the number words ks (in text order) spell, a range `2-3`, or None"""
        total = cur = 0
        prev = None                                                   # (kind, value) of the number word before
        for k in ks:
            s, num = self.w[k]["strong"], self.w[k]["number"]
            p = self.prev(k)
            waw = bool(p and self.w[p]["cls"] == "cj")
            if s in FOLD or (s in ONE and num == "plural"):
                return None
            if s in UNIT:
                v = UNIT[s]
                if prev and prev[0] == "unit" and not waw:           # שְׁנַיִם שְׁלֹשָׁה
                    lo, hi = sorted((prev[1], v))
                    return (value(lo) if lo == hi else f"{lo}-{hi}") if len(ks) == 2 else None
                cur += v
                prev = ("unit", v)
            elif s in TENS:
                if num == "plural" and TENS[s] == 10:                # עֲשָׂרֹת, tens
                    return None
                cur += TENS[s]
                prev = ("tens", TENS[s])
            elif s in TEEN:
                cur += 10
                prev = ("tens", 10)
            elif s in HUNDRED:
                if num == "plural":
                    if not (prev and prev[0] == "unit" and not waw):
                        return None
                    cur += prev[1] * 100 - prev[1]
                else:
                    cur += 200 if num == "dual" else 100
                prev = ("hundred", 0)
            else:
                unit = 1000 if s in THOUSAND else 10000
                dual = num == "dual" or bool(DUAL_END.search(ACCENTS.sub("", unicodedata.normalize("NFC", self.w[k]["text"] or ""))))
                if dual:
                    total += 2 * unit
                elif cur and not waw:
                    total += cur * unit
                    cur = 0
                elif num == "plural":
                    return None
                else:
                    total += unit
                prev = ("big", 0)
        n = total + cur
        return value(n) if n else None

    # counts
    def person_like(self, k: str) -> bool:
        x = self.w[k]
        e = self.ent.get(k)
        if e:
            return e[1] in ("person", "deity")
        if x["cls"] == "pron":
            return x["number"] == "singular"
        return x["cls"] == "noun" and x["number"] == "singular" and x["lemma"] in PERSON and \
            bool(self.article(k) or self.suffix(k) or x["state"] == "construct")     # אִשְׁתּוֹ, not אִישׁ ... וְאִשָּׁה (each)

    def simple(self, head: str, words: list[str]):
        """(count, basis) of one phrase from its head part, coordination aside"""
        h = self.w.get(head)
        if not h:
            return None
        if self.cardinal(head):                                       # the head is a number word
            ks, _ = self.number_group(head)
            n = self.number(ks)
            if n is None:
                return ("few", "quantifier") if h["strong"] in ONE and h["number"] == "plural" else None
            grp = n.isdigit() and int(n) >= 2 and (self.article(ks[0]) or self.suffix(ks[-1]))
            return n, "group" if grp else "numeral"
        if h["lemma"] == ALL:                                         # כֹּל: what it is all of
            rest = [k for k in words if self.seq[k] > self.seq[head]]
            e = next((k for k in rest if self.w[k]["cls"] in ("noun", "adj", "pron", "num") and self.wtype.get(k) != "pronominal"), None)
            if not e:
                return None
            r = self.simple(e, rest)
            if r and r[1] == "majesty":
                return None                                           # כָּל־אֱלֹהֵי
            if r and r[1] == "singular" and not (self.article(e) or self.suffix(e) or self.wtype.get(e) == "proper"
                                                 or self.w[e]["state"] == "construct"):
                return None                                           # כָּל־אִישׁ: every man
            return r
        ks = []
        for k in words:
            if self.cardinal(k) and k not in ks and self.counted(k) == head:
                ks += [x for x in self.number_group(k)[0] if x not in ks]
        if ks:
            ks.sort(key=self.seq.get)
            n = self.number(ks)
            if n:
                return n, "numeral"
            if all(self.w[k]["strong"] in ONE and self.w[k]["number"] == "plural" for k in ks):
                return "few", "quantifier"                            # יָמִים אֲחָדִים
            return None
        if h["cls"] == "noun" and h["number"] == "dual":
            if h["lemma"] in DUAL_TWO and DUAL_END.search(ACCENTS.sub("", unicodedata.normalize("NFC", h["text"] or ""))):
                return "2", "dual"                                    # שְׁנָתַיִם; not the construct שְׁנֵי (years of)
            sf = self.suffix(head)
            if h["lemma"] in DUAL_BODY and sf and self.w[sf]["number"] == "singular":
                return "2", "dual"
            return None
        e = self.ent.get(head)
        if h["number"] in ("plural", "dual"):
            nxt = next((k for k in words if self.seq[k] > self.seq[head] and self.w[k]["cls"] in ("noun", "adj")), None)
            sf = self.suffix(head)
            own_god = nxt and (self.w[nxt]["lemma"] in (FATHER, HEAVEN) or self.w[nxt]["strong"] in (ISRAEL, JACOB)
                               or (self.ent.get(nxt) and self.ent[nxt][1] == "person"))
            others = any(self.w[k]["cls"] == "adj" and self.w[k]["number"] == "plural" for k in words if k != head) \
                or (h["state"] == "construct" and not sf and not own_god) \
                or bool(sf and self.w[sf]["person"] == "third" and self.w[sf]["number"] == "plural")   # אֱלֹהֵיהֶם: often the nations' gods
            if h["lemma"] in MAJESTY and e and e[0] == self.god and not others:   # not אֱלֹהִים אֲחֵרִים, אֱלֹהֵי הָעַמִּים
                return "1", "majesty"
            if h["cls"] in ("noun", "adj") and h["lemma"] not in PLURAL_ONLY:
                own = [k for k in words if self.parent.get(k) == self.parent.get(head) or self.node.get(self.parent.get(k), {}).get("parent") ==
                       self.parent.get(head) or self.parent.get(k) == self.node.get(self.parent.get(head), {}).get("parent")]
                if any(self.w[k]["lemma"] in MANY and self.w[k]["cls"] == "adj" and self.w[k]["number"] == "plural" for k in own):
                    return "many", "quantifier"
                if any(self.w[k]["lemma"] in FEW for k in own):
                    return "few", "quantifier"
            return None
        if h["cls"] == "pron":
            return ("1", "singular") if h["number"] == "singular" else None
        if h["cls"] not in ("noun", "adj", "verb"):
            return None
        wt = self.wtype.get(head)
        if e and e[1] == "group":
            return "many", "collective"
        if wt == "proper":
            if h["strong"] == ISRAEL:                                 # the man in Genesis, the people after it
                return ("1", "singular") if head[:2] == "01" else ("many", "collective")
            if h["strong"] == JACOB and head[:2] not in TORAH_FORMER:
                return None                                           # the prophets' and psalms' Jacob is mostly the people
            return ("1", "singular") if e and e[1] in ("person", "deity", "place") else None
        if h["number"] != "singular":
            return None
        if wt == "gentilic" and self.article(head) and not (e and e[1] == "person"):
            return "many", "collective"
        if h["lemma"] in COLLECTIVE:
            return "many", "collective"
        if h["lemma"] in EITHER:
            return None
        nx = next((k for k in words if self.seq[k] > self.seq[head] and self.w[k]["cls"] == "noun"), None)
        if h["lemma"] == MAN and h["state"] == "construct" and nx and self.wtype.get(nx) == "proper":
            return "many", "collective"                               # אִישׁ יִשְׂרָאֵל, אִישׁ יָבֵישׁ: the men of
        sf = self.suffix(head)
        if h["lemma"] in EACH_OWN and sf and self.w[sf]["number"] == "plural":
            return None                                               # לִבָּם, נַפְשָׁם
        if h["lemma"] == HOUSE and h["state"] == "construct":         # בֵּית דָּוִד, בֵּית יִשְׂרָאֵל: a family or a people
            nxt = next((k for k in words if self.seq[k] > self.seq[head] and self.w[k]["cls"] == "noun"), None)
            if nxt and self.wtype.get(nxt) == "proper" and not (self.ent.get(nxt) and self.ent[nxt][1] == "deity"):
                return None
        return "1", "singular"

    def first_head(self, words: list[str]) -> str | None:
        """the head of a phrase given only its words: the noun its first number counts, else its first noun, pronoun or number"""
        for k in words:
            if self.cardinal(k):
                c = self.counted(k)
                if c in words:
                    return c
        return next((k for k in words if self.w[k]["cls"] in ("noun", "pron", "adj") and self.wtype.get(k) != "pronominal"),
                    next((k for k in words if self.cardinal(k)), None))

    def joins(self, n: int) -> list | None:
        """the parts a phrase node joins with וְ (None where it joins none); [] where אוֹ joins"""
        x = self.node.get(n)
        if not x or x["cls"] not in ("np", "pp"):
            return None
        ks = self.kids.get(n, [])
        cj = [i for _, t, i in ks if t == "w" and self.w[i]["cls"] == "cj"]
        rest = [(t, i) for _, t, i in ks if not (t == "w" and self.w[i]["cls"] in ("cj", "art", "prep", "om"))]
        if not cj or len(rest) < 2:
            return None
        if any(t == "n" and (self.node[i]["cls"] == "cl" or self.node[i]["rule"].startswith("PrepCL")) for t, i in rest):
            return None                                               # joined clauses
        firsts = [self.node_words(i)[0] if t == "n" else i for t, i in rest]
        if any(self.w[i]["strong"] in OR for i in cj) or any(self.w[k]["strong"] in UNTIL for k in firsts):
            return []                                                 # אוֹ; מִנָּבִיא וְעַד־כֹּהֵן
        return rest

    def part_count(self, t: str, i):
        """(count, basis, head) of one joined part"""
        if t == "n":
            j = self.joins(i)
            if j is not None:
                return self.joined(j)
            words = self.node_words(i)
            if self.node[i]["rule"].endswith("Appos"):                # מֹשֶׁה עֶבֶד יְהוָה: the first member
                t0, i0 = next(((t2, i2) for _, t2, i2 in self.kids.get(i, [])), (None, None))
                if t0:
                    return self.part_count(t0, i0)
        else:
            words = [k for k in self.parts[i[:11]] if self.seq[k] >= self.seq[i]]
        head = self.first_head(words)
        r = self.simple(head, words) if head else None
        return (r[0], r[1], head) if r else (None, None, head)

    def joined(self, parts: list):
        if not parts:
            return None, None, None
        rs = [self.part_count(t, i) for t, i in parts]
        heads = [h for _, _, h in rs]
        if any(c is None for c, _, _ in rs):
            return None, None, heads[0]
        if any(c == "many" for c, _, _ in rs):
            return "many", "coordination", heads[0]
        if any(not c.isdigit() for c, _, _ in rs):
            return None, None, heads[0]
        lem = {self.w[h]["lemma"] for h in heads if h}
        if all(b == "numeral" for _, b, _ in rs) and len(lem) == 1:
            return value(sum(int(c) for c, _, _ in rs)), "numeral", heads[0]
        if any(self.cardinal(h) for h in heads) and not all(self.cardinal(h) for h in heads):
            return None, None, heads[0]                               # עַל־שְׁלֹשָׁה פִּשְׁעֵי ... וְעַל־אַרְבָּעָה
        if len(lem) < len(heads):                                     # one noun again and again, no numbers: one referent or unknown
            return None, None, heads[0]
        ents = [self.ent[h][0] for h in heads if h in self.ent]
        if len(set(ents)) < len(ents):
            return None, None, heads[0]
        for (c, b, h) in rs:
            if b in ("singular", "majesty") and not self.person_like(h):
                return None, None, heads[0]
        return value(sum(int(c) for c, _, _ in rs)), "coordination", heads[0]

    def direct(self, head: str, words: list[str]):
        """(count, basis) of a constituent, tracking aside; ("", "") where a join leaves it open (no singular either)"""
        lo, hi = self.seq[words[0]], self.seq[words[-1]]
        top, n = None, self.parent.get(head)
        while n in self.node and lo <= self.node[n]["lo"] and self.node[n]["hi"] <= hi:
            if self.joins(n) is not None:
                top = n
            n = self.node[n]["parent"]
        if top is not None:
            c, b, _ = self.joined(self.joins(top))
            return (c, b) if c else ("", "")
        return self.simple(head, words)


def counts(g: Hebrew, cons: list[dict], clauses: list[dict], added: list[dict]) -> tuple[list[dict], list[dict]]:
    """one count row per constituent and one per clause of tanakh-clause-scheme"""
    cl = {c["clause"]: c for c in clauses}
    head_of, of_part = {}, {}
    spans = []
    for i, r in enumerate(cons):
        h = g.head_part(bare(r["head"])) if r["head"] else None
        ws = g.span(bare(r["first"]), bare(r["last"])) if r["first"] else []
        head_of[i] = h
        spans.append(ws)
        if r["role"] != "v":
            for k in ws:
                of_part.setdefault(k, i)
    for i, r in enumerate(cons):
        if r["role"] != "v" and head_of[i]:
            of_part[head_of[i]] = i
    out = [dict(clause=r["clause"], ord=r["ord"], head=r["head"], count=None, count_basis=None, count_from=None) for r in cons]
    verb_of = {c["clause"]: next((k for k in g.parts.get(bare(c["pred"]) or "", []) if g.w[k]["cls"] == "verb"), None)
               for c in clauses if c["pred_kind"] == "v"}
    open_join = set()
    for i, r in enumerate(cons):                                    # pass 1: what the phrase itself says
        h = head_of[i]
        if r["role"] == "v" or not h or not spans[i] or r["class"] == "cl":
            continue
        x = g.w[h]
        neg = (cl.get(r["clause"]) or {}).get("negator") or ""
        if r["role"] == "s" and "0369" in neg and x["number"] == "singular" and not g.cardinal(h) \
                and ((x["cls"] == "noun" and g.wtype.get(h) == "common") or g.wtype.get(h) in PARTICIPLE) \
                and x["state"] != "construct" and not g.article(h) and not g.suffix(h):
            out[i]["count"], out[i]["count_basis"] = "0", "negative"
            continue
        d = g.direct(h, spans[i])
        if d == ("", ""):
            open_join.add(i)
        elif d and d[1] not in ("singular", "collective"):
            out[i]["count"], out[i]["count_basis"] = d
        elif d:
            v = verb_of.get(r["clause"])
            e = g.ent.get(h)
            if r["role"] == "s" and d == ("1", "singular") and v and g.wtype.get(h) == "proper" and e and e[1] == "place":
                continue                                              # וַתֶּחֱזַק מִצְרַיִם: the land or its people
            if not (r["role"] == "s" and d == ("1", "singular") and v and g.w[v]["number"] == "plural"):
                out[i]["_late"] = d                                   # a singular subject with a plural verb stays empty

    def tracked(src: str, kind: str):
        ts = [t for t in dict.fromkeys(g.refs.get((src, kind), [])) if t in g.w and t in g.seq and g.w[t]["cls"] in NOMINAL]
        if not ts or len(ts) < len(set(g.refs.get((src, kind), []))):
            return None                                               # a referent that is no word of the text: unknown
        if len(ts) >= 2:
            order = sorted(g.seq[t] for t in ts)
            between = [g.by_seq.get(q) for a, b in zip(order, order[1:]) if b - a <= 6 for q in range(a + 1, b)]
            if any(k and g.w[k]["strong"] in ("0176", "0176a") for k in between):
                return None
            ents = [g.ent[t][0] for t in ts if t in g.ent]
            if len(set(ents)) < len(ents) or len({g.w[t]["lemma"] for t in ts}) < len(ts) or any(g.w[t]["cls"] != "noun" for t in ts):
                return None
            rs = [g.simple(t, [k for k in g.parts[t[:11]] if g.seq[k] >= g.seq[t]]) for t in ts]
            ids = " ".join("wlc:" + t[:11] for t in ts)
            if any(r is None for r in rs):
                return None
            if any(r[0] == "many" for r in rs):                       # מֹשֶׁה and יִשְׂרָאֵל: many
                return "many", ids
            together = len({of_part.get(t) for t in ts}) == 1         # named side by side (צָפוֹן וְיָמִין), or each a person
            if all(r[0] == "1" for r in rs) and (together or all(g.person_like(t) for t in ts)):
                return value(len(ts)), ids
            return None
        t = ts[0]
        if g.cardinal(t):
            n = g.number(g.number_group(t)[0])
            return (n, "wlc:" + t[:11]) if n else None
        j = of_part.get(t)
        if j is not None and out[j]["count"] and out[j]["count_basis"] not in ("singular", "majesty", "negative") \
                and (head_of[j] == t or out[j]["count_basis"] == "coordination"):
            return out[j]["count"], out[j]["head"]
        return None

    for _ in range(3):                                              # pass 2: plural pronouns followed to their referents (chains)
        for i, r in enumerate(cons):
            h = head_of[i]
            if r["role"] == "v" or not h or out[i]["count"] or i in open_join:
                continue
            if g.w[h]["cls"] == "pron" and g.w[h]["number"] in ("plural", "dual"):
                t = tracked(h, "participantref")
                if t:
                    out[i]["count"], out[i]["count_basis"], out[i]["count_from"] = t[0], "tracked", t[1]
    for o in out:                                                   # pass 3: collectives and singulars
        d = o.pop("_late", None)
        if d and not o["count"]:
            o["count"], o["count_basis"] = d

    by_clause = collections.defaultdict(list)
    for i, r in enumerate(cons):
        by_clause[r["clause"]].append(i)
    ante = {}
    for a in added:
        if a["role"] == "s" and a["antecedent"]:
            ante[a["clause"]] = bare(a["antecedent"]).replace(".", "")
    crow = []
    for c in clauses:
        ix = by_clause.get(c["clause"], [])
        row = dict(clause=c["clause"], subject_count=None, subject_count_basis=None, subject_count_from=None,
                   object_count=None, object_count_basis=None, object_count_from=None)
        s = next((i for i in ix if cons[i]["role"] == "s"), None)
        o = next((i for i in ix if cons[i]["role"] == "o"), None)
        verb = verb_of.get(c["clause"])
        vnum = g.w[verb]["number"] if verb else ""
        if s is not None:
            if out[s]["count"] and not (out[s]["count"] == "1" and out[s]["count_basis"] == "singular" and vnum == "plural"):
                row["subject_count"], row["subject_count_basis"] = out[s]["count"], out[s]["count_basis"]
                row["subject_count_from"] = out[s]["count_from"] or out[s]["head"]
        elif verb and g.wtype.get(verb) not in ("infinitive construct", "infinitive absolute"):
            ts = [t for t in dict.fromkeys(g.refs.get((verb, "subjref"), [])) if t in g.w]
            if not ts and ante.get(c["clause"]) in g.w:
                ts = [ante[c["clause"]]]
            if vnum == "singular":
                j = of_part.get(ts[0]) if len(ts) == 1 else None
                if j is not None and head_of[j] == ts[0] and out[j]["count_basis"] == "collective":
                    row["subject_count"], row["subject_count_basis"], row["subject_count_from"] = "many", "tracked", out[j]["head"]
                elif len(ts) <= 1:
                    row["subject_count"], row["subject_count_basis"] = "1", "singular"
            elif vnum in ("plural", "dual"):
                g.refs[(verb, "_s")] = ts
                t = tracked(verb, "_s")
                if t:
                    row["subject_count"], row["subject_count_basis"], row["subject_count_from"] = t[0], "tracked", t[1]
        if o is not None and out[o]["count"]:
            row["object_count"], row["object_count_basis"] = out[o]["count"], out[o]["count_basis"]
            row["object_count_from"] = out[o]["count_from"] or out[o]["head"]
        crow.append(row)
    return out, crow


def load():
    import pyarrow.parquet as pq
    cons = pq.read_table(SCHEME / "constituents.parquet", columns=["clause", "ord", "role", "head", "first", "last", "class"]).to_pylist()
    clauses = pq.read_table(SCHEME / "clauses.parquet", columns=["clause", "book", "chapter", "verse", "pred", "pred_kind", "negator"]).to_pylist()
    added = pq.read_table(SCHEME / "added.parquet", columns=["clause", "role", "antecedent"]).to_pylist()
    return cons, clauses, added


def figures(cons, out, crow) -> dict:
    nonv = [o for o, r in zip(out, cons) if r["role"] != "v"]
    return dict(constituents=len(out), non_verb=len(nonv), with_count=sum(1 for o in nonv if o["count"]),
                by_basis=dict(collections.Counter(o["count_basis"] for o in nonv if o["count"]).most_common()),
                by_count=dict(collections.Counter(o["count"] for o in nonv if o["count"] and o["count_basis"] != "singular").most_common(12)),
                clauses=len(crow), subject=dict(collections.Counter(r["subject_count_basis"] for r in crow if r["subject_count"]).most_common()),
                object=dict(collections.Counter(r["object_count_basis"] for r in crow if r["object_count"]).most_common()))


def main() -> None:
    import pyarrow as pa
    import pyarrow.parquet as pq
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if a.out.exists():
        raise SystemExit(f"{a.out} exists")
    cons, clauses, added = load()
    g = Hebrew()
    out, crow = counts(g, cons, clauses, added)
    hbo = a.out / "hbo"
    hbo.mkdir(parents=True)
    pq.write_table(pa.Table.from_pylist(out), hbo / "constituent_counts.parquet")
    pq.write_table(pa.Table.from_pylist(crow), hbo / "clause_counts.parquet")
    print(figures(cons, out, crow))


if __name__ == "__main__":
    main()

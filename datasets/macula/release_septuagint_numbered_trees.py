"""Package the Septuagint as numbered words (text 3), first step of its numbered tree. Nothing is uploaded.

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.release_septuagint_numbered_trees --version v0.2 --out DIR --trees TREES --dictionary-before FILE [--before LAST] [--allow-dirty]

Source: GLAUx (KU Leuven, A. Keersmaekers; CC BY-SA 4.0), documents 0527-*, through our word stores (shoresh/lxx/data/lxx-glaux.db and
lxx-glaux-dan-theodotion.db: book, chapter, verse, place, class, the Greek New Testament's dictionary number where the word has one) and
GLAUx's own files (grammar, head, tie, sentence, and whether a sentence was analysed by hand or by machine).

The owner's decisions of 2026-12-23: a word's id is 3 + GLAUx's own id, never an id of our making, and a row says its place in fields
(book, chapter, verse, place in verse); all books are in, and the second Greek Daniel (Theodotion's) as a book of its own, DNT. The Septuagint keeps
its own numbering: Ezra and Nehemiah are one book, Esdras II (ESB, 23 chapters), as GLAUx has it (our store cuts it in two and counts Nehemiah from 1).

GLAUx draws its trees in its own way (a preposition leads its noun, a joining word leads what it joins), so its own head and tie are
fields 82 and 83. From v0.2 the head in the numbered trees' way is there too, by the rule of numbered_tree/glaux_heads.py: as a fact
(field 76, with 84 and 85) only for the kinds of case in which the rule gives MACULA's head for 9 words of 10 or more on GLAUx's New
Testament; for the other kinds in a field of its own (86). Field 87 says how the head was found, field 77 the kind's figure. No groups
but the sentences.

From v0.4 the numbers of the dictionary words the New Testament does not have are made and published here (septuagint_numbers.py), no longer in
shared-ids. FILE is dictionary_words.tsv as published last: shared-ids-v0.4/numbers for v0.4, after that the last release's own numbers folder.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import json
import re
import sqlite3
import subprocess
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from macula import release_guard, septuagint_numbers
from macula.build_shared_ids import tsv
from macula.numbered_tree import numbers as N
from macula.numbered_tree import glaux_heads as gh
from macula.numbered_tree import profile, registry
from macula.numbered_tree import tree as nt

ROOT = Path(__file__).resolve().parents[2]
LXX = ROOT / "shoresh" / "lxx" / "data"
CARD = Path(__file__).with_name("septuagint_numbered_trees_card.md")
TEXT = 3
SECOND_DANIEL = "DNT"                                       # Theodotion's Daniel, GLAUx 0527-057; DAN is the Old Greek, 0527-056, which MACULA's ties point to
FIELDS = ("id", "sentence", "parent", "position", "book", "chapter", "verse", "place in verse", "language", "lexeme", "sub", "source's number", "class",
          "person", "number", "gender", "case", "tense", "voice", "mood", "degree", "pronoun kind", "source's head", "source's tie", "basis",
          "hangs on", "role where it hangs", "relation where it hangs", "sure of a thousand", "rule's head, not settled", "how the head was found", "text")
GROUP_FIELDS = ("id", "parent", "class", "head", "first", "last", "basis", "text")
TIE_FIELDS = ("id", "leans on", "text of leans on", "basis", "text")
HOW = {"sure": 8, "order": 9, "neighbours": 10, "number": 11}       # table 29
LINKS = Path(__file__).with_name("lexeme-spine-macula.db")          # MACULA Hebrew's Greek form and number of each word part (CC BY 4.0)
BOOK = {code: n for n, (code, _) in N.BOOK.items()}
TIE = {code: n for n, (code, _) in N.SOURCE_TIE.items()}
CLASS = {"N": 10, "V": 20, "A": 30, "D": 31, "C": 51, "P": 50, "RA": 40, "RP": 12, "RD": 12, "RR": 12, "RI": 12, "RX": 12, "M": 13, "I": 53, "X": 52}
PRONOUN = {"RP": 1, "RD": 2, "RR": 3, "RI": 4, "RX": 5}
# GLAUx's nine letters: class, person, number, tense, mood, voice, gender, case, degree
TAG = {1: ("person", {"1": 1, "2": 2, "3": 3}), 2: ("number", {"s": 1, "p": 2, "d": 3}),
       3: ("tense", {"p": 1, "i": 2, "f": 3, "a": 4, "r": 5, "l": 6, "t": 7}), 4: ("mood", {"i": 1, "s": 2, "o": 3, "m": 4, "n": 5, "p": 6}),
       5: ("voice", {"a": 1, "m": 2, "p": 3, "e": 4}), 6: ("gender", {"m": 1, "f": 2, "n": 3, "c": 4}),
       7: ("case", {"n": 1, "g": 2, "d": 3, "a": 4, "v": 5}), 8: ("degree", {"c": 1, "s": 2})}
ANALYSIS = {"manual": 6, "auto": 7}                         # table 29: the source's analysis, made by hand / by machine
ATTR = re.compile(r'([\w:]+)="([^"]*)"')


def stores() -> dict:
    """{GLAUx word id: (book, chapter, verse, place, class of ours, pronoun kind, dictionary number or 0, written form)}"""
    out = {}
    for file, only, rename in (("lxx-glaux.db", None, {}), ("lxx-glaux-dan-theodotion.db", "DAN", {"DAN": SECOND_DANIEL})):
        db = sqlite3.connect(f"file:{LXX / file}?mode=ro", uri=True)
        q = "select glaux_id, book, chapter, verse, idx, pos, strong, lemma, surface from lxx_words" + (" where book = ?" if only else "")
        for i, book, ch, v, idx, pos, strong, lemma, surface in db.execute(q, (only,) if only else ()):
            if i in out:
                raise SystemExit(f"GLAUx id {i} twice in our stores")
            cls = CLASS[pos]
            if cls == 10 and lemma[:1].isupper():           # GLAUx writes a name's dictionary word with a capital
                cls = 11
            if book in ("EZR", "NEH"):                      # back to GLAUx's one book: Nehemiah is chapters 11 to 23 of Esdras II
                book, ch = "ESB", ch + (10 if book == "NEH" else 0)
            out[i] = (BOOK[rename.get(book, book)], ch, v, idx, cls, PRONOUN.get(pos, 0), strong or 0, surface)
    return out


def glaux(folder: Path, want: dict) -> tuple:
    """GLAUx's files: {word id: (tag, head, tie, sentence, place in the sentence)}, {sentence: analysis}, {token: head} for every token"""
    words, sentences, up = {}, {}, {}
    for f in sorted(folder.glob("0527-*.xml")):
        sent, place = None, 0
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                if "<sentence " in line:
                    a = dict(ATTR.findall(line))
                    sent, place = int(a["struct_id"]), 0
                    sentences[sent] = a.get("analysis") or ""
                elif "<word " in line:
                    a = dict(ATTR.findall(line))
                    i, h = int(a["id"]), int(a.get("head") or 0)
                    up[i] = h
                    if i in want:
                        place += 1
                        words[i] = (a.get("postag") or "", h, a.get("relation") or "", sent, place)
    return words, sentences, up


def ties(tanakh: set) -> tuple:
    """Which Septuagint word a word part of the Tanakh belongs with: MACULA Hebrew gives each part the Greek form it was aligned to, not the word's place;
    the form is placed in the Septuagint's verse as in the bridge dataset (bridge_corpus_lxx.place). Old Greek only (MACULA's forms are its),
    without Daniel 3:24-90. -> rows (Septuagint word, Tanakh part, 1, how, 3), figures"""
    from macula import bridge_corpus_lxx as bl, lxx_verses as lv, text_faults
    to_nt = bl.nt_numbers()
    greek_of, gverse = {}, collections.defaultdict(list)
    for r in sorted(bl.rows(LXX / "lxx-glaux.db", False), key=lambda r: (r["book"], r["chapter"], r["verse"], r["idx"])):
        greek_of[r["glaux_id"]] = (bl.plain(r["surface"]), [to_nt.get(x, x) for x in bl.numbers(r["strong"])])
        for e in lv.greek_keys(r["book"], r["chapter"], r["verse"]):
            gverse[e].append(r["glaux_id"])
    hverse = collections.defaultdict(list)
    spine = sqlite3.connect(f"file:{LINKS}?mode=ro", uri=True)
    for key, b, ch, v, form, gs in spine.execute("select key, book, chapter, verse, greek, greekstrong from spine_words where key < '40' order by key"):
        if int("1" + key) in tanakh:
            hverse[(b, ch, v)].append((int("1" + key), bl.plain(text_faults.macula_greek(form)), [to_nt.get(x, x) for x in bl.numbers(gs)]))
    how, rows = collections.Counter(), []
    for (b, ch, v), hw in hverse.items():
        n_form = sum(1 for w in hw if w[1])
        if not n_form:
            continue
        gw = list(dict.fromkeys(s for e in lv.hebrew_keys(b, ch, v) for s in gverse.get(e, ())))
        if not gw:
            how["not placed: the Septuagint has no such verse"] += n_form
            continue
        got = bl.place(hw, [greek_of[s] for s in gw])
        for key, (j, kind) in got.items():
            rows.append([int(f"{TEXT}{gw[j]}"), key, 1, HOW[kind], TEXT])
            how[kind] += 1
        how["not placed: neither the form nor its number is in the verse"] += n_form - len(got)
    fig = {"word parts of the Tanakh with a Greek form in MACULA Hebrew": sum(how.values()), "placed": len(rows),
           **{f"how: {k}": n for k, n in sorted(how.items(), key=lambda x: -x[1])}, "Septuagint words with a tie": len({r[0] for r in rows})}
    return sorted(rows), fig


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--trees", type=Path, required=True, help="bcv-commons/numbered-trees (the Tanakh's word parts)")
    ap.add_argument("--dictionary-before", type=Path, required=True, help="dictionary_words.tsv as published last: no number in it may change")
    ap.add_argument("--before", type=Path, help="the release before this one: no cell of it may change")
    ap.add_argument("--allow-dirty", action="store_true")
    a = ap.parse_args()
    release_guard.check(a)
    if a.out.exists():
        raise SystemExit(f"{a.out} exists")
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--", "datasets/macula", "shoresh/lxx"], cwd=ROOT, text=True).strip()
    if dirty and not a.allow_dirty:
        raise SystemExit(f"uncommitted changes:\n{dirty}")
    code = subprocess.check_output(["git", "log", "-1", "--format=%h"], cwd=ROOT, text=True).strip() + ("+uncommitted" if dirty else "")
    want = stores()
    words, sentences, up = glaux(LXX / "glaux", want)
    if set(words) != set(want):
        raise SystemExit(f"{len(set(want) - set(words))} words of our stores are not in GLAUx's files")
    fig, unknown = collections.Counter(), collections.Counter()
    # the dictionary number in the Greek tree's numbering: a number of our store that MACULA Greek has no word for is settled by the written form, as for the
    # old Greek file of numbered-trees (the store's number stays beside it, field 75)
    mended, mend_fig = nt.old_greek([(i, w[6], w[7]) for i, w in want.items() if w[6]], swapped=False)
    number = {i: (n, src) for i, n, src in mended}
    dictionary, theirs, dict_fig = septuagint_numbers.septuagint(a.dictionary_before)
    shared = {int(r["id"][1:]): r["number"] for r in theirs}
    if set(shared) - {i for i, w in want.items() if not w[6]}:
        raise SystemExit("septuagint_numbers numbers a Septuagint word that has a number here")
    number.update({i: (n, 0) for i, n in shared.items()})
    T = str(TEXT)
    wid = lambda i: int(T + str(i))                                                                     # noqa: E731
    rows, members, tops = [], collections.defaultdict(list), collections.defaultdict(list)
    for i in sorted(words, key=lambda i: (want[i][0], want[i][1], want[i][2], want[i][3])):
        book, ch, v, idx, cls, kind, _, _ = want[i]
        strong, given = number.get(i, (0, 0))
        tag, h, tie, sent, place = words[i]
        own = dict.fromkeys(("person", "number", "gender", "case", "tense", "voice", "mood", "degree"), 0)
        for k, (name, values) in TAG.items():
            c = tag[k:k + 1]
            if c and c != "-":
                own[name] = values.get(c, 0)
                unknown[name, c] += not own[name]
        seen = 0
        while h and h not in want and seen < 50:            # the source hangs it on a mark or on a word it supplies itself: the nearest word above
            h, seen = up.get(h, 0), seen + 1
        if seen and h in want:
            fig["words the source hangs on a mark or on a word it supplies: the nearest word above"] += 1
        if h not in want or h == i:
            h = 0
            fig["words at the top of their sentence (no head)"] += 1
        elif words[h][3] != sent:
            raise SystemExit(f"a head in another sentence at {i}")
        if tie not in TIE:
            unknown["tie", tie] += 1
        fig["words whose dictionary word the New Testament does not have: a number of its own"] += strong > 900000
        fig["words without a dictionary number"] += not strong
        basis = ANALYSIS.get(sentences[sent], 0)
        unknown["analysis", sentences[sent]] += not basis
        rows.append([wid(i), wid(sent), wid(sent), place, book, ch, v, idx, 3, strong, 0, given, cls, own["person"], own["number"], own["gender"], own["case"],
                     own["tense"], own["voice"], own["mood"], own["degree"], kind, wid(h) if h else 0, TIE.get(tie, 0), basis, TEXT])
        members[sent].append(wid(i))
        if not h:
            tops[sent].append(wid(i))
    if +unknown:
        raise SystemExit(f"values without a number: {dict(+unknown)}")
    groups = [[wid(s), 0, 300, tops[s][0] if len(tops[s]) == 1 else 0, ws[0], ws[-1], ANALYSIS[sentences[s]], TEXT] for s, ws in members.items()]
    ids = {r[0] for r in rows}
    if len(ids) != len(rows) or len({g[0] for g in groups}) != len(groups) or ids & {g[0] for g in groups}:
        raise SystemExit("ids are not unique")
    col = {f: n for n, f in enumerate(FIELDS)}
    if len({tuple(r[4:8]) for r in rows}) != len(rows):
        raise SystemExit("two words at one place (book, chapter, verse, place in verse)")
    head = {r[0]: r[col["source's head"]] for r in rows if r[col["source's head"]]}
    for i in head:                                          # every word leads up to a word without a head
        x, n = i, 0
        while x in head:
            x, n = head[x], n + 1
            if n > 1000:
                raise SystemExit(f"heads go round at {i}")
    # the head in the numbered trees' way (v0.2): written as a fact only for the kinds of case (how x GLAUx's tie) that reach the line on the New Testament
    tok, order, _ = gh.read(sorted((LXX / "glaux").glob("0527-*.xml")))
    turned = gh.turn(tok, order, is_word=lambda i: i in want)
    nt_m = gh.measure(a.trees)
    sure, role = gh.settled(nt_m["cells"]), gh.role_table(nt_m["roles"])
    line = round(1000 * gh.LINE)
    hfig, in_lxx, full = collections.Counter(), collections.Counter(), {}
    spread = {6: collections.Counter(), 7: collections.Counter()}       # Genesis: the kinds of case in sentences analysed by hand and by machine
    for r in rows:
        i = int(str(r[0])[1:])
        h, how = turned[i]
        rel = tok[i]["rel"]
        if h and tok[h]["sent"] != tok[i]["sent"]:
            raise SystemExit(f"the rule's head of {i} is in another sentence")
        s = sure.get((how, rel), 0)
        full[i] = h
        in_lxx[how, rel] += 1
        if r[col["book"]] == BOOK["GEN"]:
            spread[r[col["basis"]]][how, rel] += 1
        by = "by hand" if r[col["basis"]] == 6 else "by machine"
        hfig[f"words in a kind of case at the line or better, analysed {by}"] += s >= line
        got = role.get((how, rel, gh.word_kind(tok[i])))
        if s >= line:
            r84, r85 = (got[0], got[1]) if h and got and got[2] >= line else (0, 0)
            hfig["a head as a fact (field 76)"] += bool(h)
            hfig["a head as a fact, with role and relation (fields 84, 85)"] += bool(h and (r84 or r85))
            hfig["no head, in a settled kind of case (the top of a sentence)"] += not h
            new = [wid(h) if h else 0, r84, r85, s, 0, gh.HOW[how]]
        else:
            hfig["the rule's head, not settled (field 86)"] += bool(h)
            hfig["no head, in a kind of case that is not settled"] += not h
            hfig["in a kind of case too rare on the New Testament to be measured (field 77 is 0)"] += not s
            new = [0, 0, 0, s, wid(h) if h else 0, gh.HOW[how]]
        r[-1:-1] = new
    for i in full:                                          # the rule's heads, settled or not, never go round
        x, n = i, 0
        while full.get(x):
            x, n = full[x], n + 1
            if n > 1000:
                raise SystemExit(f"the rule's heads go round at {i}")
    nt_t = nt_m["totals"]
    nt_n = sum(nt_t[k] for k in ("same", "cut", "top", "other"))
    keep = [c for c, v in sure.items() if v >= line]
    nt_keep = sum(nt_m["cells"][c][0] for c in keep)
    gen = {k: sum(v.values()) for k, v in spread.items()}
    apart = sum(abs(spread[6][c] / gen[6] - spread[7][c] / gen[7]) for c in set(spread[6]) | set(spread[7])) / 2
    role_seen = role_given = role_same = 0
    for (how, rel, wk), c in nt_m["roles"].items():
        if sure.get((how, rel), 0) >= line:
            role_seen += sum(c.values())
            got = role.get((how, rel, wk))
            if got and got[2] >= line:
                role_given += sum(c.values())
                role_same += c[got[0], got[1]]
    head_rule = {
        "the line": gh.LINE, "least words in a kind of case": gh.LEAST,
        "on the New Testament": {"words": nt_n, "GLAUx's head as it stands is MACULA's": nt_t["GLAUx's head as it stands"], "the rule's head is MACULA's": nt_t["same"],
                                 "differ by the sentence cut or a word only one text has (counted apart)": nt_t["cut"],
                                 "one of the two has no head": nt_t["top"], "another head": nt_t["other"],
                                 "words in machine-analysed sentences, without the cut cases": nt_t.get("machine same", 0) + nt_t.get("machine top", 0) + nt_t.get("machine other", 0),
                                 "of the machine-analysed the rule's head is MACULA's": nt_t.get("machine same", 0),
                                 "words in the kinds of case at the line or better": nt_keep, "of the words in those kinds the rule's head is MACULA's": sum(nt_m["cells"][c][1] for c in keep),
                                 "words with a settled head that is MACULA's": role_seen, "of them given a role and relation": role_given,
                                 "of them the same role and relation as MACULA's": role_same},
        "in the Septuagint": dict(hfig),
        "Genesis, by hand against by machine": {"words in sentences analysed by hand": gen[6], "by machine": gen[7],
                                                "share of words in a kind of case at the line or better, by hand": round(sum(n for c, n in spread[6].items() if sure.get(c, 0) >= line) / gen[6], 4),
                                                "by machine ": round(sum(n for c, n in spread[7].items() if sure.get(c, 0) >= line) / gen[7], 4),
                                                "how far the two spreads over the kinds of case are apart (0 the same, 1 nothing shared)": round(apart, 4)},
        "kinds of case": [{"how": gh.HOW[how], "how, in words": how, "GLAUx's tie": rel, "words on the New Testament": nt_m["cells"].get((how, rel), [0, 0])[0],
                           "same head": nt_m["cells"].get((how, rel), [0, 0])[1], "of a thousand (field 77)": sure.get((how, rel), 0),
                           "settled": sure.get((how, rel), 0) >= line, "words in the Septuagint": n}
                          for (how, rel), n in sorted(in_lxx.items(), key=lambda x: -x[1])],
        "role and relation": [{"how": gh.HOW[how], "GLAUx's tie": rel, "class and case letter": wk, "role (84)": v[0], "relation (85)": v[1], "of a thousand": v[2]}
                              for (how, rel, wk), v in sorted(role.items(), key=lambda x: (gh.HOW[x[0][0]], x[0][1], x[0][2])) if v[2] >= line and sure.get((how, rel), 0) >= line]}
    if a.before:
        old, cols = pq.read_table(a.before / "words.parquet"), {str(registry.BY_NAME[f]): n for n, f in enumerate(FIELDS)}
        byid = {r[0]: r for r in rows}
        ids_old = old.column("1").to_pylist()
        if set(ids_old) != set(byid):
            raise SystemExit("not the words of the release before")
        for c in old.schema.names:
            if [byid[i][cols[c]] for i in ids_old] != old.column(c).to_pylist():
                raise SystemExit(f"field {c} of the release before is changed")
    tie_rows, tie_fig = ties(set(pq.read_table(a.trees / "tanakh" / "words.parquet", columns=["1"]).column(0).to_pylist()))
    if {r[0] for r in tie_rows} - ids:
        raise SystemExit("a tie to a word that is not in the words table")
    if len({r[1] for r in tie_rows}) != len(tie_rows):
        raise SystemExit("a word part of the Tanakh with two ties")
    a.out.mkdir(parents=True)
    for file, fields, table in (("words", FIELDS, rows), ("groups", GROUP_FIELDS, sorted(groups)), ("ties", TIE_FIELDS, tie_rows)):
        pq.write_table(pa.table({str(registry.BY_NAME[f]): pa.array([r[n] for r in table], pa.int64()) for n, f in enumerate(fields)}), a.out / f"{file}.parquet", compression="zstd")
    (a.out / "numbers").mkdir()
    registry.write_names(a.out / "numbers/names.en.tsv")
    tsv(a.out / "numbers/dictionary_words.tsv", dictionary)
    names = (a.out / "numbers/names.en.tsv").read_text()
    (a.out / "numbers/numbers.tsv").write_text("".join("\t".join(l.split("\t")[:3]) + "\n" for l in names.splitlines()))
    (a.out / "numbers/fields.tsv").write_text("field\ttable\n" + "".join(f"{k}\t{kind}\n" for k, (_, kind, _) in sorted(registry.FIELD.items())))
    books = collections.Counter(r[col["book"]] for r in rows)
    hand = sum(1 for r in rows if r[col["basis"]] == 6)
    figures = {"words": len(rows), "books": len(books), "sentences": len(groups), "sentences analysed by hand": sum(1 for g in groups if g[6] == 6),
               "words in sentences analysed by hand": hand, "words in sentences analysed by machine": len(rows) - hand,
               "sentences with one top word (their head)": sum(1 for g in groups if g[3]), **dict(fig),
               "words with a dictionary number of the Greek tree": sum(1 for r in rows if 0 < r[col["lexeme"]] < 900000), "dictionary numbers": mend_fig, "dictionary words the New Testament does not have": dict_fig, "ties": tie_fig, "head rule": head_rule,
               "words by book": {N.BOOK[b][0]: n for b, n in sorted(books.items())},
               "by class": dict(sorted(collections.Counter(r[col["class"]] for r in rows).items())),
               "by the source's tie": {N.SOURCE_TIE[t][0]: n for t, n in sorted(collections.Counter(r[col["source's tie"]] for r in rows).items())}}
    sums = lambda d, pat: hashlib.sha256("".join(hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.glob(pat))).encode()).hexdigest()   # noqa: E731
    # what each word class carries, and the indices of synthesis (v0.3): the program and method of numbered-trees; a word's head is its field 76
    prof = profile.build(a.out, a.out)
    profile.ship(a.out)
    record = {**profile.record(code, f"bcv-commons/septuagint-numbered-trees {a.version}, words.parquet and groups.parquet", {
        "J1 what a part is": "every row is a written word of one part (the table has no field 40)",
        "J2 values the table does not write": "the positive degree (field 18 is 0); fields 19, 20 and 41 are not of this language",
        "word classes, roles and heads": "GLAUx's analysis, by machine for 97 words of 100 (field 65 says which); the head of a word is its field 76, which is written only "
                                         "where the head rule is settled, with fields 84 and 85; the unsettled head of field 86 is not read, so `agreement` and `whose` rest on the settled heads alone"}),
              "figures": prof["summary rows of every word (class 0), nouns (10) and verbs (20)"]}
    build = {"dataset": "bcv-commons/septuagint-numbered-trees", "version": a.version, "built": datetime.date.today().isoformat(), "code": code, "text": TEXT,
             "inputs": {"GLAUx files 0527-*.xml (sha256 of their sha256s)": sums(LXX / "glaux", "0527-*.xml"),
                        "lxx-glaux.db": hashlib.sha256((LXX / "lxx-glaux.db").read_bytes()).hexdigest(),
                        "lxx-glaux-dan-theodotion.db": hashlib.sha256((LXX / "lxx-glaux-dan-theodotion.db").read_bytes()).hexdigest(),
                        "lexeme-spine-macula.db": hashlib.sha256(LINKS.read_bytes()).hexdigest(),
                        "numbered-trees": json.loads((a.trees / "build.json").read_text()).get("version", ""),
                        "dictionary_words.tsv published last": hashlib.sha256(a.dictionary_before.read_bytes()).hexdigest()},
             "figures": figures, "profile rows": {k: prof[k] for k in ("profile", "agreement", "summary")}, "profile record": record}
    (a.out / "build.json").write_text(json.dumps(build, indent=1, ensure_ascii=False) + "\n")
    card = CARD.read_text()
    marks = {"VERSION": a.version, "DATE": build["built"], "CODE": code, "W": len(rows), "BOOKS": len(books), "S": len(groups), "S_HAND": figures["sentences analysed by hand"],
             "W_HAND": hand, "W_AUTO": len(rows) - hand, "S_TOP": figures["sentences with one top word (their head)"],
             "W_TOP": fig["words at the top of their sentence (no head)"], "W_CLIMB": fig["words the source hangs on a mark or on a word it supplies: the nearest word above"],
             "W_NUM": sum(1 for r in rows if 0 < r[col["lexeme"]] < 900000), "W_OWN": fig["words whose dictionary word the New Testament does not have: a number of its own"],
             "L_OWN": len({r[col["lexeme"]] for r in rows if r[col["lexeme"]] > 900000}), "W_NONUM": fig["words without a dictionary number"],
             "W_FORM": mend_fig.get("not a word of the Greek tree: the number of the same form in the Greek New Testament", 0),
             "W_UNSETTLED": mend_fig.get("not a word of the Greek tree, and its form does not settle it: no number", 0),
             "T": len(tie_rows), "T_FORMS": tie_fig["word parts of the Tanakh with a Greek form in MACULA Hebrew"], "T_WORDS": tie_fig["Septuagint words with a tie"],
             "T_8": tie_fig.get("how: sure", 0), "T_9": tie_fig.get("how: order", 0), "T_10": tie_fig.get("how: neighbours", 0), "T_11": tie_fig.get("how: number", 0),
             "T_NOT": tie_fig["word parts of the Tanakh with a Greek form in MACULA Hebrew"] - len(tie_rows), "TFIELDS": " ".join(str(registry.BY_NAME[f]) for f in TIE_FIELDS),
             "H76": hfig["a head as a fact (field 76)"], "H8485": hfig["a head as a fact, with role and relation (fields 84, 85)"],
             "H86": hfig["the rule's head, not settled (field 86)"], "HTOP": hfig["no head, in a settled kind of case (the top of a sentence)"],
             "HNONE": hfig["no head, in a kind of case that is not settled"], "HRARE": hfig["in a kind of case too rare on the New Testament to be measured (field 77 is 0)"],
             "NT_N": nt_n, "NT_ASIS": f"{100 * nt_t[chr(71) + 'LAUx' + chr(39) + 's head as it stands'] / nt_n:.1f}", "NT_RULE": f"{100 * nt_t['same'] / nt_n:.1f}",
             "NT_CUT": nt_t["cut"], "NT_NOCUT": f"{100 * nt_t['same'] / (nt_n - nt_t['cut']):.1f}",
             "NT_KEEP": f"{100 * nt_keep / (nt_n - nt_t['cut']):.1f}", "NT_KEEP_SAME": f"{100 * sum(nt_m['cells'][c][1] for c in keep) / nt_keep:.1f}",
             "NT_MACH": head_rule["on the New Testament"]["words in machine-analysed sentences, without the cut cases"],
             "NT_MACH_SAME": f"{100 * nt_t.get('machine same', 0) / max(1, head_rule['on the New Testament']['words in machine-analysed sentences, without the cut cases']):.1f}",
             "ROLE_GIVEN": f"{100 * role_given / role_seen:.1f}", "ROLE_SAME": f"{100 * role_same / role_given:.1f}",
             "GEN_HAND": gen[6], "GEN_MACH": gen[7], "GEN_HAND_KEEP": f"{100 * head_rule['Genesis, by hand against by machine']['share of words in a kind of case at the line or better, by hand']:.1f}",
             "GEN_MACH_KEEP": f"{100 * head_rule['Genesis, by hand against by machine']['by machine ']:.1f}", "GEN_APART": f"{apart:.3f}",
             "KINDS": "\n".join(f"| {N.HEAD_FOUND[k['how']][0]} | {k[chr(71) + 'LAUx' + chr(39) + 's tie']} | {k['words on the New Testament']:,} | {k['of a thousand (field 77)'] / 10:.1f} % | "
                                f"{'76' if k['settled'] else '86'} | {k['words in the Septuagint']:,} |" for k in head_rule["kinds of case"] if k["words in the Septuagint"] >= 5000),
             "PROF": prof["profile"], "AGREE": prof["agreement"], "SUM": prof["summary"],
             **{name: f"{record['figures'][f'text {TEXT}, language 3, class {cls}'][str(f)] / 1000:.2f}"
                for name, cls, f in (("I91", 0, 91), ("I94", 0, 94), ("V91", 20, 91), ("N91", 10, 91))},
             "W_DNT": books[BOOK[SECOND_DANIEL]], "W_DAN": books[BOOK["DAN"]],
             "FIELDS": " ".join(str(registry.BY_NAME[f]) for f in FIELDS), "GFIELDS": " ".join(str(registry.BY_NAME[f]) for f in GROUP_FIELDS)}
    how = dict_fig["by number"]
    marks |= {"LXX_L": dict_fig["dictionary words"], "LXX_OWN": how["a number of its own"], "LXX_NT": how["MACULA Greek's own number (the same dictionary word, letter for letter)"],
              "LXX_TAKEN": how["a Greek word numbered here before"], "LXX_BROKEN": dict_fig["not made of Greek letters only, no number"]["dictionary words"],
              "LXX_BROKEN_W": dict_fig["not made of Greek letters only, no number"]["words"], "LXX_NAMES": dict_fig["names (written with a capital)"],
              "LXX_ONCE": dict_fig["dictionary words that stand once only"]}
    for k, v in marks.items():
        card = card.replace(f"@{k}@", f"{v:,}" if isinstance(v, int) else v)
    assert "@" not in card, [x for x in card.splitlines() if "@" in x][:3]
    (a.out / "README.md").write_text(card)
    files = sorted(p for p in a.out.rglob("*") if p.is_file())
    (a.out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(a.out)}\n" for p in files))
    print(json.dumps(figures, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

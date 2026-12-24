"""The ids of the numbered source trees on the units of the bridge corpus: feature `nid` (asked for by lashon, 2026-12-24).

word        the id of its row in `words` of the text's numbered tree: every word has one.
sentence, wordgroup
            the id of its row in `groups`: the same MACULA trees. MACULA wraps most Tanakh sentences in one more group of the same words, which the
            numbered tree merges into the sentence: that wordgroup has no nid.
clause      the id of the clause group (class 200; in the Hebrew New Testaments the clause) with exactly the same words.
phrase      the id of the outermost group with exactly the same words that is no clause, else of the outermost.
Every other unit, and a unit without such a group (a phrase of one word, a clause cut another way), has none. Inside one unit type no nid stands twice;
a clause and a wordgroup of the same words have the same one.

The feature is text: Context Fabric 0.5.7 stores whole numbers in 32 bits, and these ids have up to 17 digits. The build stops if a word or a sentence
has no id, if a wordgroup is no group of the tree, or if an id stands twice in one unit type.
"""
from __future__ import annotations

import collections
from pathlib import Path

LAYER = "numbered-ids"
TREES = {"tanakh": (1, "numbered-trees", "tanakh"), "greek_nt": (2, "numbered-trees", "greek-nt"), "septuagint": (3, "septuagint-numbered-trees", "."),
         "salkinson": (4, "hebrew-nt-numbered-trees-model", "salkinson"), "delitzsch": (5, "hebrew-nt-numbered-trees-model", "delitzsch")}
SENTENCE, CLAUSE = 300, 200                                             # group classes of the trees


def add_ids(c, folders: dict[str, Path], analysis: Path) -> None:
    import pyarrow.parquet as pq
    part = {}                                                           # Hebrew NT word part -> its number in the text
    for ed in ("heb_scg", "heb_mod"):
        for r in pq.read_table(analysis / ed / "words.parquet", columns=["book", "chapter", "verse", "i", "part", "part_id"]).to_pylist():
            if r["part_id"]:                                            # a verse number is no word
                part[f"{ed} {r['book']} {r['chapter']}:{r['verse']} {r['i']}.{r['part']}"] = r["part_id"].split(":")[1]
    text_of = {}
    for h, name in c.F["name"].items():
        for s in c.nodes["text"][h[1]]:
            text_of[s] = name
    nid = c.F["nid"]
    c.origin["nid"] = LAYER
    own = {"tanakh": c.F["mid"].get, "greek_nt": c.F["mid"].get, "septuagint": c.F["glx_id"].get, "salkinson": lambda s: part[c.F["hkey"][s]],
           "delitzsch": lambda s: part[c.F["hkey"][s]]}
    rows, up, cls = {}, {}, {}
    for name, (t, ds, sub) in TREES.items():
        w = pq.read_table(folders[ds] / sub / "words.parquet", columns=["1", "3"])
        rows[name] = dict(zip(w["1"].to_pylist(), w["3"].to_pylist()))
        g = pq.read_table(folders[ds] / sub / "groups.parquet", columns=["1", "3", "8"])
        up.update(zip(g["1"].to_pylist(), g["3"].to_pylist()))
        cls.update(zip(g["1"].to_pylist(), g["8"].to_pylist()))
    st = collections.Counter()
    of = {}
    for s in c.slot.values():
        name = text_of[s]
        i = int(f"{TREES[name][0]}{own[name](s)}")
        if i not in rows[name]:
            raise SystemExit(f"nid: word {s} of {name} has no row {i} in the numbered tree")
        of[s] = i
        nid[s] = str(i)
        st[f"word, {name}"] += 1

    members, depth = collections.defaultdict(list), {}
    for name in rows:
        for w, x in rows[name].items():
            while x:
                members[x].append(w)
                x = up[x]
    for x in up:
        d, y = 0, up[x]
        while y:
            d, y = d + 1, up[y]
        depth[x] = d
    on = collections.defaultdict(list)                                  # a set of words -> its groups, the outermost first
    for x, ws in members.items():
        on[frozenset(ws)].append(x)
    for xs in on.values():
        xs.sort(key=depth.get)

    parent = c.E["tr_parent"]

    def level(h) -> int:
        d = 0
        while h in parent:
            h = next(iter(parent[h]))
            d += 1
        return d

    same = collections.defaultdict(list)
    for typ in ("sentence", "wordgroup", "clause", "phrase"):
        for n, slots in enumerate(c.nodes[typ]):
            h, name = (typ, n), text_of[next(iter(slots))]
            k = frozenset(of[s] for s in slots)
            xs = on.get(k, [])
            if typ == "wordgroup":
                same[name, k].append(h)
                continue
            if typ == "sentence":
                xs = [x for x in xs if cls[x] == SENTENCE]
                if not xs:
                    raise SystemExit(f"nid: sentence {n} of {name} is no sentence of the numbered tree")
            elif typ == "clause":
                xs = [x for x in xs if cls[x] == CLAUSE or name in ("salkinson", "delitzsch")]
            else:
                xs = [x for x in xs if cls[x] != SENTENCE]
                xs = [x for x in xs if cls[x] != CLAUSE] or xs
            if xs:
                nid[h] = str(xs[0])
            st[f"{typ}, {name}" + ("" if xs else ": one word" if len(k) == 1 else ": no group on these words")] += 1
    for (name, k), hs in same.items():
        hs.sort(key=level)
        xs = [x for x in on.get(k, []) if cls[x] != SENTENCE]
        extra = len(hs) - len(xs)
        if extra > 0:                                                   # the wrapper the tree merges into the sentence is the outermost
            if extra > 1 or not any(cls[x] == SENTENCE for x in on.get(k, [])):
                raise SystemExit(f"nid: {len(hs)} wordgroups and {len(xs)} groups of the tree on the same words ({name})")
            st[f"wordgroup, {name}: the wrapper of its sentence"] += extra
            hs = hs[extra:]
        elif extra < 0:
            raise SystemExit(f"nid: {len(hs)} wordgroups and {len(xs)} groups of the tree on the same words ({name})")
        for h, x in zip(hs, xs):
            nid[h] = str(x)
            st[f"wordgroup, {name}"] += 1
    twice = [k for k, n in collections.Counter((h[0] if isinstance(h, tuple) else "word", v) for h, v in nid.items()).items() if n > 1]
    if twice:
        raise SystemExit(f"nid: {len(twice)} ids stand on two units of one type, such as {twice[:3]}")
    c.report["layers"]["numbered ids"] = dict(sorted(st.items()))

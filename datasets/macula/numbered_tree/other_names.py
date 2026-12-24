# SPDX-License-Identifier: MIT
"""The names Universal Dependencies and UniMorph use for our numbers, so that others can read the trees (lashon's request of 2026-12-24).

Tag names only; nothing of their documentation is copied. A number without a row has no name there. fit: 1 the same thing; 2 near: their name is wider,
narrower or drawn differently (the Greek aorist, a role in a tree that is not drawn as theirs), so do not turn it back into our number.
A name that starts with ~ below is near. Keys: ("field", 0, field) or ("value", table, value).
"""
from pathlib import Path

from . import registry

V = lambda t, names: {("value", t, k): n for k, n in names.items()}      # noqa: E731
UD = {
    **{("field", 0, k): n for k, n in {8: "UPOS", 11: "Person", 12: "Number", 13: "Gender", 14: "Case", 15: "~Tense", 16: "Voice", 17: "~Mood", 18: "Degree",
                                       19: "~Definite", 20: "~HebBinyan", 69: "~Polarity", 70: "PronType", 76: "~HEAD", 84: "~DEPREL", 85: "~DEPREL"}.items()},
    **V(2, {10: "NOUN", 11: "PROPN", 12: "PRON", 13: "NUM", 20: "~VERB", 30: "ADJ", 31: "ADV", 40: "DET", 50: "ADP", 51: "~CCONJ", 52: "PART", 53: "INTJ", 90: "X"}),
    **V(4, {1: "~root", 2: "~nsubj", 3: "~obj", 5: "~iobj", 6: "~root", 7: "~obl", 8: "~vocative"}),
    **V(5, {1: "~nmod", 2: "~amod", 3: "det", 4: "conj", 5: "appos", 7: "~cc", 8: "case", 9: "case", 10: "flat"}),
    **V(8, {1: "Person=1", 2: "Person=2", 3: "Person=3"}),
    **V(9, {1: "Number=Sing", 2: "Number=Plur", 3: "Number=Dual", 4: "Number=Tri", 5: "Number=Pauc"}),
    **V(10, {1: "Gender=Masc", 2: "Gender=Fem", 3: "Gender=Neut", 4: "Gender=Com"}),
    **V(11, {1: "Case=Nom", 2: "Case=Gen", 3: "Case=Dat", 4: "Case=Acc", 5: "Case=Voc"}),
    **V(12, {1: "Tense=Pres", 2: "Tense=Imp", 3: "Tense=Fut", 4: "~Aspect=Perf|Tense=Past", 5: "~Aspect=Perf", 6: "Tense=Pqp", 7: "~Aspect=Perf|Tense=Fut", 8: "Tense=Past"}),
    **V(13, {1: "Voice=Act", 2: "Voice=Mid", 3: "Voice=Pass", 4: "~Voice=Mid,Pass"}),
    **V(14, {1: "Mood=Ind", 2: "Mood=Sub", 3: "Mood=Opt", 4: "Mood=Imp", 5: "VerbForm=Inf", 6: "VerbForm=Part"}),
    **V(15, {1: "Degree=Cmp", 2: "Degree=Sup"}), **V(16, {2: "Definite=Cons", 3: "~Definite=Def"}),
    **V(17, {k: f"~HebBinyan={n}" for k, n in {1: "PAAL", 2: "NIFAL", 3: "PIEL", 4: "PUAL", 5: "HIFIL", 6: "HUFAL", 7: "HITPAEL"}.items()}),
    **V(32, {1: "PronType=Prs", 2: "PronType=Dem", 3: "PronType=Rel", 4: "PronType=Int", 5: "PronType=Ind"}),
}
UNIMORPH = {
    **V(2, {10: "N", 11: "PROPN", 12: "PRO", 13: "NUM", 20: "V", 30: "ADJ", 31: "ADV", 40: "~DET", 50: "ADP", 51: "CONJ", 52: "PART", 53: "INTJ"}),
    **V(8, {1: "1", 2: "2", 3: "3"}), **V(9, {1: "SG", 2: "PL", 3: "DU", 4: "TRI", 5: "PAUC"}), **V(10, {1: "MASC", 2: "FEM", 3: "NEUT"}),
    **V(11, {1: "NOM", 2: "GEN", 3: "DAT", 4: "ACC", 5: "VOC"}),
    **V(12, {1: "PRS", 2: "~PST;IPFV", 3: "FUT", 4: "~PST;PFV", 5: "~PRF", 6: "~PST;PRF", 7: "~FUT;PRF", 8: "PST"}),
    **V(13, {1: "ACT", 2: "MID", 3: "PASS"}), **V(14, {1: "IND", 2: "SBJV", 3: "OPT", 4: "IMP", 5: "~NFIN", 6: "V.PTCP"}),
    **V(15, {1: "CMPR", 2: "~SPRL"}), **V(16, {2: "~PSSD", 3: "~DEF"}),
}


def write(folder: Path) -> None:
    """names.ud.tsv and names.unimorph.tsv: kind, table, number, name, fit"""
    ours = {r[:3] for r in registry.names()}
    for file, names in (("names.ud.tsv", UD), ("names.unimorph.tsv", UNIMORPH)):
        if set(names) - ours:
            raise SystemExit(f"{file}: a number the registry does not have: {set(names) - ours}")
        with open(folder / file, "x", encoding="utf-8") as f:
            f.write("kind\ttable\tnumber\tname\tfit\n")
            f.writelines(f"{k}\t{t}\t{n}\t{name.lstrip('~')}\t{2 if name[0] == '~' else 1}\n" for (k, t, n), name in sorted(names.items()))

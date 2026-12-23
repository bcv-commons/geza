"""Print the figure of the rule that turns GLAUx's heads into the numbered trees' way (numbered_tree/glaux_heads.py), on the New Testament. Writes nothing.

    cd datasets && ../shoresh/.venv/bin/python3 -m macula.measure_glaux_heads TREES ["how|tie" ...]

TREES: bcv-commons/numbered-trees v0.4 or later. Further arguments name cells (how the head was found | GLAUx's tie): some words of them whose head is
not MACULA's are printed, to read.

Figures of 2026-12-23 (numbered-trees v0.4): GLAUx's head as it stands 56.8 %; the rule 88.7 %, without the cut cases 90.8 %.
"""
import collections
import sys
from pathlib import Path

from macula.numbered_tree import glaux_heads as gh


def main() -> None:
    m = gh.measure(Path(sys.argv[1]))
    t, cells, tok, order = m["totals"], m["cells"], m["tok"], m["order"]
    n = sum(t[r] for r in ("same", "cut", "top", "other"))
    print(f"words {n}: GLAUx's head as it stands {t[chr(71) + 'LAUx' + chr(39) + 's head as it stands'] / n:.4f}; the rule: same {t['same']} ({t['same'] / n:.4f}); "
          f"differ by the sentence cut or a word only one text has {t['cut']}; one of the two has no head {t['top']}; another head {t['other']}")
    mach = t.get("machine same", 0) + t.get("machine top", 0) + t.get("machine other", 0)
    print(f"without the cut cases: {t['same'] / (n - t['cut']):.4f} | in machine-analysed sentences: {t.get('machine same', 0)} of {mach}")
    hows = collections.Counter()
    for (how, _), (k, same) in cells.items():
        hows[how, 0] += k
        hows[how, 1] += same
    print("by how:")
    for how in sorted({h for h, _ in hows}, key=lambda h: -hows[h, 0]):
        print(f"  {how:42s} {hows[how, 0]:7d} {hows[how, 1] / hows[how, 0]:.3f}")
    print("by how and GLAUx's tie (cells of 300 words or more):")
    for c in sorted(cells, key=lambda c: -cells[c][0]):
        if cells[c][0] >= 300:
            print(f"  {c[0]:42s} {c[1]:10s} {cells[c][0]:7d} {cells[c][1] / cells[c][0]:.3f}")
    for line in (0.9, 0.85, 0.8):
        keep = [c for c, (k, same) in cells.items() if k >= gh.LEAST and same / k >= line]
        a, b = sum(cells[c][1] for c in keep), sum(cells[c][0] for c in keep)
        print(f"cells at {line} or better: {b} words ({b / (n - t['cut']):.3f} of all), same head in {a / b:.4f}")
    sure = gh.settled(cells)
    table = gh.role_table(m["roles"])
    r = collections.Counter()
    for (how, tie, cls), c in m["roles"].items():
        if sure.get((how, tie), 0) < 1000 * gh.LINE:
            continue
        k = sum(c.values())
        got = table.get((how, tie, cls))
        r["words with a settled, same head"] += k
        if got and got[2] >= 1000 * gh.LINE:
            r["of them given a role and relation"] += k
            r["  the same as MACULA's"] += c[got[0], got[1]]
    print("role and relation (fields 84, 85), by how, tie and word class, at the same line:", dict(r))
    by = collections.defaultdict(collections.Counter)
    for (how, tie, cls), c in m["roles"].items():
        if sure.get((how, tie), 0) >= 1000 * gh.LINE:
            got = table.get((how, tie, cls))
            by[tie]["words"] += sum(c.values())
            if got and got[2] >= 1000 * gh.LINE:
                by[tie]["given"] += sum(c.values())
                by[tie]["same"] += c[got[0], got[1]]
    for tie in sorted(by, key=lambda x: -by[x]["words"]):
        b = by[tie]
        print(f"  {tie:10s} words {b['words']:6d}  given a role {b['given']:6d}  same {b['same']:6d}")
    show = [tuple(a.split("|")) for a in sys.argv[2:]]
    shown = collections.Counter()
    for g, _, how, rel, res, h, wg in m["rows"]:
        if res in ("top", "other") and (how, rel) in show and g % 7 == 0 and shown[how, rel] < 9:
            shown[how, rel] += 1
            near = [i for i in order[max(0, tok[g]["n"] - 10): tok[g]["n"] + 11] if tok[i]["sent"] == tok[g]["sent"]]
            print(how, rel, "|", " ".join("[" + tok[i]["form"] + "]" if i == g else tok[i]["form"] for i in near), "| rule:", tok[h]["form"] if h else "-",
                  "| MACULA:", tok[wg]["form"] if wg in tok else "-", "| GLAUx:", (tok[tok[g]["head"]]["form"] + "/" + tok[tok[g]["head"]]["rel"]) if tok[g]["head"] in tok else "-")


if __name__ == "__main__":
    main()

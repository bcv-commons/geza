"""The Greek NT's quotations as a table, one row per quotation, in the shape of the Hebrew speaker layer's quotations.tsv (readers'
request, Gilyon 2026-12-14): made from the Greek clause layout's lines (data/clauses.parquet), where each line carries its
innermost quotation and that quotation's speaker fields.

    rows = greek_quotations.table(lines)              # lines: the layout's rows (dicts), in text order

Columns: id (the layout's quotation id), level, parent, speaker, speaker_ref, speaker_basis, speaker_id, speaker_name,
speaker_name_ref, speaker_members, speaker_lexemes, speaker_name_lexemes, divine, quote_type, basis, first, last, pieces.
- first / last: the first and last word of the quotation, the quotations inside it included (as in the Hebrew table);
- pieces: how many separate runs of lines the quotation and those inside it have (2 where the narrator interrupts it);
- divine: Y where the speaker id is one labelled God in resources/speaker_quotations/nt_characters.tsv;
- quote_type: Clear's for a quotation of the speaker data (by its first word), `nested` for one inside another;
- speaker_lexemes / speaker_name_lexemes: `grc:` and MACULA's Strong's number of each word of speaker_ref / speaker_name_ref, the
  ids of lexeme-alignments' top.json.
"""
from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CHARS = ROOT / "resources" / "speaker_quotations" / "nt_characters.tsv"
SPEAKERS = ROOT / "resources" / "speaker_quotations" / "speaker_quotations.tsv"
SPINE = HERE / "macula-spine.db"
COLS = ["id", "level", "parent", "speaker", "speaker_ref", "speaker_basis", "speaker_id", "speaker_name", "speaker_name_ref",
        "speaker_members", "speaker_lexemes", "speaker_name_lexemes", "divine", "quote_type", "basis", "first", "last", "pieces"]


def _words(v) -> list[str]:
    if v is None:
        return []
    return list(v) if isinstance(v, (list, tuple)) else str(v).split()


def table(lines: list[dict]) -> list[dict]:
    with open(CHARS, encoding="utf-8") as fh:
        god = {r["id"] for r in csv.DictReader(fh, delimiter="\t") if r["label"] == "God"}
    with open(SPEAKERS, encoding="utf-8") as fh:
        clear = {r["word_start"][1:]: r["quote_type"] for r in csv.DictReader((x for x in fh if not x.startswith("#")), delimiter="\t")
                 if r["word_start"].startswith("n")}
    strong = dict(sqlite3.connect(f"file:{SPINE}?mode=ro", uri=True).execute("SELECT key, strong FROM macula_words WHERE lang='grc'"))
    lex = lambda ks: " ".join(f"grc:{strong[k]}" if strong.get(k) else "-" for k in ks)  # noqa: E731
    q: dict[str, dict] = {}
    parent: dict[str, str] = {}
    runs: dict[str, list[int]] = {}
    for i, r in enumerate(lines):
        qid = r.get("quotation")
        if not qid:
            continue
        if qid not in q:
            q[qid] = r
            parent[qid] = r.get("quotation_parent") or ""
        x = qid
        while x:                                    # the line belongs to this quotation and every one around it
            runs.setdefault(x, []).append(i)
            x = parent.get(x, "")
    out = []
    for qid, r in q.items():
        idx = runs[qid]
        words = [w for i in idx for w in _words(lines[i].get("words"))] or [lines[i]["first"] for i in idx]
        ref, name_ref = _words(r.get("speaker_ref")), _words(r.get("speaker_name_ref"))
        level = r.get("quotation_level") or 1
        out.append({"id": qid, "level": str(level), "parent": parent[qid], "speaker": r.get("speaker") or "",
                    "speaker_ref": " ".join(ref), "speaker_basis": r.get("speaker_basis") or "", "speaker_id": r.get("speaker_id") or "",
                    "speaker_name": r.get("speaker_name") or "", "speaker_name_ref": " ".join(name_ref),
                    "speaker_members": " ".join(_words(r.get("speaker_members"))), "speaker_lexemes": lex(ref),
                    "speaker_name_lexemes": lex(name_ref), "divine": "Y" if r.get("speaker_id") in god else "",
                    "quote_type": "nested" if str(level) != "1" else clear.get(qid, ""), "basis": r.get("quotation_basis") or "",
                    "first": min(words), "last": max(words),
                    "pieces": str(1 + sum(1 for a, b in zip(idx, idx[1:]) if b != a + 1))})
    out.sort(key=lambda x: (x["first"], int(x["level"])))
    return out


def write_tsv(rows: list[dict], path: Path) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, COLS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

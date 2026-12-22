"""The numbered source trees (geza builds them from 2026-12-22; lashon reads them at a pinned version).

greek.py, greek_nodes.py, greek_heads.py, against.py, check.py, numbers.py and registry.py come from lashon (lashon/trees at
4e1f5212, MIT, LICENSE-lashon), changed here where the owner decided otherwise (2026-12-22) and for MACULA Greek 8423afe:
  - the head of a preposition group is the noun, as MACULA has it; the preposition is the group's `prep` and hangs on it with
    relation 9; the group's class is 150 by MACULA's category, not by its head
  - a clause group whose parts have no roles (a joining word, an article or a particle before a clause; clauses side by side)
    is a wrapper: its kind is that of its head clause, and clauses side by side are a run of joined parts (210)
  - `content` only where a linking verb is the head
  - ids are the shared ids (tree.py)
"""

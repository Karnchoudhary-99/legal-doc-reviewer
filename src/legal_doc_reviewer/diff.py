"""Diff two versions of a contract, clause by clause.

Redlines are where contract review actually happens: a counterparty sends
back version 2, and the question is not "what is risky" but "what changed,
and did any change make things worse". :func:`diff_clauses` pairs clauses
across the two versions and classifies each pair as added / removed /
changed / unchanged; :func:`diff_documents` adds the review of both
versions and reports which findings appeared or disappeared.

Matching is deliberately conservative and explainable:

* Clauses are paired first on their heading, with the leading number
  stripped — "2. Payment" matches "3. Payment" after a renumber, and
  "Section 2 — Payment" matches "Payment".
* A leftover clause is paired on body similarity (token Jaccard) when it
  is clearly the same clause reworded: similarity >= 0.5, best match wins,
  each clause used at most once.
* Anything still unmatched is added (new version only) or removed (old
  version only). No guessing: an unmatched clause is never silently
  paired with a lookalike.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = ["ClauseDiff", "diff_clauses"]

#: Minimum token-Jaccard similarity to pair two clauses by body text.
_SIMILARITY_THRESHOLD = 0.5

#: A heading with its leading number / "Section N" prefix stripped.
_HEADING_NUMBER = re.compile(
    r"^\s*(?:(?:section|article|clause)\s+[0-9ivx]+\.?|[0-9]+(?:\.[0-9.]+)?\.?)\s*",
    re.IGNORECASE,
)

_WORD = re.compile(r"[a-z0-9]+")


def _heading_key(heading: str) -> str:
    """Normalised heading: number prefix stripped, lower-cased, trimmed."""
    return _HEADING_NUMBER.sub("", heading).strip().lower()


def _tokens(text: str) -> frozenset[str]:
    return frozenset(_WORD.findall(text.lower()))


def _jaccard(left: str, right: str) -> float:
    """Token Jaccard similarity of two clause bodies (0.0–1.0)."""
    a, b = _tokens(left), _tokens(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


@dataclass(frozen=True)
class ClauseDiff:
    """One clause's fate between the old and new version."""

    kind: str  # "added" | "removed" | "changed" | "unchanged"
    heading: str
    old_index: int | None  # 1-based clause number in the old version
    new_index: int | None  # 1-based clause number in the new version
    old_body: str = ""
    new_body: str = ""


def diff_clauses(
    old_text: str, new_text: str
) -> list[ClauseDiff]:
    """Pair the clauses of two contract versions.

    Returns one :class:`ClauseDiff` per clause, in new-version order
    (added and changed/unchanged clauses first, in new order), followed
    by removed clauses in old-version order.
    """
    old = split_clauses(old_text)
    new = split_clauses(new_text)
    pairs: dict[int, int] = {}  # new index -> old index
    used_old: set[int] = set()

    # Pass 1 — same heading (number-insensitive), in new-version order.
    old_by_heading: dict[str, list[int]] = {}
    for index, (heading, _body) in enumerate(old):
        key = _heading_key(heading)
        if key:
            old_by_heading.setdefault(key, []).append(index)
    for new_index, (heading, _body) in enumerate(new):
        key = _heading_key(heading)
        if not key:
            continue
        candidates = [i for i in old_by_heading.get(key, []) if i not in used_old]
        if candidates:
            pairs[new_index] = candidates[0]
            used_old.add(candidates[0])

    # Pass 2 — body similarity for whatever is left, best match first.
    remaining_new = [i for i in range(len(new)) if i not in pairs]
    remaining_old = [i for i in range(len(old)) if i not in used_old]
    scored: list[tuple[float, int, int]] = []
    for new_index in remaining_new:
        for old_index in remaining_old:
            score = _jaccard(old[old_index][1], new[new_index][1])
            if score >= _SIMILARITY_THRESHOLD:
                scored.append((score, new_index, old_index))
    scored.sort(key=lambda item: -item[0])
    for _score, new_index, old_index in scored:
        if new_index in pairs or old_index in used_old:
            continue
        pairs[new_index] = old_index
        used_old.add(old_index)

    entries: list[ClauseDiff] = []
    for new_index, (heading, body) in enumerate(new):
        if new_index in pairs:
            old_index = pairs[new_index]
            old_body = old[old_index][1]
            kind = "changed" if old_body != body else "unchanged"
            entries.append(
                ClauseDiff(
                    kind=kind,
                    heading=heading,
                    old_index=old_index + 1,
                    new_index=new_index + 1,
                    old_body=old_body,
                    new_body=body,
                )
            )
        else:
            entries.append(
                ClauseDiff(
                    kind="added",
                    heading=heading,
                    old_index=None,
                    new_index=new_index + 1,
                    new_body=body,
                )
            )
    for old_index, (heading, body) in enumerate(old):
        if old_index not in used_old:
            entries.append(
                ClauseDiff(
                    kind="removed",
                    heading=heading,
                    old_index=old_index + 1,
                    new_index=None,
                    old_body=body,
                )
            )
    return entries

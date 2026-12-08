"""Classify each clause into a topic category.

A clause's category comes from its heading first ("Limitation of
Liability" is a liability clause whatever its body says) and from its
body when the heading is empty or uninformative. Categories mirror the
rule library's categories, so the breakdown lines up with the findings:
a document's ``category_breakdown`` says how many clauses cover each
topic, and the findings say which of those clauses are risky.

Classification is keyword-based and deliberately conservative: unknown
wording lands in ``"general"`` rather than being guessed into a topic.
"""

from __future__ import annotations

__all__ = ["CATEGORIES", "classify_clause"]

#: Stable display order for breakdowns and reports.
CATEGORIES = (
    "liability",
    "indemnity",
    "termination",
    "payment",
    "confidentiality",
    "ip",
    "general",
)

#: Lower-case substrings that mark a category. Heading matches win over
#: body matches; within one text, the first category in CATEGORIES order
#: with a hit wins (so "indemnification" beats a stray "payment" mention).
_KEYWORDS: dict[str, tuple[str, ...]] = {
    "liability": ("liabilit",),
    "indemnity": ("indemnif",),
    "termination": ("terminat", "renew", "expir"),
    "payment": ("payment", "fees", "invoice", "interest", "payable"),
    "confidentiality": ("confidential",),
    "ip": ("intellectual property", "work product", "ownership", "licen"),
}


def _classify_text(text: str) -> str | None:
    lowered = text.lower()
    for category in CATEGORIES:
        if category == "general":
            continue
        if any(keyword in lowered for keyword in _KEYWORDS[category]):
            return category
    return None


def classify_clause(heading: str, body: str) -> str:
    """Return the topic category of one clause (heading, body).

    The heading decides when it names a topic; otherwise the body is
    scanned; anything unrecognised is ``"general"``.
    """
    return _classify_text(heading) or _classify_text(body) or "general"

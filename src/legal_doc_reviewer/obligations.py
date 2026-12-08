"""Extract dated obligations from a contract: who owes what, by when.

A reviewed contract tells you what is risky; the obligations list tells
you what has to *happen*. Each clause is scanned sentence by sentence for
an obligating verb (``shall``, ``must``, ``agrees to``, ``will`` — a
permission such as "may terminate" is not an obligation) together with a
deadline expression:

* ``within N days`` — a relative deadline, N days after the trigger;
* ``by`` / ``no later than`` / ``on or before`` a calendar date — an
  absolute deadline, normalised to ISO ``YYYY-MM-DD``;
* ``at least N days before <event>`` — a notice deadline;
* ``every month`` / ``quarterly`` / ``annually`` — a recurring obligation.

A sentence can hold at most one deadline (the first matching expression
wins); a sentence with an obligating verb but no deadline is still an
obligation, listed last with no due date. "On N days' written notice" is
a notice *period*, not a deadline, and is deliberately not captured.

The actor is the party phrase nearest before the verb — a named party
("Acme", "Beta"), a role ("the Client", "the Vendor"), or "either party" /
"each party" / "both parties" — or "unspecified" when the sentence names
nobody. Dates are parsed from month names ("1 January 2027",
"January 1, 2027") and ISO form ("2027-01-01"); ambiguous numeric dates
such as 01/02/2027 are not guessed at.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .clauses import split_clauses

__all__ = ["Obligation", "extract_obligations"]

#: Verbs that create an obligation (a permission like "may" does not).
_OBLIGATION_VERBS = re.compile(
    r"\b(?:shall|must|agrees?\s+to|will|is\s+(?:required|obligated)\s+to)\b",
    re.IGNORECASE,
)

#: "within 30 days" / "within 14 days of receipt".
_WITHIN_DAYS = re.compile(r"\bwithin\s+(\d+)\s+days?\b", re.IGNORECASE)

#: "at least 30 days before expiry".
_AT_LEAST_DAYS_BEFORE = re.compile(
    r"\bat\s+least\s+(\d+)\s+days?\s+before\b", re.IGNORECASE
)

#: "every month" / "each quarter" / "annually" / "on a monthly basis".
_RECURRING = re.compile(
    r"\b(?:every|each)\s+(month|quarter|year)\b"
    r"|\b(monthly|quarterly|annually|yearly)\b"
    r"|\bon\s+a\s+(monthly|quarterly|annual)\s+basis\b",
    re.IGNORECASE,
)

_MONTHS = (
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
)
_MONTH_NUM = {name: i + 1 for i, name in enumerate(_MONTHS)}
_MONTH_ALTERNATION = "|".join(_MONTHS)

#: "1 January 2027" or "January 1, 2027" (year required).
_DATE_NAMED = re.compile(
    rf"\b(?:(\d{{1,2}})\s+({_MONTH_ALTERNATION})\s+(\d{{4}})"
    rf"|({_MONTH_ALTERNATION})\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}}))\b",
    re.IGNORECASE,
)

#: "2027-01-01".
_DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")

#: "by 1 January 2027" / "no later than January 1, 2027" /
#: "on or before 2027-01-01".
_BY_DATE = re.compile(
    r"\b(?:by|no\s+later\s+than|on\s+or\s+before)\s+",
    re.IGNORECASE,
)

#: Party phrases recognised as the actor of an obligation.
_PARTIES = re.compile(
    r"\b(?:either\s+party|each\s+party|both\s+parties"
    r"|the\s+(?:client|vendor|provider|company|contractor|licensor|licensee)"
    r"|[A-Z][A-Za-z0-9]*(?:\s+(?:Corp|Inc|Ltd|LLC|Co))?)\b"
)

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])")

# Short name for a recurring period, for display.
_RECURRING_LABEL = {
    "month": "monthly", "monthly": "monthly",
    "quarter": "quarterly", "quarterly": "quarterly",
    "year": "annually", "annually": "annually", "yearly": "annually",
    "annual": "annually",
}


@dataclass(frozen=True)
class Obligation:
    """One thing a party must do, and when (if the contract says)."""

    clause_index: int  # 1-based clause number
    clause_heading: str
    actor: str
    action: str  # the obligating sentence, trimmed
    deadline_text: str  # the deadline as written, "" when none
    deadline_kind: str  # "relative-days" | "date" | "recurring" | "none"
    days: int | None = None  # relative deadline in days (None otherwise)
    date: str | None = None  # absolute deadline, ISO YYYY-MM-DD
    recurring: str | None = None  # "monthly" | "quarterly" | "annually"


def _parse_date(text: str) -> str | None:
    """Parse a month-name or ISO date in *text* to ISO form, else None."""
    match = _DATE_ISO.search(text)
    if match:
        year, month, day = (int(g) for g in match.groups())
        if 1 <= month <= 12 and 1 <= day <= 31:
            return f"{year:04d}-{month:02d}-{day:02d}"
        return None
    match = _DATE_NAMED.search(text)
    if match:
        if match.group(1):
            day, month_name, year = match.group(1), match.group(2), match.group(3)
        else:
            month_name, day, year = match.group(4), match.group(5), match.group(6)
        month = _MONTH_NUM[month_name.lower()]
        day_num = int(day)
        if 1 <= day_num <= 31:
            return f"{int(year):04d}-{month:02d}-{day_num:02d}"
    return None


def _deadline(sentence: str) -> tuple[str, str, int | None, str | None, str | None]:
    """Extract the deadline from one sentence.

    Returns ``(deadline_text, kind, days, date, recurring)``; kind
    ``"none"`` when the sentence carries no deadline expression.
    """
    match = _WITHIN_DAYS.search(sentence)
    if match:
        return match.group(0), "relative-days", int(match.group(1)), None, None
    match = _AT_LEAST_DAYS_BEFORE.search(sentence)
    if match:
        return match.group(0), "relative-days", int(match.group(1)), None, None
    match = _BY_DATE.search(sentence)
    if match:
        rest = sentence[match.end():]
        iso = _parse_date(rest)
        if iso is not None:
            # The deadline as written: the "by …" prefix plus the date.
            date_match = _DATE_ISO.search(rest) or _DATE_NAMED.search(rest)
            matched = sentence[match.start(): match.end() + date_match.end()]
            return matched, "date", None, iso, None
    match = _RECURRING.search(sentence)
    if match:
        word = next(g for g in match.groups() if g is not None)
        return match.group(0), "recurring", None, None, _RECURRING_LABEL[word.lower()]
    return "", "none", None, None, None


def _actor(sentence: str, verb_start: int) -> str:
    """Party phrase nearest before the obligating verb, or "unspecified".

    A bare capitalised word only counts as a party when it is not a
    common sentence word ("This", "Neither", "On", …).
    """
    before = sentence[:verb_start]
    candidates = list(_PARTIES.finditer(before))
    while candidates:
        actor = candidates.pop().group(0)
        if " " not in actor and actor.lower() in _NON_PARTY_WORDS:
            continue
        return actor
    return "unspecified"


#: Capitalised words that are not party names, for the actor matcher.
_NON_PARTY_WORDS = frozenset(
    {
        "this", "that", "the", "each", "neither", "on", "in", "all", "no",
        "any", "if", "when", "upon", "under", "per", "for", "with",
        "without", "and", "or", "but", "not", "by", "from", "to", "at",
        "as", "is", "are", "was", "were", "be", "been", "it", "its",
        "their", "his", "her", "our", "your", "my", "an", "a",
    }
)


def _sentences(body: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_END.split(body) if s.strip()]


#: "shall not …" / "must not …" is a prohibition, not an obligation.
_NEGATED_VERB = re.compile(r"^\s+not\b", re.IGNORECASE)


def _sort_key(obligation: Obligation) -> tuple[int, str, int]:
    """Dated first (earliest date, then fewest days), undated last."""
    if obligation.date is not None:
        return (0, obligation.date, 0)
    if obligation.days is not None:
        return (1, "", obligation.days)
    if obligation.recurring is not None:
        return (2, "", 0)
    return (3, "", 0)


def extract_obligations(text: str) -> list[Obligation]:
    """Extract every dated (and undated) obligation in *text*.

    Results are sorted by deadline: absolute dates first (earliest
    first), then relative day counts (fewest first), then recurring
    obligations, then obligations with no deadline.
    """
    found: list[Obligation] = []
    for index, (heading, body) in enumerate(split_clauses(text), 1):
        for sentence in _sentences(body):
            verb = _OBLIGATION_VERBS.search(sentence)
            if verb is None:
                continue
            if _NEGATED_VERB.match(sentence[verb.end():]):
                continue  # "shall not …" is a prohibition, not an obligation
            if re.search(r"\bneither\b", sentence[: verb.start()], re.IGNORECASE):
                continue  # "Neither party shall …" negates the whole sentence
            deadline_text, kind, days, date, recurring = _deadline(sentence)
            found.append(
                Obligation(
                    clause_index=index,
                    clause_heading=heading,
                    actor=_actor(sentence, verb.start()),
                    action=sentence,
                    deadline_text=deadline_text,
                    deadline_kind=kind,
                    days=days,
                    date=date,
                    recurring=recurring,
                )
            )
    found.sort(key=_sort_key)
    return found


def obligations_to_dict(
    obligations: list[Obligation], source: str | Path
) -> dict:
    """Serialize *obligations* (as written by ``--report-json``)."""
    return {
        "file": str(source),
        "obligations": len(obligations),
        "items": [
            {
                "clause": o.clause_index,
                "clause_heading": o.clause_heading,
                "actor": o.actor,
                "action": o.action,
                "deadline": o.deadline_text,
                "deadline_kind": o.deadline_kind,
                "days": o.days,
                "date": o.date,
                "recurring": o.recurring,
            }
            for o in obligations
        ],
    }


def render_obligations_json(
    obligations: list[Obligation], source: str | Path
) -> str:
    """Render *obligations* as a JSON string (2-space indent)."""
    return json.dumps(obligations_to_dict(obligations, source), indent=2)


def render_obligations_markdown(
    obligations: list[Obligation], source: str | Path
) -> str:
    """Render *obligations* as a Markdown report (deadline order)."""
    lines: list[str] = [
        f"# Obligations: {Path(source).name}",
        "",
        f"Source: `{source}`",
        f"Obligations: **{len(obligations)}**",
        "",
    ]
    if not obligations:
        lines.append("No obligations found.")
        lines.append("")
    lines.append("| Due | Actor | Clause | Obligation |")
    lines.append("| --- | ----- | ------ | ---------- |")
    for item in obligations:
        if item.date is not None:
            due = item.date
        elif item.days is not None:
            due = f"within {item.days} days"
        elif item.recurring is not None:
            due = item.recurring
        else:
            due = "no deadline"
        heading = item.clause_heading or f"Clause {item.clause_index}"
        lines.append(
            f"| {due} | {item.actor} | {item.clause_index}: {heading} "
            f"| {item.action} |"
        )
    lines.append("")
    lines.append(
        "> This is a pattern-based review aid, not legal advice. "
        "Have a lawyer read the contract before signing."
    )
    lines.append("")
    return "\n".join(lines)

"""One-page executive summary of a contract.

A review tells you what is risky; a summary tells you what the contract
*is*, in plain language, on one page: who the parties are, when it takes
effect, how long it runs, what it costs to pay late, what the liability
cap is, which law governs it, and the headline risk picture (score, band,
top findings) plus how many obligations it creates.

Everything here is extracted, never invented: a field the contract does
not state comes back as ``None`` and is shown as "Not stated", so a
summary of a sparse contract is honest about its gaps instead of
guessing. Dates are parsed from month names ("1 January 2027",
"January 1, 2027") and ISO form ("2027-01-01"); ambiguous numeric dates
such as 01/02/2027 are not guessed at.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .categories import classify_clause
from .clauses import split_clauses
from .contract_type import ContractType, detect_contract_type
from .obligations import extract_obligations
from .scoring import Finding, review_document

__all__ = [
    "ContractSummary",
    "render_summary_json",
    "render_summary_markdown",
    "summarize_document",
]

_MONTHS = (
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
)
_MONTH_NUM = {name: i + 1 for i, name in enumerate(_MONTHS)}
_MONTH_ALTERNATION = "|".join(_MONTHS)

#: "entered into between Acme Corp and Beta Ltd" — the preamble's party
#: line. Names stop at a comma, a parenthetical definition ("Acme Corp
#: (\"Acme\")"), or the end of the line — a comma matters because the
#: effective date often follows in the same sentence.
_PARTIES = re.compile(
    r"\bbetween\s+"
    r"(.+?)\s+and\s+(.+?)"
    r"(?:\s*\(|,|\.\s*$|$)",
    re.IGNORECASE,
)

#: "effective as of 1 January 2027" / "Effective Date: January 1, 2027".
_EFFECTIVE_DATE = re.compile(
    rf"\beffective\s+(?:as\s+of\s+|date\s*:\s*)?"
    rf"(?:(\d{{1,2}})\s+({_MONTH_ALTERNATION})\s+(\d{{4}})"
    rf"|({_MONTH_ALTERNATION})\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})"
    rf"|(\d{{4}})-(\d{{2}})-(\d{{2}}))",
    re.IGNORECASE,
)

#: "initial term of 2 years" / "term of this agreement is 12 months".
_TERM = re.compile(
    r"\bterm\b[^.;]{0,60}?(\d+)\s+(years?|months?)\b",
    re.IGNORECASE,
)

#: "governed by the laws of England" / "governed by California law".
_GOVERNING_LAW = re.compile(
    r"\bgoverned\s+by\s+(?:the\s+laws?\s+of\s+|the\s+laws?\s+of\s+the\s+State\s+of\s+)?"
    r"([A-Z][A-Za-z .]+?)(?:\.|,|;|\s+and\s+|\s*$)",
    re.IGNORECASE,
)

#: "within 30 days of receipt" / "net 30".
_PAYMENT_DAYS = re.compile(
    r"\bwithin\s+(\d+)\s+days?\b|\bnet\s+(\d+)\b", re.IGNORECASE
)

#: "$50,000" / "$1,000,000" — a dollar amount in a liability clause.
_MONEY = re.compile(r"\$[\d,]+(?:\.\d{1,2})?")

#: "fees paid in the twelve months before the claim" — a cap expressed
#: as a look-back over fees already paid, not a fixed amount.
_FEES_LOOKBACK = re.compile(
    r"\bfees?\s+paid\s+in\s+the\s+(?:preceding\s+|prior\s+|previous\s+)?"
    r"(?:twelve|12|six|6|three|3)\s+months?\b",
    re.IGNORECASE,
)

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])")


def _sentences(text: str) -> list[str]:
    """Split *text* into sentences on end punctuation + capital."""
    return [s.strip() for s in _SENTENCE_END.split(text) if s.strip()]


def _parse_date_match(match: re.Match[str]) -> str | None:
    """Normalise an effective-date match to ISO ``YYYY-MM-DD``."""
    day, month_name, year = match.group(1), match.group(2), match.group(3)
    if day is None:
        month_name, day, year = match.group(4), match.group(5), match.group(6)
    if day is None:  # ISO form: YYYY-MM-DD already.
        year, month, day = match.group(7), match.group(8), match.group(9)
        return f"{year}-{month}-{day}"
    month = _MONTH_NUM[month_name.lower()]
    return f"{int(year):04d}-{month:02d}-{int(day):02d}"


def _clean_party(name: str) -> str:
    """Strip quotes, trailing punctuation and defined-term markers."""
    name = name.strip().strip("\"'").rstrip(".,;")
    name = re.sub(r"\s*\(.*$", "", name).strip()
    return name


@dataclass(frozen=True)
class ContractSummary:
    """The one-page picture of a contract; unstated fields are None."""

    parties: list[str] = field(default_factory=list)
    effective_date: str | None = None  # ISO YYYY-MM-DD
    term: str | None = None  # as written, e.g. "2 years"
    payment_terms: str | None = None  # payment sentence, as written
    payment_days: int | None = None  # "within N days" / "net N"
    liability_cap: str | None = None  # cap sentence, as written
    governing_law: str | None = None
    contract_type: ContractType = field(
        default_factory=lambda: ContractType("unknown", "Unknown", "none")
    )
    clauses_reviewed: int = 0
    risk_score: int = 0
    risk_band: str = "Low"
    finding_counts: dict[str, int] = field(default_factory=dict)
    top_findings: list[Finding] = field(default_factory=list)
    obligation_counts: dict[str, int] = field(default_factory=dict)
    category_breakdown: dict[str, int] = field(default_factory=dict)


def summarize_document(
    text: str,
    rules: list | None = None,
    contract_type: ContractType | None = None,
) -> ContractSummary:
    """Build the executive summary of *text* (see module docstring).

    *contract_type* overrides detection (the caller knows better than
    the heuristic); when omitted the type is detected from the text.
    """
    review = review_document(text, rules=rules)
    detected = contract_type or detect_contract_type(text)
    obligations = extract_obligations(text)
    clauses = split_clauses(text)
    preamble = clauses[0][1] if clauses and not clauses[0][0] else text[:500]

    parties: list[str] = []
    parties_match = _PARTIES.search(preamble)
    if parties_match:
        for raw in parties_match.groups():
            cleaned = _clean_party(raw)
            if cleaned:
                parties.append(cleaned)

    effective_date: str | None = None
    date_match = _EFFECTIVE_DATE.search(text[:2000])
    if date_match:
        effective_date = _parse_date_match(date_match)

    term: str | None = None
    term_match = _TERM.search(text)
    if term_match:
        term = f"{term_match.group(1)} {term_match.group(2).lower()}"

    payment_terms: str | None = None
    payment_days: int | None = None
    liability_cap: str | None = None
    governing_law: str | None = None
    for heading, body in clauses:
        category = classify_clause(heading, body)
        if category == "payment" and payment_terms is None:
            for sentence in _sentences(body):
                days_match = _PAYMENT_DAYS.search(sentence)
                if days_match:
                    payment_terms = sentence
                    payment_days = int(
                        days_match.group(1) or days_match.group(2)
                    )
                    break
        if category == "liability" and liability_cap is None:
            for sentence in _sentences(body):
                if _MONEY.search(sentence) or _FEES_LOOKBACK.search(sentence):
                    liability_cap = sentence
                    break
        if governing_law is None:
            law_match = _GOVERNING_LAW.search(f"{heading} {body}")
            if law_match:
                governing_law = law_match.group(1).strip().rstrip(".,;")

    obligation_counts: dict[str, int] = {"total": len(obligations)}
    for obligation in obligations:
        key = obligation.deadline_kind
        obligation_counts[key] = obligation_counts.get(key, 0) + 1

    return ContractSummary(
        parties=parties,
        effective_date=effective_date,
        term=term,
        payment_terms=payment_terms,
        payment_days=payment_days,
        liability_cap=liability_cap,
        governing_law=governing_law,
        contract_type=detected,
        clauses_reviewed=review.clauses_reviewed,
        risk_score=review.risk_score,
        risk_band=review.risk_band,
        finding_counts=dict(review.counts),
        top_findings=list(review.findings[:5]),
        obligation_counts=obligation_counts,
        category_breakdown=dict(review.category_breakdown),
    )


def _finding_dict(finding: Finding) -> dict:
    return {
        "rule_id": finding.rule_id,
        "title": finding.title,
        "severity": finding.severity,
        "clause": finding.clause_heading,
        "clause_index": finding.clause_index,
        "excerpt": finding.excerpt,
        "suggestion": finding.suggestion,
    }


def render_summary_json(summary: ContractSummary) -> str:
    """Serialise *summary* as indented JSON."""
    return json.dumps(
        {
            "parties": summary.parties,
            "effective_date": summary.effective_date,
            "term": summary.term,
            "payment_terms": summary.payment_terms,
            "payment_days": summary.payment_days,
            "liability_cap": summary.liability_cap,
            "governing_law": summary.governing_law,
            "contract_type": {
                "type": summary.contract_type.type,
                "label": summary.contract_type.label,
                "confidence": summary.contract_type.confidence,
                "signals": list(summary.contract_type.signals),
            },
            "clauses_reviewed": summary.clauses_reviewed,
            "risk_score": summary.risk_score,
            "risk_band": summary.risk_band,
            "finding_counts": summary.finding_counts,
            "top_findings": [_finding_dict(f) for f in summary.top_findings],
            "obligation_counts": summary.obligation_counts,
            "category_breakdown": summary.category_breakdown,
        },
        indent=2,
    )


def _value(value: str | None) -> str:
    return value if value else "Not stated"


def render_summary_markdown(summary: ContractSummary) -> str:
    """Render *summary* as a one-page Markdown executive summary."""
    lines = ["# Contract Summary", ""]
    lines.append("## At a glance")
    lines.append("")
    lines.append(
        f"- **Parties:** {', '.join(summary.parties) if summary.parties else 'Not stated'}"
    )
    lines.append(
        f"- **Contract type:** {summary.contract_type.label}"
        f" ({summary.contract_type.confidence} confidence)"
        if summary.contract_type.known
        else "- **Contract type:** Unknown"
    )
    lines.append(f"- **Effective date:** {_value(summary.effective_date)}")
    lines.append(f"- **Term:** {_value(summary.term)}")
    lines.append(f"- **Payment terms:** {_value(summary.payment_terms)}")
    lines.append(f"- **Liability cap:** {_value(summary.liability_cap)}")
    lines.append(f"- **Governing law:** {_value(summary.governing_law)}")
    lines.append("")
    lines.append("## Risk")
    lines.append("")
    lines.append(
        f"- **Risk score:** {summary.risk_score} ({summary.risk_band}) "
        f"across {summary.clauses_reviewed} clauses"
    )
    counts = summary.finding_counts
    lines.append(
        "- **Findings:** "
        + ", ".join(
            f"{counts.get(sev, 0)} {sev}"
            for sev in ("high", "medium", "low")
        )
    )
    if summary.top_findings:
        lines.append("")
        lines.append("### Top risks")
        lines.append("")
        for finding in summary.top_findings:
            lines.append(
                f"- **[{finding.severity}] {finding.title}** "
                f"(clause {finding.clause_index}"
                + (f" — {finding.clause_heading}" if finding.clause_heading else "")
                + f"): {finding.suggestion}"
            )
    lines.append("")
    lines.append("## Obligations")
    lines.append("")
    counts = summary.obligation_counts
    lines.append(f"- **Total obligations:** {counts.get('total', 0)}")
    for kind, label in (
        ("date", "with a calendar date"),
        ("relative-days", "due within N days"),
        ("recurring", "recurring"),
        ("none", "with no deadline stated"),
    ):
        if counts.get(kind):
            lines.append(f"- {counts[kind]} {label}")
    lines.append("")
    lines.append(
        "_Fields marked 'Not stated' are not in the contract text — "
        "they are not guessed at._"
    )
    lines.append("")
    return "\n".join(lines)

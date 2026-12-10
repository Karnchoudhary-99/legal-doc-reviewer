"""Renewal and auto-renewal check for a contract.

The trap clause in a services or SaaS agreement is rarely the price
— it is the renewal. A contract that "automatically renews for
successive one-year terms unless either party gives written notice
at least 90 days before expiry" is fine if someone diaries the
date. The same sentence with a 10-day opt-out window is a trap:
miss one short window and the customer is locked in for another
year. And a renewal term longer than the initial term means the
commitment quietly grows on every renewal.

This module finds the renewal clause (or the absence of one) and
reports what it actually says: whether renewal is automatic or
needs agreement, how long the initial and renewal terms are, and
how many days' notice the opt-out window gives. Three things are
flagged as issues:

* *Short opt-out window* — auto-renewal with less than 30 days to
  opt out. Thirty days is the floor a reviewer should ask for;
  anything shorter is easy to miss.
* *No opt-out window stated* — the contract auto-renews but never
  says how to stop it, so the renewal is effectively unstoppable
  on the face of the document.
* *Renewal longer than the initial term* — each renewal commits
  the parties for longer than the term they first agreed to.

Three guards keep the check honest:

* *A mention is not a renewal clause.* A clause counts only when
  its heading names renewal, or its body carries a renewal signal
  (an auto/manual/no-renewal phrase, or a renewal-term phrase) —
  a termination clause that says "fees survive renewal" does not
  count.
* *Nothing is invented.* Durations and notice windows are reported
  exactly as written, with the clause they came from. A renewal
  term or notice window that cannot be extracted is reported as
  unstated, not guessed — except that an auto-renewal with no
  stated window is itself an issue, because the document leaves
  the reader with no way to stop the renewal.
* *Number words are understood.* "Ninety (90) days", "ninety
  days" and "90 days" are the same window, and "one (1) year"
  is twelve months when terms are compared.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "RenewalIssue",
    "RenewalReport",
    "check_renewal",
    "render_renewal_json",
    "render_renewal_markdown",
    "renewal_to_dict",
]

#: An opt-out window shorter than this is easy to miss.
MIN_NOTICE_DAYS = 30

#: Number words, for durations and notice windows written out
#: ("ninety days", "one (1) year").
_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}

_WORDS = (
    "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
    "|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen"
    "|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
)

#: A count: digits, or a number word, optionally followed by the
#: digits in parentheses ("thirty (30) days" — the digits win).
_COUNT = rf"(?:(?P<num>\d+|{_WORDS})(?:\s*\(\s*(?P<paren>\d+)\s*\))?)"

#: Auto-renewal signals — the contract renews itself unless someone
#: acts. Matched against heading + body, lowercased.
_AUTO_PATTERNS = (
    r"automatically renew",
    r"renew(?:s|ed)? automatically",
    r"automatic renewal",
    r"auto[\s-]?renew",
    r"renew(?:s|ed)? for successive",
    r"successive .* renewal terms?",
    r"shall renew",
)

#: Manual-renewal signals — renewal needs a fresh agreement.
_MANUAL_PATTERNS = (
    r"may renew",
    r"renew(?:al)? by (?:mutual )?written agreement",
    r"renew(?:al)? by mutual agreement",
    r"option to renew",
    r"renew(?:al)? upon (?:mutual )?agreement",
    r"may be renewed",
)

#: Explicit no-renewal signals — the contract says it ends.
_NO_RENEWAL_PATTERNS = (
    r"shall not renew",
    r"will not renew",
    r"no automatic renewal",
    r"does not automatically renew",
    r"terminates? (?:at|on|upon) the (?:end|expir\w+) of the initial term",
    r"expires? (?:at|on|upon) the (?:end|expir\w+) of the initial term",
)


def _count_value(match: re.Match) -> int:
    """The integer a count match stands for (parenthetical digits win)."""
    if match.group("paren"):
        return int(match.group("paren"))
    raw = match.group("num")
    if raw.isdigit():
        return int(raw)
    return _NUMBER_WORDS[raw.lower()]


def _parse_duration(text: str) -> tuple[str, float] | None:
    """Parse the first duration ("12 months", "one (1) year") in *text*.

    Returns the duration as written and its length in months, or
    None when no duration is present. A year is 12 months, a month
    is 1, a week is 0.25 and a day is 1/30 — coarse, but enough to
    compare an initial term with a renewal term. Hyphenated forms
    ("one-year", "12-month") are understood.
    """
    pattern = re.compile(
        rf"{_COUNT}[\s-]+(?P<unit>days?|weeks?|months?|years?)\b",
        re.IGNORECASE,
    )
    match = pattern.search(text)
    if not match:
        return None
    value = _count_value(match)
    unit = match.group("unit").lower()
    months = {
        "day": value / 30,
        "days": value / 30,
        "week": value / 4,
        "weeks": value / 4,
        "month": float(value),
        "months": float(value),
        "year": value * 12,
        "years": value * 12,
    }[unit]
    written = match.group(0).strip()
    return written, months


def _parse_notice_days(text: str) -> int | None:
    """Parse the opt-out notice window in days from *text*.

    "At least 90 days' prior written notice", "not less than 60
    days before expiry", "written notice 30 days before the end of
    the term" — all the same window. Returns None when no window is
    stated.
    """
    patterns = (
        rf"at least\s+{_COUNT}\s+days?['\u2019]?\s+(?:prior\s+)?(?:written\s+)?notice",
        rf"not less than\s+{_COUNT}\s+days?",
        rf"{_COUNT}\s+days?['\u2019]?\s+(?:prior\s+)?written notice",
        rf"(?:written\s+)?notice\s+(?:of\s+)?(?:at least\s+)?{_COUNT}\s+days?\s+before",
        rf"(?:written\s+)?notice\s+(?:of\s+)?(?:at least\s+)?{_COUNT}\s+days?\s+prior to",
        rf"{_COUNT}\s+days?\s+(?:prior\s+)?notice\s+before",
        rf"at least\s+{_COUNT}\s+days?\s+before",
    )
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return _count_value(match)
    return None


@dataclass(frozen=True)
class RenewalIssue:
    """One thing about the renewal terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class RenewalReport:
    """The renewal check over one contract.

    ``kind`` is "auto" (renews unless stopped), "manual" (needs a
    fresh agreement), "none" (no renewal clause — or the contract
    states it does not renew) or "unclear" (a renewal clause the
    check could not classify). Durations are reported as written
    with their length in months, so a human can see the comparison
    behind a "renewal longer than the initial term" issue.
    """

    kind: str = "none"
    initial_term: str | None = None
    initial_term_months: float | None = None
    renewal_term: str | None = None
    renewal_term_months: float | None = None
    notice_days: int | None = None
    clause_indices: tuple[int, ...] = ()
    explicit_no_renewal: bool = False
    issues: tuple[RenewalIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a renewal clause was found at all."""
        return self.kind != "none" or self.explicit_no_renewal


#: Extra topic signals — a clause that talks about renewal terms
#: without matching a classification pattern is still a renewal
#: clause ("renewal for a further term of 12 months"), but a bare
#: mention ("fees due on renewal survive termination") is not.
_TOPIC_PATTERNS = (
    r"renewal terms?",
    r"renew(?:s|ed)? for",
    r"renew(?:s|ed)? (?:the )?(?:agreement|contract)",
    r"renewal of (?:the )?(?:agreement|contract|term)",
)


def _is_renewal_topic(heading: str, body: str) -> bool:
    """Whether a clause is about renewal, not just mentioning it.

    A heading that names renewal always counts. Otherwise the body
    must carry a classification signal or a renewal-term phrase —
    a passing "on renewal" in an unrelated clause does not.
    """
    if re.search(r"renew", heading, re.IGNORECASE):
        return True
    text = body.lower()
    return any(
        re.search(pattern, text)
        for pattern in (
            *_AUTO_PATTERNS,
            *_MANUAL_PATTERNS,
            *_NO_RENEWAL_PATTERNS,
            *_TOPIC_PATTERNS,
        )
    )


def _classify(heading: str, body: str) -> str:
    """Classify one renewal-topic clause as auto, manual or none.

    The specific signals win over the broad ones: a clause that
    says the agreement "shall renew by mutual written agreement"
    is manual, not automatic, even though it contains "shall renew".
    """
    text = f"{heading} {body}".lower()
    if any(re.search(p, text) for p in _NO_RENEWAL_PATTERNS):
        return "none"
    if any(re.search(p, text) for p in _MANUAL_PATTERNS):
        return "manual"
    if any(re.search(p, text) for p in _AUTO_PATTERNS):
        return "auto"
    return "unclear"


def _extract_terms(
    renewal_text: str, full_text: str
) -> tuple[tuple[str, float] | None, tuple[str, float] | None]:
    """The initial and renewal terms stated in a contract.

    The initial term is the duration after "initial term of/is" —
    searched in the full text, because it usually lives in the Term
    clause, not the renewal clause. The renewal term is the duration
    after "renewal term of/is", "successive terms of", or "renew(s)
    for" — searched only in the renewal clauses, so a payment term
    elsewhere in the contract is never mistaken for one. A bare
    "term of 12 months" in a renewal clause is the initial term —
    the renewal term is only taken from a phrase that names it.
    """
    initial: tuple[str, float] | None = None
    renewal: tuple[str, float] | None = None
    match = re.search(
        rf"initial term\b[^.\n;]{{0,80}}?{_COUNT}[\s-]+"
        r"(?:days?|weeks?|months?|years?)\b",
        full_text,
        re.IGNORECASE,
    )
    if match:
        initial = _parse_duration(match.group(0))
    else:
        match = re.search(
            rf"\bterm of\b[^.\n;]{{0,80}}?{_COUNT}[\s-]+"
            r"(?:days?|weeks?|months?|years?)\b",
            renewal_text,
            re.IGNORECASE,
        )
        if match:
            initial = _parse_duration(match.group(0))
    for pattern in (
        (
            rf"renewal terms? (?:of|is|shall be)\s+{_COUNT}[\s-]+"
            r"(?:days?|weeks?|months?|years?)\b"
        ),
        (
            rf"successive (?:terms?|periods?) of\s+{_COUNT}[\s-]+"
            r"(?:days?|weeks?|months?|years?)\b"
        ),
        (
            rf"additional (?:terms?|periods?) of\s+{_COUNT}[\s-]+"
            r"(?:days?|weeks?|months?|years?)\b"
        ),
        (
            rf"renew(?:s|ed)? (?:for )?(?:successive )?"
            rf"{_COUNT}[\s-]+(?:days?|weeks?|months?|years?)\b"
        ),
    ):
        match = re.search(pattern, renewal_text, re.IGNORECASE)
        if match:
            renewal = _parse_duration(match.group(0))
            break
    return initial, renewal


def check_renewal(text: str) -> RenewalReport:
    """Check the renewal terms of *text*.

    Renewal-topic clauses are found by heading or body ("renew",
    "renewal"). Each is classified; auto-renewal wins over manual
    when a contract somehow states both, because the automatic
    reading is the one that traps the reader. Terms and the notice
    window are taken from the renewal clauses, in document order.
    With no renewal clause the report is kind "none" with no
    issues — most contracts simply do not renew.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_renewal_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return RenewalReport(kind="none")
    kinds = [_classify(heading, body) for _, heading, body in topic]
    if "auto" in kinds:
        kind = "auto"
    elif "manual" in kinds:
        kind = "manual"
    elif "none" in kinds:
        kind = "none"
    else:
        kind = "unclear"
    explicit_no_renewal = kind == "none" and any(
        re.search(p, f"{h} {b}".lower())
        for _, h, b in topic
        for p in _NO_RENEWAL_PATTERNS
    )
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    initial, renewal = _extract_terms(joined, text)
    notice_days = _parse_notice_days(joined)
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[RenewalIssue] = []
    if kind == "auto":
        if notice_days is None:
            issues.append(
                RenewalIssue(
                    kind="no_notice_window",
                    message=(
                        "This contract renews automatically but never "
                        "says how to stop it — no opt-out notice window "
                        "is stated."
                    ),
                    clause_index=first_index,
                    clause_heading=first_heading,
                )
            )
        elif notice_days < MIN_NOTICE_DAYS:
            issues.append(
                RenewalIssue(
                    kind="short_notice",
                    message=(
                        f"Auto-renewal with only {notice_days} days to "
                        f"opt out — shorter than the {MIN_NOTICE_DAYS}-day "
                        "floor a reviewer should ask for, and easy to miss."
                    ),
                    clause_index=first_index,
                    clause_heading=first_heading,
                )
            )
        if renewal is None:
            issues.append(
                RenewalIssue(
                    kind="unstated_renewal_term",
                    message=(
                        "This contract renews automatically but never "
                        "says for how long each renewal lasts."
                    ),
                    clause_index=first_index,
                    clause_heading=first_heading,
                )
            )
        elif initial is not None and renewal[1] > initial[1]:
            issues.append(
                RenewalIssue(
                    kind="longer_renewal",
                    message=(
                        f"Each renewal ({renewal[0]}) is longer than the "
                        f"initial term ({initial[0]}) — the commitment "
                        "grows on every renewal."
                    ),
                    clause_index=first_index,
                    clause_heading=first_heading,
                )
            )
    return RenewalReport(
        kind=kind,
        initial_term=initial[0] if initial else None,
        initial_term_months=initial[1] if initial else None,
        renewal_term=renewal[0] if renewal else None,
        renewal_term_months=renewal[1] if renewal else None,
        notice_days=notice_days,
        clause_indices=tuple(index for index, _, _ in topic),
        explicit_no_renewal=explicit_no_renewal,
        issues=tuple(issues),
    )


def renewal_to_dict(report: RenewalReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "initial_term": report.initial_term,
        "initial_term_months": report.initial_term_months,
        "renewal_term": report.renewal_term,
        "renewal_term_months": report.renewal_term_months,
        "notice_days": report.notice_days,
        "clause_indices": list(report.clause_indices),
        "explicit_no_renewal": report.explicit_no_renewal,
        "issues": [
            {
                "kind": issue.kind,
                "message": issue.message,
                "clause_index": issue.clause_index,
                "clause_heading": issue.clause_heading,
            }
            for issue in report.issues
        ],
    }


def render_renewal_json(report: RenewalReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(renewal_to_dict(report), indent=2)


def render_renewal_markdown(report: RenewalReport, source: str = "") -> str:
    """Render *report* as a Markdown renewal report."""
    lines = ["# Renewal", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "auto": "Automatic renewal",
        "manual": "Renewal by agreement",
        "none": "No renewal",
        "unclear": "Renewal clause unclear",
    }
    lines.append(f"Renewal: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "none" and not report.explicit_no_renewal:
        lines.append("No renewal clause found — the contract does not renew.")
        lines.append("")
        return "\n".join(lines)
    if report.explicit_no_renewal:
        lines.append("The contract states it does not renew automatically.")
        lines.append("")
    if report.clause_indices:
        lines.append(
            "Renewal clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    lines.append(f"- **Initial term:** {report.initial_term or 'Not stated'}")
    lines.append(f"- **Renewal term:** {report.renewal_term or 'Not stated'}")
    notice = (
        f"{report.notice_days} days" if report.notice_days is not None else "Not stated"
    )
    lines.append(f"- **Opt-out notice window:** {notice}")
    lines.append("")
    if report.issues:
        lines.append("## Issues")
        lines.append("")
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append("No renewal issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

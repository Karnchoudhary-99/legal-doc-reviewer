"""Termination check for a contract.

Termination decides how the contract ends — and three things in
that clause routinely trap a reader:

* *One-sided termination for convenience* — only one party may
  walk away at will, while the other is locked in. In a sale or
  a strategy change, the locked-in side cannot exit a deal that
  no longer works for it.
* *A short cure period* — the breaching party gets a week to fix
  a breach before the other side may terminate. Thirty days is
  the floor a reviewer should ask for; anything shorter is easy
  to miss and hard to meet.
* *Immediate termination with no cure* — a breach ends the
  contract on the spot, with no chance to fix it. A missed
  delivery or a late invoice becomes a termination event.

Three guards keep the check honest:

* *A mention is not a termination clause.* A clause counts only
  when its heading names termination, or its body talks about
  terminating the agreement ("may terminate", "terminate this
  agreement", "termination for cause") — a passing "termination
  of any Statement of Work" in an unrelated clause does not
  count.
* *Notice is the cure window.* A breach termination "on 30 days'
  written notice" gives the breaching party those 30 days to put
  things right, so the notice period counts as the cure period
  when no separate cure period is stated. Nothing is invented
  beyond that: a cure period that cannot be extracted is
  reported as unstated, not guessed.
* *Nothing is invented.* Who may terminate for convenience, how
  much notice is required, and whether a breach can be cured are
  reported exactly as written, with the clause they came from.
  A contract with no termination clause says so instead of
  guessing — silence is reported, not flagged.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "TerminationIssue",
    "TerminationReport",
    "check_termination",
    "render_termination_json",
    "render_termination_markdown",
    "termination_to_dict",
]

#: A cure period shorter than this is easy to miss and hard to meet.
MIN_CURE_DAYS = 30

#: Convenience signals — a party may walk away at will.
_CONVENIENCE_PATTERNS = (
    r"terminate (?:this )?(?:agreement|contract) for convenience",
    r"termination for convenience",
    r"terminate (?:this )?(?:agreement|contract) at will",
)

#: Cause signals — termination follows a breach.
_CAUSE_PATTERNS = (
    r"terminate (?:this )?(?:agreement|contract) for (?:cause|material breach)",
    r"termination for (?:cause|material breach)",
    r"terminate (?:this )?(?:agreement|contract) (?:upon|on) (?:a )?material breach",
    r"terminate (?:this )?(?:agreement|contract) (?:if|when) (?:a )?(?:party )?breaches",
    r"upon (?:a )?material breach",
    r"for (?:a )?material breach",
)

#: Immediate-termination signals — the contract ends on the spot.
_IMMEDIATE_PATTERNS = (
    r"terminate (?:this )?(?:agreement|contract) immediately",
    r"termination (?:shall be )?effective immediately",
    r"terminate (?:this )?(?:agreement|contract) with immediate effect",
    r"immediate termination",
)


def _parse_cure_days(text: str) -> int | None:
    """The cure period in days, if one is stated.

    "Cured within 30 days of written notice", "a cure period of
    14 days", or a breach termination "on 30 days' written
    notice" — the notice period is the cure window when no
    separate cure period is stated. Returns None when no period
    is stated.
    """
    match = re.search(r"cur(?:e|ed) within\s+(\d+)\s+days?", text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    match = re.search(r"cure period of\s+(\d+)\s+days?", text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    match = re.search(r"not cured within\s+(\d+)\s+days?", text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    match = re.search(
        r"on\s+(\d+)\s+days?['\u2019]?\s+written notice",
        text,
        re.IGNORECASE,
    )
    if match:
        return int(match.group(1))
    return None


def _parse_convenience_notice_days(text: str) -> int | None:
    """The convenience-termination notice period, if stated.

    "Terminate for convenience on 90 days' written notice" — the
    number is the notice period. Returns None when no period is
    stated.
    """
    match = re.search(
        r"for convenience.{0,60}?(\d+)\s+days?['\u2019]?\s+"
        r"(?:prior\s+)?(?:written\s+)?notice",
        text,
        re.IGNORECASE,
    )
    if match:
        return int(match.group(1))
    return None


def _convenience_side(text: str) -> str | None:
    """Which side may terminate for convenience.

    "Either party", "each party" or "both parties" is symmetric.
    "Only one party may terminate for convenience", or one side
    free while the other is barred, is one-sided. Anything else
    is unstated, not guessed.
    """
    if re.search(
        r"(?:either|each|both) part(?:y|ies) may terminate",
        text,
        re.IGNORECASE,
    ):
        return "either"
    if re.search(r"only one party may terminate", text, re.IGNORECASE):
        return "one"
    if re.search(r"only (?:the )?[\w ]+? may terminate", text, re.IGNORECASE):
        return "one"
    free = re.search(
        r"(?:the )?([A-Z][A-Za-z ]*?) may terminate",
        text,
    )
    barred = re.search(
        r"(?:the )?([A-Z][A-Za-z ]*?) may not terminate",
        text,
    )
    if (
        free
        and barred
        and free.group(1).strip().lower() != barred.group(1).strip().lower()
    ):
        return "one"
    return None


@dataclass(frozen=True)
class TerminationIssue:
    """One thing about the termination terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class TerminationReport:
    """The termination check over one contract.

    ``kind`` is "present" (a termination clause was found) or
    "silent" (no such clause — reported, not flagged).
    ``convenience`` is "either" (both sides may terminate at
    will), "one" (only one side may), or None when the contract
    states no convenience termination or does not say who may use
    it.
    ``convenience_notice_days`` is the notice period for a
    convenience termination; ``cause`` is whether the contract
    may be terminated for breach; ``cure_days`` is the period the
    breaching party gets to fix the breach; ``immediate`` is
    whether a breach ends the contract on the spot.
    """

    kind: str = "silent"
    convenience: str | None = None
    convenience_notice_days: int | None = None
    cause: bool = False
    cure_days: int | None = None
    immediate: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[TerminationIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a termination clause was found at all."""
        return self.kind != "silent"


def _is_termination_topic(heading: str, body: str) -> bool:
    """Whether a clause is about terminating the agreement.

    A heading that names termination always counts. Otherwise the
    body must talk about terminating the agreement — a passing
    "termination of any Statement of Work" in an unrelated clause
    does not count.
    """
    if re.search(r"terminat", heading, re.IGNORECASE):
        return True
    text = body.lower()
    return bool(
        re.search(r"may terminate", text)
        or re.search(r"terminate (?:this )?(?:agreement|contract)", text)
        or re.search(r"termination for (?:cause|convenience|material breach)", text)
    )


def check_termination(text: str) -> TerminationReport:
    """Check the termination terms of *text*.

    Termination clauses are found by heading or body. Convenience,
    cause, cure and immediacy are taken from those clauses, in
    document order. With no termination clause the report is kind
    "silent" with no issues — many contracts simply leave
    termination to the background law.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_termination_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return TerminationReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    has_convenience = bool(
        any(re.search(p, joined, re.IGNORECASE) for p in _CONVENIENCE_PATTERNS)
    )
    convenience = None
    notice_days = None
    if has_convenience:
        convenience = _convenience_side(joined)
        notice_days = _parse_convenience_notice_days(joined)
    cause = bool(any(re.search(p, joined, re.IGNORECASE) for p in _CAUSE_PATTERNS))
    immediate = bool(
        any(re.search(p, joined, re.IGNORECASE) for p in _IMMEDIATE_PATTERNS)
    )
    cure_days = _parse_cure_days(joined) if cause else None
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[TerminationIssue] = []
    if convenience == "one":
        issues.append(
            TerminationIssue(
                kind="one_sided_convenience",
                message=(
                    "Only one party may terminate this agreement for "
                    "convenience — the other party is locked in. In "
                    "a sale or a strategy change, the locked-in side "
                    "cannot exit a deal that no longer works for it."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if cause and cure_days is not None and cure_days < MIN_CURE_DAYS:
        issues.append(
            TerminationIssue(
                kind="short_cure",
                message=(
                    f"A breach must be cured within {cure_days} days — "
                    f"shorter than the {MIN_CURE_DAYS}-day floor a "
                    "reviewer should ask for, and easy to miss and "
                    "hard to meet."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if cause and immediate and cure_days is None:
        issues.append(
            TerminationIssue(
                kind="immediate_no_cure",
                message=(
                    "A breach ends this agreement immediately, with "
                    "no chance to fix it — a missed delivery or a "
                    "late invoice becomes a termination event."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    return TerminationReport(
        kind="present",
        convenience=convenience,
        convenience_notice_days=notice_days,
        cause=cause,
        cure_days=cure_days,
        immediate=immediate,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def termination_to_dict(report: TerminationReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "convenience": report.convenience,
        "convenience_notice_days": report.convenience_notice_days,
        "cause": report.cause,
        "cure_days": report.cure_days,
        "immediate": report.immediate,
        "clause_indices": list(report.clause_indices),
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


def render_termination_json(report: TerminationReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(termination_to_dict(report), indent=2)


def render_termination_markdown(report: TerminationReport, source: str = "") -> str:
    """Render *report* as a Markdown termination report."""
    lines = ["# Termination", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Termination clause present",
        "silent": "No termination clause",
    }
    lines.append(f"Termination: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No termination clause found — the contract leaves "
            "termination to the background law."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Termination clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    convenience = {
        "either": "Either party",
        "one": "One party only",
    }.get(report.convenience, "Not stated")
    lines.append(f"- **Termination for convenience:** {convenience}")
    notice = (
        f"{report.convenience_notice_days} days"
        if report.convenience_notice_days is not None
        else "Not stated"
    )
    lines.append(f"- **Convenience notice period:** {notice}")
    lines.append("- **Termination for cause:** " + ("Yes" if report.cause else "No"))
    cure = f"{report.cure_days} days" if report.cure_days is not None else "Not stated"
    lines.append(f"- **Cure period:** {cure}")
    lines.append(
        "- **Immediate termination:** " + ("Yes" if report.immediate else "No")
    )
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
        lines.append("No termination issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

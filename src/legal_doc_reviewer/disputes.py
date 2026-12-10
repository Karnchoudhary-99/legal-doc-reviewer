"""Governing law and dispute resolution check for a contract.

When the relationship breaks down, the disputes clause decides
where the fight happens and under which law — and four things in
that clause routinely trap a reader:

* *Arbitration with no seat* — the contract says "binding
  arbitration" but never says where, so the parties argue about
  the forum before they argue about the dispute.
* *Arbitration with no rules* — no ICC, AAA, JAMS or other rules
  are named, so there is no agreed procedure, no agreed
  appointment mechanism, and no agreed timetable.
* *A jury waiver* — one clause quietly gives up the right to a
  jury trial, which many readers do not notice until they need
  it.
* *A disputes clause with no governing law* — the contract sets
  up a forum but never says which law applies, so the parties
  argue about the law before they argue about the dispute.

Three guards keep the check honest:

* *A mention is not a disputes clause.* A clause counts only
  when its heading names governing law, disputes, arbitration,
  jurisdiction or venue, or its body states the governing law or
  a dispute mechanism ("governed by the laws of", "binding
  arbitration", "exclusive jurisdiction") — a passing "any
  dispute about the scope is resolved by the project manager" in
  an unrelated clause does not count.
* *Governing law is reported as written.* The law is taken from
  the clause's own words ("governed by the laws of Delaware")
  and reported with the clause it came from. A law that cannot
  be extracted is reported as unstated, not guessed.
* *Nothing is invented.* The mechanism (arbitration, mediation,
  litigation or unstated), the seat, the rules and the jury
  waiver are reported exactly as written. A contract with no
  disputes clause says so instead of guessing — silence is
  reported, not flagged, because many contracts simply leave
  disputes to the background law.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "DisputesIssue",
    "DisputesReport",
    "check_disputes",
    "disputes_to_dict",
    "render_disputes_json",
    "render_disputes_markdown",
]

#: Arbitration rules a reviewer expects to see named.
_ARBITRATION_RULES = (
    "ICC",
    "AAA",
    "JAMS",
    "LCIA",
    "SIAC",
    "UNCITRAL",
)

#: Jury-waiver signals — the right to a jury trial is given up.
_JURY_WAIVER_PATTERNS = (
    r"waives? (?:the )?right to a jury trial",
    r"waiver of (?:the )?right to a jury trial",
    r"jury trial (?:is )?waived",
    r"waives? trial by jury",
)


def _parse_governing_law(text: str) -> str | None:
    """The governing law as written, if one is stated.

    "Governed by the laws of Delaware", "governed by the laws of
    the State of New York" — the place is the law. Returns None
    when no governing law is stated.
    """
    match = re.search(
        r"governed by the laws of (?:the (?:State|state) of )?([^.,;]+)",
        text,
        re.IGNORECASE,
    )
    if match:
        return match.group(1).strip()
    return None


def _parse_arbitration_seat(text: str) -> str | None:
    """The seat of arbitration, if one is stated.

    "The seat of arbitration shall be London", "arbitration in
    Singapore" — the place is the seat. Returns None when no seat
    is stated.
    """
    match = re.search(
        r"seat of (?:the )?arbitration (?:shall be|is)?\s*([A-Z][A-Za-z]+)",
        text,
    )
    if match:
        return match.group(1)
    match = re.search(
        r"arbitration (?:shall take place )?in ([A-Z][A-Za-z]+)",
        text,
    )
    if match:
        return match.group(1)
    return None


def _parse_arbitration_rules(text: str) -> tuple[str, ...]:
    """The arbitration rules named in the clause, if any."""
    return tuple(rule for rule in _ARBITRATION_RULES if re.search(rf"\b{rule}\b", text))


def _mechanism(text: str) -> str:
    """How disputes are resolved: arbitration, mediation, litigation.

    Arbitration wins over mediation when both are named (a
    mediation-first clause that ends in arbitration is an
    arbitration clause). Litigation is the courts. Anything else
    is unstated, not guessed.
    """
    lowered = text.lower()
    if "arbitration" in lowered:
        return "arbitration"
    if "mediation" in lowered:
        return "mediation"
    if re.search(r"courts? of", lowered):
        return "litigation"
    if "exclusive jurisdiction" in lowered:
        return "litigation"
    if "litigation" in lowered:
        return "litigation"
    return "unstated"


@dataclass(frozen=True)
class DisputesIssue:
    """One thing about the disputes terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class DisputesReport:
    """The disputes check over one contract.

    ``kind`` is "present" (a disputes or governing-law clause was
    found) or "silent" (no such clause — reported, not flagged).
    ``governing_law`` is the law as written, or None when
    unstated; ``mechanism`` is "arbitration", "mediation",
    "litigation" or "unstated"; ``arbitration_seat`` and
    ``arbitration_rules`` describe an arbitration clause;
    ``jury_waiver`` is whether the right to a jury trial is given
    up.
    """

    kind: str = "silent"
    governing_law: str | None = None
    mechanism: str = "unstated"
    arbitration_seat: str | None = None
    arbitration_rules: tuple[str, ...] = ()
    jury_waiver: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[DisputesIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a disputes clause was found at all."""
        return self.kind != "silent"


def _is_disputes_topic(heading: str, body: str) -> bool:
    """Whether a clause is about governing law or disputes.

    A heading that names governing law, disputes, arbitration,
    jurisdiction or venue always counts. Otherwise the body must
    state the governing law or a dispute mechanism — a passing
    "any dispute about the scope" in an unrelated clause does
    not count.
    """
    heading_lower = heading.lower()
    if re.search(r"governing law", heading_lower):
        return True
    if re.search(r"dispute", heading_lower):
        return True
    if re.search(r"arbitration", heading_lower):
        return True
    if re.search(r"jurisdiction", heading_lower):
        return True
    if re.search(r"venue", heading_lower):
        return True
    text = body.lower()
    return bool(
        re.search(r"governed by the laws of", text)
        or re.search(r"disputes? shall be resolved", text)
        or re.search(r"binding arbitration", text)
        or re.search(r"exclusive jurisdiction", text)
    )


def check_disputes(text: str) -> DisputesReport:
    """Check the governing law and dispute terms of *text*.

    Disputes clauses are found by heading or body. The governing
    law, mechanism, arbitration seat and rules, and jury waiver
    are taken from those clauses, in document order. With no
    disputes clause the report is kind "silent" with no issues —
    many contracts simply leave disputes to the background law.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_disputes_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return DisputesReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    governing_law = _parse_governing_law(joined)
    mechanism = _mechanism(joined)
    seat = _parse_arbitration_seat(joined) if mechanism == "arbitration" else None
    rules = _parse_arbitration_rules(joined) if mechanism == "arbitration" else ()
    jury_waiver = bool(
        any(re.search(p, joined, re.IGNORECASE) for p in _JURY_WAIVER_PATTERNS)
    )
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[DisputesIssue] = []
    if mechanism == "arbitration" and seat is None:
        issues.append(
            DisputesIssue(
                kind="arbitration_no_seat",
                message=(
                    "This contract requires binding arbitration but "
                    "never says where — the parties argue about the "
                    "forum before they argue about the dispute."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if mechanism == "arbitration" and not rules:
        issues.append(
            DisputesIssue(
                kind="arbitration_no_rules",
                message=(
                    "This contract requires binding arbitration but "
                    "names no rules — no agreed procedure, no agreed "
                    "appointment mechanism, and no agreed timetable."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if jury_waiver:
        issues.append(
            DisputesIssue(
                kind="jury_waiver",
                message=(
                    "This contract waives the right to a jury trial — "
                    "a right many readers do not notice giving up "
                    "until they need it."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if governing_law is None:
        issues.append(
            DisputesIssue(
                kind="no_governing_law",
                message=(
                    "This contract sets up a way to resolve disputes "
                    "but never says which law applies — the parties "
                    "argue about the law before they argue about the "
                    "dispute."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    return DisputesReport(
        kind="present",
        governing_law=governing_law,
        mechanism=mechanism,
        arbitration_seat=seat,
        arbitration_rules=rules,
        jury_waiver=jury_waiver,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def disputes_to_dict(report: DisputesReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "governing_law": report.governing_law,
        "mechanism": report.mechanism,
        "arbitration_seat": report.arbitration_seat,
        "arbitration_rules": list(report.arbitration_rules),
        "jury_waiver": report.jury_waiver,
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


def render_disputes_json(report: DisputesReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(disputes_to_dict(report), indent=2)


def render_disputes_markdown(report: DisputesReport, source: str = "") -> str:
    """Render *report* as a Markdown disputes report."""
    lines = ["# Governing Law and Disputes", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Disputes clause present",
        "silent": "No disputes clause",
    }
    lines.append(f"Disputes: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No disputes clause found — the contract leaves "
            "disputes to the background law."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Disputes clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    lines.append(f"- **Governing law:** {report.governing_law or 'Not stated'}")
    mechanism = {
        "arbitration": "Arbitration",
        "mediation": "Mediation",
        "litigation": "Litigation",
        "unstated": "Not stated",
    }.get(report.mechanism, report.mechanism)
    lines.append(f"- **Mechanism:** {mechanism}")
    lines.append(f"- **Arbitration seat:** {report.arbitration_seat or 'Not stated'}")
    rules = (
        ", ".join(report.arbitration_rules)
        if report.arbitration_rules
        else "Not stated"
    )
    lines.append(f"- **Arbitration rules:** {rules}")
    lines.append("- **Jury trial waived:** " + ("Yes" if report.jury_waiver else "No"))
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
        lines.append("No disputes issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

"""Warranty check for a contract.

The warranty clause is where a provider promises the work will
actually be fit for what was bought — and six things in that
clause routinely trap a reader:

* *Everything disclaimed* — the deliverables are provided "as
  is" and all warranties are disclaimed, so the client pays for
  work nobody stands behind.
* *Nothing promised* — the clause disclaims the implied
  warranties but states no express warranty at all, so there is
  no promise to enforce.
* *A very short warranty period* — cover that expires in under
  90 days usually runs out before a defect in real use shows
  itself.
* *No remedy* — a warranty is promised but the clause never
  says what happens when it is breached: no repair, no
  replacement, no re-performance, no refund.
* *An exclusive remedy with no refund* — repair or replacement
  is the sole remedy, so if the provider cannot fix the work
  the client still cannot get its money back.
* *A very short claim window* — a claim must be notified in
  under 15 days after discovery, so a defect found while the
  responsible team is away is lost before it is reported.

Four guards keep the check honest:

* *A mention is not a warranty clause.* A clause counts only
  when its heading names warranties or representations, or its
  body states a warranty or a disclaimer ("warrants that",
  "represents and warrants", "disclaims ... warranties") — a
  passing "fees exclude warranty costs" in a payment clause,
  or "breach of warranty" inside an indemnity, does not count.
* *Disclaiming implied warranties is normal.* A clause that
  gives express warranties and disclaims the implied ones
  (merchantability, fitness for a particular purpose) is
  reported as written, not flagged — the trap is disclaiming
  everything, or promising nothing.
* *Periods are reported as written.* "Twelve (12) months" is
  reported in those words and converted to days only for the
  short-period test (a month counts as 30 days, a year as
  365); an unstated period is reported, not guessed, and is
  not flagged on its own.
* *Nothing is invented.* Who warrants, what is warranted, the
  period, the disclaimer, the remedy and the claim window are
  reported exactly as written. A contract with no warranty
  clause says so instead of guessing — silence is reported,
  not flagged, because many contracts leave warranties to the
  background law (the missing-clause check covers the types
  that normally carry one).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "WarrantyIssue",
    "WarrantyReport",
    "check_warranty",
    "render_warranty_json",
    "render_warranty_markdown",
    "warranty_to_dict",
]

_PROVIDER_WORDS = r"(?:provider|beta|vendor|supplier|contractor|service provider)"
_CLIENT_WORDS = r"(?:client|acme|customer)"

#: What an express warranty can promise.
_SCOPE_PATTERNS = {
    "professional_services": (
        r"professional (?:and workmanlike )?manner",
        r"workmanlike manner",
        r"qualified (?:and experienced )?personnel",
        r"industry standards",
    ),
    "conformance": (
        (
            r"conform(?:s|ing)? (?:in all material respects |materially )?"
            r"(?:to|with) (?:the )?(?:specifications|documentation|requirements)"
        ),
        r"in accordance with (?:the )?(?:specifications|documentation)",
    ),
    "non_infringement": (
        r"(?:will not|does not|shall not) infringe",
        r"non-?infringement",
        r"free from (?:any )?infringement",
    ),
    "compliance_with_law": (
        r"compl(?:y|ies|iance) with (?:all )?applicable laws?",
        r"in compliance with (?:all )?applicable laws?",
    ),
    "no_malware": (
        r"free from (?:viruses|malware|malicious code)",
        r"no (?:viruses|malware|malicious code)",
        r"does not contain (?:any )?(?:viruses|malware|malicious code)",
    ),
    "authority": (
        r"authority to enter into",
        r"duly authori[sz]ed to (?:enter|execute)",
        r"power to execute",
    ),
}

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
    "fourteen": 14,
    "fifteen": 15,
    "thirty": 30,
    "forty-five": 45,
    "sixty": 60,
    "ninety": 90,
    "twelve": 12,
}

_UNIT_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}

_DURATION = (
    r"(?P<dur>(?P<amount>\d+|" + "|".join(_NUMBER_WORDS) + r")"
    r"(?:\s*\(\d+\))?\s*(?P<unit>days?|weeks?|months?|years?))"
)


def _duration_days(match: re.Match) -> tuple[int, str]:
    """A duration match as (days, as written)."""
    amount = match.group("amount")
    value = int(amount) if amount.isdigit() else _NUMBER_WORDS[amount]
    unit = match.group("unit").rstrip("s")
    return value * _UNIT_DAYS[unit], match.group("dur")


def _parse_warrantor(text: str) -> str:
    """Who gives the warranties, as written.

    "mutual" (each party), "provider", "client", or "none"
    (the clause only disclaims).
    """
    lowered = text.lower()
    if re.search(r"each party (?:represents and )?warrants", lowered):
        return "mutual"
    provider = bool(
        re.search(rf"(?:the )?{_PROVIDER_WORDS} (?:represents and )?warrants", lowered)
    )
    client = bool(
        re.search(rf"(?:the )?{_CLIENT_WORDS} (?:represents and )?warrants", lowered)
    )
    if provider and client:
        return "mutual"
    if provider:
        return "provider"
    if client:
        return "client"
    return "none"


def _parse_scope(text: str) -> tuple[str, ...]:
    """The express warranties promised, as written."""
    lowered = text.lower()
    found: list[str] = []
    for category, patterns in _SCOPE_PATTERNS.items():
        if any(re.search(pattern, lowered) for pattern in patterns):
            found.append(category)
    return tuple(found)


def _parse_disclaimer(text: str) -> str:
    """The disclaimer, as written: "all", "implied" or "none"."""
    lowered = text.lower()
    if re.search(r"disclaims? (?:all|any and all) warranties", lowered):
        return "all"
    if re.search(r"no warranties of any kind", lowered):
        return "all"
    if re.search(r"\"?as is\"?[^.]*disclaim", lowered) or re.search(
        r"disclaim[^.]*\"?as is\"?", lowered
    ):
        return "all"
    if re.search(r"disclaims?[^.]*implied warranties", lowered):
        return "implied"
    if re.search(r"implied warranties[^.]*disclaimed", lowered):
        return "implied"
    return "none"


def _parse_period(text: str) -> tuple[int | None, str | None]:
    """The warranty period as (days, as written), or unstated."""
    lowered = text.lower()
    for pattern in (
        rf"warranty period (?:is|of) {_DURATION}",
        rf"period of {_DURATION} (?:from|following|after)",
        rf"warrants?[^.]{{0,80}}?for (?:a period of )?{_DURATION}",
    ):
        match = re.search(pattern, lowered)
        if match:
            return _duration_days(match)
    return None, None


def _parse_remedy(text: str) -> tuple[str, bool]:
    """The remedy for breach of warranty, and whether exclusive.

    "repair_replace_refund", "repair_replace", "refund" or
    "unstated".
    """
    lowered = text.lower()
    repair = bool(
        re.search(r"repair or replace", lowered)
        or re.search(r"re-?perform", lowered)
        or re.search(r"(?:shall|will) (?:repair|replace|correct)", lowered)
    )
    refund = bool(re.search(r"refund", lowered))
    exclusive = bool(re.search(r"(?:sole and )?exclusive remedy", lowered))
    if repair and refund:
        return "repair_replace_refund", exclusive
    if repair:
        return "repair_replace", exclusive
    if refund:
        return "refund", exclusive
    return "unstated", exclusive


def _parse_claim_notice_days(text: str) -> int | None:
    """Days after discovery a claim must be notified in."""
    lowered = text.lower()
    match = re.search(
        rf"(?:notify|notice|claim)[^.]*?within {_DURATION} "
        r"(?:after|of) (?:discovery|discovering|becoming aware)",
        lowered,
    )
    if match:
        return _duration_days(match)[0]
    return None


@dataclass(frozen=True)
class WarrantyIssue:
    """One thing about the warranty terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class WarrantyReport:
    """The warranty check over one contract.

    ``kind`` is "present" or "silent" (no warranty clause —
    reported, not flagged). ``warrantor`` is "mutual",
    "provider", "client" or "none"; ``scope`` lists the express
    warranties promised; ``period_days`` / ``period_as_written``
    are the warranty period; ``disclaimer`` is "all", "implied"
    or "none"; ``remedy`` is "repair_replace_refund",
    "repair_replace", "refund" or "unstated", with
    ``exclusive_remedy`` whether it is the sole remedy;
    ``claim_notice_days`` is the claim notification window.
    """

    kind: str = "silent"
    warrantor: str = "none"
    scope: tuple[str, ...] = ()
    period_days: int | None = None
    period_as_written: str | None = None
    disclaimer: str = "none"
    remedy: str = "unstated"
    exclusive_remedy: bool = False
    claim_notice_days: int | None = None
    clause_indices: tuple[int, ...] = ()
    issues: tuple[WarrantyIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a warranty clause was found at all."""
        return self.kind != "silent"


def _is_warranty_topic(heading: str, body: str) -> bool:
    """Whether a clause is about warranties.

    A heading that names warranties or representations always
    counts. Otherwise the body must state a warranty or a
    disclaimer — "breach of warranty" inside an indemnity, or
    "fees exclude warranty costs" in a payment clause, does
    not count.
    """
    if re.search(r"warrant|representations", heading.lower()):
        return True
    text = body.lower()
    return bool(
        re.search(r"\bwarrants? that\b", text)
        or re.search(r"represents and warrants", text)
        or re.search(r"warranty period", text)
        or re.search(r"disclaims?[^.]*warrant", text)
        or re.search(r"no warranties of any kind", text)
        or re.search(r"express warranties", text)
    )


def check_warranty(text: str) -> WarrantyReport:
    """Check the warranty terms of *text*.

    Warranty clauses are found by heading or body. Who
    warrants, what is promised, the period, the disclaimer,
    the remedy and the claim window are taken from those
    clauses, in document order. With no warranty clause the
    report is kind "silent" with no issues.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_warranty_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return WarrantyReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    warrantor = _parse_warrantor(joined)
    scope = _parse_scope(joined)
    disclaimer = _parse_disclaimer(joined)
    period_days, period_as_written = _parse_period(joined)
    remedy, exclusive = _parse_remedy(joined)
    claim_days = _parse_claim_notice_days(joined)
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[WarrantyIssue] = []

    def issue(kind: str, message: str) -> None:
        issues.append(
            WarrantyIssue(
                kind=kind,
                message=message,
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )

    if disclaimer == "all":
        issue(
            "all_warranties_disclaimed",
            "All warranties are disclaimed and the work is "
            "provided as is, so the client pays for work nobody "
            "stands behind.",
        )
    elif not scope:
        issue(
            "no_express_warranty",
            "The clause states no express warranty at all, so "
            "there is no promise about the quality of the work "
            "to enforce.",
        )
    if period_days is not None and period_days < 90:
        issue(
            "short_warranty_period",
            f"The warranty period is only {period_as_written}, "
            "so cover usually runs out before a defect in real "
            "use shows itself.",
        )
    if scope and remedy == "unstated":
        issue(
            "no_warranty_remedy",
            "A warranty is promised but the clause never says "
            "what happens when it is breached — no repair, no "
            "replacement, no re-performance and no refund.",
        )
    if exclusive and remedy == "repair_replace":
        issue(
            "exclusive_remedy_no_refund",
            "Repair or replacement is the sole and exclusive "
            "remedy, so if the provider cannot fix the work "
            "the client still cannot get its money back.",
        )
    if claim_days is not None and claim_days < 15:
        issue(
            "short_claim_notice",
            f"A warranty claim must be notified within "
            f"{claim_days} days after discovery, so a defect "
            "found while the responsible team is away is lost "
            "before it is reported.",
        )
    return WarrantyReport(
        kind="present",
        warrantor=warrantor,
        scope=scope,
        period_days=period_days,
        period_as_written=period_as_written,
        disclaimer=disclaimer,
        remedy=remedy,
        exclusive_remedy=exclusive,
        claim_notice_days=claim_days,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def warranty_to_dict(report: WarrantyReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "warrantor": report.warrantor,
        "scope": list(report.scope),
        "period_days": report.period_days,
        "period_as_written": report.period_as_written,
        "disclaimer": report.disclaimer,
        "remedy": report.remedy,
        "exclusive_remedy": report.exclusive_remedy,
        "claim_notice_days": report.claim_notice_days,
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


def render_warranty_json(report: WarrantyReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(warranty_to_dict(report), indent=2)


_SCOPE_LABELS = {
    "professional_services": "Professional and workmanlike services",
    "conformance": "Conformance to the specifications",
    "non_infringement": "Non-infringement",
    "compliance_with_law": "Compliance with applicable law",
    "no_malware": "Free from malware",
    "authority": "Authority to enter into the agreement",
}

_WARRANTOR_LABELS = {
    "mutual": "Mutual (each party warrants)",
    "provider": "Provider only",
    "client": "Client only",
    "none": "None stated",
}

_DISCLAIMER_LABELS = {
    "all": "All warranties disclaimed (as is)",
    "implied": "Implied warranties disclaimed",
    "none": "None",
}

_REMEDY_LABELS = {
    "repair_replace_refund": "Repair, replace or re-perform, then refund",
    "repair_replace": "Repair, replace or re-perform",
    "refund": "Refund",
    "unstated": "Not stated",
}


def render_warranty_markdown(report: WarrantyReport, source: str = "") -> str:
    """Render *report* as a Markdown warranty report."""
    lines = ["# Warranty", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Warranty clause present",
        "silent": "No warranty clause",
    }
    lines.append(f"Warranty: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No warranty clause found — the contract leaves "
            "warranties to the background law."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Warranty clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    lines.append(
        "- **Warrantor:** " + _WARRANTOR_LABELS.get(report.warrantor, report.warrantor)
    )
    scope = (
        ", ".join(_SCOPE_LABELS.get(item, item) for item in report.scope)
        or "None stated"
    )
    lines.append(f"- **Express warranties:** {scope}")
    period = (
        f"{report.period_as_written} ({report.period_days} days)"
        if report.period_as_written
        else "Not stated"
    )
    lines.append(f"- **Warranty period:** {period}")
    lines.append(
        "- **Disclaimer:** "
        + _DISCLAIMER_LABELS.get(report.disclaimer, report.disclaimer)
    )
    remedy = _REMEDY_LABELS.get(report.remedy, report.remedy)
    if report.exclusive_remedy:
        remedy += " (sole and exclusive remedy)"
    lines.append(f"- **Remedy:** {remedy}")
    claim = (
        f"Within {report.claim_notice_days} days after discovery"
        if report.claim_notice_days is not None
        else "Not stated"
    )
    lines.append(f"- **Claim notice:** {claim}")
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
        lines.append("No warranty issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

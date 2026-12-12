"""Service levels (SLA) check for a contract.

A service level clause promises how available a hosted
service will be and what happens when it is not — but the
details routinely leave the customer with a promise that
cannot be enforced or a remedy that is not worth claiming:

* *No availability commitment* — the clause talks about
  service levels without ever stating a number, so there
  is nothing to measure a failure against.
* *Low availability* — a commitment under 99% allows more
  than seven hours of downtime a month and still counts
  as the provider keeping its word.
* *Target, not commitment* — the number is only a target
  the provider will use reasonable endeavours to hit, so
  missing it breaches nothing.
* *No measurement period* — nobody says whether the
  percentage is measured monthly, quarterly or over the
  whole term, and a bad month can hide inside a good year.
* *No service credits* — missing the level costs the
  provider nothing.
* *Low credit cap* — credits are capped at ten percent
  of the fees or less, so even a total outage is cheap.
* *Sole remedy* — the credits are the customer's sole
  and exclusive remedy, barring any other claim for the
  outage however bad it was.
* *Short claim window* — credits must be claimed within
  a few days or they are forfeited, so a customer who
  does not watch the calendar loses them.
* *No chronic-failure exit* — repeated failures month
  after month never give the customer a right to walk
  away.
* *No reporting* — the provider never has to report the
  availability it achieved, so the customer must detect
  and prove every failure itself.

Guards keep the check honest:

* *A mention is not an SLA.* A clause counts only when
  its heading names service levels, availability or
  uptime, or its body states an availability/uptime
  percentage, service credits, or a service level
  commitment. Goods being "available for delivery", a
  party being "available" for a meeting, or support
  hours with no availability promise are not this
  clause.
* *Nothing is invented.* The percentage, the measurement
  period, the credit cap and the claim window are
  reported exactly as written. A contract with no
  service level clause says so instead of guessing —
  silence is reported, not flagged.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "ServiceLevelsIssue",
    "ServiceLevelsReport",
    "check_service_levels",
    "render_service_levels_json",
    "render_service_levels_markdown",
    "service_levels_to_dict",
]

#: What downtime the clause takes out of the measurement.
_EXCLUSION_PATTERNS = {
    "scheduled_maintenance": (
        r"scheduled maintenance",
        r"planned maintenance",
        r"maintenance windows?",
    ),
    "emergency_maintenance": (r"emergency maintenance",),
    "force_majeure": (
        r"force majeure",
        r"beyond (?:its|the provider'?s|our) reasonable control",
    ),
    "customer_caused": (
        r"caused by (?:the )?(?:customer|client)",
        r"customer'?s (?:equipment|network|acts|omissions)",
        r"client'?s (?:equipment|network|acts|omissions)",
    ),
    "third_party": (
        r"third[- ]party (?:services|networks|providers)",
        r"internet (?:service )?provider",
    ),
}

_NUMBER_WORDS = {
    "five": 5,
    "seven": 7,
    "ten": 10,
    "fourteen": 14,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    "forty-five": 45,
    "sixty": 60,
    "ninety": 90,
}

_NUMBER = (
    r"(?:\d+|five|seven|ten|fourteen|fifteen|twenty|thirty"
    r"|forty-five|sixty|ninety)(?:\s*\(\d+\))?"
)

_PERCENT = r"(\d+(?:\.\d+)?)\s*(?:%|percent|per cent)"


def _number_value(raw: str) -> int:
    digits = re.search(r"\((\d+)\)", raw)
    if digits:
        return int(digits.group(1))
    if raw.isdigit():
        return int(raw)
    return _NUMBER_WORDS[raw.lower()]


def _sentences(text: str) -> list[str]:
    return [
        part.strip()
        for part in re.split(r"(?<=[.;])\s+", text)
        if part.strip()
    ]


def _availability(text: str) -> tuple[float | None, str | None]:
    """The committed availability percentage, as written.

    Only a percentage in a sentence about availability or
    uptime counts, so a service-credit percentage or a fee
    increase is never read as the commitment. The first
    such percentage is the commitment; lower percentages
    later in the clause are the credit tiers below it.
    """
    for sentence in _sentences(text.lower()):
        if "credit" in sentence:
            continue
        if not re.search(r"availab|uptime|service level", sentence):
            continue
        match = re.search(_PERCENT, sentence)
        if match:
            value = float(match.group(1))
            return value, f"{value:g}%"
    return None, None


def _measurement_period(text: str) -> str:
    """How often availability is measured, or "unstated"."""
    lowered = text.lower()
    if re.search(
        r"each (?:calendar )?month|monthly|per month"
        r"|in any (?:calendar )?month",
        lowered,
    ):
        return "monthly"
    if re.search(r"each (?:calendar )?quarter|quarterly|per quarter", lowered):
        return "quarterly"
    if re.search(
        r"each (?:calendar )?year|annually|per year|annual basis",
        lowered,
    ):
        return "annual"
    return "unstated"


def _credits(text: str) -> tuple[bool, float | None, float | None]:
    """Whether credits exist, the largest tier, and the cap.

    The cap is a percentage tied to a ceiling ("shall not
    exceed", "capped at", "maximum"); every other
    percentage in a credit sentence is a tier, and the
    largest tier is what a bad month can actually earn.
    """
    lowered = text.lower()
    if "service credit" not in lowered:
        return False, None, None
    cap: float | None = None
    tiers: list[float] = []
    for sentence in _sentences(lowered):
        if "credit" not in sentence:
            continue
        for match in re.finditer(_PERCENT, sentence):
            before = sentence[: match.start()]
            if re.search(
                r"(?:not exceed|capped at|maximum|up to|in excess of)\s*$"
                r"|(?:not exceed|capped at|maximum of|up to)\s+"
                r"(?:an aggregate of\s+)?$",
                before,
            ) or re.search(
                r"(?:shall not|will not|may not|not)\s+exceed[^.]*$",
                before,
            ):
                cap = float(match.group(1))
            else:
                tiers.append(float(match.group(1)))
    return True, (max(tiers) if tiers else None), cap


def _claim_window(text: str) -> tuple[int | None, str | None]:
    """Days the customer has to claim a credit, as written.

    Only a period tied to claiming or requesting the
    credit counts, so a payment window is never read as
    the claim deadline.
    """
    lowered = text.lower()
    patterns = (
        rf"(?:claim|request|notify)[^.]*?\bwithin\s+"
        rf"(?:the\s+)?({_NUMBER})\s+(business\s+)?days?",
        rf"within\s+(?:the\s+)?({_NUMBER})\s+(business\s+)?days?"
        r"[^.]*\b(?:claim|request)\b",
    )
    for pattern in patterns:
        match = re.search(pattern, lowered)
        if match:
            raw = match.group(1).strip()
            business = "business " if match.group(2) else ""
            return _number_value(raw), f"{raw} {business}days"
    return None, None


def _exclusions(text: str) -> tuple[str, ...]:
    lowered = text.lower()
    if not re.search(r"exclud|not count|does not include|downtime", lowered):
        return ()
    found: list[str] = []
    for group, patterns in _EXCLUSION_PATTERNS.items():
        if any(re.search(pattern, lowered) for pattern in patterns):
            found.append(group)
    return tuple(found)


@dataclass(frozen=True)
class ServiceLevelsIssue:
    """One thing about the service level terms to fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class ServiceLevelsReport:
    """The service levels check over one contract.

    ``kind`` is "present" or "silent" (no service level
    clause — reported, not flagged).
    ``availability_percent`` is the committed percentage
    exactly as written; ``measurement_period`` is
    "monthly", "quarterly", "annual" or "unstated";
    ``max_credit_percent`` and ``credit_cap_percent``
    state what a failure can earn and the ceiling on it;
    ``claim_window_days`` is how long the customer has
    to claim before the credit is forfeited.
    """

    kind: str = "silent"
    availability_percent: float | None = None
    availability_as_written: str | None = None
    target_only: bool = False
    measurement_period: str = "unstated"
    service_credits: bool = False
    max_credit_percent: float | None = None
    credit_cap_percent: float | None = None
    sole_remedy: bool = False
    claim_window_days: int | None = None
    claim_window_as_written: str | None = None
    exclusions: tuple[str, ...] = ()
    chronic_failure_termination: bool = False
    reporting: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[ServiceLevelsIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a service level clause was found at all."""
        return self.kind != "silent"


def _is_topic(heading: str, body: str) -> bool:
    """Whether a clause is the service levels clause.

    A heading that names service levels, availability or
    uptime always counts. Otherwise the body must state
    an availability or uptime percentage, grant service
    credits, or make a service level commitment. Being
    "available" in the ordinary sense does not count.
    """
    lowered_heading = heading.lower()
    if re.search(
        r"service levels?|\bsla\b|availability|uptime|service credits?",
        lowered_heading,
    ):
        return True
    for sentence in _sentences(body):
        lowered = sentence.lower()
        if "service credit" in lowered:
            return True
        if re.search(r"service levels?", lowered) and re.search(
            r"commit|shall|will|maintain|meet|fail|target",
            lowered,
        ):
            return True
        if re.search(r"availab|uptime", lowered) and re.search(
            _PERCENT, lowered
        ):
            return True
    return False


def check_service_levels(text: str) -> ServiceLevelsReport:
    """Check the service level terms of *text*.

    Service level clauses are found by heading or body.
    The commitment, measurement period, credits, claim
    window and exclusions are taken from those clauses,
    in document order. With no such clause the report is
    kind "silent" with no issues.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return ServiceLevelsReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    lowered = joined.lower()
    availability, availability_written = _availability(joined)
    period = _measurement_period(joined)
    credits, max_credit, credit_cap = _credits(joined)
    claim_days, claim_written = _claim_window(joined)
    exclusions = _exclusions(joined)
    target_language = bool(
        re.search(
            r"\btarget\b|reasonable endeavours|best efforts"
            r"|\baim(?:s|ing)? to\b",
            lowered,
        )
    )
    commitment_language = bool(
        re.search(
            r"\b(?:shall|will|must)\s+(?:maintain|achieve|meet)"
            r"|\bcommits? to\b|\bguarantee[sd]?\b",
            lowered,
        )
    )
    target_only = target_language and not commitment_language
    sole_remedy = bool(
        re.search(
            r"sole and exclusive remedy|sole remedy|exclusive remedy",
            lowered,
        )
    )
    chronic = bool(
        re.search(
            r"chronic|consecutive (?:months|periods)"
            r"|(?:two|three|2|3) (?:or more )?(?:times|months)"
            r"[^.]*\bterminat",
            lowered,
        )
    ) and "terminat" in lowered
    reporting = bool(
        re.search(
            r"(?:monthly|quarterly|periodic) report"
            r"|report(?:s|ing)? (?:on )?(?:the )?"
            r"(?:availability|uptime|performance|service levels?)",
            lowered,
        )
    )
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[ServiceLevelsIssue] = []

    def issue(kind: str, message: str) -> None:
        issues.append(
            ServiceLevelsIssue(
                kind=kind,
                message=message,
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )

    if availability is None:
        issue(
            "no_availability_commitment",
            "The service level clause never states an "
            "availability percentage, so there is no "
            "number to measure a failure against.",
        )
    elif availability < 99:
        issue(
            "low_availability",
            f"The availability commitment is only "
            f"{availability_written}, which allows more "
            "than seven hours of downtime a month while "
            "still counting as the provider keeping its "
            "word.",
        )
    if target_only:
        issue(
            "target_not_commitment",
            "The service level is stated only as a target "
            "to use endeavours to hit, not as a commitment, "
            "so missing it breaches nothing.",
        )
    if period == "unstated":
        issue(
            "no_measurement_period",
            "Nothing says over what period availability "
            "is measured, so a bad month can hide inside "
            "a good year.",
        )
    if not credits:
        issue(
            "no_service_credits",
            "Missing the service level earns no service "
            "credits, so a failure costs the provider "
            "nothing.",
        )
    if credit_cap is not None and credit_cap <= 10:
        issue(
            "low_credit_cap",
            f"Service credits are capped at "
            f"{credit_cap:g}% of the fees, so even a "
            "total outage is cheap for the provider.",
        )
    if sole_remedy:
        issue(
            "sole_remedy_credits",
            "The service credits are the customer's sole "
            "and exclusive remedy, barring any other "
            "claim for an outage however bad it was.",
        )
    if claim_days is not None and claim_days < 30:
        issue(
            "short_claim_window",
            f"A service credit must be claimed within "
            f"{claim_written} or it is forfeited, so a "
            "customer who does not watch the calendar "
            "loses it.",
        )
    if not chronic:
        issue(
            "no_chronic_failure_exit",
            "Repeated service level failures never give "
            "the customer a right to terminate, however "
            "many months in a row the level is missed.",
        )
    if not reporting:
        issue(
            "no_reporting",
            "The provider never has to report the "
            "availability it achieved, so the customer "
            "must detect and prove every failure itself.",
        )
    return ServiceLevelsReport(
        kind="present",
        availability_percent=availability,
        availability_as_written=availability_written,
        target_only=target_only,
        measurement_period=period,
        service_credits=credits,
        max_credit_percent=max_credit,
        credit_cap_percent=credit_cap,
        sole_remedy=sole_remedy,
        claim_window_days=claim_days,
        claim_window_as_written=claim_written,
        exclusions=exclusions,
        chronic_failure_termination=chronic,
        reporting=reporting,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def service_levels_to_dict(report: ServiceLevelsReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "availability_percent": report.availability_percent,
        "availability_as_written": report.availability_as_written,
        "target_only": report.target_only,
        "measurement_period": report.measurement_period,
        "service_credits": report.service_credits,
        "max_credit_percent": report.max_credit_percent,
        "credit_cap_percent": report.credit_cap_percent,
        "sole_remedy": report.sole_remedy,
        "claim_window_days": report.claim_window_days,
        "claim_window_as_written": report.claim_window_as_written,
        "exclusions": list(report.exclusions),
        "chronic_failure_termination": (
            report.chronic_failure_termination
        ),
        "reporting": report.reporting,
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


def render_service_levels_json(report: ServiceLevelsReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(service_levels_to_dict(report), indent=2)


_EXCLUSION_LABELS = {
    "scheduled_maintenance": "Scheduled maintenance",
    "emergency_maintenance": "Emergency maintenance",
    "force_majeure": "Force majeure",
    "customer_caused": "Customer-caused",
    "third_party": "Third-party services",
}

_PERIOD_LABELS = {
    "monthly": "Monthly",
    "quarterly": "Quarterly",
    "annual": "Annual",
    "unstated": "Not stated",
}


def render_service_levels_markdown(
    report: ServiceLevelsReport, source: str = ""
) -> str:
    """Render *report* as a Markdown service levels report."""
    lines = ["# Service levels", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Service level clause present",
        "silent": "No service level clause",
    }
    lines.append(
        f"Service levels: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No service level clause found — the contract "
            "promises no availability and no service level."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Service level clause(s): "
            + ", ".join(
                f"clause {index}" for index in report.clause_indices
            )
        )
        lines.append("")
    availability = report.availability_as_written or "Not stated"
    if report.target_only:
        availability += " (target only)"
    lines.append(f"- **Availability commitment:** {availability}")
    lines.append(
        "- **Measurement period:** "
        + _PERIOD_LABELS.get(
            report.measurement_period, report.measurement_period
        )
    )
    if report.service_credits:
        credits = "Yes"
        if report.max_credit_percent is not None:
            credits += f" (up to {report.max_credit_percent:g}% of fees)"
        if report.credit_cap_percent is not None:
            credits += f", capped at {report.credit_cap_percent:g}%"
    else:
        credits = "No"
    lines.append(f"- **Service credits:** {credits}")
    lines.append(
        "- **Credits are the sole remedy:** "
        + ("Yes" if report.sole_remedy else "No")
    )
    lines.append(
        "- **Claim window:** "
        + (report.claim_window_as_written or "Not stated")
    )
    exclusions = (
        ", ".join(
            _EXCLUSION_LABELS.get(item, item) for item in report.exclusions
        )
        or "None named"
    )
    lines.append(f"- **Excluded downtime:** {exclusions}")
    lines.append(
        "- **Chronic-failure termination:** "
        + ("Yes" if report.chronic_failure_termination else "No")
    )
    lines.append(
        "- **Availability reporting:** "
        + ("Yes" if report.reporting else "No")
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
        lines.append(
            "No service level issues — nothing here traps the reader."
        )
        lines.append("")
    return "\n".join(lines)

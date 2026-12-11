"""Insurance check for a contract.

An insurance clause is only worth the paper it is printed on
when it says what cover, how much, and how the client finds
out if it lapses — and nine things in that clause routinely
trap a reader:

* *No coverage types named* — "the provider shall maintain
  insurance" with no line of cover named, so a token policy
  of any kind satisfies the clause.
* *No minimum limit* — cover is named but no amount, so a
  policy with a trivial limit satisfies the clause.
* *Low minimum limit* — the smallest stated limit is under
  1,000,000, which a single serious claim can exhaust.
* *No certificate* — nothing requires the provider to prove
  the cover exists, so the client never sees a certificate
  of insurance.
* *No additional insured* — general liability cover is
  required but the client is not named as an additional
  insured, so the policy does not defend the client.
* *No cancellation notice* — the policy can lapse or be
  cancelled without the client being told.
* *Short cancellation notice* — under 30 days' notice of
  cancellation, too little time to react before cover ends.
* *Self-insurance allowed* — the provider may self-insure
  in lieu of buying cover, so there may be no insurer behind
  the promise at all.
* *No tail coverage* — claims-made cover (professional or
  cyber liability) ends with the contract, so a claim made
  after termination for work done during the term is
  uninsured.

Four guards keep the check honest:

* *A mention is not an insurance clause.* A clause counts
  only when its heading names insurance, or its body requires
  a party to maintain or procure insurance coverage, furnish
  a certificate of insurance, or name an additional insured
  — "fees exclude the client's insurance costs" does not
  count.
* *Additional insured only fits liability cover.* The client
  is flagged as unnamed only when general liability or
  automobile cover is required, the lines an additional
  insured endorsement actually attaches to.
* *Tail coverage only fits claims-made lines.* A missing
  post-termination tail is flagged only when professional or
  cyber liability cover is required; occurrence-based cover
  needs no tail.
* *Nothing is invented.* Coverage types, limits, the
  certificate duty, additional-insured status, waiver of
  subrogation, cancellation notice, tail period and
  self-insurance are reported exactly as written. A contract
  with no insurance clause says so instead of guessing —
  silence is reported, not flagged, because not every
  contract needs an insurance clause at all.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "InsuranceIssue",
    "InsuranceReport",
    "check_insurance",
    "insurance_to_dict",
    "render_insurance_json",
    "render_insurance_markdown",
]

#: Lines of cover a clause can name.
_COVERAGE_PATTERNS = {
    "general_liability": (
        r"commercial general liability",
        r"general liability",
        r"public liability",
        r"\bcgl\b",
    ),
    "professional_liability": (
        r"professional liability",
        r"professional indemnity",
        r"errors and omissions",
        r"\be&o\b",
    ),
    "cyber": (
        r"cyber (?:liability|insurance|cover)",
        r"network security (?:liability|insurance)",
        r"data breach (?:liability|insurance)",
    ),
    "workers_compensation": (
        r"workers'? compensation",
        r"employers'? liability",
    ),
    "automobile": (
        r"automobile (?:liability|insurance)",
        r"motor (?:liability|insurance)",
        r"auto liability",
    ),
    "property": (
        r"property (?:insurance|cover)",
        r"all[- ]risks? (?:insurance|cover)",
    ),
}

#: Claims-made lines, which need a post-termination tail.
_CLAIMS_MADE = ("professional_liability", "cyber")

#: Lines an additional-insured endorsement attaches to.
_ADDITIONAL_INSURED_LINES = ("general_liability", "automobile")

_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "six": 6,
    "ten": 10,
    "fourteen": 14,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    "sixty": 60,
    "ninety": 90,
}

_DURATION = (
    r"(?P<amount>\d+|" + "|".join(_NUMBER_WORDS) + r")"
    r"(?:\s*\(\d+\))?\s*(?P<unit>days?|months?|years?)"
)

_AMOUNT = re.compile(
    r"(?:\$|£|€|usd|gbp|eur)\s*([\d,]+(?:\.\d+)?)\s*"
    r"(million|m\b)?",
    re.IGNORECASE,
)

_LIMIT_CONTEXT = re.compile(
    r"limit|per occurrence|per claim|aggregate|not less than"
    r"|at least|coverage of|cover of",
    re.IGNORECASE,
)


def _parse_coverage(text: str) -> tuple[str, ...]:
    """The lines of cover named, as written."""
    lowered = text.lower()
    found: list[str] = []
    for category, patterns in _COVERAGE_PATTERNS.items():
        if any(re.search(pattern, lowered) for pattern in patterns):
            found.append(category)
    return tuple(found)


def _parse_minimum_limit(text: str) -> int | None:
    """The smallest stated limit, as written.

    Only amounts stated as a limit count — an amount in a
    sentence about limits, occurrences, aggregates or a
    "not less than" floor. A deductible or a fee mentioned
    in the same clause is not a limit.
    """
    limits: list[int] = []
    for sentence in re.split(r"(?<=[.;])\s+", text):
        if not _LIMIT_CONTEXT.search(sentence):
            continue
        for match in _AMOUNT.finditer(sentence):
            value = float(match.group(1).replace(",", ""))
            if match.group(2):
                value *= 1_000_000
            limits.append(int(value))
    return min(limits) if limits else None


def _has_certificate(text: str) -> bool:
    """Whether a certificate of insurance must be furnished."""
    lowered = text.lower()
    return bool(
        re.search(
            r"(?:furnish|provide|deliver|supply|produce)"
            r"[^.]*certificate of insurance",
            lowered,
        )
        or re.search(
            r"certificate of insurance[^.]*(?:on request"
            r"|upon request|shall be (?:furnished|provided))",
            lowered,
        )
    )


def _has_additional_insured(text: str) -> bool:
    """Whether the client is named as an additional insured."""
    lowered = text.lower()
    return bool(
        re.search(r"additional insured", lowered)
        or re.search(r"named as an? insured", lowered)
    )


def _has_waiver_of_subrogation(text: str) -> bool:
    """Whether subrogation against the client is waived."""
    return "waiver of subrogation" in text.lower() or bool(
        re.search(r"waiv\w+[^.]*subrogation", text.lower())
    )


def _parse_cancellation_notice(text: str) -> int | None:
    """Days' notice of cancellation, as written."""
    lowered = text.lower()
    if "cancellation" not in lowered and "cancel" not in lowered:
        return None
    match = re.search(
        rf"{_DURATION}(?:'|’)?\s*(?:prior )?(?:written )?notice"
        r"[^.]*cancel",
        lowered,
    ) or re.search(
        rf"notice[^.]*cancel[^.]*?within {_DURATION}",
        lowered,
    ) or re.search(
        rf"cancel[^.]*?{_DURATION}(?:'|’)?\s*(?:prior )?notice",
        lowered,
    )
    if not match:
        return None
    amount = match.group("amount")
    value = int(amount) if amount.isdigit() else _NUMBER_WORDS[amount]
    unit = match.group("unit")
    if unit.startswith("month"):
        value *= 30
    elif unit.startswith("year"):
        value *= 365
    return value


def _has_cancellation_notice_duty(text: str) -> bool:
    """Whether any notice of cancellation must be given."""
    lowered = text.lower()
    return bool(
        re.search(r"notice[^.]*cancel", lowered)
        or re.search(r"cancel[^.]*notice", lowered)
        or re.search(r"(?:notify|inform)[^.]*cancel", lowered)
    )


def _parse_tail_months(text: str) -> int | None:
    """Months of cover kept after termination, as written."""
    lowered = text.lower()
    match = re.search(
        rf"(?:maintain|keep|continue|run-?off|tail)[^.]*?"
        rf"for {_DURATION}[^.]*"
        r"(?:after|following|post)[^.]*"
        r"(?:termination|expiry|expiration|completion)",
        lowered,
    ) or re.search(
        rf"(?:run-?off|tail) (?:coverage|cover|period)"
        rf"[^.]*?{_DURATION}",
        lowered,
    )
    if not match:
        return None
    amount = match.group("amount")
    value = int(amount) if amount.isdigit() else _NUMBER_WORDS[amount]
    unit = match.group("unit")
    if unit.startswith("year"):
        value *= 12
    elif unit.startswith("day"):
        value = max(1, round(value / 30))
    return value


def _allows_self_insurance(text: str) -> bool:
    """Whether the provider may self-insure instead of buying cover."""
    lowered = text.lower()
    return bool(
        re.search(r"may self-?insure", lowered)
        or re.search(r"self-?insur\w+ in lieu", lowered)
        or re.search(r"in lieu of[^.]*insurance", lowered)
    )


@dataclass(frozen=True)
class InsuranceIssue:
    """One thing about the insurance terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class InsuranceReport:
    """The insurance check over one contract.

    ``kind`` is "present" or "silent" (no insurance clause —
    reported, not flagged). ``coverage_types`` lists the
    lines of cover named; ``minimum_limit`` is the smallest
    stated limit; ``cancellation_notice_days`` and
    ``tail_months`` are the notice window and the
    post-termination tail, as written.
    """

    kind: str = "silent"
    coverage_types: tuple[str, ...] = ()
    minimum_limit: int | None = None
    certificate: bool = False
    additional_insured: bool = False
    waiver_of_subrogation: bool = False
    cancellation_notice_days: int | None = None
    tail_months: int | None = None
    self_insurance_allowed: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[InsuranceIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether an insurance clause was found at all."""
        return self.kind != "silent"


def _is_insurance_topic(heading: str, body: str) -> bool:
    """Whether a clause is about insurance.

    A heading that names insurance always counts. Otherwise
    the body must require a party to maintain or procure
    insurance coverage, furnish a certificate of insurance,
    or name an additional insured — "fees exclude the
    client's insurance costs" does not count.
    """
    if "insurance" in heading.lower():
        return True
    text = body.lower()
    return bool(
        re.search(
            r"(?:maintain|procure|obtain|carry|keep in force)"
            r"[^.]*insurance",
            text,
        )
        or re.search(r"certificate of insurance", text)
        or re.search(r"additional insured", text)
    )


def check_insurance(text: str) -> InsuranceReport:
    """Check the insurance terms of *text*.

    Insurance clauses are found by heading or body. Coverage
    types, limits, the certificate duty, additional-insured
    status, waiver of subrogation, cancellation notice, tail
    period and self-insurance are taken from those clauses,
    in document order. With no such clause the report is
    kind "silent" with no issues.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_insurance_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return InsuranceReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    coverage = _parse_coverage(joined)
    minimum_limit = _parse_minimum_limit(joined)
    certificate = _has_certificate(joined)
    additional_insured = _has_additional_insured(joined)
    waiver = _has_waiver_of_subrogation(joined)
    cancellation_days = _parse_cancellation_notice(joined)
    cancellation_duty = _has_cancellation_notice_duty(joined)
    tail_months = _parse_tail_months(joined)
    self_insurance = _allows_self_insurance(joined)
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[InsuranceIssue] = []

    def issue(kind: str, message: str) -> None:
        issues.append(
            InsuranceIssue(
                kind=kind,
                message=message,
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )

    if not coverage:
        issue(
            "no_coverage_types",
            "No line of cover is named — the clause requires "
            "insurance of some kind, so a token policy of any "
            "kind satisfies it.",
        )
    if minimum_limit is None:
        issue(
            "no_minimum_limit",
            "No minimum limit is stated, so a policy with a "
            "trivial limit satisfies the clause.",
        )
    elif minimum_limit < 1_000_000:
        issue(
            "low_minimum_limit",
            f"The smallest stated limit is {minimum_limit:,}, "
            "under 1,000,000, which a single serious claim "
            "can exhaust.",
        )
    if not certificate:
        issue(
            "no_certificate",
            "Nothing requires a certificate of insurance, so "
            "the client never sees proof the cover exists.",
        )
    if (
        any(line in coverage for line in _ADDITIONAL_INSURED_LINES)
        and not additional_insured
    ):
        issue(
            "no_additional_insured",
            "Liability cover is required but the client is not "
            "named as an additional insured, so the policy "
            "does not defend the client.",
        )
    if not cancellation_duty:
        issue(
            "no_cancellation_notice",
            "No notice of cancellation is required, so the "
            "policy can lapse or be cancelled without the "
            "client being told.",
        )
    elif cancellation_days is not None and cancellation_days < 30:
        issue(
            "short_cancellation_notice",
            f"Cancellation notice may be as short as "
            f"{cancellation_days} days, under 30 days, too "
            "little time to react before cover ends.",
        )
    if self_insurance:
        issue(
            "self_insurance_allowed",
            "The provider may self-insure in lieu of buying "
            "cover, so there may be no insurer behind the "
            "promise at all.",
        )
    if (
        any(line in coverage for line in _CLAIMS_MADE)
        and tail_months is None
    ):
        issue(
            "no_tail_coverage",
            "Claims-made cover (professional or cyber "
            "liability) is required with no post-termination "
            "tail, so a claim made after termination for work "
            "done during the term is uninsured.",
        )
    return InsuranceReport(
        kind="present",
        coverage_types=coverage,
        minimum_limit=minimum_limit,
        certificate=certificate,
        additional_insured=additional_insured,
        waiver_of_subrogation=waiver,
        cancellation_notice_days=cancellation_days,
        tail_months=tail_months,
        self_insurance_allowed=self_insurance,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def insurance_to_dict(report: InsuranceReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "coverage_types": list(report.coverage_types),
        "minimum_limit": report.minimum_limit,
        "certificate": report.certificate,
        "additional_insured": report.additional_insured,
        "waiver_of_subrogation": report.waiver_of_subrogation,
        "cancellation_notice_days": report.cancellation_notice_days,
        "tail_months": report.tail_months,
        "self_insurance_allowed": report.self_insurance_allowed,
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


def render_insurance_json(report: InsuranceReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(insurance_to_dict(report), indent=2)


_COVERAGE_LABELS = {
    "general_liability": "General liability",
    "professional_liability": "Professional liability",
    "cyber": "Cyber liability",
    "workers_compensation": "Workers' compensation",
    "automobile": "Automobile liability",
    "property": "Property",
}


def render_insurance_markdown(
    report: InsuranceReport, source: str = ""
) -> str:
    """Render *report* as a Markdown insurance report."""
    lines = ["# Insurance", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Insurance clause present",
        "silent": "No insurance clause",
    }
    lines.append(f"Insurance: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No insurance clause found — the contract does "
            "not require any party to carry insurance."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Insurance clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    coverage = (
        ", ".join(
            _COVERAGE_LABELS.get(item, item)
            for item in report.coverage_types
        )
        or "None named"
    )
    lines.append(f"- **Coverage types:** {coverage}")
    limit = (
        f"{report.minimum_limit:,}"
        if report.minimum_limit is not None
        else "Not stated"
    )
    lines.append(f"- **Minimum limit:** {limit}")
    lines.append(
        "- **Certificate of insurance:** "
        + ("Yes" if report.certificate else "No")
    )
    lines.append(
        "- **Client named as additional insured:** "
        + ("Yes" if report.additional_insured else "No")
    )
    lines.append(
        "- **Waiver of subrogation:** "
        + ("Yes" if report.waiver_of_subrogation else "No")
    )
    if report.cancellation_notice_days is not None:
        cancellation = f"{report.cancellation_notice_days} days"
    else:
        cancellation = "Not stated"
    lines.append(f"- **Cancellation notice:** {cancellation}")
    tail = (
        f"{report.tail_months} months after termination"
        if report.tail_months is not None
        else "Not stated"
    )
    lines.append(f"- **Tail coverage:** {tail}")
    lines.append(
        "- **Self-insurance allowed:** "
        + ("Yes" if report.self_insurance_allowed else "No")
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
        lines.append("No insurance issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

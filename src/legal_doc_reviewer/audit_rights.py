"""Audit rights check for a contract.

An audit clause lets one side inspect the other's books to
verify fees, royalties or compliance — reasonable in itself,
but the details routinely trap the party being audited:

* *No notice period* — the clause grants the right without
  saying how much warning the audited party gets, so an
  audit could in principle start tomorrow.
* *Short notice* — fewer than five days' warning, not
  enough time to gather records or staff the audit.
* *No frequency limit* — nothing caps how often audits may
  run, so the audited party can be put through them again
  and again; "at any time" makes that explicit.
* *No confidentiality* — the auditor is never bound to
  keep what it sees confidential, even though an audit
  exposes pricing, margins and customer lists.
* *Audited party pays* — the party being audited bears the
  cost of every audit, however clean the books turn out
  to be, instead of the cost shifting only when an audit
  finds a real underpayment.
* *High underpayment threshold* — the cost shifts only
  when the underpayment exceeds more than ten percent, so
  the shift almost never triggers.
* *No lookback limit* — nothing limits how far back an
  audit may reach, so years of closed books stay open.
* *Long lookback* — the audit reaches back more than
  three years, past the point where records are routinely
  kept.
* *Unbounded access* — the auditor may enter premises or
  systems with no business-hours limit, so access is not
  confined to when the audited party is even open.

Guards keep the check honest:

* *A mention is not an audit clause.* A clause counts only
  when its heading names audit or inspection of records, or
  its body grants a right to audit or inspect books,
  records, accounts, fees, premises or systems. Audited
  financial statements a party prepares about itself are
  not this clause, and neither is the data-protection right
  to audit the processing of personal data — that belongs
  to the data protection check.
* *Nothing is invented.* Scope, notice, frequency, cost
  allocation, the underpayment threshold and the lookback
  are reported exactly as written. "Reasonable notice" is
  a notice duty with no stated period, not a number. A
  contract with no audit clause says so instead of
  guessing — silence is reported, not flagged.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "AuditRightsIssue",
    "AuditRightsReport",
    "audit_rights_to_dict",
    "check_audit_rights",
    "render_audit_rights_json",
    "render_audit_rights_markdown",
]

#: What an audit clause can reach.
_SCOPE_PATTERNS = {
    "records": (
        r"\bbooks\b",
        r"\brecords\b",
        r"\baccounts\b",
        r"\binvoices\b",
        r"\bdocumentation\b",
    ),
    "systems": (r"\bsystems?\b", r"\bnetworks?\b"),
    "premises": (r"\bpremises\b", r"\bfacilities\b", r"\boffices\b"),
    "personnel": (
        r"\bpersonnel\b",
        r"\binterview\w*\b",
        r"\bstaff\b",
    ),
    "subcontractors": (
        r"\bsubcontractors?\b",
        r"\bsub-processors?\b",
        r"\bsuppliers?\b",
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
    "ten": 10,
    "fourteen": 14,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    "sixty": 60,
    "ninety": 90,
}

_NUMBER = (
    r"(?:\d+|one|two|three|four|five|six|seven|ten|fourteen"
    r"|fifteen|twenty|thirty|sixty|ninety)(?:\s*\(\d+\))?"
)


def _number_value(raw: str) -> int:
    digits = re.search(r"\((\d+)\)", raw)
    if digits:
        return int(digits.group(1))
    if raw.isdigit():
        return int(raw)
    return _NUMBER_WORDS[raw.lower()]


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.;])\s+", text) if part.strip()]


def _scope(text: str) -> tuple[str, ...]:
    lowered = text.lower()
    found: list[str] = []
    for group, patterns in _SCOPE_PATTERNS.items():
        if any(re.search(pattern, lowered) for pattern in patterns):
            found.append(group)
    return tuple(found)


def _notice(text: str) -> tuple[int | None, str | None, bool]:
    """Notice period in days, as written, and whether any duty exists.

    Only a period tied to notice of the audit counts, so a
    lookback or a payment window is never read as notice.
    "Reasonable notice" states a duty with no period.
    """
    lowered = text.lower()
    patterns = (
        rf"(?:on|upon|with|giving|give|given)\s+(?:at least\s+)?"
        rf"({_NUMBER})\s+(business\s+)?days?'?\s+(?:prior\s+|advance\s+)?"
        r"(?:written\s+)?notice",
        rf"({_NUMBER})\s+(business\s+)?days?'?\s+(?:prior\s+|advance\s+)?"
        r"(?:written\s+)?notice",
        rf"notice\s+(?:of\s+)?(?:at least\s+)?({_NUMBER})\s+"
        r"(business\s+)?days?",
    )
    for pattern in patterns:
        match = re.search(pattern, lowered)
        if match:
            raw = match.group(1).strip()
            business = "business " if match.group(2) else ""
            return _number_value(raw), f"{raw} {business}days", True
    duty = bool(re.search(r"\bnotice\b", lowered))
    return None, None, duty


def _frequency(text: str) -> tuple[int | None, str | None, bool]:
    """Audits per year, as written, and whether unlimited is explicit."""
    lowered = text.lower()
    unlimited = bool(
        re.search(
            r"\bat any time\b|\bas often as\b"
            r"|\bwithout limitation\b|\bunlimited\b",
            lowered,
        )
    )
    patterns = (
        (r"\bonce\s+(?:per|a|each)\s+(?:calendar\s+)?year\b", 1, "once per year"),
        (r"\btwice\s+(?:per|a|each)\s+(?:calendar\s+)?year\b", 2, "twice per year"),
        (
            rf"\bno more than\s+({_NUMBER})\s+times?\s+"
            r"(?:per|a|each|in any)\s+(?:calendar\s+)?year\b",
            None,
            None,
        ),
        (
            rf"\bnot more than\s+({_NUMBER})\s+times?\s+"
            r"(?:per|a|each|in any)\s+(?:calendar\s+)?year\b",
            None,
            None,
        ),
        (
            rf"\b({_NUMBER})\s+times?\s+(?:per|a|each)\s+"
            r"(?:calendar\s+)?year\b",
            None,
            None,
        ),
        (r"\bannually\b", 1, "annually"),
    )
    for pattern, value, written in patterns:
        match = re.search(pattern, lowered)
        if match:
            if value is None:
                value = _number_value(match.group(1).strip())
                written = f"{value} times per year"
            return value, written, unlimited
    return None, None, unlimited


def _cost(text: str) -> tuple[str, float | None]:
    """Who bears the audit cost, and the underpayment threshold.

    A threshold in an underpayment sentence means the cost
    shifts only when the audit finds a real shortfall —
    the normal arrangement. Without one, a sentence putting
    the cost on the audited party, or on the auditing party,
    is taken at face value. Anything else is unstated.
    """
    lowered = text.lower()
    threshold: float | None = None
    for sentence in _sentences(lowered):
        if "underpay" in sentence or "under-report" in sentence or "shortfall" in sentence:
            match = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent|per cent)", sentence)
            if match:
                threshold = float(match.group(1))
    if threshold is not None and re.search(
        r"cost|expense|bear|reimburse", lowered
    ):
        return "underpayment_shift", threshold
    if re.search(
        r"(?:audited party|provider|supplier|vendor|licensee|seller)"
        r"[^.]*\b(?:bear|pay|reimburse)[^.]*\b(?:cost|expense)",
        lowered,
    ) or re.search(
        r"\b(?:cost|expense)s?\b[^.]*\b(?:borne|paid)\b[^.]*\bby\b"
        r"[^.]*\b(?:audited party|provider|supplier|vendor|licensee|seller)\b",
        lowered,
    ) or re.search(
        r"\bat the (?:sole )?(?:cost|expense) of the "
        r"(?:audited party|provider|supplier|vendor|licensee|seller)\b",
        lowered,
    ):
        return "audited_party", threshold
    if re.search(
        r"(?:auditing party|client|customer|purchaser|buyer|licensor)"
        r"[^.]*\b(?:bear|pay)[^.]*\b(?:cost|expense)",
        lowered,
    ) or re.search(
        r"\bat the (?:sole )?(?:cost|expense) of the "
        r"(?:auditing party|client|customer|purchaser|buyer|licensor)\b",
        lowered,
    ) or re.search(r"\bat its own (?:cost|expense)\b", lowered):
        return "auditing_party", threshold
    return "unstated", threshold


def _lookback(text: str) -> tuple[int | None, str | None]:
    """How far back the audit may reach, in years and as written.

    Only a period tied to the records or the period under
    audit counts, so a notice window is never read as a
    lookback.
    """
    lowered = text.lower()
    patterns = (
        rf"(?:preceding|previous|prior|past)\s+({_NUMBER})\s+years?",
        rf"({_NUMBER})\s+years?\s+(?:preceding|prior to|before)\b",
        rf"records?\s+(?:for|covering)\s+(?:the\s+)?"
        rf"(?:preceding\s+|previous\s+)?({_NUMBER})\s+years?",
        rf"retain\w*\s+[^.]*\bfor\s+(?:at least\s+)?({_NUMBER})\s+years?",
    )
    for pattern in patterns:
        match = re.search(pattern, lowered)
        if match:
            raw = match.group(1).strip()
            return _number_value(raw), f"{raw} years"
    return None, None


@dataclass(frozen=True)
class AuditRightsIssue:
    """One thing about the audit terms to fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class AuditRightsReport:
    """The audit rights check over one contract.

    ``kind`` is "present" or "silent" (no audit clause —
    reported, not flagged). ``scope`` lists what the audit
    may reach; ``notice_days`` and ``notice_as_written``
    state the warning period exactly as written (``None``
    when no period is stated, even if "reasonable notice"
    is promised); ``frequency_per_year`` caps how often
    audits may run; ``cost_bearer`` is "auditing_party",
    "audited_party", "underpayment_shift" or "unstated";
    ``lookback_years`` limits how far back the audit
    reaches.
    """

    kind: str = "silent"
    scope: tuple[str, ...] = ()
    notice_days: int | None = None
    notice_as_written: str | None = None
    notice_duty: bool = False
    frequency_per_year: int | None = None
    frequency_as_written: str | None = None
    unlimited_frequency: bool = False
    business_hours: bool = False
    confidentiality: bool = False
    independent_auditor: bool = False
    copies_allowed: bool = False
    cost_bearer: str = "unstated"
    underpayment_threshold_percent: float | None = None
    lookback_years: int | None = None
    lookback_as_written: str | None = None
    clause_indices: tuple[int, ...] = ()
    issues: tuple[AuditRightsIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether an audit clause was found at all."""
        return self.kind != "silent"


def _is_topic(heading: str, body: str) -> bool:
    """Whether a clause is the audit rights clause.

    A heading that names audit or inspection of records
    always counts. Otherwise the body must grant a right to
    audit or inspect books, records, accounts, fees,
    premises or systems. Audited financial statements a
    party prepares about itself do not count, and neither
    does auditing the processing of personal data — that
    is the data protection check's territory.
    """
    lowered_heading = heading.lower()
    if re.search(r"\baudit\b|inspection of records|books and records", lowered_heading):
        return True
    for sentence in _sentences(body):
        lowered = sentence.lower()
        if "personal data" in lowered or "processing" in lowered:
            continue
        if "financial statements" in lowered and "audit" in lowered:
            continue
        if re.search(
            r"\b(?:right to|may|shall be entitled to|entitled to)\s+"
            r"(?:audit|inspect|examine)\b",
            lowered,
        ) and re.search(
            r"\b(?:books|records|accounts|fees|premises|systems|"
            r"compliance|charges|royalt\w*)\b",
            lowered,
        ):
            return True
        if re.search(r"\baudit rights?\b", lowered):
            return True
        if re.search(
            r"\bmake available\b[^.]*\b(?:books|records)\b[^.]*\baudit\b",
            lowered,
        ):
            return True
    return False


def check_audit_rights(text: str) -> AuditRightsReport:
    """Check the audit rights terms of *text*.

    Audit clauses are found by heading or body. Scope,
    notice, frequency, cost and lookback are taken from
    those clauses, in document order. With no such clause
    the report is kind "silent" with no issues.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return AuditRightsReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    lowered = joined.lower()
    scope = _scope(joined)
    notice_days, notice_written, notice_duty = _notice(joined)
    frequency, frequency_written, unlimited = _frequency(joined)
    business_hours = bool(
        re.search(r"\bbusiness hours\b|\bnormal working hours\b", lowered)
    )
    confidentiality = bool(
        re.search(
            r"confidential|non-disclosure|not disclose",
            lowered,
        )
    )
    independent = bool(
        re.search(
            r"\bindependent (?:auditor|accountant|third party)\b"
            r"|\bexternal auditor\b|\bcertified public accountant\b",
            lowered,
        )
    )
    copies = bool(re.search(r"\b(?:make|take|obtain) copies\b|\bcopy\b", lowered))
    cost_bearer, threshold = _cost(joined)
    lookback_years, lookback_written = _lookback(joined)
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[AuditRightsIssue] = []

    def issue(kind: str, message: str) -> None:
        issues.append(
            AuditRightsIssue(
                kind=kind,
                message=message,
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )

    if notice_days is None:
        issue(
            "no_notice_period",
            "No notice period is stated for an audit"
            + (
                " beyond a promise of reasonable notice"
                if notice_duty
                else ""
            )
            + ", so the audited party cannot tell how much "
            "warning it will get.",
        )
    elif notice_days < 5:
        issue(
            "short_notice",
            f"Only {notice_written} of notice is required "
            "before an audit, not enough time to gather "
            "records or staff it.",
        )
    if frequency is None:
        issue(
            "unlimited_frequency" if unlimited else "no_frequency_limit",
            "Nothing caps how often audits may run"
            + (" — the clause says at any time" if unlimited else "")
            + ", so the audited party can be put through "
            "them again and again.",
        )
    if not confidentiality:
        issue(
            "no_confidentiality",
            "The auditor is never bound to keep what it "
            "sees confidential, even though an audit "
            "exposes pricing, margins and customer lists.",
        )
    if cost_bearer == "audited_party":
        issue(
            "audited_party_pays",
            "The party being audited bears the cost of "
            "every audit, however clean the books turn "
            "out to be.",
        )
    if threshold is not None and threshold > 10:
        issue(
            "high_underpayment_threshold",
            f"The audit cost shifts only when the "
            f"underpayment exceeds {threshold:g}%, so the "
            "shift almost never triggers.",
        )
    if lookback_years is None:
        issue(
            "no_lookback_limit",
            "Nothing limits how far back an audit may "
            "reach, so years of closed books stay open.",
        )
    elif lookback_years > 3:
        issue(
            "long_lookback",
            f"The audit reaches back {lookback_written}, "
            "past the point where records are routinely "
            "kept.",
        )
    if {"premises", "systems"} & set(scope) and not business_hours:
        issue(
            "unbounded_access",
            "The auditor may enter premises or systems "
            "with no business-hours limit, so access is "
            "not confined to when the audited party is "
            "even open.",
        )
    return AuditRightsReport(
        kind="present",
        scope=scope,
        notice_days=notice_days,
        notice_as_written=notice_written,
        notice_duty=notice_duty,
        frequency_per_year=frequency,
        frequency_as_written=frequency_written,
        unlimited_frequency=unlimited,
        business_hours=business_hours,
        confidentiality=confidentiality,
        independent_auditor=independent,
        copies_allowed=copies,
        cost_bearer=cost_bearer,
        underpayment_threshold_percent=threshold,
        lookback_years=lookback_years,
        lookback_as_written=lookback_written,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def audit_rights_to_dict(report: AuditRightsReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "scope": list(report.scope),
        "notice_days": report.notice_days,
        "notice_as_written": report.notice_as_written,
        "notice_duty": report.notice_duty,
        "frequency_per_year": report.frequency_per_year,
        "frequency_as_written": report.frequency_as_written,
        "unlimited_frequency": report.unlimited_frequency,
        "business_hours": report.business_hours,
        "confidentiality": report.confidentiality,
        "independent_auditor": report.independent_auditor,
        "copies_allowed": report.copies_allowed,
        "cost_bearer": report.cost_bearer,
        "underpayment_threshold_percent": (
            report.underpayment_threshold_percent
        ),
        "lookback_years": report.lookback_years,
        "lookback_as_written": report.lookback_as_written,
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


def render_audit_rights_json(report: AuditRightsReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(audit_rights_to_dict(report), indent=2)


_SCOPE_LABELS = {
    "records": "Books and records",
    "systems": "Systems",
    "premises": "Premises",
    "personnel": "Personnel",
    "subcontractors": "Subcontractors",
}

_COST_LABELS = {
    "auditing_party": "Auditing party",
    "audited_party": "Audited party",
    "underpayment_shift": "Shifts on underpayment",
    "unstated": "Not stated",
}


def render_audit_rights_markdown(
    report: AuditRightsReport, source: str = ""
) -> str:
    """Render *report* as a Markdown audit rights report."""
    lines = ["# Audit rights", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Audit clause present",
        "silent": "No audit clause",
    }
    lines.append(f"Audit rights: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No audit clause found — the contract grants "
            "neither party a right to audit the other's "
            "books or records."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Audit clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    scope = (
        ", ".join(_SCOPE_LABELS.get(item, item) for item in report.scope)
        or "None named"
    )
    lines.append(f"- **Scope:** {scope}")
    notice = report.notice_as_written or (
        "Reasonable notice (no period stated)"
        if report.notice_duty
        else "Not stated"
    )
    lines.append(f"- **Notice:** {notice}")
    frequency = report.frequency_as_written or (
        "Unlimited" if report.unlimited_frequency else "Not stated"
    )
    lines.append(f"- **Frequency:** {frequency}")
    lines.append(
        "- **Business hours only:** "
        + ("Yes" if report.business_hours else "No")
    )
    lines.append(
        "- **Auditor bound by confidentiality:** "
        + ("Yes" if report.confidentiality else "No")
    )
    lines.append(
        "- **Independent auditor:** "
        + ("Yes" if report.independent_auditor else "No")
    )
    lines.append(
        "- **May take copies:** " + ("Yes" if report.copies_allowed else "No")
    )
    cost = _COST_LABELS.get(report.cost_bearer, report.cost_bearer)
    if report.underpayment_threshold_percent is not None:
        cost += (
            f" (threshold "
            f"{report.underpayment_threshold_percent:g}%)"
        )
    lines.append(f"- **Audit cost borne by:** {cost}")
    lines.append(
        "- **Lookback:** " + (report.lookback_as_written or "Not stated")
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
        lines.append("No audit rights issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

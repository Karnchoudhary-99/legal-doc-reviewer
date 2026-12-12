"""Subcontracting check for a contract.

A subcontracting clause decides who actually does the
work the customer thought it was buying — and the
details routinely let the provider hand that work to
strangers while keeping the customer's money:

* *Unrestricted subcontracting* — the provider may
  subcontract any or all of its obligations without
  the customer's consent.
* *Permission unstated* — the clause mentions
  subcontractors but never says whether consent or
  even notice is needed before one is appointed.
* *Short notice period* — a new subcontractor can be
  appointed on a few days' notice, too late for the
  customer to check who is getting its work and data.
* *No flow-down* — nothing binds the subcontractor to
  obligations no less protective than the provider's
  own, so confidentiality and security promises stop
  at the provider's door.
* *No liability retained* — the provider never states
  that it remains liable for its subcontractors, so a
  failure becomes an argument about whose fault it was.
* *Liability disclaimed* — worse, the provider
  expressly disclaims liability for its subcontractors.
* *No objection right* — the customer cannot object
  to a proposed subcontractor, however unsuitable.
* *No approved list* — subcontractors are not limited
  to an approved list or schedule the customer has seen.
* *Affiliate blanket carve-out* — affiliates may be
  used without consent or notice, so the consent
  requirement can be routed around inside the group.

Guards keep the check honest:

* *A mention is not a subcontracting clause.* A clause
  counts only when its heading names subcontracting,
  or a sentence ties subcontractors to permission —
  consent, notice, a prohibition, appointing or
  engaging one. "Assign tasks to subcontractors as
  needed" is delegation of work, not this clause.
* *Sub-processors are not subcontractors.* Engaging a
  sub-processor to process personal data belongs to
  the data protection check and never triggers this one.
* *Nothing is invented.* The permission, the notice
  period and the safeguards are reported exactly as
  written. A contract with no subcontracting clause
  says so instead of guessing — silence is reported,
  not flagged. An outright prohibition is the
  strongest protection, so the safeguard issues do
  not fire against it.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "SubcontractingIssue",
    "SubcontractingReport",
    "check_subcontracting",
    "render_subcontracting_json",
    "render_subcontracting_markdown",
    "subcontracting_to_dict",
]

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


def _number_value(raw: str) -> int:
    digits = re.search(r"\((\d+)\)", raw)
    if digits:
        return int(digits.group(1))
    if raw.isdigit():
        return int(raw)
    return _NUMBER_WORDS[raw.lower()]


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.;])\s+", text) if part.strip()]


def _notice_period(text: str) -> tuple[int | None, str | None]:
    """Days' notice before a subcontractor is appointed.

    Only a period tied to notice counts, so a payment
    window is never read as the notice period.
    """
    lowered = text.lower()
    patterns = (
        rf"({_NUMBER})\s+(business\s+)?days?'?\s+"
        r"(?:written\s+)?notice",
        rf"notice[^.]*?\b(?:at least\s+)?({_NUMBER})\s+"
        r"(business\s+)?days?\b",
        rf"(?:notify|inform)[^.]*?\b(?:at least\s+)?"
        rf"({_NUMBER})\s+(business\s+)?days?\b",
    )
    for pattern in patterns:
        match = re.search(pattern, lowered)
        if match:
            raw = match.group(1).strip()
            business = "business " if match.group(2) else ""
            return _number_value(raw), f"{raw} {business}days"
    return None, None


@dataclass(frozen=True)
class SubcontractingIssue:
    """One thing about the subcontracting terms to fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class SubcontractingReport:
    """The subcontracting check over one contract.

    ``kind`` is "present" or "silent" (no subcontracting
    clause — reported, not flagged). ``permission`` is
    "prohibited", "consent_required", "notice_only",
    "unrestricted" or "unstated", exactly as written;
    ``notice_days`` is how much notice an appointment
    needs; the booleans state which safeguards the
    clause carries.
    """

    kind: str = "silent"
    permission: str = "unstated"
    consent_required: bool = False
    notice_days: int | None = None
    notice_as_written: str | None = None
    approved_list: bool = False
    objection_right: bool = False
    flow_down: bool = False
    liability_retained: bool = False
    liability_disclaimed: bool = False
    affiliate_carveout: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[SubcontractingIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a subcontracting clause was found at all."""
        return self.kind != "silent"


def _is_topic(heading: str, body: str) -> bool:
    """Whether a clause is the subcontracting clause.

    A heading that names subcontracting always counts.
    Otherwise a sentence must tie subcontractors to
    permission — consent, notice, a prohibition, or
    appointing, engaging or approving one. Assigning
    tasks to subcontractors, and engaging sub-processors
    for personal data, do not count.
    """
    if re.search(r"subcontract", heading.lower()):
        return True
    for sentence in _sentences(body):
        lowered = sentence.lower()
        if "subcontract" not in lowered:
            continue
        if re.search(
            r"consent|notice|notify|prohibit|shall not|may not"
            r"|must not|appoint|engage|approved|may subcontract"
            r"|subcontract (?:any|all|its|the|part)",
            lowered,
        ):
            return True
    return False


def check_subcontracting(text: str) -> SubcontractingReport:
    """Check the subcontracting terms of *text*.

    Subcontracting clauses are found by heading or body.
    The permission, notice period and safeguards are
    taken from those clauses, in document order. With
    no such clause the report is kind "silent" with no
    issues.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return SubcontractingReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    lowered = joined.lower()
    sentences = [sentence.lower() for sentence in _sentences(joined)]

    def any_sentence(pattern: str, exclude: str | None = None) -> bool:
        return any(
            re.search(pattern, sentence)
            and not (exclude and re.search(exclude, sentence))
            for sentence in sentences
        )

    affiliate_carveout = any_sentence(
        r"affiliate[^.]*\bwithout\b[^.]*\b(?:consent|notice)\b"
        r"|\bwithout\b[^.]*\b(?:consent|notice)\b[^.]*affiliate"
    )
    unrestricted = any_sentence(
        r"(?:may|can|is entitled to)\s+subcontract[^.]*"
        r"\bwithout\b[^.]*\b(?:consent|approval)\b"
        r"|subcontract(?:ors?|ing)?[^.]*at (?:its|their) "
        r"(?:own )?discretion",
        exclude=r"affiliate",
    )
    consent_required = any_sentence(
        r"(?:shall not|may not|must not|will not)\s+"
        r"(?:subcontract|appoint|engage)[^.]*\bwithout\b"
        r"[^.]*\b(?:prior\s+)?(?:written\s+)?"
        r"(?:consent|approval)\b"
        r"|only with[^.]*\b(?:consent|approval)\b"
        r"|subject to[^.]*\b(?:consent|approval)\b"
        r"|requires?[^.]*\b(?:consent|approval)\b[^.]*subcontract",
        exclude=r"affiliate",
    )
    prohibited = (
        any_sentence(
            r"(?:shall not|may not|must not|will not|is prohibited from)"
            r"\s+subcontract|subcontracting is prohibited"
            r"|no subcontracting",
        )
        and not consent_required
    )
    notice_days, notice_written = _notice_period(joined)
    notice_required = notice_days is not None or bool(
        re.search(
            r"(?:give|giving|provide)\b[^.]*\bnotice\b[^.]*subcontract"
            r"|subcontract[^.]*\bnotice\b|notify[^.]*subcontract",
            lowered,
        )
    )
    if prohibited:
        permission = "prohibited"
    elif unrestricted:
        permission = "unrestricted"
    elif consent_required:
        permission = "consent_required"
    elif notice_required:
        permission = "notice_only"
    else:
        permission = "unstated"

    approved_list = bool(
        re.search(
            r"approved subcontractor (?:schedule|list)"
            r"|schedule of approved subcontractors?"
            r"|only subcontractors? (?:listed|named|approved)"
            r"|subcontractors? listed in",
            lowered,
        )
    )
    objection_right = bool(
        re.search(
            r"may object|right to object|object to (?:any|a) "
            r"(?:proposed )?(?:subcontractor|appointment)",
            lowered,
        )
    )
    flow_down = bool(
        re.search(
            r"no less protective|flow(?:s|ed)? down"
            r"|bound by (?:the same|obligations)"
            r"|same obligations as|comply with this agreement",
            lowered,
        )
    )
    liability_disclaimed = bool(
        re.search(
            r"(?:not|never) (?:be )?liable for[^.]*subcontractor"
            r"|no liability for[^.]*subcontractor"
            r"|not responsible for[^.]*subcontractor",
            lowered,
        )
    )
    liability_retained = (
        bool(
            re.search(
                r"remains? (?:fully )?liable|remains? (?:fully )?responsible"
                r"|liable for the acts[^.]*subcontractor",
                lowered,
            )
        )
        and not liability_disclaimed
    )

    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[SubcontractingIssue] = []

    def issue(kind: str, message: str) -> None:
        issues.append(
            SubcontractingIssue(
                kind=kind,
                message=message,
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )

    if permission == "unrestricted":
        issue(
            "unrestricted_subcontracting",
            "The provider may subcontract its obligations "
            "without the customer's consent, so the work "
            "can be handed to a stranger the customer "
            "never agreed to.",
        )
    elif permission == "unstated":
        issue(
            "permission_unstated",
            "The clause mentions subcontractors but never "
            "says whether the customer's consent or even "
            "notice is needed before one is appointed.",
        )
    if permission != "prohibited":
        if notice_days is not None and notice_days < 30:
            issue(
                "short_notice_period",
                f"A subcontractor can be appointed on only "
                f"{notice_written}' notice, too late for "
                "the customer to check who is getting its "
                "work and data.",
            )
        if not flow_down:
            issue(
                "no_flow_down",
                "Nothing binds a subcontractor to "
                "obligations no less protective than the "
                "provider's own, so the confidentiality "
                "and security promises stop at the "
                "provider's door.",
            )
        if liability_disclaimed:
            issue(
                "liability_disclaimed",
                "The provider expressly disclaims liability "
                "for its subcontractors, so the party the "
                "customer chose is not answerable for the "
                "party actually doing the work.",
            )
        elif not liability_retained:
            issue(
                "no_liability_retained",
                "The provider never states that it remains "
                "liable for its subcontractors, so a "
                "failure becomes an argument about whose "
                "fault it was.",
            )
        if not objection_right:
            issue(
                "no_objection_right",
                "The customer has no right to object to a "
                "proposed subcontractor, however "
                "unsuitable the appointment is.",
            )
        if not approved_list:
            issue(
                "no_approved_list",
                "Subcontractors are not limited to an "
                "approved list or schedule the customer "
                "has seen, so nobody has agreed in "
                "advance who may do the work.",
            )
        if affiliate_carveout:
            issue(
                "affiliate_blanket_carveout",
                "Affiliates may be used as subcontractors "
                "without consent or notice, so the "
                "consent requirement can be routed around "
                "inside the provider's group.",
            )
    return SubcontractingReport(
        kind="present",
        permission=permission,
        consent_required=consent_required,
        notice_days=notice_days,
        notice_as_written=notice_written,
        approved_list=approved_list,
        objection_right=objection_right,
        flow_down=flow_down,
        liability_retained=liability_retained,
        liability_disclaimed=liability_disclaimed,
        affiliate_carveout=affiliate_carveout,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def subcontracting_to_dict(report: SubcontractingReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "permission": report.permission,
        "consent_required": report.consent_required,
        "notice_days": report.notice_days,
        "notice_as_written": report.notice_as_written,
        "approved_list": report.approved_list,
        "objection_right": report.objection_right,
        "flow_down": report.flow_down,
        "liability_retained": report.liability_retained,
        "liability_disclaimed": report.liability_disclaimed,
        "affiliate_carveout": report.affiliate_carveout,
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


def render_subcontracting_json(report: SubcontractingReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(subcontracting_to_dict(report), indent=2)


_PERMISSION_LABELS = {
    "prohibited": "Prohibited",
    "consent_required": "Prior consent required",
    "notice_only": "Notice only",
    "unrestricted": "Unrestricted (no consent needed)",
    "unstated": "Not stated",
}


def render_subcontracting_markdown(
    report: SubcontractingReport, source: str = ""
) -> str:
    """Render *report* as a Markdown subcontracting report."""
    lines = ["# Subcontracting", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Subcontracting clause present",
        "silent": "No subcontracting clause",
    }
    lines.append(f"Subcontracting: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No subcontracting clause found — the contract "
            "never says who else may do the work."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Subcontracting clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    lines.append(
        "- **Permission:** "
        + _PERMISSION_LABELS.get(report.permission, report.permission)
    )
    lines.append("- **Notice period:** " + (report.notice_as_written or "Not stated"))
    lines.append(
        "- **Approved list only:** " + ("Yes" if report.approved_list else "No")
    )
    lines.append(
        "- **Objection right:** " + ("Yes" if report.objection_right else "No")
    )
    lines.append(
        "- **Flow-down of obligations:** " + ("Yes" if report.flow_down else "No")
    )
    if report.liability_disclaimed:
        liability = "Disclaimed"
    elif report.liability_retained:
        liability = "Retained by the provider"
    else:
        liability = "Not stated"
    lines.append(f"- **Liability for subcontractors:** {liability}")
    lines.append(
        "- **Affiliate carve-out:** "
        + ("Yes (no consent or notice)" if report.affiliate_carveout else "No")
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
        lines.append("No subcontracting issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

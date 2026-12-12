"""Change control check for a contract.

A change control clause decides how the scope of the
services can change after signing — and the details
routinely turn a fixed-price deal into a blank cheque:

* *No written request* — changes can be asked for in a
  call or a corridor, with nothing recording what was
  actually requested.
* *No impact assessment* — nobody has to work out what
  a change does to the fees or the timetable before it
  is agreed.
* *No fee or timetable impact stated* — an assessment
  exists, but it never has to state the effect on the
  fees or on the timetable, so the price and the dates
  drift without ever being agreed.
* *Work before approval* — nothing says the provider
  must wait for a signed change order before starting,
  so the customer is billed for work it never approved.
* *Proceeding without approval* — the provider may
  start a change before a change order is signed, for
  example whenever it considers the change minor.
* *Deemed approval* — silence is treated as approval
  of a proposed change, so a missed email authorises
  the work and the bill.
* *Oral changes* — changes may be agreed orally, so
  the signed scope is whatever either side later
  remembers from a call.
* *Unilateral scope change* — the provider may change
  the scope of the services at its own discretion,
  without the customer's consent.
* *No rejection right* — nothing says the customer may
  reject a proposed change and keep the services as
  they are.
* *Assessment fee* — the customer pays a fee merely
  for the provider to assess a change request, however
  small the change.
* *No response period* — the provider never has to
  answer a change request by any date, so requested
  changes wait indefinitely.
* *Slow response* — the provider may take more than
  fifteen days merely to respond to a change request.
* *No emergency route* — there is no route for an
  urgent change needed to restore the services, so an
  emergency waits for the full paperwork.

Guards keep the check honest:

* *A mention of change is not change control.* A
  clause counts only when its heading names change
  control, change requests or changes to the scope or
  services, or a sentence mentions a change request, a
  change order, the change control procedure, or
  requesting a change to the scope or services. A
  change of control, a change in law, a change of
  address and a written-amendment requirement do not
  count — those belong to other checks.
* *Negations read as negations.* "No oral change shall
  be effective" is a safeguard, not oral changes; "no
  fee shall be charged for assessing a change request"
  is not an assessment fee.
* *An emergency change is not proceeding without
  approval.* Making an urgent change to restore the
  services, with a change request to follow, is the
  emergency route working as intended.
* *Nothing is invented.* The response and deemed
  approval periods are reported exactly as written. A
  contract with no change control clause says so
  instead of guessing — silence is reported, not
  flagged.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "ChangeControlIssue",
    "ChangeControlReport",
    "change_control_to_dict",
    "check_change_control",
    "render_change_control_json",
    "render_change_control_markdown",
]

_NUMBER_WORDS = {
    "three": 3,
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
    r"(?:\d+|three|five|seven|ten|fourteen|fifteen"
    r"|twenty|thirty|forty-five|sixty|ninety)(?:\s*\(\d+\))?"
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


@dataclass(frozen=True)
class ChangeControlIssue:
    """One thing about the change control terms to fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class ChangeControlReport:
    """The change control check over one contract.

    ``kind`` is "present" or "silent" (no change
    control clause — reported, not flagged). The
    booleans state which safeguards and which traps
    the clause carries; the periods are reported
    exactly as written.
    """

    kind: str = "silent"
    written_request_required: bool = False
    impact_assessment: bool = False
    fees_impact_stated: bool = False
    timetable_impact_stated: bool = False
    approval_required: bool = False
    rejection_right: bool = False
    emergency_route: bool = False
    deemed_approval: bool = False
    deemed_approval_days: int | None = None
    deemed_approval_as_written: str | None = None
    oral_changes_allowed: bool = False
    proceed_without_approval: bool = False
    unilateral_scope_change: bool = False
    assessment_fee: bool = False
    response_days: int | None = None
    response_as_written: str | None = None
    clause_indices: tuple[int, ...] = ()
    issues: tuple[ChangeControlIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a change control clause was found at all."""
        return self.kind != "silent"


def _is_topic(heading: str, body: str) -> bool:
    """Whether a clause is the change control clause.

    A heading that names change control, change
    requests, change orders or changes to the scope or
    services always counts. Otherwise a sentence must
    mention a change request, a change order, the
    change control procedure, or requesting a change
    to the scope or services. A change of control, a
    change in law and an amendment requirement do not
    count.
    """
    if re.search(
        r"change control|change requests?|change orders?"
        r"|changes? to (?:the )?(?:scope|services)",
        heading.lower(),
    ):
        return True
    for sentence in _sentences(body):
        lowered = sentence.lower()
        if re.search(
            r"\bchange requests?\b|\bchange orders?\b"
            r"|\bchange control\b"
            r"|\brequest\w* a change to (?:the )?(?:scope|services)\b"
            r"|\bchanges? to the scope of the services\b",
            lowered,
        ):
            return True
    return False


def _period(
    sentences: list[str], anchors: str
) -> tuple[int | None, str | None]:
    """Days in a sentence matching *anchors*, as written.

    Only a period in a sentence about the anchored
    event counts, so a notice or payment period is
    never read as the response or deemed approval
    period.
    """
    for sentence in sentences:
        if not re.search(anchors, sentence):
            continue
        match = re.search(
            rf"\bwithin (?:a period of )?({_NUMBER})\s+"
            r"((?:business\s+)?days?)\b",
            sentence,
        )
        if match:
            raw = match.group(1).strip()
            return _number_value(raw), f"{raw} {match.group(2)}"
    return None, None


def check_change_control(text: str) -> ChangeControlReport:
    """Check the change control terms in *text*."""
    clauses = split_clauses(text)
    topic = [
        (index, heading, body)
        for index, (heading, body) in enumerate(clauses, start=1)
        if _is_topic(heading, body)
    ]
    if not topic:
        return ChangeControlReport()

    first_index, first_heading, _ = topic[0]
    body = " ".join(part for _, _, part in topic)
    lowered = body.lower()
    sentences = [sentence.lower() for sentence in _sentences(body)]

    written_request_required = bool(
        re.search(
            r"written change requests?"
            r"|change requests?[^.]*\bin writing\b"
            r"|request\w* a change[^.]*\bin writing\b"
            r"|submit\w*[^.]*change requests?[^.]*\bin writing\b",
            lowered,
        )
    )
    impact_assessment = bool(
        re.search(
            r"impact assessment"
            r"|assess\w* (?:the )?impact"
            r"|evaluat\w* (?:the )?impact",
            lowered,
        )
    )
    fees_impact_stated = bool(
        re.search(
            r"(?:effect|impact) on the fees"
            r"|adjust\w* (?:to )?the fees"
            r"|fees (?:will|shall) be adjusted"
            r"|additional fees[^.]*change order",
            lowered,
        )
    )
    timetable_impact_stated = bool(
        re.search(
            r"(?:effect|impact) on the "
            r"(?:timetable|timeline|schedule|delivery dates|milestones)"
            r"|adjust\w* (?:to )?the "
            r"(?:timetable|timeline|schedule|delivery dates|milestones)",
            lowered,
        )
    )
    approval_required = bool(
        re.search(
            r"(?:no change|provider shall not "
            r"(?:begin|start|implement|proceed|carry out))"
            r"[^.]*\buntil\b[^.]*"
            r"(?:signed|approved|written approval|change order)"
            r"|change order (?:is )?signed by both"
            r"|written approval[^.]*\bbefore\b[^.]*"
            r"(?:begin|start|implement|proceed|work)"
            r"|shall not (?:begin|start) work[^.]*\buntil\b",
            lowered,
        )
    )
    rejection_right = bool(
        re.search(
            r"may (?:reject|decline) (?:any )?(?:proposed )?change"
            r"|right to (?:reject|decline)[^.]*change",
            lowered,
        )
    )
    emergency_route = bool(
        re.search(r"\bemergency\b|\burgent change\b", lowered)
    )
    deemed_approval = bool(
        re.search(
            r"deemed (?:approved|accepted)"
            r"|silence[^.]*\bapproval\b"
            r"|failure to respond[^.]*deemed",
            lowered,
        )
    )
    deemed_days, deemed_written = _period(
        sentences, r"deemed (?:approved|accepted)|does not respond"
    )
    if not deemed_approval:
        deemed_days, deemed_written = None, None

    oral_changes_allowed = False
    assessment_fee = False
    for sentence in sentences:
        if re.search(
            r"agreed orally|oral(?:ly)? (?:change|agreement)"
            r"|verbally agree",
            sentence,
        ) and not re.search(
            r"\bno oral\b|oral[^.]*\bnot\b[^.]*"
            r"(?:effective|binding|valid)",
            sentence,
        ):
            oral_changes_allowed = True
        if re.search(
            r"(?:fee|charge) for (?:the )?"
            r"(?:assessment|assessing|evaluating)"
            r"|charge\w* for assessing",
            sentence,
        ) and not re.search(
            r"\bno (?:fee|charge)\b|not be charged|free of charge",
            sentence,
        ):
            assessment_fee = True

    proceed_without_approval = bool(
        re.search(
            r"(?:proceed|begin|start|implement|carry out)"
            r"[^.]*\b(?:before|without)\b[^.]*"
            r"(?:approval|change order|signed)",
            lowered,
        )
    )
    unilateral_scope_change = bool(
        re.search(
            r"(?:provider|supplier) may (?:change|modify|vary)"
            r" the (?:scope|services)[^.]*"
            r"(?:discretion|without (?:the )?(?:customer's )?consent"
            r"|unilaterally|on notice|at any time)",
            lowered,
        )
    )
    response_days, response_written = _period(
        sentences, r"\brespond\b|\bresponse\b|impact assessment"
    )

    issues: list[ChangeControlIssue] = []

    def issue(kind: str, message: str) -> None:
        issues.append(
            ChangeControlIssue(
                kind=kind,
                message=message,
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )

    if not written_request_required:
        issue(
            "no_written_request",
            "Nothing requires a change to be requested "
            "in writing, so what was actually asked for "
            "is whatever either side remembers.",
        )
    if not impact_assessment:
        issue(
            "no_impact_assessment",
            "Nobody has to assess the impact of a "
            "proposed change before it is agreed.",
        )
    elif not fees_impact_stated and not timetable_impact_stated:
        issue(
            "no_fee_or_timetable_impact",
            "The impact assessment never has to state "
            "the effect on the fees or on the "
            "timetable, so the price and the dates "
            "drift without ever being agreed.",
        )
    if proceed_without_approval:
        issue(
            "proceed_without_approval",
            "The provider may start a change before a "
            "change order is signed, so the customer "
            "can be billed for work it never approved.",
        )
    elif not approval_required:
        issue(
            "no_approval_required",
            "Nothing says the provider must wait for a "
            "signed change order or written approval "
            "before starting work on a change.",
        )
    if deemed_approval:
        issue(
            "deemed_approval",
            "Silence is treated as approval of a "
            "proposed change, so a missed email "
            "authorises the work and the bill.",
        )
    if oral_changes_allowed:
        issue(
            "oral_changes_allowed",
            "Changes may be agreed orally, so the "
            "signed scope is whatever either side "
            "later remembers from a call.",
        )
    if unilateral_scope_change:
        issue(
            "unilateral_scope_change",
            "The provider may change the scope of the "
            "services at its own discretion, without "
            "the customer's consent.",
        )
    if not rejection_right:
        issue(
            "no_rejection_right",
            "Nothing says the customer may reject a "
            "proposed change and keep the services "
            "as they are.",
        )
    if assessment_fee:
        issue(
            "assessment_fee",
            "The customer pays a fee merely for the "
            "provider to assess a change request, "
            "however small the change.",
        )
    if response_days is None:
        issue(
            "no_response_period",
            "The provider never has to respond to a "
            "change request by any date, so requested "
            "changes wait indefinitely.",
        )
    elif response_days > 15:
        issue(
            "slow_response",
            f"The provider may take {response_written} "
            "merely to respond to a change request.",
        )
    if not emergency_route:
        issue(
            "no_emergency_route",
            "There is no route for an urgent change "
            "needed to restore the services, so an "
            "emergency waits for the full paperwork.",
        )

    return ChangeControlReport(
        kind="present",
        written_request_required=written_request_required,
        impact_assessment=impact_assessment,
        fees_impact_stated=fees_impact_stated,
        timetable_impact_stated=timetable_impact_stated,
        approval_required=approval_required,
        rejection_right=rejection_right,
        emergency_route=emergency_route,
        deemed_approval=deemed_approval,
        deemed_approval_days=deemed_days,
        deemed_approval_as_written=deemed_written,
        oral_changes_allowed=oral_changes_allowed,
        proceed_without_approval=proceed_without_approval,
        unilateral_scope_change=unilateral_scope_change,
        assessment_fee=assessment_fee,
        response_days=response_days,
        response_as_written=response_written,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def change_control_to_dict(report: ChangeControlReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "written_request_required": report.written_request_required,
        "impact_assessment": report.impact_assessment,
        "fees_impact_stated": report.fees_impact_stated,
        "timetable_impact_stated": report.timetable_impact_stated,
        "approval_required": report.approval_required,
        "rejection_right": report.rejection_right,
        "emergency_route": report.emergency_route,
        "deemed_approval": report.deemed_approval,
        "deemed_approval_days": report.deemed_approval_days,
        "deemed_approval_as_written": (
            report.deemed_approval_as_written
        ),
        "oral_changes_allowed": report.oral_changes_allowed,
        "proceed_without_approval": report.proceed_without_approval,
        "unilateral_scope_change": report.unilateral_scope_change,
        "assessment_fee": report.assessment_fee,
        "response_days": report.response_days,
        "response_as_written": report.response_as_written,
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


def render_change_control_json(report: ChangeControlReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(change_control_to_dict(report), indent=2)


def render_change_control_markdown(
    report: ChangeControlReport, source: str = ""
) -> str:
    """Render *report* as a Markdown change-control report."""
    lines = ["# Change Control", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Change control present",
        "silent": "No change control",
    }
    lines.append(
        f"Change control: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No change control clause found — the contract "
            "carries no change request, change order or "
            "change control wording."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Change control clause(s): "
            + ", ".join(
                f"clause {index}" for index in report.clause_indices
            )
        )
        lines.append("")
    lines.append(
        "- **Written change request required:** "
        + ("Yes" if report.written_request_required else "No")
    )
    lines.append(
        "- **Impact assessment:** "
        + ("Yes" if report.impact_assessment else "No")
    )
    lines.append(
        "- **Effect on fees stated:** "
        + ("Yes" if report.fees_impact_stated else "No")
    )
    lines.append(
        "- **Effect on timetable stated:** "
        + ("Yes" if report.timetable_impact_stated else "No")
    )
    lines.append(
        "- **Approval before work starts:** "
        + ("Yes" if report.approval_required else "No")
    )
    lines.append(
        "- **Customer may reject a change:** "
        + ("Yes" if report.rejection_right else "No")
    )
    lines.append(
        "- **Emergency route:** "
        + ("Yes" if report.emergency_route else "No")
    )
    lines.append(
        "- **Deemed approval:** "
        + ("Yes" if report.deemed_approval else "No")
    )
    lines.append(
        "- **Deemed approval period:** "
        + (report.deemed_approval_as_written or "Not stated")
    )
    lines.append(
        "- **Oral changes allowed:** "
        + ("Yes" if report.oral_changes_allowed else "No")
    )
    lines.append(
        "- **May proceed without approval:** "
        + ("Yes" if report.proceed_without_approval else "No")
    )
    lines.append(
        "- **Unilateral scope change:** "
        + ("Yes" if report.unilateral_scope_change else "No")
    )
    lines.append(
        "- **Assessment fee:** "
        + ("Yes" if report.assessment_fee else "No")
    )
    lines.append(
        "- **Response period:** "
        + (report.response_as_written or "Not stated")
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
            "No change-control issues — nothing here traps the reader."
        )
        lines.append("")
    return "\n".join(lines)

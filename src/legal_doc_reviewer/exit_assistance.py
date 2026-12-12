"""Exit assistance check for a contract.

An exit assistance (transition services) clause decides
what help the customer gets leaving — and the details
routinely strand the customer with a provider it has
already fired:

* *No exit assistance offered* — the clause talks about
  exit or transition but the provider never actually
  commits to helping the customer migrate away.
* *Short assistance period* — help ends a few weeks
  after termination, long before a migration of any
  size can finish. Under ninety days is flagged.
* *Premium or then-current fees* — exit help is charged
  at premium rates, or whatever the provider's rates
  happen to be on the day the customer is leaving.
* *Fees unstated* — assistance is promised but the
  clause never says what it costs, so the price is
  negotiated when the customer has no leverage left.
* *No data return in a usable format* — nothing
  obliges the provider to hand the customer's data
  back, or to export it in a format anyone can read.
* *Deletion not certified* — copies left with the
  provider are never confirmed deleted, so the
  customer's data lives on after the relationship ends.
* *No cooperation with a successor* — the provider
  need not work with the replacement provider, who
  then has to migrate blind.
* *Data withheld pending payment* — the provider may
  hold the customer's data or materials hostage until
  every disputed invoice is paid.
* *Assistance terminable at discretion* — the provider
  may end the help at its sole discretion, or only
  provides it while fees keep being paid.
* *No knowledge transfer* — no training, knowledge
  transfer sessions or documentation handover, so what
  the provider knows leaves with it.

Guards keep the check honest:

* *A mention of termination is not an exit clause.* A
  clause counts only when its heading names exit,
  transition, handover or migration, or a sentence ties
  exit, transition, migration, handover or a successor
  to expiry or termination. "On termination, all unpaid
  fees become due" and onboarding migration help do not
  count.
* *Nothing is invented.* The assistance period and the
  fees are reported exactly as written. A contract with
  no exit clause says so instead of guessing — silence
  is reported, not flagged. The period, the fees and
  knowledge transfer are qualities of the assistance
  itself, so they are only flagged when assistance is
  actually offered; the data return, deletion and
  successor duties stand on their own and are checked
  either way.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "ExitAssistanceIssue",
    "ExitAssistanceReport",
    "check_exit_assistance",
    "exit_assistance_to_dict",
    "render_exit_assistance_json",
    "render_exit_assistance_markdown",
]

_NUMBER_WORDS = {
    "three": 3,
    "five": 5,
    "six": 6,
    "seven": 7,
    "ten": 10,
    "twelve": 12,
    "fourteen": 14,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    "forty-five": 45,
    "sixty": 60,
    "ninety": 90,
}

_NUMBER = (
    r"(?:\d+|three|five|six|seven|ten|twelve|fourteen|fifteen"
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


def _assistance_period(text: str) -> tuple[int | None, str | None]:
    """Length of the exit assistance period, in days.

    Only a period tied to the assistance, the transition
    or the time after termination or expiry counts, so a
    notice or payment window is never read as the exit
    period. Months count as thirty days.
    """
    lowered = text.lower()
    patterns = (
        rf"(?:exit|transition) (?:assistance|services|support|period)"
        rf"[^.]*?\bfor (?:a period of )?(?:at least )?({_NUMBER})"
        r"\s+(days?|months?)\b",
        rf"(?:assistance|transition) period[^.]*?\b({_NUMBER})"
        r"\s+(days?|months?)\b",
        rf"\bfor (?:a period of )?(?:at least )?({_NUMBER})"
        r"\s+(days?|months?)\b[^.]*?\bafter\b[^.]*?"
        r"\b(?:termination|expiry|expiration)\b",
        rf"\b({_NUMBER})\s+(days?|months?)\b[^.]*?"
        r"\b(?:after|following)\b[^.]*?"
        r"\b(?:termination|expiry|expiration)\b",
    )
    for pattern in patterns:
        match = re.search(pattern, lowered)
        if match:
            raw = match.group(1).strip()
            unit = match.group(2)
            value = _number_value(raw)
            days = value * 30 if unit.startswith("month") else value
            return days, f"{raw} {unit}"
    return None, None


@dataclass(frozen=True)
class ExitAssistanceIssue:
    """One thing about the exit assistance terms to fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class ExitAssistanceReport:
    """The exit assistance check over one contract.

    ``kind`` is "present" or "silent" (no exit clause —
    reported, not flagged). ``assistance_offered`` says
    whether the provider commits to helping the customer
    leave; ``period_days`` is how long that help lasts;
    ``fees`` is "included", "stated", "premium" or
    "unstated", exactly as written; the booleans state
    which safeguards the clause carries.
    """

    kind: str = "silent"
    assistance_offered: bool = False
    period_days: int | None = None
    period_as_written: str | None = None
    fees: str = "unstated"
    data_return_usable: bool = False
    deletion_certified: bool = False
    successor_cooperation: bool = False
    withholding_allowed: bool = False
    discretionary_termination: bool = False
    knowledge_transfer: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[ExitAssistanceIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether an exit assistance clause was found at all."""
        return self.kind != "silent"


def _is_topic(heading: str, body: str) -> bool:
    """Whether a clause is the exit assistance clause.

    A heading that names exit, transition, handover or
    migration always counts. Otherwise a sentence must
    tie exit, transition, migration, handover or a
    successor to expiry or termination, or name exit or
    transition assistance outright. A bare mention of
    termination, and migration help during onboarding,
    do not count.
    """
    if re.search(r"exit|transition|handover|hand-over|migration", heading.lower()):
        return True
    for sentence in _sentences(body):
        lowered = sentence.lower()
        if re.search(
            r"\b(?:exit|transition) (?:assistance|services|support)\b",
            lowered,
        ):
            return True
        if re.search(
            r"\b(?:exit|transition|migration|handover|hand-over|successor)\b",
            lowered,
        ) and re.search(
            r"\b(?:termination|terminate|expiry|expire|expiration)\b",
            lowered,
        ):
            return True
    return False


def check_exit_assistance(text: str) -> ExitAssistanceReport:
    """Check the exit assistance terms of *text*.

    Exit clauses are found by heading or body. The
    assistance offered, its period and fees, and the
    safeguards are taken from those clauses, in document
    order. With no such clause the report is kind
    "silent" with no issues.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return ExitAssistanceReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    lowered = joined.lower()
    sentences = [sentence.lower() for sentence in _sentences(joined)]

    def any_sentence(pattern: str, exclude: str | None = None) -> bool:
        return any(
            re.search(pattern, sentence)
            and not (exclude and re.search(exclude, sentence))
            for sentence in sentences
        )

    assistance_offered = any_sentence(
        r"\b(?:shall|will|must|agrees to)\b[^.]*?"
        r"\b(?:provide|offer|give|deliver|perform)\b[^.]*?"
        r"\b(?:exit|transition) (?:assistance|services|support)\b"
        r"|\b(?:exit|transition) (?:assistance|services|support)\b"
        r"[^.]*?\b(?:shall|will) be (?:provided|available)\b"
        r"|\b(?:shall|will|must)\b[^.]*?\bassist\b[^.]*?"
        r"\b(?:transition|migration|exit)\b",
        exclude=r"not (?:be )?(?:obliged|required)|no obligation",
    )
    period_days, period_written = _assistance_period(joined)

    premium_fees = any_sentence(
        r"\bpremium\b[^.]*?\b(?:rates?|fees?|charges?)\b"
        r"|\bthen[- ]current\b[^.]*?\b(?:rates?|fees?|charges?|prices?)\b"
        r"|\b(?:rates?|fees?|charges?)\b[^.]*?\bthen[- ]current\b"
        r"|\brates? then in effect\b"
    )
    fees_included = bool(
        re.search(
            r"included in the fees|no additional (?:charge|fee|cost)"
            r"|at no (?:additional|extra) (?:charge|fee|cost)"
            r"|without additional (?:charge|fee|cost)",
            lowered,
        )
    )
    fees_stated = fees_included or bool(
        re.search(
            r"\b(?:fees?|charges?|rates?)\b[^.]*?"
            r"\b(?:set out|specified|in effect during|rate card"
            r"|schedule|agreed)\b"
            r"|\bat the (?:same )?rates?\b[^.]*?\bterm\b"
            r"|\bcharged\b[^.]*?\b(?:rates?|fees?)\b",
            lowered,
        )
    )
    if premium_fees:
        fees = "premium"
    elif fees_included:
        fees = "included"
    elif fees_stated:
        fees = "stated"
    else:
        fees = "unstated"

    data_return_usable = any_sentence(
        r"\b(?:return|export|provide|deliver|make available)\b[^.]*?"
        r"\b(?:customer |client )?data\b[^.]*?"
        r"\b(?:machine-readable|commonly used|standard format"
        r"|usable format|csv|json|open format)\b"
        r"|\bexport\b[^.]*?\bdata\b[^.]*?"
        r"\b(?:machine-readable|commonly used|standard format"
        r"|usable format|csv|json|open format)\b"
    )
    deletion_certified = any_sentence(
        r"\bcertif\w*\b[^.]*?\bdelet\w*\b"
        r"|\bdelet\w*\b[^.]*?\bcertif\w*\b"
        r"|\bwritten confirmation\b[^.]*?\bdelet\w*\b"
        r"|\bconfirm\w* in writing\b[^.]*?\bdelet\w*\b"
    )
    successor_cooperation = any_sentence(
        r"\bcooperat\w*\b[^.]*?"
        r"\b(?:successor|replacement|new) (?:provider|supplier|vendor)\b"
        r"|\bassist\b[^.]*?"
        r"\b(?:successor|replacement|new) (?:provider|supplier|vendor)\b"
    )
    withholding_allowed = any_sentence(
        r"\b(?:may|can|is entitled to)\b[^.]*?"
        r"\b(?:withhold|retain)\b[^.]*?"
        r"\b(?:data|materials|documents|records)\b[^.]*?"
        r"\b(?:pending|until|unless)\b[^.]*?"
        r"\b(?:payment|fees? (?:are )?paid|paid in full)\b",
        exclude=r"shall not|may not|must not|will not|not withhold",
    )
    discretionary_termination = any_sentence(
        r"\b(?:terminate|end|withdraw|suspend|stop)\b[^.]*?"
        r"\b(?:exit|transition) (?:assistance|services|support)\b"
        r"[^.]*?\b(?:sole discretion|its discretion|any reason)\b"
        r"|\b(?:exit|transition) (?:assistance|services|support)\b"
        r"[^.]*?\bonly (?:while|if|for so long as)\b[^.]*?"
        r"\b(?:fees?|payment)\b"
        r"|\bprovided only\b[^.]*?\bfees? (?:are )?paid\b"
    )
    knowledge_transfer = bool(
        re.search(
            r"knowledge transfer"
            r"|hand ?over[^.]*\bdocumentation\b"
            r"|\bdocumentation\b[^.]*\bhand ?over\b"
            r"|handover of[^.]*\bdocumentation\b",
            lowered,
        )
    )

    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[ExitAssistanceIssue] = []

    def issue(kind: str, message: str) -> None:
        issues.append(
            ExitAssistanceIssue(
                kind=kind,
                message=message,
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )

    if not assistance_offered:
        issue(
            "no_exit_assistance",
            "The clause talks about exit or transition but "
            "the provider never commits to providing exit "
            "assistance, so the customer is on its own "
            "migrating away.",
        )
    else:
        if period_days is not None and period_days < 90:
            issue(
                "short_assistance_period",
                f"Exit assistance lasts only "
                f"{period_written} after the agreement "
                "ends, too short to migrate anything of "
                "size to a successor.",
            )
        if fees == "premium":
            issue(
                "premium_exit_fees",
                "Exit assistance is charged at premium or "
                "then-current rates, so leaving costs "
                "whatever the provider decides to charge "
                "on the day.",
            )
        elif fees == "unstated":
            issue(
                "exit_fees_unstated",
                "The clause promises exit assistance but "
                "never says what it costs, so the price is "
                "negotiated when the customer has no "
                "leverage left.",
            )
        if not knowledge_transfer:
            issue(
                "no_knowledge_transfer",
                "There is no knowledge transfer or "
                "documentation handover, so what the "
                "provider knows about the customer's "
                "systems leaves with it.",
            )
    if not data_return_usable:
        issue(
            "no_data_return",
            "Nothing obliges the provider to return or "
            "export the customer's data in a usable, "
            "machine-readable format on exit.",
        )
    if not deletion_certified:
        issue(
            "deletion_not_certified",
            "Deletion of the customer's data left with "
            "the provider is never confirmed or "
            "certified, so copies may live on after the "
            "relationship ends.",
        )
    if not successor_cooperation:
        issue(
            "no_successor_cooperation",
            "The provider need not cooperate with a "
            "successor provider, who then has to plan "
            "the migration blind.",
        )
    if withholding_allowed:
        issue(
            "data_withheld_pending_payment",
            "The provider may withhold the customer's "
            "data or materials pending payment, holding "
            "the exit hostage to every disputed invoice.",
        )
    if discretionary_termination:
        issue(
            "assistance_terminable_at_discretion",
            "Exit assistance can be ended at the "
            "provider's discretion, or only runs while "
            "fees keep being paid, so the help can stop "
            "mid-migration.",
        )
    return ExitAssistanceReport(
        kind="present",
        assistance_offered=assistance_offered,
        period_days=period_days,
        period_as_written=period_written,
        fees=fees,
        data_return_usable=data_return_usable,
        deletion_certified=deletion_certified,
        successor_cooperation=successor_cooperation,
        withholding_allowed=withholding_allowed,
        discretionary_termination=discretionary_termination,
        knowledge_transfer=knowledge_transfer,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def exit_assistance_to_dict(report: ExitAssistanceReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "assistance_offered": report.assistance_offered,
        "period_days": report.period_days,
        "period_as_written": report.period_as_written,
        "fees": report.fees,
        "data_return_usable": report.data_return_usable,
        "deletion_certified": report.deletion_certified,
        "successor_cooperation": report.successor_cooperation,
        "withholding_allowed": report.withholding_allowed,
        "discretionary_termination": report.discretionary_termination,
        "knowledge_transfer": report.knowledge_transfer,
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


def render_exit_assistance_json(report: ExitAssistanceReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(exit_assistance_to_dict(report), indent=2)


_FEES_LABELS = {
    "included": "Included in the fees",
    "stated": "Stated in the clause",
    "premium": "Premium or then-current rates",
    "unstated": "Not stated",
}


def render_exit_assistance_markdown(
    report: ExitAssistanceReport, source: str = ""
) -> str:
    """Render *report* as a Markdown exit assistance report."""
    lines = ["# Exit assistance", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Exit assistance clause present",
        "silent": "No exit assistance clause",
    }
    lines.append(
        f"Exit assistance: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No exit assistance clause found — the contract "
            "never says what help the customer gets leaving."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Exit assistance clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    lines.append(
        "- **Assistance offered:** "
        + ("Yes" if report.assistance_offered else "No")
    )
    lines.append(
        "- **Assistance period:** " + (report.period_as_written or "Not stated")
    )
    lines.append("- **Fees:** " + _FEES_LABELS.get(report.fees, report.fees))
    lines.append(
        "- **Data return in a usable format:** "
        + ("Yes" if report.data_return_usable else "No")
    )
    lines.append(
        "- **Deletion certified:** "
        + ("Yes" if report.deletion_certified else "No")
    )
    lines.append(
        "- **Cooperation with a successor:** "
        + ("Yes" if report.successor_cooperation else "No")
    )
    lines.append(
        "- **Data withheld pending payment:** "
        + ("Yes" if report.withholding_allowed else "No")
    )
    lines.append(
        "- **Terminable at provider's discretion:** "
        + ("Yes" if report.discretionary_termination else "No")
    )
    lines.append(
        "- **Knowledge transfer:** "
        + ("Yes" if report.knowledge_transfer else "No")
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
        lines.append("No exit assistance issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

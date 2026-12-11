"""Data protection check for a contract.

When a provider processes personal data for a client, the data
protection clause is the client's only handle on that data —
and eight things in that clause routinely trap a reader:

* *No instructions limit* — the processor may process the
  personal data for its own purposes, not only on the
  controller's documented instructions.
* *No security measures named* — the clause promises nothing
  specific: no encryption, no access controls, no
  pseudonymisation, nothing a reviewer can hold the provider
  to after an incident.
* *Unrestricted sub-processors* — the provider may hand the
  data to sub-processors at its own discretion, without the
  client's consent or even notice.
* *No breach notice* — the provider need not tell the client
  about a personal data breach at all, so the client learns
  of it from the regulator or the press.
* *Slow breach notice* — notice within more than 72 hours,
  which leaves the controller unable to meet its own 72-hour
  regulator notification duty.
* *No return or deletion* — nothing says the personal data
  comes back or is deleted when the services end, so copies
  linger with the provider indefinitely.
* *Transfers without safeguards* — personal data may be
  transferred abroad with no standard contractual clauses or
  other safeguard named.
* *No help with data-subject requests* — the client must
  answer access and erasure requests but the provider, who
  holds the data, need not assist.

Four guards keep the check honest:

* *A mention is not a data protection clause.* A clause
  counts only when its heading names data protection, privacy
  or personal data, or its body deals with personal data as a
  controller or processor — "fees exclude data protection
  costs" in a payment clause, or a link to a privacy policy,
  does not count.
* *The instructions limit only binds a processor.* Joint
  controllers each decide their own purposes, so a clause that
  makes both parties controllers is not flagged for lacking
  an instructions limit.
* *Breach timing is reported as written.* "Without undue
  delay" with no number is a notice duty with no stated
  window — reported, not flagged; only a stated window over
  72 hours is flagged.
* *Nothing is invented.* Roles, instructions, security
  measures, sub-processors, breach notice, assistance,
  return or deletion, transfers and audit rights are reported
  exactly as written. A contract with no data protection
  clause says so instead of guessing — silence is reported,
  not flagged, because not every contract involves personal
  data at all.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "DataProtectionIssue",
    "DataProtectionReport",
    "check_data_protection",
    "data_protection_to_dict",
    "render_data_protection_json",
    "render_data_protection_markdown",
]

#: Security measures a clause can name.
_SECURITY_PATTERNS = {
    "encryption": (r"encrypt",),
    "access_controls": (r"access controls?", r"least[- ]privilege"),
    "pseudonymisation": (r"pseudonymi[sz]ation", r"anonymi[sz]ation"),
    "backups": (r"backups?", r"restore (?:the )?availability"),
    "regular_testing": (
        r"regular(?:ly)? test",
        r"penetration test",
        r"vulnerability (?:scanning|testing)",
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
    "twelve": 12,
    "twenty-four": 24,
    "forty-eight": 48,
    "seventy-two": 72,
}

_DURATION = (
    r"(?P<amount>\d+|" + "|".join(_NUMBER_WORDS) + r")"
    r"(?:\s*\(\d+\))?\s*(?P<unit>hours?|days?)"
)


def _parse_roles(text: str) -> str:
    """The parties' data protection roles, as written.

    "joint_controllers", "controller_processor", "processor",
    "controller" or "unstated".
    """
    lowered = text.lower()
    if re.search(r"joint controllers", lowered) or re.search(
        r"each party is (?:a |an )?(?:independent )?controller", lowered
    ):
        return "joint_controllers"
    controller = bool(re.search(r"\bcontroller\b", lowered))
    processor = bool(re.search(r"\bprocessor\b", lowered))
    if controller and processor:
        return "controller_processor"
    if processor:
        return "processor"
    if controller:
        return "controller"
    return "unstated"


def _has_instructions_limit(text: str) -> bool:
    """Whether processing is limited to documented instructions."""
    lowered = text.lower()
    return bool(
        re.search(r"only on (?:the )?documented instructions", lowered)
        or re.search(r"solely on (?:the )?documented instructions", lowered)
        or re.search(
            r"process[^.]*only (?:in accordance with|as instructed)",
            lowered,
        )
    )


def _parse_security(text: str) -> tuple[str, ...]:
    """The security measures named, as written."""
    lowered = text.lower()
    found: list[str] = []
    for category, patterns in _SECURITY_PATTERNS.items():
        if any(re.search(pattern, lowered) for pattern in patterns):
            found.append(category)
    return tuple(found)


def _parse_subprocessors(text: str) -> str:
    """Sub-processor terms, as written.

    "unrestricted", "consent_required", "notice_objection"
    or "unstated".
    """
    lowered = text.lower()
    if "sub-processor" not in lowered and "subprocessor" not in lowered:
        return "unstated"
    # Consent first: "shall not engage ... without the prior
    # written consent" also contains "engage ... without
    # consent", which on its own would read as unrestricted.
    if re.search(
        r"(?:shall not|must not|may not|will not) engage (?:any )?sub-?processors?"
        r"[^.]*without (?:the )?prior written consent",
        lowered,
    ) or re.search(r"engage (?:any )?sub-?processors? only with[^.]*consent", lowered):
        return "consent_required"
    if re.search(
        r"engage (?:any )?sub-?processors?[^.]*(?:at its (?:own )?discretion"
        r"|without (?:the )?(?:prior )?(?:written )?consent"
        r"|without notice)",
        lowered,
    ):
        return "unrestricted"
    if re.search(r"object to (?:any |a )?(?:new )?sub-?processor", lowered):
        return "notice_objection"
    if re.search(r"(?:notify|notice)[^.]*sub-?processor", lowered) and re.search(
        r"object", lowered
    ):
        return "notice_objection"
    return "unstated"


def _parse_breach_notice(text: str) -> tuple[bool, int | None]:
    """Breach notification duty and its window in hours."""
    lowered = text.lower()
    duty = bool(
        re.search(r"(?:notify|inform|tell)[^.]*personal data breach", lowered)
        or re.search(r"notice of (?:a |any )?personal data breach", lowered)
        or re.search(r"personal data breach[^.]*notify", lowered)
    )
    if not duty:
        return False, None
    match = re.search(
        rf"personal data breach[^.]*?within {_DURATION}", lowered
    ) or re.search(rf"within {_DURATION}[^.]*personal data breach", lowered)
    if not match:
        return True, None
    amount = match.group("amount")
    value = int(amount) if amount.isdigit() else _NUMBER_WORDS[amount]
    if match.group("unit").startswith("day"):
        value *= 24
    return True, value


def _has_assistance(text: str) -> bool:
    """Whether the provider must help with data-subject requests."""
    lowered = text.lower()
    return bool(
        re.search(r"assist[^.]*data subject", lowered)
        or re.search(r"assist[^.]*requests? from data subjects", lowered)
        or re.search(r"help[^.]*data subject requests", lowered)
    )


def _has_return_or_delete(text: str) -> bool:
    """Whether data is returned or deleted at the end."""
    lowered = text.lower()
    return bool(
        re.search(r"return or delete", lowered)
        or re.search(r"delete or return", lowered)
        or re.search(
            r"(?:at the end|on termination|upon termination|expiry)"
            r"[^.]*(?:return|delete|destroy)[^.]*personal data",
            lowered,
        )
    )


def _parse_transfers(text: str) -> tuple[bool, bool]:
    """Whether transfers abroad are mentioned, and safeguarded."""
    lowered = text.lower()
    mentioned = bool(
        re.search(r"transfer[^.]*personal data", lowered)
        or re.search(r"international transfers?", lowered)
    )
    safeguards = bool(
        re.search(r"standard contractual clauses", lowered)
        or re.search(r"binding corporate rules", lowered)
        or re.search(r"adequacy decision", lowered)
    )
    return mentioned, safeguards


def _has_audit_right(text: str) -> bool:
    """Whether the client may audit the processing."""
    lowered = text.lower()
    return bool(
        re.search(r"(?:may|right to) audit", lowered)
        or re.search(r"audit rights?", lowered)
        or re.search(r"make available[^.]*information[^.]*audit", lowered)
    )


@dataclass(frozen=True)
class DataProtectionIssue:
    """One thing about the data terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class DataProtectionReport:
    """The data protection check over one contract.

    ``kind`` is "present" or "silent" (no data protection
    clause — reported, not flagged). ``roles`` is
    "joint_controllers", "controller_processor", "processor",
    "controller" or "unstated"; ``security_measures`` lists
    the measures named; ``subprocessors`` is "unrestricted",
    "consent_required", "notice_objection" or "unstated";
    ``breach_notice`` / ``breach_notice_hours`` are the breach
    duty and its window; ``transfers_mentioned`` /
    ``transfer_safeguards`` cover transfers abroad.
    """

    kind: str = "silent"
    roles: str = "unstated"
    instructions_only: bool = False
    security_measures: tuple[str, ...] = ()
    subprocessors: str = "unstated"
    breach_notice: bool = False
    breach_notice_hours: int | None = None
    data_subject_assistance: bool = False
    return_or_delete: bool = False
    transfers_mentioned: bool = False
    transfer_safeguards: bool = False
    audit_right: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[DataProtectionIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a data protection clause was found at all."""
        return self.kind != "silent"


def _is_data_protection_topic(heading: str, body: str) -> bool:
    """Whether a clause is about data protection.

    A heading that names data protection, privacy or personal
    data always counts. Otherwise the body must deal with
    personal data as a controller or processor — "fees
    exclude data protection costs", or a link to a privacy
    policy, does not count.
    """
    if re.search(r"data protection|privacy|personal data", heading.lower()):
        return True
    text = body.lower()
    if "personal data" not in text:
        return False
    return bool(
        re.search(r"\b(?:controller|processor|sub-?processor)\b", text)
        or re.search(r"process(?:ing)? personal data", text)
        or re.search(r"data subjects?", text)
    )


def check_data_protection(text: str) -> DataProtectionReport:
    """Check the data protection terms of *text*.

    Data protection clauses are found by heading or body.
    Roles, instructions, security measures, sub-processors,
    breach notice, assistance, return or deletion, transfers
    and audit rights are taken from those clauses, in document
    order. With no such clause the report is kind "silent"
    with no issues.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_data_protection_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return DataProtectionReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    roles = _parse_roles(joined)
    instructions_only = _has_instructions_limit(joined)
    security = _parse_security(joined)
    subprocessors = _parse_subprocessors(joined)
    breach_notice, breach_hours = _parse_breach_notice(joined)
    assistance = _has_assistance(joined)
    return_or_delete = _has_return_or_delete(joined)
    transfers_mentioned, safeguards = _parse_transfers(joined)
    audit = _has_audit_right(joined)
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[DataProtectionIssue] = []

    def issue(kind: str, message: str) -> None:
        issues.append(
            DataProtectionIssue(
                kind=kind,
                message=message,
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )

    if roles in ("controller_processor", "processor") and not instructions_only:
        issue(
            "no_instructions_limit",
            "The processor is not limited to processing the "
            "personal data only on the controller's documented "
            "instructions, so it may use the data for its own "
            "purposes.",
        )
    if not security:
        issue(
            "no_security_measures",
            "No security measures are named — no encryption, "
            "no access controls, no pseudonymisation — so "
            "there is nothing specific to hold the provider "
            "to after an incident.",
        )
    if subprocessors == "unrestricted":
        issue(
            "unrestricted_subprocessors",
            "The provider may engage sub-processors at its own "
            "discretion, without the client's consent, so the "
            "personal data can be handed to companies the "
            "client has never approved.",
        )
    if not breach_notice:
        issue(
            "no_breach_notice",
            "The provider need not tell the client about a "
            "personal data breach, so the client may learn of "
            "it from the regulator or the press.",
        )
    elif breach_hours is not None and breach_hours > 72:
        issue(
            "slow_breach_notice",
            f"Breach notice may take up to {breach_hours} "
            "hours, which leaves the controller unable to "
            "meet its own 72-hour regulator notification duty.",
        )
    if not return_or_delete:
        issue(
            "no_return_or_delete",
            "Nothing says the personal data is returned or "
            "deleted when the services end, so copies can "
            "linger with the provider indefinitely.",
        )
    if transfers_mentioned and not safeguards:
        issue(
            "transfer_without_safeguards",
            "Personal data may be transferred abroad with no "
            "standard contractual clauses or other safeguard "
            "named.",
        )
    if not assistance:
        issue(
            "no_data_subject_assistance",
            "The provider need not assist with data-subject "
            "requests, so the client must answer access and "
            "erasure requests for data the provider holds.",
        )
    return DataProtectionReport(
        kind="present",
        roles=roles,
        instructions_only=instructions_only,
        security_measures=security,
        subprocessors=subprocessors,
        breach_notice=breach_notice,
        breach_notice_hours=breach_hours,
        data_subject_assistance=assistance,
        return_or_delete=return_or_delete,
        transfers_mentioned=transfers_mentioned,
        transfer_safeguards=safeguards,
        audit_right=audit,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def data_protection_to_dict(report: DataProtectionReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "roles": report.roles,
        "instructions_only": report.instructions_only,
        "security_measures": list(report.security_measures),
        "subprocessors": report.subprocessors,
        "breach_notice": report.breach_notice,
        "breach_notice_hours": report.breach_notice_hours,
        "data_subject_assistance": report.data_subject_assistance,
        "return_or_delete": report.return_or_delete,
        "transfers_mentioned": report.transfers_mentioned,
        "transfer_safeguards": report.transfer_safeguards,
        "audit_right": report.audit_right,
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


def render_data_protection_json(report: DataProtectionReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(data_protection_to_dict(report), indent=2)


_ROLES_LABELS = {
    "joint_controllers": "Joint controllers",
    "controller_processor": "Client is controller, provider is processor",
    "processor": "Processor (controller not named)",
    "controller": "Controller (processor not named)",
    "unstated": "Not stated",
}

_SECURITY_LABELS = {
    "encryption": "Encryption",
    "access_controls": "Access controls",
    "pseudonymisation": "Pseudonymisation",
    "backups": "Backups",
    "regular_testing": "Regular testing",
}

_SUBPROCESSOR_LABELS = {
    "unrestricted": "Unrestricted (no consent needed)",
    "consent_required": "Prior written consent required",
    "notice_objection": "Notice with a right to object",
    "unstated": "Not stated",
}


def render_data_protection_markdown(
    report: DataProtectionReport, source: str = ""
) -> str:
    """Render *report* as a Markdown data protection report."""
    lines = ["# Data Protection", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Data protection clause present",
        "silent": "No data protection clause",
    }
    lines.append(f"Data protection: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No data protection clause found — the contract "
            "does not deal with personal data."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Data protection clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    lines.append(f"- **Roles:** {_ROLES_LABELS.get(report.roles, report.roles)}")
    lines.append(
        "- **Documented instructions only:** "
        + ("Yes" if report.instructions_only else "No")
    )
    security = (
        ", ".join(_SECURITY_LABELS.get(item, item) for item in report.security_measures)
        or "None named"
    )
    lines.append(f"- **Security measures:** {security}")
    lines.append(
        "- **Sub-processors:** "
        + _SUBPROCESSOR_LABELS.get(report.subprocessors, report.subprocessors)
    )
    if report.breach_notice and report.breach_notice_hours is not None:
        breach = f"Yes, within {report.breach_notice_hours} hours"
    elif report.breach_notice:
        breach = "Yes, no window stated"
    else:
        breach = "No"
    lines.append(f"- **Breach notice:** {breach}")
    lines.append(
        "- **Data-subject assistance:** "
        + ("Yes" if report.data_subject_assistance else "No")
    )
    lines.append(
        "- **Return or delete at the end:** "
        + ("Yes" if report.return_or_delete else "No")
    )
    if report.transfers_mentioned:
        transfers = (
            "Mentioned, with safeguards"
            if report.transfer_safeguards
            else "Mentioned, no safeguards named"
        )
    else:
        transfers = "Not mentioned"
    lines.append(f"- **Transfers abroad:** {transfers}")
    lines.append("- **Audit right:** " + ("Yes" if report.audit_right else "No"))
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
        lines.append("No data protection issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

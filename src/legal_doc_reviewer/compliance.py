"""Compliance check for a contract.

A compliance clause decides whether the parties have
actually promised to obey the law while performing —
and the details routinely leave one side carrying the
other side's legal risk:

* *No compliance-with-laws duty* — a compliance
  clause exists, but nobody has to comply with the
  applicable laws in general.
* *No anti-bribery undertaking* — nothing promises
  that bribes will not be offered, given or accepted,
  or that anti-bribery and anti-corruption laws will
  be obeyed.
* *No sanctions undertaking* — nothing promises to
  obey sanctions or export controls, so a sanctioned
  person or destination can slip into performance.
* *No modern-slavery undertaking* — nothing promises
  against modern slavery, human trafficking or forced
  labour in the supply chain.
* *No flow-down* — the duty stops at the contracting
  party and never reaches its subcontractors or
  personnel, the people actually doing the work.
* *No duty to report breaches* — a party that learns
  of a suspected breach need not tell the other, so
  the problem surfaces from a regulator instead.
* *No termination or suspension right* — even a
  proven compliance breach gives no right to
  terminate or suspend, so performance must continue
  alongside the breach.
* *One-sided duty* — only one party is expressly
  bound to comply, and the other is expressly left
  out.
* *Disclaimed responsibility* — a party expressly
  disclaims responsibility for legal compliance.
* *Laws frozen at signing* — compliance is limited
  to the laws in effect at signing, with no duty for
  later changes in law.

Environmental compliance and training, records or
audit cooperation are reported when present, but
their absence is not flagged.

Guards keep the check honest:

* *Governing law is not compliance.* A clause saying
  which law governs the contract, without a duty to
  comply with applicable laws, does not count.
* *Data protection is not this check.* Complying
  with the GDPR or with data-protection or privacy
  laws alone belongs to the data protection check; a
  general duty to comply with all applicable laws
  still counts even if data protection is named as
  one example.
* *"Comply with instructions" is not compliance.*
  Following documented or customer instructions,
  without more, does not count.
* *Negations read as negations.* "Shall not offer
  bribes" is an anti-bribery safeguard, not a trap.
* *Nothing is invented.* A reporting period is
  reported exactly as written. A contract with no
  compliance clause says so instead of guessing —
  silence is reported, not flagged.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "ComplianceIssue",
    "ComplianceReport",
    "check_compliance",
    "compliance_to_dict",
    "render_compliance_json",
    "render_compliance_markdown",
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
class ComplianceIssue:
    """One thing about the compliance terms to fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class ComplianceReport:
    """The compliance check over one contract.

    ``kind`` is "present" or "silent" (no compliance
    clause — reported, not flagged). The booleans
    state which undertakings and which traps the
    clause carries; the reporting period is reported
    exactly as written.
    """

    kind: str = "silent"
    compliance_with_laws: bool = False
    anti_bribery: bool = False
    sanctions: bool = False
    modern_slavery: bool = False
    environmental: bool = False
    flow_down: bool = False
    duty_to_report_breaches: bool = False
    termination_or_suspension_right: bool = False
    training_records_or_audit: bool = False
    one_sided_duty: bool = False
    disclaims_responsibility: bool = False
    limited_to_signing_laws: bool = False
    reporting_days: int | None = None
    reporting_as_written: str | None = None
    clause_indices: tuple[int, ...] = ()
    issues: tuple[ComplianceIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a compliance clause was found at all."""
        return self.kind != "silent"


_GENERAL_DUTY = (
    r"compl\w+ with (?:all )?(?:applicable )?"
    r"(?:laws?|legal requirements?|regulations?|legislation)\b"
    r"|compl\w+ with all laws\b"
    r"|in compliance with (?:all )?(?:applicable )?"
    r"(?:laws?|legal requirements?|regulations?)\b"
    r"|compliance with (?:all )?(?:applicable )?"
    r"(?:laws?|legal requirements?|regulations?)\b"
    r"|(?:conduct|carry on|perform)[^.]*\bin accordance with "
    r"(?:all )?(?:applicable )?(?:laws?|legal requirements?)\b"
    r"|obey (?:all )?(?:applicable )?(?:laws?|legal requirements?)\b"
)

_TOPIC_SENTENCE = (
    _GENERAL_DUTY
    + r"|anti[- ]bribery|anti[- ]corruption"
    r"|\bbrib\w*\b|\bcorrupt payments?\b"
    r"|\bsanctions?\b|\bsanctioned\b|export controls?\b"
    r"|modern slavery|human trafficking|forced labou?r"
    r"|child labou?r|human rights\b"
    r"|environmental (?:laws?|compliance|regulations?)\b"
    r"|compliance (?:breach|clause|training|records?|programme|program|policy)\b"
    r"|breach of (?:the )?compliance\b"
    r"|responsib\w+ for (?:legal )?compliance\b"
    r"|disclaim\w*[^.]*\bcompliance\b"
)


def _is_topic(heading: str, body: str) -> bool:
    """Whether a clause is a compliance clause.

    A sentence must carry a compliance signal: a
    general compliance-with-laws duty, anti-bribery,
    sanctions or export controls, modern slavery,
    environmental compliance, or compliance
    breach/training/records wording. A heading naming
    compliance, anti-bribery, sanctions or modern
    slavery also counts, unless the body is only
    data-protection/GDPR compliance, a governing-law
    clause, or a duty to comply with instructions —
    none of those is this check.
    """
    lowered_body = body.lower()
    for sentence in _sentences(lowered_body):
        if re.search(_TOPIC_SENTENCE, sentence):
            return True
    if re.search(
        r"compliance|anti[- ]bribery|anti[- ]corruption"
        r"|sanctions?|modern slavery|export controls?",
        heading.lower(),
    ):
        # A compliance heading over a body that is only
        # GDPR/data-protection compliance, governing law
        # or complying with instructions is not this
        # check; those belong elsewhere.
        if re.search(
            r"\bgdpr\b|data protection|privacy laws?"
            r"|governed by|governing law"
            r"|compl\w+ with [^.]*instructions?\b",
            lowered_body,
        ):
            return False
        return True
    return False


def _reporting_period(
    sentences: list[str],
) -> tuple[int | None, str | None]:
    """Days to report a breach, exactly as written.

    Only a period in a sentence about reporting or
    notifying a breach counts, so a notice or payment
    period is never read as the reporting period.
    """
    for sentence in sentences:
        if not re.search(
            r"\b(?:notify|report|inform)\w*\b[^.]*"
            r"\b(?:breach|violation)\w*\b"
            r"|\b(?:breach|violation)\w*\b[^.]*"
            r"\b(?:notify|report|inform)\w*\b",
            sentence,
        ):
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


def check_compliance(text: str) -> ComplianceReport:
    """Check the compliance terms in *text*."""
    clauses = split_clauses(text)
    topic = [
        (index, heading, body)
        for index, (heading, body) in enumerate(clauses, start=1)
        if _is_topic(heading, body)
    ]
    if not topic:
        return ComplianceReport()

    first_index, first_heading, _ = topic[0]
    body = " ".join(part for _, _, part in topic)
    lowered = body.lower()
    sentences = [sentence.lower() for sentence in _sentences(body)]

    compliance_with_laws = any(
        re.search(_GENERAL_DUTY, sentence) for sentence in sentences
    )
    anti_bribery = bool(
        re.search(
            r"anti[- ]bribery|anti[- ]corruption"
            r"|\bbrib\w*\b|\bcorrupt payments?\b"
            r"|facilitation payments?\b",
            lowered,
        )
    )
    sanctions = bool(
        re.search(
            r"\bsanctions?\b|\bsanctioned\b|export controls?\b",
            lowered,
        )
    )
    modern_slavery = bool(
        re.search(
            r"modern slavery|human trafficking"
            r"|forced labou?r|child labou?r|human rights\b",
            lowered,
        )
    )
    environmental = bool(
        re.search(
            r"environmental (?:laws?|compliance|regulations?|requirements?)\b"
            r"|compl\w+ with [^.]*environmental\b",
            lowered,
        )
    )
    flow_down = bool(
        re.search(
            r"(?:ensure|require|procure|cause)[^.]*"
            r"(?:subcontractors?|personnel|employees?|agents?"
            r"|representatives?|suppliers?)[^.]*"
            r"(?:compl\w+|bound|observe|adhere)"
            r"|(?:subcontractors?|personnel|employees?|agents?)"
            r" (?:shall|must|will) compl\w+"
            r"|flow(?:ed|s)? down[^.]*"
            r"(?:subcontractors?|personnel|employees?|agents?)"
            r"|impos\w+[^.]*"
            r"(?:subcontractors?|personnel|employees?|agents?)"
            r"[^.]*(?:equivalent|same|compliance)",
            lowered,
        )
    )
    duty_to_report_breaches = bool(
        re.search(
            r"(?:shall|must|will|undertakes? to) "
            r"(?:promptly |immediately )?"
            r"(?:notify|report|inform)\w*[^.]*"
            r"(?:breach|violation|non[- ]compliance)"
            r"|(?:notify|report|inform)\w*[^.]*"
            r"(?:suspected|actual|any) (?:breach|violation)",
            lowered,
        )
    )
    termination_or_suspension_right = bool(
        re.search(
            r"(?:may|right to) (?:terminate|suspend)[^.]*"
            r"(?:breach|violation|non[- ]compliance)"
            r"|(?:terminate|suspend)[^.]*"
            r"(?:if|where|when)[^.]*"
            r"(?:breach\w*|violat\w+|fail\w* to compl\w+)",
            lowered,
        )
    )
    training_records_or_audit = bool(
        re.search(
            r"compliance training|training[^.]*compliance"
            r"|compliance records?|records?[^.]*compliance"
            r"|cooperat\w+[^.]*audit|audit[^.]*compliance"
            r"|make[^.]*records? available[^.]*"
            r"(?:audit|inspection)",
            lowered,
        )
    )
    one_sided_duty = bool(
        re.search(
            r"\bonly (?:the )?(?:provider|customer|supplier"
            r"|client|company) (?:shall|must|will|is required to) "
            r"compl\w+"
            r"|\b(?:provider|customer|supplier|client|company) alone "
            r"(?:shall|must|will) compl\w+"
            r"|\b(?:provider|customer|supplier|client|company) "
            r"(?:has no|shall have no|is under no) obligation to compl\w+"
            r"|nothing (?:in this (?:agreement|clause) )?"
            r"requires (?:the )?(?:provider|customer|supplier"
            r"|client|company) to compl\w+",
            lowered,
        )
    )
    disclaims_responsibility = False
    for sentence in sentences:
        if re.search(
            r"disclaim\w*[^.]*responsib\w+[^.]*compliance"
            r"|(?:not|no|never) responsib\w+ for "
            r"(?:ensuring )?(?:legal )?compliance"
            r"|no responsibility for (?:legal )?compliance"
            r"|not be responsible for [^.]*compl\w+ with",
            sentence,
        ) and not re.search(
            r"nothing[^.]*reliev\w+|does not relieve"
            r"|shall not relieve",
            sentence,
        ):
            disclaims_responsibility = True
    limited_to_signing_laws = bool(
        re.search(
            r"(?:only|limited) to (?:the )?laws? "
            r"(?:in effect|in force|as in force) "
            r"(?:at|on) (?:signing|the signing date"
            r"|the effective date|the date of this agreement)"
            r"|laws? (?:in effect|in force) "
            r"(?:at|on) (?:signing|the signing date"
            r"|the effective date|the date of this agreement)"
            r"[^.]*\bonly\b"
            r"|no (?:duty|obligation) to compl\w+ with "
            r"(?:later|subsequent|future|new) "
            r"(?:changes? in law|laws?)"
            r"|need not compl\w+ with "
            r"(?:later|subsequent|future) changes? in law"
            r"|not (?:be )?required to compl\w+ with laws? "
            r"(?:enacted|introduced|coming into force) after "
            r"(?:signing|the effective date)",
            lowered,
        )
    )
    reporting_days, reporting_as_written = _reporting_period(sentences)
    if not duty_to_report_breaches:
        reporting_days, reporting_as_written = None, None

    issues: list[ComplianceIssue] = []

    def issue(kind: str, message: str) -> None:
        issues.append(
            ComplianceIssue(
                kind=kind,
                message=message,
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )

    if not compliance_with_laws:
        issue(
            "no_compliance_with_laws",
            "Nothing requires either party to comply "
            "with the applicable laws in general.",
        )
    if not anti_bribery:
        issue(
            "no_anti_bribery_undertaking",
            "There is no anti-bribery or anti-corruption "
            "undertaking, so nothing promises that "
            "bribes will not be offered, given or "
            "accepted.",
        )
    if not sanctions:
        issue(
            "no_sanctions_undertaking",
            "There is no sanctions or export-controls "
            "undertaking, so a sanctioned person or "
            "destination can slip into performance.",
        )
    if not modern_slavery:
        issue(
            "no_modern_slavery_undertaking",
            "There is no modern-slavery or human-rights "
            "undertaking, so nothing promises against "
            "forced labour in the supply chain.",
        )
    if not flow_down:
        issue(
            "no_flow_down",
            "The compliance duty is not flowed down to "
            "subcontractors or personnel, the people "
            "actually doing the work.",
        )
    if not duty_to_report_breaches:
        issue(
            "no_duty_to_report_breaches",
            "A party that learns of a suspected "
            "compliance breach need not report it to "
            "the other party.",
        )
    if not termination_or_suspension_right:
        issue(
            "no_termination_right_for_breach",
            "There is no right to terminate or suspend "
            "for a compliance breach, so performance "
            "must continue alongside the breach.",
        )
    if one_sided_duty:
        issue(
            "one_sided_duty",
            "Only one party is expressly bound to "
            "comply with the applicable laws, and the "
            "other is expressly left out.",
        )
    if disclaims_responsibility:
        issue(
            "disclaims_compliance_responsibility",
            "A party expressly disclaims responsibility "
            "for legal compliance.",
        )
    if limited_to_signing_laws:
        issue(
            "limited_to_signing_laws",
            "Compliance is limited to the laws in "
            "effect at signing, with no duty to comply "
            "with later changes in law.",
        )

    return ComplianceReport(
        kind="present",
        compliance_with_laws=compliance_with_laws,
        anti_bribery=anti_bribery,
        sanctions=sanctions,
        modern_slavery=modern_slavery,
        environmental=environmental,
        flow_down=flow_down,
        duty_to_report_breaches=duty_to_report_breaches,
        termination_or_suspension_right=(termination_or_suspension_right),
        training_records_or_audit=training_records_or_audit,
        one_sided_duty=one_sided_duty,
        disclaims_responsibility=disclaims_responsibility,
        limited_to_signing_laws=limited_to_signing_laws,
        reporting_days=reporting_days,
        reporting_as_written=reporting_as_written,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def compliance_to_dict(report: ComplianceReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "compliance_with_laws": report.compliance_with_laws,
        "anti_bribery": report.anti_bribery,
        "sanctions": report.sanctions,
        "modern_slavery": report.modern_slavery,
        "environmental": report.environmental,
        "flow_down": report.flow_down,
        "duty_to_report_breaches": report.duty_to_report_breaches,
        "termination_or_suspension_right": (
            report.termination_or_suspension_right
        ),
        "training_records_or_audit": report.training_records_or_audit,
        "one_sided_duty": report.one_sided_duty,
        "disclaims_responsibility": report.disclaims_responsibility,
        "limited_to_signing_laws": report.limited_to_signing_laws,
        "reporting_days": report.reporting_days,
        "reporting_as_written": report.reporting_as_written,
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


def render_compliance_json(report: ComplianceReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(compliance_to_dict(report), indent=2)


def render_compliance_markdown(
    report: ComplianceReport, source: str = ""
) -> str:
    """Render *report* as a Markdown compliance report."""
    lines = ["# Compliance", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Compliance present",
        "silent": "No compliance",
    }
    lines.append(f"Compliance: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No compliance clause found — the contract "
            "carries no compliance-with-laws, anti-bribery, "
            "sanctions or modern-slavery wording."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Compliance clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    lines.append(
        "- **Compliance with applicable laws:** "
        + ("Yes" if report.compliance_with_laws else "No")
    )
    lines.append(
        "- **Anti-bribery undertaking:** "
        + ("Yes" if report.anti_bribery else "No")
    )
    lines.append(
        "- **Sanctions / export-controls undertaking:** "
        + ("Yes" if report.sanctions else "No")
    )
    lines.append(
        "- **Modern-slavery undertaking:** "
        + ("Yes" if report.modern_slavery else "No")
    )
    lines.append(
        "- **Environmental compliance:** "
        + ("Yes" if report.environmental else "No")
    )
    lines.append(
        "- **Flow-down to subcontractors/personnel:** "
        + ("Yes" if report.flow_down else "No")
    )
    lines.append(
        "- **Duty to report breaches:** "
        + ("Yes" if report.duty_to_report_breaches else "No")
    )
    lines.append(
        "- **Reporting period:** "
        + (report.reporting_as_written or "Not stated")
    )
    lines.append(
        "- **Termination/suspension for breach:** "
        + ("Yes" if report.termination_or_suspension_right else "No")
    )
    lines.append(
        "- **Training, records or audit cooperation:** "
        + ("Yes" if report.training_records_or_audit else "No")
    )
    lines.append(
        "- **One-sided duty:** "
        + ("Yes" if report.one_sided_duty else "No")
    )
    lines.append(
        "- **Disclaims responsibility:** "
        + ("Yes" if report.disclaims_responsibility else "No")
    )
    lines.append(
        "- **Limited to laws at signing:** "
        + ("Yes" if report.limited_to_signing_laws else "No")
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
        lines.append("No compliance issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

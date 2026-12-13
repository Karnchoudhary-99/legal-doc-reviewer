"""The unified full review: every check in one report.

The tool grew one check at a time — risk rules, obligations, defined
terms, cross-references, PII, the executive summary — each with its own
subcommand and its own report. A reviewer signing off a contract wants
all of that in one place, in one pass, with one verdict: is this
contract ready to sign, or what still needs fixing?

:func:`run_full_review` runs every check over the same text and returns
a :class:`FullReview` holding each section's result. The renderers in
this module turn it into a single Markdown or JSON report; the HTML
renderer lives in :mod:`legal_doc_reviewer.report` style in
``full_review_html`` (see ``cli.full-review --report-html``).

The verdict is deliberately conservative: a contract is "Ready to
sign" only when there are no high-severity findings, no dangling
cross-references, no undefined capitalised terms, no internal
conflicts, no missing clauses, no party left unsigned once signing
has started, no auto-renewal trap, no assignment trap, no force
majeure trap, no confidentiality trap, no payment trap, no
termination trap, no liability trap, no disputes trap, no IP trap,
no indemnity trap, no warranty trap, no data
protection trap, and no PII left in
the text.
Anything else is "Review before signing" — or "Do not sign yet"
when a high-severity finding is present. The verdict is a review
aid, not legal advice; every report carries that disclaimer.
"""

from __future__ import annotations

import html as _html
import json
from dataclasses import dataclass, field
from pathlib import Path

from .assignment import (
    AssignmentReport,
    assignment_to_dict,
    check_assignment,
)
from .audit_rights import (
    AuditRightsReport,
    audit_rights_to_dict,
    check_audit_rights,
)
from .conflicts import (
    CONCEPT_LABELS,
    ConflictsReport,
    check_conflicts,
    conflicts_to_dict,
)
from .confidentiality import (
    ConfidentialityReport,
    check_confidentiality,
    confidentiality_to_dict,
)
from .contract_type import ContractType, detect_contract_type
from .data_protection import (
    DataProtectionReport,
    check_data_protection,
    data_protection_to_dict,
)
from .definitions import (
    DefinedTermsReport,
    check_defined_terms,
    render_definitions_json,
)
from .disputes import (
    DisputesReport,
    check_disputes,
    disputes_to_dict,
)
from .force_majeure import (
    ForceMajeureReport,
    check_force_majeure,
    force_majeure_to_dict,
)
from .indemnity import (
    IndemnityReport,
    check_indemnity,
    indemnity_to_dict,
)
from .insurance import (
    InsuranceReport,
    check_insurance,
    insurance_to_dict,
)
from .ip import IpReport, check_ip, ip_to_dict
from .liability import (
    LiabilityReport,
    check_liability,
    liability_to_dict,
)
from .missing import (
    MissingClausesReport,
    check_missing_clauses,
    missing_to_dict,
)
from .non_solicitation import (
    NonSolicitationReport,
    check_non_solicitation,
    non_solicitation_to_dict,
)
from .notices import NoticesReport, check_notices, notices_to_dict
from .obligations import Obligation, extract_obligations, obligations_to_dict
from .pii import PIIFinding, detect_pii, pii_to_dict
from .payment import (
    PaymentReport,
    check_payment,
    payment_to_dict,
)
from .renewal import (
    RenewalReport,
    check_renewal,
    renewal_to_dict,
)
from .report import HTML_STYLE, review_to_dict
from .service_levels import (
    ServiceLevelsReport,
    check_service_levels,
    service_levels_to_dict,
)
from .scoring import DocumentReview, review_document
from .signatures import (
    SignaturesReport,
    check_signatures,
    signatures_to_dict,
)
from .subcontracting import (
    SubcontractingReport,
    check_subcontracting,
    subcontracting_to_dict,
)
from .exit_assistance import (
    ExitAssistanceReport,
    check_exit_assistance,
    exit_assistance_to_dict,
)
from .publicity import (
    PublicityReport,
    check_publicity,
    publicity_to_dict,
)
from .general_provisions import (
    GeneralProvisionsReport,
    check_general_provisions,
    general_provisions_to_dict,
)
from .change_control import (
    ChangeControlReport,
    change_control_to_dict,
    check_change_control,
)
from .compliance import (
    ComplianceReport,
    check_compliance,
    compliance_to_dict,
)
from .summary import ContractSummary, render_summary_json, summarize_document
from .termination import (
    TerminationReport,
    check_termination,
    termination_to_dict,
)
from .warranty import WarrantyReport, check_warranty, warranty_to_dict
from .xrefs import CrossRefsReport, check_cross_references, render_xrefs_json

__all__ = [
    "FullReview",
    "full_review_to_dict",
    "render_full_review_html",
    "render_full_review_json",
    "render_full_review_markdown",
    "run_full_review",
]

_DISCLAIMER = (
    "This is a pattern-based review aid, not legal advice. "
    "Have a lawyer read the contract before signing."
)

#: Verdicts, worst first. ``run_full_review`` picks the worst that
#: applies; a clean contract gets the last one.
_VERDICT_BLOCKED = "Do not sign yet"
_VERDICT_REVIEW = "Review before signing"
_VERDICT_READY = "Ready to sign"


@dataclass(frozen=True)
class FullReview:
    """Every check of one contract, run over the same text."""

    source: str
    review: DocumentReview
    summary: ContractSummary
    contract_type: ContractType = field(
        default_factory=lambda: ContractType("unknown", "Unknown", "none")
    )
    obligations: tuple[Obligation, ...] = ()
    defined_terms: DefinedTermsReport = field(default_factory=DefinedTermsReport)
    xrefs: CrossRefsReport = field(default_factory=CrossRefsReport)
    conflicts: ConflictsReport = field(default_factory=ConflictsReport)
    missing: MissingClausesReport = field(
        default_factory=lambda: MissingClausesReport(
            ContractType("unknown", "Unknown", "none")
        )
    )
    signatures: SignaturesReport = field(default_factory=SignaturesReport)
    renewal: RenewalReport = field(default_factory=RenewalReport)
    assignment: AssignmentReport = field(default_factory=AssignmentReport)
    force_majeure: ForceMajeureReport = field(
        default_factory=ForceMajeureReport
    )
    confidentiality: ConfidentialityReport = field(
        default_factory=ConfidentialityReport
    )
    payment: PaymentReport = field(default_factory=PaymentReport)
    termination: TerminationReport = field(
        default_factory=TerminationReport
    )
    liability: LiabilityReport = field(default_factory=LiabilityReport)
    disputes: DisputesReport = field(default_factory=DisputesReport)
    ip: IpReport = field(default_factory=IpReport)
    indemnity: IndemnityReport = field(default_factory=IndemnityReport)
    warranty: WarrantyReport = field(default_factory=WarrantyReport)
    data_protection: DataProtectionReport = field(
        default_factory=DataProtectionReport
    )
    insurance: InsuranceReport = field(default_factory=InsuranceReport)
    notices: NoticesReport = field(default_factory=NoticesReport)
    non_solicitation: NonSolicitationReport = field(
        default_factory=NonSolicitationReport
    )
    audit_rights: AuditRightsReport = field(
        default_factory=AuditRightsReport
    )
    service_levels: ServiceLevelsReport = field(
        default_factory=ServiceLevelsReport
    )
    subcontracting: SubcontractingReport = field(
        default_factory=SubcontractingReport
    )
    exit_assistance: ExitAssistanceReport = field(
        default_factory=ExitAssistanceReport
    )
    publicity: PublicityReport = field(default_factory=PublicityReport)
    general_provisions: GeneralProvisionsReport = field(
        default_factory=GeneralProvisionsReport
    )
    change_control: ChangeControlReport = field(
        default_factory=ChangeControlReport
    )
    compliance: ComplianceReport = field(
        default_factory=ComplianceReport
    )
    pii: tuple[PIIFinding, ...] = ()

    @property
    def open_issues(self) -> int:
        """Things a human still has to deal with before signing.

        High- and medium-severity findings, dangling references,
        capitalised terms used but never defined, definitions never
        used, attachments never referenced, internal conflicts,
        clauses missing for the contract type, parties without a
        signed signature block once signing has started, renewal
        traps, assignment traps, force majeure traps, confidentiality
        traps, payment traps, termination traps, liability traps,
        disputes traps, IP traps, indemnity traps, warranty traps,
        data protection traps, insurance traps, notices traps,
        non-solicitation traps, audit rights traps,
        service level traps,
        subcontracting traps,
        exit assistance traps, publicity traps,
        general provisions traps, change control traps,
        compliance traps,
        and PII left in
        the text. Low-severity
        findings are noted in the report but do not count as open
        issues — they are polish, not blockers.
        """
        counts = self.review.counts
        return (
            counts.get("high", 0)
            + counts.get("medium", 0)
            + len(self.xrefs.dangling)
            + len(self.defined_terms.undefined)
            + len(self.defined_terms.unused)
            + len(self.xrefs.unreferenced)
            + len(self.conflicts.conflicts)
            + len(self.missing.missing)
            + len(self.signatures.missing)
            + len(self.renewal.issues)
            + len(self.assignment.issues)
            + len(self.force_majeure.issues)
            + len(self.confidentiality.issues)
            + len(self.payment.issues)
            + len(self.termination.issues)
            + len(self.liability.issues)
            + len(self.disputes.issues)
            + len(self.ip.issues)
            + len(self.indemnity.issues)
            + len(self.warranty.issues)
            + len(self.data_protection.issues)
            + len(self.insurance.issues)
            + len(self.notices.issues)
            + len(self.non_solicitation.issues)
            + len(self.audit_rights.issues)
            + len(self.service_levels.issues)
            + len(self.subcontracting.issues)
            + len(self.exit_assistance.issues)
            + len(self.publicity.issues)
            + len(self.general_provisions.issues)
            + len(self.change_control.issues)
            + len(self.compliance.issues)
            + len(self.pii)
        )

    @property
    def verdict(self) -> str:
        """One-line sign-off verdict (see module docstring)."""
        if self.review.counts.get("high", 0):
            return _VERDICT_BLOCKED
        if self.open_issues:
            return _VERDICT_REVIEW
        return _VERDICT_READY


def run_full_review(
    text: str,
    source: str | Path = "",
    rules: list | None = None,
    contract_type: ContractType | None = None,
) -> FullReview:
    """Run every check over *text* and return the combined result.

    Each section is computed by the module that owns it, over the same
    text, so the full review can never disagree with the individual
    subcommands run on the same file. *contract_type* overrides
    detection (the caller knows better than the heuristic).
    """
    detected = contract_type or detect_contract_type(text)
    review = review_document(text, rules=rules)
    summary = summarize_document(text, rules=rules, contract_type=detected)
    obligations = tuple(extract_obligations(text))
    defined_terms = check_defined_terms(text)
    xrefs = check_cross_references(text)
    conflicts = check_conflicts(text)
    missing = check_missing_clauses(text, contract_type=detected)
    signatures = check_signatures(text, parties=tuple(summary.parties))
    renewal = check_renewal(text)
    assignment = check_assignment(text)
    force_majeure = check_force_majeure(text)
    confidentiality = check_confidentiality(text)
    payment = check_payment(text)
    termination = check_termination(text)
    liability = check_liability(text)
    disputes = check_disputes(text)
    ip = check_ip(text)
    indemnity = check_indemnity(text)
    warranty = check_warranty(text)
    data_protection = check_data_protection(text)
    insurance = check_insurance(text)
    notices = check_notices(text)
    non_solicitation = check_non_solicitation(text)
    audit_rights = check_audit_rights(text)
    service_levels = check_service_levels(text)
    subcontracting = check_subcontracting(text)
    exit_assistance = check_exit_assistance(text)
    publicity = check_publicity(text)
    general_provisions = check_general_provisions(text)
    change_control = check_change_control(text)
    compliance = check_compliance(text)
    pii = tuple(detect_pii(text))
    return FullReview(
        source=str(source),
        review=review,
        summary=summary,
        contract_type=detected,
        obligations=obligations,
        defined_terms=defined_terms,
        xrefs=xrefs,
        conflicts=conflicts,
        missing=missing,
        signatures=signatures,
        renewal=renewal,
        assignment=assignment,
        force_majeure=force_majeure,
        confidentiality=confidentiality,
        payment=payment,
        termination=termination,
        liability=liability,
        disputes=disputes,
        ip=ip,
        indemnity=indemnity,
        warranty=warranty,
        data_protection=data_protection,
        insurance=insurance,
        notices=notices,
        non_solicitation=non_solicitation,
        audit_rights=audit_rights,
        service_levels=service_levels,
        subcontracting=subcontracting,
        exit_assistance=exit_assistance,
        publicity=publicity,
        general_provisions=general_provisions,
        change_control=change_control,
        compliance=compliance,
        pii=pii,
    )


def full_review_to_dict(review: FullReview) -> dict:
    """Serialize *review* (as written by ``--report-json`` / ``--json``).

    Each section reuses the dict the owning module already produces,
    so the full-review JSON can never disagree with the individual
    subcommand reports on the same file.
    """
    return {
        "source": review.source,
        "verdict": review.verdict,
        "open_issues": review.open_issues,
        "disclaimer": _DISCLAIMER,
        "contract_type": {
            "type": review.contract_type.type,
            "label": review.contract_type.label,
            "confidence": review.contract_type.confidence,
            "signals": list(review.contract_type.signals),
        },
        "risk": review_to_dict(review.review, review.source),
        "summary": json.loads(render_summary_json(review.summary)),
        "obligations": obligations_to_dict(
            list(review.obligations), review.source
        ),
        "defined_terms": json.loads(
            render_definitions_json(review.defined_terms)
        ),
        "cross_references": json.loads(render_xrefs_json(review.xrefs)),
        "conflicts": conflicts_to_dict(review.conflicts),
        "missing_clauses": missing_to_dict(review.missing),
        "signatures": signatures_to_dict(review.signatures),
        "renewal": renewal_to_dict(review.renewal),
        "assignment": assignment_to_dict(review.assignment),
        "force_majeure": force_majeure_to_dict(review.force_majeure),
        "confidentiality": confidentiality_to_dict(review.confidentiality),
        "payment": payment_to_dict(review.payment),
        "termination": termination_to_dict(review.termination),
        "liability": liability_to_dict(review.liability),
        "disputes": disputes_to_dict(review.disputes),
        "ip": ip_to_dict(review.ip),
        "indemnity": indemnity_to_dict(review.indemnity),
        "warranty": warranty_to_dict(review.warranty),
        "data_protection": data_protection_to_dict(
            review.data_protection
        ),
        "insurance": insurance_to_dict(review.insurance),
        "notices": notices_to_dict(review.notices),
        "non_solicitation": non_solicitation_to_dict(
            review.non_solicitation
        ),
        "audit_rights": audit_rights_to_dict(review.audit_rights),
        "service_levels": service_levels_to_dict(review.service_levels),
        "subcontracting": subcontracting_to_dict(review.subcontracting),
        "exit_assistance": exit_assistance_to_dict(review.exit_assistance),
        "publicity": publicity_to_dict(review.publicity),
        "general_provisions": general_provisions_to_dict(
            review.general_provisions
        ),
        "change_control": change_control_to_dict(
            review.change_control
        ),
        "compliance": compliance_to_dict(review.compliance),
        "pii": pii_to_dict(list(review.pii), review.source),
    }


def render_full_review_json(review: FullReview) -> str:
    """Render *review* as indented JSON."""
    return json.dumps(full_review_to_dict(review), indent=2)


def _esc(value: str) -> str:
    return _html.escape(value)


def render_full_review_html(review: FullReview) -> str:
    """Render *review* as a standalone HTML page (no external assets).

    Same content as the Markdown report: verdict, at-a-glance summary,
    before-signing checklist, then one section per check. All
    contract-derived text is HTML-escaped, so a clause containing
    markup can never break out of the page.
    """
    name = _esc(Path(review.source).name) if review.source else "contract"
    summary = review.summary
    if review.contract_type.known:
        type_row = (
            f"<tr><td>Contract type</td><td>"
            f"{_esc(review.contract_type.label)} "
            f"({review.contract_type.confidence} confidence)</td></tr>"
        )
    else:
        type_row = "<tr><td>Contract type</td><td>Unknown</td></tr>"
    parts: list[str] = [
        "<!DOCTYPE html>",
        "<html lang=\"en\"><head><meta charset=\"utf-8\">",
        f"<title>Full review: {name}</title>",
        f"<style>{HTML_STYLE}</style></head><body>",
        f"<h1>Full review: {name}</h1>",
        f"<p>Source: <code>{_esc(review.source)}</code></p>" if review.source else "",
        f"<p><strong>Verdict: {_esc(review.verdict)}</strong> — "
        f"{review.open_issues} open issue(s)</p>",
        f"<p>Risk score: <strong>{review.review.risk_score} "
        f"({review.review.risk_band})</strong> across "
        f"{review.review.clauses_reviewed} clauses</p>",
        "<h2>At a glance</h2><table>"
        "<tr><th>Field</th><th>Value</th></tr>"
        f"<tr><td>Parties</td><td>{_esc(', '.join(summary.parties) if summary.parties else 'Not stated')}</td></tr>"
        + type_row +
        f"<tr><td>Effective date</td><td>{_esc(_value(summary.effective_date))}</td></tr>"
        f"<tr><td>Term</td><td>{_esc(_value(summary.term))}</td></tr>"
        f"<tr><td>Payment terms</td><td>{_esc(_value(summary.payment_terms))}</td></tr>"
        f"<tr><td>Liability cap</td><td>{_esc(_value(summary.liability_cap))}</td></tr>"
        f"<tr><td>Governing law</td><td>{_esc(_value(summary.governing_law))}</td></tr>"
        "</table>",
    ]
    parts.append("<h2>Before signing</h2>")
    checklist = _checklist(review)[2:]  # drop the "## Before signing" heading
    if len(checklist) == 2 and checklist[0].startswith("No open issues"):
        parts.append(f"<p>{_esc(checklist[0])}</p>")
    else:
        parts.append("<ul>")
        for line in checklist:
            if line.startswith("- [ ] "):
                parts.append(f"<li>{_esc(line[6:])}</li>")
        parts.append("</ul>")
    parts.append("<h2>Risk findings</h2>")
    if not review.review.findings:
        parts.append("<p>No risky clauses found.</p>")
    for finding in review.review.findings:
        parts.append(
            f"<div class=\"finding {finding.severity}\">"
            f"<p><span class=\"badge\">{finding.severity}</span> "
            f"<strong>{_esc(finding.title)}</strong> "
            f"(clause {finding.clause_index}: {_esc(finding.clause_heading)})</p>"
            f"<p>Excerpt: <q>{_esc(finding.excerpt)}</q></p>"
            f"<p>Why it matters: {_esc(finding.explanation)}</p>"
            f"<p>Suggested rewrite: {_esc(finding.suggestion)}</p></div>"
        )
    parts.append("<h2>Clauses by category</h2>")
    if not review.review.category_breakdown:
        parts.append("<p>No clauses classified.</p>")
    else:
        findings_by_category: dict[str, int] = {}
        for finding in review.review.findings:
            key = finding.category
            findings_by_category[key] = findings_by_category.get(key, 0) + 1
        parts.append(
            "<table><tr><th>Category</th><th>Clauses</th>"
            "<th>Findings</th></tr>"
        )
        for category in sorted(
            review.review.category_breakdown,
            key=lambda c: -review.review.category_breakdown[c],
        ):
            parts.append(
                f"<tr><td>{_esc(category)}</td>"
                f"<td>{review.review.category_breakdown[category]}</td>"
                f"<td>{findings_by_category.get(category, 0)}</td></tr>"
            )
        parts.append("</table>")
    parts.append("<h2>Obligations</h2>")
    if not review.obligations:
        parts.append("<p>No obligations found.</p>")
    else:
        parts.append(
            "<table><tr><th>Due</th><th>Actor</th><th>Clause</th>"
            "<th>Obligation</th></tr>"
        )
        for item in review.obligations:
            if item.date is not None:
                due = item.date
            elif item.days is not None:
                due = f"within {item.days} days"
            elif item.recurring is not None:
                due = item.recurring
            else:
                due = "no deadline"
            parts.append(
                f"<tr><td>{_esc(due)}</td><td>{_esc(item.actor)}</td>"
                f"<td>{item.clause_index}: {_esc(item.clause_heading)}</td>"
                f"<td>{_esc(item.action)}</td></tr>"
            )
        parts.append("</table>")
    parts.append("<h2>Defined terms</h2>")
    if review.defined_terms.undefined:
        parts.append("<h3>Used but never defined</h3><ul>")
        for use in review.defined_terms.undefined:
            parts.append(
                f"<li><strong>{_esc(use.term)}</strong> — used "
                f"{use.uses} time(s), first in clause "
                f"{use.first_clause_index + 1}: "
                f"{_esc(use.first_clause_heading)}</li>"
            )
        parts.append("</ul>")
    if review.defined_terms.unused:
        parts.append("<h3>Defined but never used</h3><ul>")
        for term in review.defined_terms.unused:
            parts.append(
                f"<li><strong>{_esc(term.term)}</strong> — defined in "
                f"clause {term.clause_index + 1}: "
                f"{_esc(term.clause_heading)}</li>"
            )
        parts.append("</ul>")
    if not review.defined_terms.defined and not review.defined_terms.undefined:
        parts.append("<p>No defined terms and no undefined capitalised terms.</p>")
    parts.append("<h2>Cross-references</h2>")
    if review.xrefs.dangling:
        parts.append("<h3>Dangling references</h3><ul>")
        for ref in review.xrefs.dangling:
            parts.append(
                f"<li><strong>{ref.kind.title()} {_esc(ref.target)}</strong> "
                f"— cited in clause {ref.clause_index + 1}: "
                f"{_esc(ref.clause_heading)} — "
                f"<q>{_esc(ref.excerpt)}</q></li>"
            )
        parts.append("</ul>")
    if review.xrefs.external:
        parts.append("<h3>External references (verify the attachment)</h3><ul>")
        for ref in review.xrefs.external:
            parts.append(
                f"<li><strong>{ref.kind.title()} {_esc(ref.target)}</strong> "
                f"— cited in clause {ref.clause_index + 1}: "
                f"{_esc(ref.clause_heading)}</li>"
            )
        parts.append("</ul>")
    if review.xrefs.unreferenced:
        parts.append("<h3>Attached but never referenced</h3><ul>")
        for item in review.xrefs.unreferenced:
            parts.append(
                f"<li><strong>{item.kind.title()} {_esc(item.target)}</strong> "
                f"— {_esc(item.heading)}</li>"
            )
        parts.append("</ul>")
    if not review.xrefs.references and not review.xrefs.external:
        parts.append("<p>No cross-references found.</p>")
    parts.append("<h2>Internal conflicts</h2>")
    if not review.conflicts.conflicts:
        parts.append("<p>No internal conflicts found.</p>")
    else:
        for conflict in review.conflicts.conflicts:
            parts.append(f"<h3>{_esc(conflict.label)}</h3><ul>")
            for value in conflict.values:
                qualifier = (
                    f" ({_esc(value.qualifier)})" if value.qualifier else ""
                )
                heading = (
                    value.clause_heading or f"Clause {value.clause_index}"
                )
                parts.append(
                    f"<li><strong>{_esc(value.display)}</strong>"
                    f"{qualifier} — clause {value.clause_index}: "
                    f"{_esc(heading)} — <q>{_esc(value.excerpt)}</q></li>"
                )
            parts.append("</ul>")
    parts.append("<h2>Missing clauses</h2>")
    if not review.missing.checked:
        parts.append(
            "<p>The contract type is unknown, so this check could not "
            "run — it does not know which clauses to expect.</p>"
        )
    else:
        parts.append(
            f"<p>Expected clauses: <strong>{review.missing.expected}"
            f"</strong> ({len(review.missing.present)} present, "
            f"{len(review.missing.missing)} missing)</p>"
        )
        if review.missing.present:
            parts.append("<ul>")
            for item in review.missing.present:
                heading = (
                    item.clause_heading or f"Clause {item.clause_index}"
                )
                parts.append(
                    f"<li><strong>{_esc(item.label)}</strong> — clause "
                    f"{item.clause_index}: {_esc(heading)}</li>"
                )
            parts.append("</ul>")
        if review.missing.missing:
            parts.append("<ul>")
            for item in review.missing.missing:
                parts.append(
                    f"<li><strong>{_esc(item.label)}</strong> — "
                    f"{_esc(item.why)}</li>"
                )
            parts.append("</ul>")
        else:
            parts.append(
                "<p>No clauses missing — the contract covers every "
                "clause expected of its type.</p>"
            )
    parts.append("<h2>Signatures</h2>")
    if not review.signatures.checked:
        parts.append(
            "<p>No signature blocks found — the contract appears "
            "unsigned. That is the normal state of a draft under "
            "review, so no party is reported as missing a "
            "signature.</p>"
        )
    else:
        parts.append(
            f"<p>Signature blocks: <strong>{len(review.signatures.blocks)}"
            f"</strong> ({sum(1 for b in review.signatures.blocks if b.signed)} "
            f"signed)</p>"
        )
        parts.append("<ul>")
        for block in review.signatures.blocks:
            who = block.party or block.signer or "Unnamed block"
            state = "signed" if block.signed else "blank — not signed"
            detail = (
                f" — signer {_esc(block.signer)}" if block.signer else ""
            )
            date = f" on {_esc(block.date)}" if block.date else ""
            parts.append(
                f"<li><strong>{_esc(who)}</strong> — {state}{detail}{date}</li>"
            )
        parts.append("</ul>")
        if review.signatures.missing:
            parts.append("<ul>")
            for item in review.signatures.missing:
                parts.append(
                    f"<li><strong>{_esc(item.party)}</strong> — "
                    f"{_esc(item.reason)}</li>"
                )
            parts.append("</ul>")
        else:
            parts.append(
                "<p>Every party has a signed signature block.</p>"
            )
    parts.append("<h2>Renewal</h2>")
    renewal_labels = {
        "auto": "Automatic renewal",
        "manual": "Renewal by agreement",
        "none": "No renewal",
        "unclear": "Renewal clause unclear",
    }
    parts.append(
        f"<p>Renewal: <strong>"
        f"{_esc(renewal_labels.get(review.renewal.kind, review.renewal.kind))}"
        f"</strong></p>"
    )
    if review.renewal.kind == "none" and not review.renewal.explicit_no_renewal:
        parts.append("<p>No renewal clause found.</p>")
    else:
        notice = (
            f"{review.renewal.notice_days} days"
            if review.renewal.notice_days is not None
            else "Not stated"
        )
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            f"<tr><td>Initial term</td><td>"
            f"{_esc(review.renewal.initial_term or 'Not stated')}</td></tr>"
            f"<tr><td>Renewal term</td><td>"
            f"{_esc(review.renewal.renewal_term or 'Not stated')}</td></tr>"
            f"<tr><td>Opt-out notice window</td><td>{_esc(notice)}</td></tr>"
            "</table>"
        )
        if review.renewal.issues:
            parts.append("<ul>")
            for issue in review.renewal.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No renewal issues.</p>")
    parts.append("<h2>Assignment</h2>")
    assignment_labels = {
        "free": "Assignment freely permitted",
        "consent": "Assignment requires consent",
        "prohibited": "Assignment prohibited",
        "silent": "No assignment clause",
        "unclear": "Assignment clause unclear",
    }
    parts.append(
        f"<p>Assignment: <strong>"
        f"{_esc(assignment_labels.get(review.assignment.kind, review.assignment.kind))}"
        f"</strong></p>"
    )
    if review.assignment.kind == "silent":
        parts.append(
            "<p>No assignment clause found — the contract leaves "
            "assignment to the background law.</p>"
        )
    else:
        freely = review.assignment.freely_assignable_by
        freely_label = {
            "either": "Either party",
            "one": "One party only",
        }.get(freely, "Not stated")
        if review.assignment.consent_reasonableness is None:
            reasonable = "Not applicable"
        elif review.assignment.consent_reasonableness:
            reasonable = "Yes"
        else:
            reasonable = "No — not stated"
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            f"<tr><td>Freely assignable by</td><td>{_esc(freely_label)}</td></tr>"
            f"<tr><td>Consent must be reasonable</td><td>{_esc(reasonable)}</td></tr>"
            f"<tr><td>Affiliate / successor carve-out</td><td>"
            f"{'Yes' if review.assignment.affiliate_carveout else 'No'}</td></tr>"
            f"<tr><td>Change of control counts as assignment</td><td>"
            f"{'Yes' if review.assignment.change_of_control else 'No'}</td></tr>"
            "</table>"
        )
        if review.assignment.issues:
            parts.append("<ul>")
            for issue in review.assignment.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No assignment issues.</p>")
    parts.append("<h2>Force majeure</h2>")
    force_majeure_labels = {
        "present": "Force majeure clause present",
        "silent": "No force majeure clause",
    }
    parts.append(
        f"<p>Force majeure: <strong>"
        f"{_esc(force_majeure_labels.get(review.force_majeure.kind, review.force_majeure.kind))}"
        f"</strong></p>"
    )
    if review.force_majeure.kind == "silent":
        parts.append(
            "<p>No force majeure clause found — the contract leaves "
            "force majeure to the background law.</p>"
        )
    else:
        events = (
            ", ".join(review.force_majeure.events)
            if review.force_majeure.events
            else "None stated"
        )
        notice = (
            f"{review.force_majeure.notice_days} days"
            if review.force_majeure.notice_days is not None
            else (
                "Yes"
                if review.force_majeure.notice_required
                else "No"
            )
        )
        threshold = (
            f"after {review.force_majeure.termination_threshold_days} days"
            if review.force_majeure.termination_threshold_days is not None
            else ("Yes" if review.force_majeure.termination_right else "No")
        )
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            f"<tr><td>Events covered</td><td>{_esc(events)}</td></tr>"
            f"<tr><td>Notice required</td><td>{_esc(notice)}</td></tr>"
            f"<tr><td>Termination right</td><td>{_esc(threshold)}</td></tr>"
            "<tr><td>Mitigation duty</td><td>"
            f"{'Yes' if review.force_majeure.mitigation_duty else 'No'}</td></tr>"
            "</table>"
        )
        if review.force_majeure.issues:
            parts.append("<ul>")
            for issue in review.force_majeure.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No force majeure issues.</p>")
    parts.append("<h2>Confidentiality</h2>")
    confidentiality_labels = {
        "mutual": "Mutual confidentiality",
        "one_way": "One-way confidentiality",
        "silent": "No confidentiality clause",
        "unclear": "Confidentiality clause unclear",
    }
    parts.append(
        f"<p>Confidentiality: <strong>"
        f"{_esc(confidentiality_labels.get(review.confidentiality.kind, review.confidentiality.kind))}"
        f"</strong></p>"
    )
    if review.confidentiality.kind == "silent":
        parts.append(
            "<p>No confidentiality clause found — the contract leaves "
            "confidentiality to a separate NDA.</p>"
        )
    else:
        duration = (
            f"{review.confidentiality.duration_years:g} years"
            if review.confidentiality.duration_years is not None
            else "Not stated"
        )
        carveouts = (
            ", ".join(review.confidentiality.carveouts)
            if review.confidentiality.carveouts
            else "None stated"
        )
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            f"<tr><td>Survival period</td><td>{_esc(duration)}</td></tr>"
            f"<tr><td>Carve-outs</td><td>{_esc(carveouts)}</td></tr>"
            "<tr><td>Return or destroy</td><td>"
            f"{'Yes' if review.confidentiality.return_or_destroy else 'No'}</td></tr>"
            "</table>"
        )
        if review.confidentiality.issues:
            parts.append("<ul>")
            for issue in review.confidentiality.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No confidentiality issues.</p>")
    parts.append("<h2>Payment terms</h2>")
    payment_labels = {
        "present": "Payment clause present",
        "silent": "No payment clause",
    }
    parts.append(
        f"<p>Payment terms: <strong>"
        f"{_esc(payment_labels.get(review.payment.kind, review.payment.kind))}"
        f"</strong></p>"
    )
    if review.payment.kind == "silent":
        parts.append(
            "<p>No payment clause found — the contract states no "
            "payment terms in the body under review.</p>"
        )
    else:
        due = (
            f"{review.payment.due_days} days"
            if review.payment.due_days is not None
            else "Not stated"
        )
        acceptance = (
            f"Yes — deemed acceptance within "
            f"{review.payment.acceptance_deadline_days} days"
            if review.payment.acceptance_deadline_days is not None
            else ("Yes" if review.payment.acceptance_gated else "No")
        )
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            f"<tr><td>Payment term</td><td>{_esc(due)}</td></tr>"
            "<tr><td>Late-payment interest</td><td>"
            f"{_esc(review.payment.late_interest_rate or 'Not stated')}</td></tr>"
            "<tr><td>Invoicing terms</td><td>"
            f"{'Yes' if review.payment.invoicing else 'No'}</td></tr>"
            f"<tr><td>Acceptance-gated</td><td>{_esc(acceptance)}</td></tr>"
            "<tr><td>Currency</td><td>"
            f"{_esc(review.payment.currency or 'Not stated')}</td></tr>"
            "</table>"
        )
        if review.payment.issues:
            parts.append("<ul>")
            for issue in review.payment.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No payment issues.</p>")
    parts.append("<h2>Termination</h2>")
    termination_labels = {
        "present": "Termination clause present",
        "silent": "No termination clause",
    }
    parts.append(
        f"<p>Termination: <strong>"
        f"{_esc(termination_labels.get(review.termination.kind, review.termination.kind))}"
        f"</strong></p>"
    )
    if review.termination.kind == "silent":
        parts.append(
            "<p>No termination clause found — the contract leaves "
            "termination to the background law.</p>"
        )
    else:
        convenience = {
            "either": "Either party",
            "one": "One party only",
        }.get(review.termination.convenience, "Not stated")
        notice = (
            f"{review.termination.convenience_notice_days} days"
            if review.termination.convenience_notice_days is not None
            else "Not stated"
        )
        cure = (
            f"{review.termination.cure_days} days"
            if review.termination.cure_days is not None
            else "Not stated"
        )
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            "<tr><td>Termination for convenience</td><td>"
            f"{_esc(convenience)}</td></tr>"
            f"<tr><td>Convenience notice period</td><td>{_esc(notice)}</td></tr>"
            "<tr><td>Termination for cause</td><td>"
            f"{'Yes' if review.termination.cause else 'No'}</td></tr>"
            f"<tr><td>Cure period</td><td>{_esc(cure)}</td></tr>"
            "<tr><td>Immediate termination</td><td>"
            f"{'Yes' if review.termination.immediate else 'No'}</td></tr>"
            "</table>"
        )
        if review.termination.issues:
            parts.append("<ul>")
            for issue in review.termination.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No termination issues.</p>")
    parts.append("<h2>Liability</h2>")
    liability_labels = {
        "capped": "Liability capped",
        "uncapped": "Liability uncapped",
        "silent": "No liability clause",
        "unclear": "Liability clause unclear",
    }
    parts.append(
        f"<p>Liability: <strong>"
        f"{_esc(liability_labels.get(review.liability.kind, review.liability.kind))}"
        f"</strong></p>"
    )
    if review.liability.kind == "silent":
        parts.append(
            "<p>No liability clause found — the contract leaves "
            "liability to the background law.</p>"
        )
    else:
        cap = (
            f"{review.liability.cap_months:g} months of fees"
            if review.liability.cap_months is not None
            else "Not stated in months"
        )
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            f"<tr><td>Cap</td><td>{_esc(cap)}</td></tr>"
            "<tr><td>Consequential damages waived</td><td>"
            f"{'Yes' if review.liability.consequential_waiver else 'No'}</td></tr>"
            "<tr><td>One-sided cap</td><td>"
            f"{'Yes' if review.liability.one_sided else 'No'}</td></tr>"
            "</table>"
        )
        if review.liability.issues:
            parts.append("<ul>")
            for issue in review.liability.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No liability issues.</p>")
    parts.append("<h2>Governing law and disputes</h2>")
    disputes_labels = {
        "present": "Disputes clause present",
        "silent": "No disputes clause",
    }
    parts.append(
        f"<p>Disputes: <strong>"
        f"{_esc(disputes_labels.get(review.disputes.kind, review.disputes.kind))}"
        f"</strong></p>"
    )
    if review.disputes.kind == "silent":
        parts.append(
            "<p>No disputes clause found — the contract leaves "
            "disputes to the background law.</p>"
        )
    else:
        mechanism = {
            "arbitration": "Arbitration",
            "mediation": "Mediation",
            "litigation": "Litigation",
            "unstated": "Not stated",
        }.get(review.disputes.mechanism, review.disputes.mechanism)
        rules = (
            ", ".join(review.disputes.arbitration_rules)
            if review.disputes.arbitration_rules
            else "Not stated"
        )
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            "<tr><td>Governing law</td><td>"
            f"{_esc(review.disputes.governing_law or 'Not stated')}</td></tr>"
            f"<tr><td>Mechanism</td><td>{_esc(mechanism)}</td></tr>"
            "<tr><td>Arbitration seat</td><td>"
            f"{_esc(review.disputes.arbitration_seat or 'Not stated')}</td></tr>"
            f"<tr><td>Arbitration rules</td><td>{_esc(rules)}</td></tr>"
            "<tr><td>Jury trial waived</td><td>"
            f"{'Yes' if review.disputes.jury_waiver else 'No'}</td></tr>"
            "</table>"
        )
        if review.disputes.issues:
            parts.append("<ul>")
            for issue in review.disputes.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No disputes issues.</p>")
    parts.append("<h2>Intellectual property</h2>")
    ip_labels = {
        "present": "IP clause present",
        "silent": "No IP clause",
    }
    parts.append(
        f"<p>Intellectual property: <strong>"
        f"{_esc(ip_labels.get(review.ip.kind, review.ip.kind))}"
        f"</strong></p>"
    )
    if review.ip.kind == "silent":
        parts.append(
            "<p>No intellectual property clause found — the "
            "contract leaves IP to the background law.</p>"
        )
    else:
        ownership = {
            "client": "Client",
            "provider": "Provider",
            "joint": "Joint",
            "unstated": "Not stated",
        }.get(review.ip.ownership, review.ip.ownership)
        licence = {
            "exclusive": "Exclusive",
            "non-exclusive": "Non-exclusive",
            "granted": "Granted (exclusivity not stated)",
            "none": "None granted",
            "not_applicable": "Not applicable (client owns the work)",
        }.get(review.ip.licence, review.ip.licence)
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            "<tr><td>Ownership of work product</td><td>"
            f"{_esc(ownership)}</td></tr>"
            f"<tr><td>Licence to client</td><td>{_esc(licence)}</td></tr>"
            "<tr><td>Background IP carved out</td><td>"
            f"{'Yes' if review.ip.background_ip_carveout else 'No'}</td></tr>"
            "</table>"
        )
        if review.ip.issues:
            parts.append("<ul>")
            for issue in review.ip.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No intellectual property issues.</p>")
    parts.append("<h2>Indemnity</h2>")
    indemnity_labels = {
        "present": "Indemnity clause present",
        "silent": "No indemnity clause",
    }
    parts.append(
        f"<p>Indemnity: <strong>"
        f"{_esc(indemnity_labels.get(review.indemnity.kind, review.indemnity.kind))}"
        f"</strong></p>"
    )
    if review.indemnity.kind == "silent":
        parts.append(
            "<p>No indemnity clause found — the "
            "contract leaves indemnity to the background law.</p>"
        )
    else:
        direction = {
            "mutual": "Mutual (each party indemnifies the other)",
            "provider": "One-way (provider indemnifies the client)",
            "client": "One-way (client indemnifies the provider)",
            "unclear": "Not stated",
        }.get(review.indemnity.direction, review.indemnity.direction)
        scope_labels = {
            "third_party": "Third-party claims",
            "ip_infringement": "IP infringement",
            "breach": "Breach of the agreement",
            "negligence": "Negligence or wilful misconduct",
        }
        scope = (
            ", ".join(
                scope_labels.get(item, item) for item in review.indemnity.scope
            )
            or "None stated"
        )
        cap = {
            "liability_cap": "Capped at the liability cap",
            "fixed": "Capped at a fixed sum",
            "uncapped": "Uncapped",
            "unstated": "Not stated",
        }.get(review.indemnity.cap, review.indemnity.cap)
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            f"<tr><td>Direction</td><td>{_esc(direction)}</td></tr>"
            f"<tr><td>Scope</td><td>{_esc(scope)}</td></tr>"
            f"<tr><td>Cap</td><td>{_esc(cap)}</td></tr>"
            "<tr><td>Duty to defend</td><td>"
            f"{'Yes' if review.indemnity.defense_duty else 'No'}</td></tr>"
            "<tr><td>Notice required</td><td>"
            f"{'Yes' if review.indemnity.notice_required else 'No'}</td></tr>"
            "<tr><td>Cooperation required</td><td>"
            f"{'Yes' if review.indemnity.cooperation_required else 'No'}</td></tr>"
            "</table>"
        )
        if review.indemnity.issues:
            parts.append("<ul>")
            for issue in review.indemnity.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No indemnity issues.</p>")
    parts.append("<h2>Warranty</h2>")
    warranty_labels = {
        "present": "Warranty clause present",
        "silent": "No warranty clause",
    }
    parts.append(
        f"<p>Warranty: <strong>"
        f"{_esc(warranty_labels.get(review.warranty.kind, review.warranty.kind))}"
        f"</strong></p>"
    )
    if review.warranty.kind == "silent":
        parts.append(
            "<p>No warranty clause found — the "
            "contract leaves warranties to the background law.</p>"
        )
    else:
        warrantor = {
            "mutual": "Mutual (each party warrants)",
            "provider": "Provider only",
            "client": "Client only",
            "none": "None stated",
        }.get(review.warranty.warrantor, review.warranty.warrantor)
        scope_labels = {
            "professional_services": "Professional and workmanlike services",
            "conformance": "Conformance to the specifications",
            "non_infringement": "Non-infringement",
            "compliance_with_law": "Compliance with applicable law",
            "no_malware": "Free from malware",
            "authority": "Authority to enter into the agreement",
        }
        scope = (
            ", ".join(
                scope_labels.get(item, item) for item in review.warranty.scope
            )
            or "None stated"
        )
        period = (
            f"{review.warranty.period_as_written} "
            f"({review.warranty.period_days} days)"
            if review.warranty.period_as_written
            else "Not stated"
        )
        disclaimer = {
            "all": "All warranties disclaimed (as is)",
            "implied": "Implied warranties disclaimed",
            "none": "None",
        }.get(review.warranty.disclaimer, review.warranty.disclaimer)
        remedy = {
            "repair_replace_refund": "Repair, replace or re-perform, then refund",
            "repair_replace": "Repair, replace or re-perform",
            "refund": "Refund",
            "unstated": "Not stated",
        }.get(review.warranty.remedy, review.warranty.remedy)
        if review.warranty.exclusive_remedy:
            remedy += " (sole and exclusive remedy)"
        claim = (
            f"Within {review.warranty.claim_notice_days} days after discovery"
            if review.warranty.claim_notice_days is not None
            else "Not stated"
        )
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            f"<tr><td>Warrantor</td><td>{_esc(warrantor)}</td></tr>"
            f"<tr><td>Express warranties</td><td>{_esc(scope)}</td></tr>"
            f"<tr><td>Warranty period</td><td>{_esc(period)}</td></tr>"
            f"<tr><td>Disclaimer</td><td>{_esc(disclaimer)}</td></tr>"
            f"<tr><td>Remedy</td><td>{_esc(remedy)}</td></tr>"
            f"<tr><td>Claim notice</td><td>{_esc(claim)}</td></tr>"
            "</table>"
        )
        if review.warranty.issues:
            parts.append("<ul>")
            for issue in review.warranty.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No warranty issues.</p>")
    parts.append("<h2>Data protection</h2>")
    dp_labels = {
        "present": "Data protection clause present",
        "silent": "No data protection clause",
    }
    parts.append(
        f"<p>Data protection: <strong>"
        f"{_esc(dp_labels.get(review.data_protection.kind, review.data_protection.kind))}"
        f"</strong></p>"
    )
    if review.data_protection.kind == "silent":
        parts.append(
            "<p>No data protection clause found — the "
            "contract does not deal with personal data.</p>"
        )
    else:
        dp = review.data_protection
        roles = {
            "joint_controllers": "Joint controllers",
            "controller_processor": "Client is controller, provider is processor",
            "processor": "Processor (controller not named)",
            "controller": "Controller (processor not named)",
            "unstated": "Not stated",
        }.get(dp.roles, dp.roles)
        security_labels = {
            "encryption": "Encryption",
            "access_controls": "Access controls",
            "pseudonymisation": "Pseudonymisation",
            "backups": "Backups",
            "regular_testing": "Regular testing",
        }
        security = (
            ", ".join(
                security_labels.get(item, item)
                for item in dp.security_measures
            )
            or "None named"
        )
        subprocessors = {
            "unrestricted": "Unrestricted (no consent needed)",
            "consent_required": "Prior written consent required",
            "notice_objection": "Notice with a right to object",
            "unstated": "Not stated",
        }.get(dp.subprocessors, dp.subprocessors)
        if dp.breach_notice and dp.breach_notice_hours is not None:
            breach = f"Yes, within {dp.breach_notice_hours} hours"
        elif dp.breach_notice:
            breach = "Yes, no window stated"
        else:
            breach = "No"
        if dp.transfers_mentioned:
            transfers = (
                "Mentioned, with safeguards"
                if dp.transfer_safeguards
                else "Mentioned, no safeguards named"
            )
        else:
            transfers = "Not mentioned"
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            f"<tr><td>Roles</td><td>{_esc(roles)}</td></tr>"
            "<tr><td>Documented instructions only</td><td>"
            f"{'Yes' if dp.instructions_only else 'No'}</td></tr>"
            f"<tr><td>Security measures</td><td>{_esc(security)}</td></tr>"
            f"<tr><td>Sub-processors</td><td>{_esc(subprocessors)}</td></tr>"
            f"<tr><td>Breach notice</td><td>{_esc(breach)}</td></tr>"
            "<tr><td>Data-subject assistance</td><td>"
            f"{'Yes' if dp.data_subject_assistance else 'No'}</td></tr>"
            "<tr><td>Return or delete at the end</td><td>"
            f"{'Yes' if dp.return_or_delete else 'No'}</td></tr>"
            f"<tr><td>Transfers abroad</td><td>{_esc(transfers)}</td></tr>"
            "<tr><td>Audit right</td><td>"
            f"{'Yes' if dp.audit_right else 'No'}</td></tr>"
            "</table>"
        )
        if dp.issues:
            parts.append("<ul>")
            for issue in dp.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No data protection issues.</p>")
    parts.append("<h2>Insurance</h2>")
    ins_labels = {
        "present": "Insurance clause present",
        "silent": "No insurance clause",
    }
    parts.append(
        f"<p>Insurance: <strong>"
        f"{_esc(ins_labels.get(review.insurance.kind, review.insurance.kind))}"
        f"</strong></p>"
    )
    if review.insurance.kind == "silent":
        parts.append(
            "<p>No insurance clause found — the contract "
            "does not require any party to carry insurance.</p>"
        )
    else:
        ins = review.insurance
        coverage_labels = {
            "general_liability": "General liability",
            "professional_liability": "Professional liability",
            "cyber": "Cyber liability",
            "workers_compensation": "Workers' compensation",
            "automobile": "Automobile liability",
            "property": "Property",
        }
        coverage = (
            ", ".join(
                coverage_labels.get(item, item)
                for item in ins.coverage_types
            )
            or "None named"
        )
        limit = (
            f"{ins.minimum_limit:,}"
            if ins.minimum_limit is not None
            else "Not stated"
        )
        cancellation = (
            f"{ins.cancellation_notice_days} days"
            if ins.cancellation_notice_days is not None
            else "Not stated"
        )
        tail = (
            f"{ins.tail_months} months after termination"
            if ins.tail_months is not None
            else "Not stated"
        )
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            f"<tr><td>Coverage types</td><td>{_esc(coverage)}</td></tr>"
            f"<tr><td>Minimum limit</td><td>{_esc(limit)}</td></tr>"
            "<tr><td>Certificate of insurance</td><td>"
            f"{'Yes' if ins.certificate else 'No'}</td></tr>"
            "<tr><td>Client named as additional insured</td><td>"
            f"{'Yes' if ins.additional_insured else 'No'}</td></tr>"
            "<tr><td>Waiver of subrogation</td><td>"
            f"{'Yes' if ins.waiver_of_subrogation else 'No'}</td></tr>"
            "<tr><td>Cancellation notice</td><td>"
            f"{_esc(cancellation)}</td></tr>"
            f"<tr><td>Tail coverage</td><td>{_esc(tail)}</td></tr>"
            "<tr><td>Self-insurance allowed</td><td>"
            f"{'Yes' if ins.self_insurance_allowed else 'No'}</td></tr>"
            "</table>"
        )
        if ins.issues:
            parts.append("<ul>")
            for issue in ins.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No insurance issues.</p>")
    parts.append("<h2>Notices</h2>")
    not_labels = {
        "present": "Notices clause present",
        "silent": "No notices clause",
    }
    parts.append(
        f"<p>Notices: <strong>"
        f"{_esc(not_labels.get(review.notices.kind, review.notices.kind))}"
        f"</strong></p>"
    )
    if review.notices.kind == "silent":
        parts.append(
            "<p>No notices clause found — the contract "
            "does not say how notices under it must be given.</p>"
        )
    else:
        notr = review.notices
        method_labels = {
            "personal_delivery": "Personal delivery",
            "courier": "Courier",
            "registered_mail": "Registered mail",
            "post": "Post",
            "email": "Email",
            "fax": "Fax",
            "portal": "Portal",
        }
        methods = (
            ", ".join(
                method_labels.get(item, item)
                for item in notr.methods
            )
            or "None named"
        )
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            "<tr><td>Must be in writing</td><td>"
            f"{'Yes' if notr.writing_required else 'No'}</td></tr>"
            "<tr><td>Oral notices allowed</td><td>"
            f"{'Yes' if notr.oral_allowed else 'No'}</td></tr>"
            f"<tr><td>Delivery methods</td><td>{_esc(methods)}</td></tr>"
            "<tr><td>Notice addresses stated</td><td>"
            f"{'Yes' if notr.addresses_stated else 'No'}</td></tr>"
            "<tr><td>Deemed receipt rule</td><td>"
            f"{'Yes' if notr.deemed_receipt else 'No'}</td></tr>"
            "<tr><td>Deemed received when sent</td><td>"
            f"{'Yes' if notr.deemed_on_sending else 'No'}</td></tr>"
            "<tr><td>Email confirmation</td><td>"
            f"{'Yes' if notr.email_confirmation else 'No'}</td></tr>"
            "<tr><td>Email notices excluded</td><td>"
            f"{'Yes' if notr.email_excluded else 'No'}</td></tr>"
            "<tr><td>Address-change mechanism</td><td>"
            f"{'Yes' if notr.address_change else 'No'}</td></tr>"
            "</table>"
        )
        if notr.issues:
            parts.append("<ul>")
            for issue in notr.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No notices issues.</p>")
    parts.append("<h2>Non-solicitation</h2>")
    ns_labels = {
        "present": "Non-solicitation clause present",
        "silent": "No non-solicitation clause",
    }
    parts.append(
        "<p>Non-solicitation: <strong>"
        f"{_esc(ns_labels.get(review.non_solicitation.kind, review.non_solicitation.kind))}"
        "</strong></p>"
    )
    if review.non_solicitation.kind == "silent":
        parts.append(
            "<p>No non-solicitation clause found — the contract "
            "does not restrict either party from soliciting "
            "the other party's people or customers.</p>"
        )
    else:
        nsr = review.non_solicitation
        direction_labels = {
            "mutual": "Mutual",
            "one_way": "One-way",
            "unclear": "Unclear",
        }
        restricted_labels = {
            "employees": "Employees",
            "contractors": "Contractors",
            "customers": "Customers",
            "suppliers": "Suppliers",
        }
        restricted = (
            ", ".join(
                restricted_labels.get(item, item)
                for item in nsr.restricted
            )
            or "None named"
        )
        duration = nsr.duration_as_written or "Not stated"
        if nsr.duration_months is not None:
            duration += f" ({nsr.duration_months} months)"
        carve_out_labels = {
            "general_advertising": "General advertising",
            "search_firms": "Search firms",
            "unsolicited": "Unsolicited applications",
            "former_employees": "Former employees",
            "consent": "Prior consent",
        }
        carve_outs = (
            ", ".join(
                carve_out_labels.get(item, item)
                for item in nsr.carve_outs
            )
            or "None stated"
        )
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            "<tr><td>Direction</td><td>"
            f"{_esc(direction_labels.get(nsr.direction, nsr.direction))}"
            "</td></tr>"
            f"<tr><td>Off limits</td><td>{_esc(restricted)}</td></tr>"
            f"<tr><td>Duration</td><td>{_esc(duration)}</td></tr>"
            "<tr><td>Bars hiring itself</td><td>"
            f"{'Yes' if nsr.covers_hiring else 'No'}</td></tr>"
            "<tr><td>Covers indirect solicitation</td><td>"
            f"{'Yes' if nsr.indirect else 'No'}</td></tr>"
            f"<tr><td>Carve-outs</td><td>{_esc(carve_outs)}</td></tr>"
            "</table>"
        )
        if nsr.issues:
            parts.append("<ul>")
            for issue in nsr.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No non-solicitation issues.</p>")
    parts.append("<h2>Audit rights</h2>")
    ar_labels = {
        "present": "Audit clause present",
        "silent": "No audit clause",
    }
    parts.append(
        "<p>Audit rights: <strong>"
        f"{_esc(ar_labels.get(review.audit_rights.kind, review.audit_rights.kind))}"
        "</strong></p>"
    )
    if review.audit_rights.kind == "silent":
        parts.append(
            "<p>No audit clause found — the contract grants "
            "neither party a right to audit the other's "
            "books or records.</p>"
        )
    else:
        arr = review.audit_rights
        scope_labels = {
            "records": "Books and records",
            "systems": "Systems",
            "premises": "Premises",
            "personnel": "Personnel",
            "subcontractors": "Subcontractors",
        }
        scope = (
            ", ".join(scope_labels.get(item, item) for item in arr.scope)
            or "None named"
        )
        notice = arr.notice_as_written or (
            "Reasonable notice (no period stated)"
            if arr.notice_duty
            else "Not stated"
        )
        frequency = arr.frequency_as_written or (
            "Unlimited" if arr.unlimited_frequency else "Not stated"
        )
        cost_labels = {
            "auditing_party": "Auditing party",
            "audited_party": "Audited party",
            "underpayment_shift": "Shifts on underpayment",
            "unstated": "Not stated",
        }
        cost = cost_labels.get(arr.cost_bearer, arr.cost_bearer)
        if arr.underpayment_threshold_percent is not None:
            cost += f" (threshold {arr.underpayment_threshold_percent:g}%)"
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            f"<tr><td>Scope</td><td>{_esc(scope)}</td></tr>"
            f"<tr><td>Notice</td><td>{_esc(notice)}</td></tr>"
            f"<tr><td>Frequency</td><td>{_esc(frequency)}</td></tr>"
            "<tr><td>Business hours only</td><td>"
            f"{'Yes' if arr.business_hours else 'No'}</td></tr>"
            "<tr><td>Auditor bound by confidentiality</td><td>"
            f"{'Yes' if arr.confidentiality else 'No'}</td></tr>"
            "<tr><td>Independent auditor</td><td>"
            f"{'Yes' if arr.independent_auditor else 'No'}</td></tr>"
            f"<tr><td>Audit cost borne by</td><td>{_esc(cost)}</td></tr>"
            "<tr><td>Lookback</td><td>"
            f"{_esc(arr.lookback_as_written or 'Not stated')}</td></tr>"
            "</table>"
        )
        if arr.issues:
            parts.append("<ul>")
            for issue in arr.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No audit rights issues.</p>")
    parts.append("<h2>Service levels</h2>")
    sl_labels = {
        "present": "Service level clause present",
        "silent": "No service level clause",
    }
    parts.append(
        "<p>Service levels: <strong>"
        f"{_esc(sl_labels.get(review.service_levels.kind, review.service_levels.kind))}"
        "</strong></p>"
    )
    if review.service_levels.kind == "silent":
        parts.append(
            "<p>No service level clause found — the contract "
            "promises no availability and no service level.</p>"
        )
    else:
        slr = review.service_levels
        availability = slr.availability_as_written or "Not stated"
        if slr.target_only:
            availability += " (target only)"
        period_labels = {
            "monthly": "Monthly",
            "quarterly": "Quarterly",
            "annual": "Annual",
            "unstated": "Not stated",
        }
        period = period_labels.get(
            slr.measurement_period, slr.measurement_period
        )
        if slr.service_credits:
            credits = "Yes"
            if slr.max_credit_percent is not None:
                credits += f" (up to {slr.max_credit_percent:g}% of fees)"
            if slr.credit_cap_percent is not None:
                credits += f", capped at {slr.credit_cap_percent:g}%"
        else:
            credits = "No"
        exclusion_labels = {
            "scheduled_maintenance": "Scheduled maintenance",
            "emergency_maintenance": "Emergency maintenance",
            "force_majeure": "Force majeure",
            "customer_caused": "Customer-caused",
            "third_party": "Third-party services",
        }
        exclusions = (
            ", ".join(
                exclusion_labels.get(item, item) for item in slr.exclusions
            )
            or "None named"
        )
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            "<tr><td>Availability commitment</td><td>"
            f"{_esc(availability)}</td></tr>"
            f"<tr><td>Measurement period</td><td>{_esc(period)}</td></tr>"
            f"<tr><td>Service credits</td><td>{_esc(credits)}</td></tr>"
            "<tr><td>Credits are the sole remedy</td><td>"
            f"{'Yes' if slr.sole_remedy else 'No'}</td></tr>"
            "<tr><td>Claim window</td><td>"
            f"{_esc(slr.claim_window_as_written or 'Not stated')}</td></tr>"
            "<tr><td>Excluded downtime</td><td>"
            f"{_esc(exclusions)}</td></tr>"
            "<tr><td>Chronic-failure termination</td><td>"
            f"{'Yes' if slr.chronic_failure_termination else 'No'}</td></tr>"
            "<tr><td>Availability reporting</td><td>"
            f"{'Yes' if slr.reporting else 'No'}</td></tr>"
            "</table>"
        )
        if slr.issues:
            parts.append("<ul>")
            for issue in slr.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No service level issues.</p>")
    parts.append("<h2>Subcontracting</h2>")
    sub_labels = {
        "present": "Subcontracting clause present",
        "silent": "No subcontracting clause",
    }
    parts.append(
        "<p>Subcontracting: <strong>"
        f"{_esc(sub_labels.get(review.subcontracting.kind, review.subcontracting.kind))}"
        "</strong></p>"
    )
    if review.subcontracting.kind == "silent":
        parts.append(
            "<p>No subcontracting clause found — the contract "
            "never says who else may do the work.</p>"
        )
    else:
        subr = review.subcontracting
        permission_labels = {
            "prohibited": "Prohibited",
            "consent_required": "Prior consent required",
            "notice_only": "Notice only",
            "unrestricted": "Unrestricted (no consent needed)",
            "unstated": "Not stated",
        }
        permission = permission_labels.get(
            subr.permission, subr.permission
        )
        if subr.liability_disclaimed:
            liability = "Disclaimed"
        elif subr.liability_retained:
            liability = "Retained by the provider"
        else:
            liability = "Not stated"
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            "<tr><td>Permission</td><td>"
            f"{_esc(permission)}</td></tr>"
            "<tr><td>Notice period</td><td>"
            f"{_esc(subr.notice_as_written or 'Not stated')}</td></tr>"
            "<tr><td>Approved list only</td><td>"
            f"{'Yes' if subr.approved_list else 'No'}</td></tr>"
            "<tr><td>Objection right</td><td>"
            f"{'Yes' if subr.objection_right else 'No'}</td></tr>"
            "<tr><td>Flow-down of obligations</td><td>"
            f"{'Yes' if subr.flow_down else 'No'}</td></tr>"
            "<tr><td>Liability for subcontractors</td><td>"
            f"{_esc(liability)}</td></tr>"
            "<tr><td>Affiliate carve-out</td><td>"
            f"{'Yes (no consent or notice)' if subr.affiliate_carveout else 'No'}"
            "</td></tr>"
            "</table>"
        )
        if subr.issues:
            parts.append("<ul>")
            for issue in subr.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No subcontracting issues.</p>")
    parts.append("<h2>Exit assistance</h2>")
    exit_labels = {
        "present": "Exit assistance clause present",
        "silent": "No exit assistance clause",
    }
    parts.append(
        "<p>Exit assistance: <strong>"
        f"{_esc(exit_labels.get(review.exit_assistance.kind, review.exit_assistance.kind))}"
        "</strong></p>"
    )
    if review.exit_assistance.kind == "silent":
        parts.append(
            "<p>No exit assistance clause found — the contract "
            "never says what help the customer gets leaving.</p>"
        )
    else:
        exitr = review.exit_assistance
        fees_labels = {
            "included": "Included in the fees",
            "stated": "Stated in the clause",
            "premium": "Premium or then-current rates",
            "unstated": "Not stated",
        }
        fees = fees_labels.get(exitr.fees, exitr.fees)
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            "<tr><td>Assistance offered</td><td>"
            f"{'Yes' if exitr.assistance_offered else 'No'}</td></tr>"
            "<tr><td>Assistance period</td><td>"
            f"{_esc(exitr.period_as_written or 'Not stated')}</td></tr>"
            "<tr><td>Fees</td><td>"
            f"{_esc(fees)}</td></tr>"
            "<tr><td>Data return in a usable format</td><td>"
            f"{'Yes' if exitr.data_return_usable else 'No'}</td></tr>"
            "<tr><td>Deletion certified</td><td>"
            f"{'Yes' if exitr.deletion_certified else 'No'}</td></tr>"
            "<tr><td>Cooperation with a successor</td><td>"
            f"{'Yes' if exitr.successor_cooperation else 'No'}</td></tr>"
            "<tr><td>Data withheld pending payment</td><td>"
            f"{'Yes' if exitr.withholding_allowed else 'No'}</td></tr>"
            "<tr><td>Terminable at provider's discretion</td><td>"
            f"{'Yes' if exitr.discretionary_termination else 'No'}</td></tr>"
            "<tr><td>Knowledge transfer</td><td>"
            f"{'Yes' if exitr.knowledge_transfer else 'No'}</td></tr>"
            "</table>"
        )
        if exitr.issues:
            parts.append("<ul>")
            for issue in exitr.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No exit assistance issues.</p>")
    parts.append("<h2>Publicity</h2>")
    publicity_labels = {
        "present": "Publicity clause present",
        "silent": "No publicity clause",
    }
    parts.append(
        "<p>Publicity: <strong>"
        f"{_esc(publicity_labels.get(review.publicity.kind, review.publicity.kind))}"
        "</strong></p>"
    )
    if review.publicity.kind == "silent":
        parts.append(
            "<p>No publicity clause found — the contract "
            "never says whether either party may use the "
            "other's name or logo in marketing.</p>"
        )
    else:
        pubr = review.publicity
        permission_labels = {
            "consent_required": "Prior consent required",
            "without_consent": "Use allowed without consent",
            "prohibited": "Publicity use prohibited",
            "unstated": "Not stated",
        }
        permission = permission_labels.get(pubr.permission, pubr.permission)
        covered = ", ".join(pubr.covered_uses) if pubr.covered_uses else "Not stated"
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            "<tr><td>Permission</td><td>"
            f"{_esc(permission)}</td></tr>"
            "<tr><td>Covered uses</td><td>"
            f"{_esc(covered)}</td></tr>"
            "<tr><td>Prior approval of materials</td><td>"
            f"{'Yes' if pubr.approval_required else 'No'}</td></tr>"
            "<tr><td>Consent may be withdrawn</td><td>"
            f"{'Yes' if pubr.revocation_right else 'No'}</td></tr>"
            "<tr><td>Removal duty</td><td>"
            f"{'Yes' if pubr.removal_duty else 'No'}</td></tr>"
            "<tr><td>Removal period</td><td>"
            f"{_esc(pubr.removal_period_as_written or 'Not stated')}</td></tr>"
            "<tr><td>Deemed consent</td><td>"
            f"{'Yes' if pubr.deemed_consent else 'No'}</td></tr>"
            "<tr><td>Deemed approval</td><td>"
            f"{'Yes' if pubr.deemed_approval else 'No'}</td></tr>"
            "<tr><td>Use survives termination</td><td>"
            f"{'Yes' if pubr.survives_termination else 'No'}</td></tr>"
            "<tr><td>Endorsement may be implied</td><td>"
            f"{'Yes' if pubr.endorsement_allowed else 'No'}</td></tr>"
            "<tr><td>One-sided</td><td>"
            f"{'Yes' if pubr.one_sided else 'No'}</td></tr>"
            "<tr><td>May disclose the deal</td><td>"
            f"{'Yes' if pubr.disclosure_allowed else 'No'}</td></tr>"
            "</table>"
        )
        if pubr.issues:
            parts.append("<ul>")
            for issue in pubr.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No publicity issues.</p>")
    parts.append("<h2>General Provisions</h2>")
    gp_labels = {
        "present": "General provisions present",
        "silent": "No general provisions",
    }
    parts.append(
        "<p>General provisions: <strong>"
        f"{_esc(gp_labels.get(review.general_provisions.kind, review.general_provisions.kind))}"
        "</strong></p>"
    )
    if review.general_provisions.kind == "silent":
        parts.append(
            "<p>No general provisions found — the contract "
            "carries no entire-agreement, severability, "
            "waiver, amendment or counterparts wording.</p>"
        )
    else:
        gpr = review.general_provisions
        provisions = (
            ", ".join(gpr.provisions) if gpr.provisions else "None"
        )
        tpb_labels = {
            "none": "None — outsiders may not enforce",
            "granted": "Granted — outsiders may enforce",
            "unstated": "Not stated",
        }
        construction_labels = {
            "neutral": "Neutral — not against the drafter",
            "against_one_party": "Against one named party",
            "unstated": "Not stated",
        }
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            "<tr><td>Provisions present</td><td>"
            f"{_esc(provisions)}</td></tr>"
            "<tr><td>Entire agreement</td><td>"
            f"{'Yes' if gpr.entire_agreement else 'No'}</td></tr>"
            "<tr><td>Severability</td><td>"
            f"{'Yes' if gpr.severability else 'No'}</td></tr>"
            "<tr><td>Court may rewrite a provision</td><td>"
            f"{'Yes' if gpr.severability_reformation else 'No'}</td></tr>"
            "<tr><td>No-waiver protection</td><td>"
            f"{'Yes' if gpr.no_waiver else 'No'}</td></tr>"
            "<tr><td>Amendment must be in signed writing</td><td>"
            f"{'Yes' if gpr.written_amendment_required else 'No'}</td></tr>"
            "<tr><td>Oral amendment allowed</td><td>"
            f"{'Yes' if gpr.oral_amendment_allowed else 'No'}</td></tr>"
            "<tr><td>Unilateral amendment</td><td>"
            f"{'Yes' if gpr.unilateral_amendment else 'No'}</td></tr>"
            "<tr><td>Counterparts</td><td>"
            f"{'Yes' if gpr.counterparts else 'No'}</td></tr>"
            "<tr><td>Electronic signatures count</td><td>"
            f"{'Yes' if gpr.electronic_signatures else 'No'}</td></tr>"
            "<tr><td>Electronic signatures rejected</td><td>"
            f"{'Yes' if gpr.electronic_signatures_rejected else 'No'}</td></tr>"
            "<tr><td>Third-party beneficiaries</td><td>"
            f"{_esc(tpb_labels.get(gpr.third_party_beneficiaries, gpr.third_party_beneficiaries))}</td></tr>"
            "<tr><td>Headings for convenience only</td><td>"
            f"{'Yes' if gpr.headings_for_convenience else 'No'}</td></tr>"
            "<tr><td>Headings part of the agreement</td><td>"
            f"{'Yes' if gpr.headings_part_of_agreement else 'No'}</td></tr>"
            "<tr><td>Construction</td><td>"
            f"{_esc(construction_labels.get(gpr.construction, gpr.construction))}</td></tr>"
            "<tr><td>Remedies cumulative</td><td>"
            f"{'Yes' if gpr.cumulative_remedies else 'No'}</td></tr>"
            "<tr><td>Remedies exclusive</td><td>"
            f"{'Yes' if gpr.exclusive_remedies else 'No'}</td></tr>"
            "<tr><td>Order of precedence</td><td>"
            f"{'Yes' if gpr.order_of_precedence else 'No'}</td></tr>"
            "<tr><td>Provider terms prevail</td><td>"
            f"{'Yes' if gpr.provider_terms_prevail else 'No'}</td></tr>"
            "</table>"
        )
        if gpr.issues:
            parts.append("<ul>")
            for issue in gpr.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No general-provisions issues.</p>")
    parts.append("<h2>Change Control</h2>")
    cc_labels = {
        "present": "Change control present",
        "silent": "No change control",
    }
    parts.append(
        "<p>Change control: <strong>"
        f"{_esc(cc_labels.get(review.change_control.kind, review.change_control.kind))}"
        "</strong></p>"
    )
    if review.change_control.kind == "silent":
        parts.append(
            "<p>No change control clause found — the contract "
            "carries no change request, change order or "
            "change control wording.</p>"
        )
    else:
        ccr = review.change_control
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            "<tr><td>Written change request required</td><td>"
            f"{'Yes' if ccr.written_request_required else 'No'}</td></tr>"
            "<tr><td>Impact assessment</td><td>"
            f"{'Yes' if ccr.impact_assessment else 'No'}</td></tr>"
            "<tr><td>Effect on fees stated</td><td>"
            f"{'Yes' if ccr.fees_impact_stated else 'No'}</td></tr>"
            "<tr><td>Effect on timetable stated</td><td>"
            f"{'Yes' if ccr.timetable_impact_stated else 'No'}</td></tr>"
            "<tr><td>Approval before work starts</td><td>"
            f"{'Yes' if ccr.approval_required else 'No'}</td></tr>"
            "<tr><td>Customer may reject a change</td><td>"
            f"{'Yes' if ccr.rejection_right else 'No'}</td></tr>"
            "<tr><td>Emergency route</td><td>"
            f"{'Yes' if ccr.emergency_route else 'No'}</td></tr>"
            "<tr><td>Deemed approval</td><td>"
            f"{'Yes' if ccr.deemed_approval else 'No'}</td></tr>"
            "<tr><td>Deemed approval period</td><td>"
            f"{_esc(ccr.deemed_approval_as_written or 'Not stated')}</td></tr>"
            "<tr><td>Oral changes allowed</td><td>"
            f"{'Yes' if ccr.oral_changes_allowed else 'No'}</td></tr>"
            "<tr><td>May proceed without approval</td><td>"
            f"{'Yes' if ccr.proceed_without_approval else 'No'}</td></tr>"
            "<tr><td>Unilateral scope change</td><td>"
            f"{'Yes' if ccr.unilateral_scope_change else 'No'}</td></tr>"
            "<tr><td>Assessment fee</td><td>"
            f"{'Yes' if ccr.assessment_fee else 'No'}</td></tr>"
            "<tr><td>Response period</td><td>"
            f"{_esc(ccr.response_as_written or 'Not stated')}</td></tr>"
            "</table>"
        )
        if ccr.issues:
            parts.append("<ul>")
            for issue in ccr.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No change-control issues.</p>")
    parts.append("<h2>Compliance</h2>")
    comp_labels = {
        "present": "Compliance present",
        "silent": "No compliance",
    }
    parts.append(
        "<p>Compliance: <strong>"
        f"{_esc(comp_labels.get(review.compliance.kind, review.compliance.kind))}"
        "</strong></p>"
    )
    if review.compliance.kind == "silent":
        parts.append(
            "<p>No compliance clause found — the contract "
            "carries no compliance-with-laws, anti-bribery, "
            "sanctions or modern-slavery wording.</p>"
        )
    else:
        compr = review.compliance
        parts.append(
            "<table><tr><th>Field</th><th>Value</th></tr>"
            "<tr><td>Compliance with applicable laws</td><td>"
            f"{'Yes' if compr.compliance_with_laws else 'No'}</td></tr>"
            "<tr><td>Anti-bribery undertaking</td><td>"
            f"{'Yes' if compr.anti_bribery else 'No'}</td></tr>"
            "<tr><td>Sanctions / export-controls undertaking</td><td>"
            f"{'Yes' if compr.sanctions else 'No'}</td></tr>"
            "<tr><td>Modern-slavery undertaking</td><td>"
            f"{'Yes' if compr.modern_slavery else 'No'}</td></tr>"
            "<tr><td>Environmental compliance</td><td>"
            f"{'Yes' if compr.environmental else 'No'}</td></tr>"
            "<tr><td>Flow-down to subcontractors/personnel</td><td>"
            f"{'Yes' if compr.flow_down else 'No'}</td></tr>"
            "<tr><td>Duty to report breaches</td><td>"
            f"{'Yes' if compr.duty_to_report_breaches else 'No'}</td></tr>"
            "<tr><td>Reporting period</td><td>"
            f"{_esc(compr.reporting_as_written or 'Not stated')}</td></tr>"
            "<tr><td>Termination/suspension for breach</td><td>"
            f"{'Yes' if compr.termination_or_suspension_right else 'No'}</td></tr>"
            "<tr><td>Training, records or audit cooperation</td><td>"
            f"{'Yes' if compr.training_records_or_audit else 'No'}</td></tr>"
            "<tr><td>One-sided duty</td><td>"
            f"{'Yes' if compr.one_sided_duty else 'No'}</td></tr>"
            "<tr><td>Disclaims responsibility</td><td>"
            f"{'Yes' if compr.disclaims_responsibility else 'No'}</td></tr>"
            "<tr><td>Limited to laws at signing</td><td>"
            f"{'Yes' if compr.limited_to_signing_laws else 'No'}</td></tr>"
            "</table>"
        )
        if compr.issues:
            parts.append("<ul>")
            for issue in compr.issues:
                heading = (
                    issue.clause_heading
                    or f"Clause {issue.clause_index}"
                )
                parts.append(
                    f"<li><strong>[{_esc(issue.kind)}]</strong> "
                    f"{_esc(issue.message)} (clause "
                    f"{issue.clause_index}: {_esc(heading)})</li>"
                )
            parts.append("</ul>")
        else:
            parts.append("<p>No compliance issues.</p>")
    parts.append("<h2>Personal data</h2>")
    if not review.pii:
        parts.append("<p>No personal data found in the contract text.</p>")
    else:
        parts.append("<ul>")
        for finding in review.pii:
            parts.append(
                f"<li><strong>{finding.kind}</strong> in clause "
                f"{finding.clause_index}: {_esc(finding.clause_heading)} "
                f"(masked as <code>{finding.placeholder}</code>)</li>"
            )
        parts.append("</ul>")
    parts.append(f"<p class=\"disclaimer\">{_esc(_DISCLAIMER)}</p>")
    parts.append("</body></html>")
    return "\n".join(p for p in parts if p != "")


def _value(value: str | None) -> str:
    return value if value else "Not stated"


def _checklist(review: FullReview) -> list[str]:
    """The open issues as a Markdown checklist, worst first."""
    lines = ["## Before signing", ""]
    items: list[str] = []
    for finding in review.review.findings:
        if finding.severity not in ("high", "medium"):
            continue
        items.append(
            f"[{finding.severity}] {finding.title} "
            f"(clause {finding.clause_index}: {finding.clause_heading})"
        )
    for ref in review.xrefs.dangling:
        items.append(
            f"[dangling] {ref.kind.title()} {ref.target} referenced in "
            f"clause {ref.clause_index + 1} does not exist"
        )
    for use in review.defined_terms.undefined:
        items.append(
            f"[undefined] \"{use.term}\" is used {use.uses} time(s) "
            "but never defined"
        )
    for term in review.defined_terms.unused:
        items.append(f"[unused] \"{term.term}\" is defined but never used")
    for item in review.xrefs.unreferenced:
        items.append(
            f"[unreferenced] {item.kind.title()} {item.target} is "
            "attached but never referenced"
        )
    for conflict in review.conflicts.conflicts:
        stated = ", ".join(
            f"{value.display} (clause {value.clause_index})"
            for value in conflict.values
        )
        items.append(f"[conflict] {conflict.label}: {stated}")
    for item in review.missing.missing:
        items.append(f"[missing] {item.label} clause is missing — {item.why}")
    for item in review.signatures.missing:
        items.append(f"[signature] {item.party} — {item.reason}")
    for issue in review.renewal.issues:
        items.append(
            f"[renewal] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.assignment.issues:
        items.append(
            f"[assignment] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.force_majeure.issues:
        items.append(
            f"[force-majeure] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.confidentiality.issues:
        items.append(
            f"[confidentiality] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.payment.issues:
        items.append(
            f"[payment] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.termination.issues:
        items.append(
            f"[termination] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.liability.issues:
        items.append(
            f"[liability] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.disputes.issues:
        items.append(
            f"[disputes] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.ip.issues:
        items.append(
            f"[ip] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.indemnity.issues:
        items.append(
            f"[indemnity] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.warranty.issues:
        items.append(
            f"[warranty] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.data_protection.issues:
        items.append(
            f"[data-protection] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.insurance.issues:
        items.append(
            f"[insurance] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.notices.issues:
        items.append(
            f"[notices] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.non_solicitation.issues:
        items.append(
            f"[non-solicitation] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.audit_rights.issues:
        items.append(
            f"[audit-rights] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.service_levels.issues:
        items.append(
            f"[service-levels] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.subcontracting.issues:
        items.append(
            f"[subcontracting] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.exit_assistance.issues:
        items.append(
            f"[exit-assistance] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.publicity.issues:
        items.append(
            f"[publicity] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.general_provisions.issues:
        items.append(
            f"[general-provisions] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.change_control.issues:
        items.append(
            f"[change-control] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for issue in review.compliance.issues:
        items.append(
            f"[compliance] {issue.message} "
            f"(clause {issue.clause_index}: {issue.clause_heading})"
        )
    for finding in review.pii:
        items.append(
            f"[pii] {finding.kind} found in clause "
            f"{finding.clause_index}: {finding.clause_heading}"
        )
    if not items:
        lines.append("No open issues — nothing blocks signing.")
    else:
        for item in items:
            lines.append(f"- [ ] {item}")
    lines.append("")
    return lines


def _risk_section(review: FullReview) -> list[str]:
    """The risk findings as a Markdown section, worst first."""
    lines = ["## Risk findings", ""]
    counts = review.review.counts
    lines.append(
        "- **Findings:** "
        + ", ".join(
            f"{counts.get(sev, 0)} {sev}" for sev in ("high", "medium", "low")
        )
    )
    lines.append("")
    if not review.review.findings:
        lines.append("No risky clauses found.")
        lines.append("")
        return lines
    for finding in review.review.findings:
        lines.append(
            f"- **[{finding.severity}] {finding.title}** "
            f"(clause {finding.clause_index}: {finding.clause_heading})"
        )
        lines.append(f"  - Excerpt: \"{finding.excerpt}\"")
        lines.append(f"  - Why it matters: {finding.explanation}")
        lines.append(f"  - Suggested rewrite: {finding.suggestion}")
    lines.append("")
    return lines


def _obligations_section(review: FullReview) -> list[str]:
    """The obligations as a Markdown section, deadline order."""
    lines = ["## Obligations", ""]
    if not review.obligations:
        lines.append("No obligations found.")
        lines.append("")
        return lines
    lines.append(f"Obligations: **{len(review.obligations)}**")
    lines.append("")
    lines.append("| Due | Actor | Clause | Obligation |")
    lines.append("| --- | ----- | ------ | ---------- |")
    for item in review.obligations:
        if item.date is not None:
            due = item.date
        elif item.days is not None:
            due = f"within {item.days} days"
        elif item.recurring is not None:
            due = item.recurring
        else:
            due = "no deadline"
        heading = item.clause_heading or f"Clause {item.clause_index}"
        lines.append(
            f"| {due} | {item.actor} | {item.clause_index}: {heading} "
            f"| {item.action} |"
        )
    lines.append("")
    return lines


def _defined_terms_section(review: FullReview) -> list[str]:
    """The defined-terms check as a Markdown section."""
    report = review.defined_terms
    lines = ["## Defined terms", ""]
    if not report.defined and not report.undefined:
        lines.append("No defined terms and no undefined capitalised terms.")
        lines.append("")
        return lines
    if report.defined:
        lines.append("### Defined")
        lines.append("")
        for term in report.defined:
            lines.append(
                f"- **\"{term.term}\"** — defined in clause "
                f"{term.clause_index + 1}: {term.clause_heading}; "
                f"used {term.uses} time(s)"
            )
        lines.append("")
    if report.undefined:
        lines.append("### Used but never defined")
        lines.append("")
        for use in report.undefined:
            lines.append(
                f"- **\"{use.term}\"** — used {use.uses} time(s), first in "
                f"clause {use.first_clause_index + 1}: "
                f"{use.first_clause_heading}"
            )
        lines.append("")
    if report.unused:
        lines.append("### Defined but never used")
        lines.append("")
        for term in report.unused:
            lines.append(
                f"- **\"{term.term}\"** — defined in clause "
                f"{term.clause_index + 1}: {term.clause_heading}"
            )
        lines.append("")
    return lines


def _xrefs_section(review: FullReview) -> list[str]:
    """The cross-reference check as a Markdown section."""
    report = review.xrefs
    lines = ["## Cross-references", ""]
    if not report.references and not report.external:
        lines.append("No cross-references found.")
        lines.append("")
        return lines
    resolved = sum(1 for ref in report.references if ref.resolved)
    lines.append(
        f"References: **{len(report.references)}** "
        f"({resolved} resolve, {len(report.dangling)} dangle); "
        f"external: **{len(report.external)}**; "
        f"unreferenced attachments: **{len(report.unreferenced)}**"
    )
    lines.append("")
    if report.dangling:
        lines.append("### Dangling references")
        lines.append("")
        for ref in report.dangling:
            lines.append(
                f"- **{ref.kind.title()} {ref.target}** — cited in clause "
                f"{ref.clause_index + 1}: {ref.clause_heading}"
            )
            lines.append(f"  - \"{ref.excerpt}\"")
        lines.append("")
    if report.external:
        lines.append("### External references (verify the attachment)")
        lines.append("")
        for ref in report.external:
            lines.append(
                f"- **{ref.kind.title()} {ref.target}** — cited in clause "
                f"{ref.clause_index + 1}: {ref.clause_heading}"
            )
        lines.append("")
    if report.unreferenced:
        lines.append("### Attached but never referenced")
        lines.append("")
        for item in report.unreferenced:
            lines.append(
                f"- **{item.kind.title()} {item.target}** — {item.heading}"
            )
        lines.append("")
    return lines


def _conflicts_section(review: FullReview) -> list[str]:
    """The internal-conflicts check as a Markdown section."""
    report = review.conflicts
    lines = ["## Internal conflicts", ""]
    if report.concepts_checked:
        checked = ", ".join(
            f"{CONCEPT_LABELS[c]} ({len(report.values_for(c))} value(s))"
            for c in report.concepts_checked
        )
        lines.append(f"Checked: {checked}.")
        lines.append("")
    if not report.conflicts:
        lines.append("No internal conflicts found.")
        lines.append("")
        return lines
    lines.append(f"Conflicts: **{len(report.conflicts)}**")
    lines.append("")
    for conflict in report.conflicts:
        lines.append(f"### {conflict.label}")
        lines.append("")
        for value in conflict.values:
            qualifier = f" ({value.qualifier})" if value.qualifier else ""
            heading = value.clause_heading or f"Clause {value.clause_index}"
            lines.append(
                f"- **{value.display}**{qualifier} — "
                f"clause {value.clause_index}: {heading}"
            )
            lines.append(f"  > {value.excerpt}")
        lines.append("")
    return lines


def _missing_section(review: FullReview) -> list[str]:
    """The missing-clause check as a Markdown section."""
    report = review.missing
    lines = ["## Missing clauses", ""]
    if not report.checked:
        lines.append(
            "The contract type is unknown, so this check could not run — "
            "it does not know which clauses to expect. State the type "
            "with `--contract-type` if you know it."
        )
        lines.append("")
        return lines
    lines.append(
        f"Expected clauses: **{report.expected}** "
        f"({len(report.present)} present, {len(report.missing)} missing)"
    )
    lines.append("")
    if report.present:
        for item in report.present:
            heading = item.clause_heading or f"Clause {item.clause_index}"
            lines.append(
                f"- **{item.label}** — clause {item.clause_index}: {heading}"
            )
        lines.append("")
    if report.missing:
        for item in report.missing:
            lines.append(f"- **{item.label}** — {item.why}")
        lines.append("")
    else:
        lines.append("No clauses missing — the contract covers every "
                     "clause expected of its type.")
        lines.append("")
    return lines


def _signatures_section(review: FullReview) -> list[str]:
    """The signature check as a Markdown section."""
    report = review.signatures
    lines = ["## Signatures", ""]
    if not report.checked:
        lines.append(
            "No signature blocks found — the contract appears "
            "unsigned. That is the normal state of a draft under "
            "review, so no party is reported as missing a signature."
        )
        lines.append("")
        return lines
    lines.append(
        f"Signature blocks: **{len(report.blocks)}** "
        f"({sum(1 for b in report.blocks if b.signed)} signed)"
    )
    lines.append("")
    for block in report.blocks:
        who = block.party or block.signer or "Unnamed block"
        state = "signed" if block.signed else "blank — not signed"
        detail = f" — signer {block.signer}" if block.signer else ""
        date = f" on {block.date}" if block.date else ""
        lines.append(f"- **{who}** — {state}{detail}{date}")
    lines.append("")
    if report.missing:
        for item in report.missing:
            lines.append(f"- **{item.party}** — {item.reason}.")
        lines.append("")
    else:
        lines.append("Every party has a signed signature block.")
        lines.append("")
    if report.unmatched:
        lines.append(
            "Unmatched blocks (a party or signer the contract's party "
            "list does not contain — reported, not flagged):"
        )
        lines.append("")
        for block in report.unmatched:
            who = block.party or block.signer or "Unnamed block"
            lines.append(f"- **{who}** (line {block.line})")
        lines.append("")
    return lines


def _renewal_section(review: FullReview) -> list[str]:
    """The renewal check as a Markdown section."""
    report = review.renewal
    lines = ["## Renewal", ""]
    kind_labels = {
        "auto": "Automatic renewal",
        "manual": "Renewal by agreement",
        "none": "No renewal",
        "unclear": "Renewal clause unclear",
    }
    lines.append(f"Renewal: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "none" and not report.explicit_no_renewal:
        lines.append("No renewal clause found — the contract does not renew.")
        lines.append("")
        return lines
    if report.explicit_no_renewal:
        lines.append("The contract states it does not renew automatically.")
        lines.append("")
    lines.append(f"- **Initial term:** {report.initial_term or 'Not stated'}")
    lines.append(f"- **Renewal term:** {report.renewal_term or 'Not stated'}")
    notice = (
        f"{report.notice_days} days"
        if report.notice_days is not None
        else "Not stated"
    )
    lines.append(f"- **Opt-out notice window:** {notice}")
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append("No renewal issues — nothing here traps the reader.")
        lines.append("")
    return lines


def _assignment_section(review: FullReview) -> list[str]:
    """The assignment check as a Markdown section."""
    report = review.assignment
    lines = ["## Assignment", ""]
    kind_labels = {
        "free": "Assignment freely permitted",
        "consent": "Assignment requires consent",
        "prohibited": "Assignment prohibited",
        "silent": "No assignment clause",
        "unclear": "Assignment clause unclear",
    }
    lines.append(
        f"Assignment: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No assignment clause found — the contract leaves "
            "assignment to the background law."
        )
        lines.append("")
        return lines
    freely = report.freely_assignable_by
    freely_label = {"either": "Either party", "one": "One party only"}.get(
        freely, "Not stated"
    )
    lines.append(f"- **Freely assignable by:** {freely_label}")
    if report.consent_reasonableness is None:
        lines.append("- **Consent must be reasonable:** Not applicable")
    else:
        lines.append(
            "- **Consent must be reasonable:** "
            + ("Yes" if report.consent_reasonableness else "No — not stated")
        )
    lines.append(
        "- **Affiliate / successor carve-out:** "
        + ("Yes" if report.affiliate_carveout else "No")
    )
    lines.append(
        "- **Change of control counts as assignment:** "
        + ("Yes" if report.change_of_control else "No")
    )
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append("No assignment issues — nothing here traps the reader.")
        lines.append("")
    return lines


def _force_majeure_section(review: FullReview) -> list[str]:
    """The force majeure check as a Markdown section."""
    report = review.force_majeure
    lines = ["## Force majeure", ""]
    kind_labels = {
        "present": "Force majeure clause present",
        "silent": "No force majeure clause",
    }
    lines.append(
        f"Force majeure: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No force majeure clause found — the contract leaves "
            "force majeure to the background law."
        )
        lines.append("")
        return lines
    events = ", ".join(report.events) if report.events else "None stated"
    lines.append(f"- **Events covered:** {events}")
    notice = (
        f"{report.notice_days} days"
        if report.notice_days is not None
        else ("Yes" if report.notice_required else "No")
    )
    lines.append(f"- **Notice required:** {notice}")
    threshold = (
        f"after {report.termination_threshold_days} days"
        if report.termination_threshold_days is not None
        else ("Yes" if report.termination_right else "No")
    )
    lines.append(f"- **Termination right:** {threshold}")
    lines.append(
        "- **Mitigation duty:** " + ("Yes" if report.mitigation_duty else "No")
    )
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append("No force majeure issues — nothing here traps the reader.")
        lines.append("")
    return lines


def _confidentiality_section(review: FullReview) -> list[str]:
    """The confidentiality check as a Markdown section."""
    report = review.confidentiality
    lines = ["## Confidentiality", ""]
    kind_labels = {
        "mutual": "Mutual confidentiality",
        "one_way": "One-way confidentiality",
        "silent": "No confidentiality clause",
        "unclear": "Confidentiality clause unclear",
    }
    lines.append(
        f"Confidentiality: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No confidentiality clause found — the contract leaves "
            "confidentiality to a separate NDA."
        )
        lines.append("")
        return lines
    duration = (
        f"{report.duration_years:g} years"
        if report.duration_years is not None
        else "Not stated"
    )
    lines.append(f"- **Survival period:** {duration}")
    carveouts = (
        ", ".join(report.carveouts) if report.carveouts else "None stated"
    )
    lines.append(f"- **Carve-outs:** {carveouts}")
    lines.append(
        "- **Return or destroy:** "
        + ("Yes" if report.return_or_destroy else "No")
    )
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append("No confidentiality issues — nothing here traps the reader.")
        lines.append("")
    return lines


def _payment_section(review: FullReview) -> list[str]:
    """The payment terms check as a Markdown section."""
    report = review.payment
    lines = ["## Payment terms", ""]
    kind_labels = {
        "present": "Payment clause present",
        "silent": "No payment clause",
    }
    lines.append(
        f"Payment terms: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No payment clause found — the contract states no "
            "payment terms in the body under review."
        )
        lines.append("")
        return lines
    due = (
        f"{report.due_days} days" if report.due_days is not None else "Not stated"
    )
    lines.append(f"- **Payment term:** {due}")
    lines.append(
        f"- **Late-payment interest:** {report.late_interest_rate or 'Not stated'}"
    )
    lines.append("- **Invoicing terms:** " + ("Yes" if report.invoicing else "No"))
    acceptance = (
        f"Yes — deemed acceptance within {report.acceptance_deadline_days} days"
        if report.acceptance_deadline_days is not None
        else ("Yes" if report.acceptance_gated else "No")
    )
    lines.append(f"- **Acceptance-gated:** {acceptance}")
    lines.append(f"- **Currency:** {report.currency or 'Not stated'}")
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append("No payment issues — nothing here traps the reader.")
        lines.append("")
    return lines


def _termination_section(review: FullReview) -> list[str]:
    """The termination check as a Markdown section."""
    report = review.termination
    lines = ["## Termination", ""]
    kind_labels = {
        "present": "Termination clause present",
        "silent": "No termination clause",
    }
    lines.append(
        f"Termination: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No termination clause found — the contract leaves "
            "termination to the background law."
        )
        lines.append("")
        return lines
    convenience = {
        "either": "Either party",
        "one": "One party only",
    }.get(report.convenience, "Not stated")
    lines.append(f"- **Termination for convenience:** {convenience}")
    notice = (
        f"{report.convenience_notice_days} days"
        if report.convenience_notice_days is not None
        else "Not stated"
    )
    lines.append(f"- **Convenience notice period:** {notice}")
    lines.append(
        "- **Termination for cause:** " + ("Yes" if report.cause else "No")
    )
    cure = (
        f"{report.cure_days} days" if report.cure_days is not None else "Not stated"
    )
    lines.append(f"- **Cure period:** {cure}")
    lines.append(
        "- **Immediate termination:** " + ("Yes" if report.immediate else "No")
    )
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append("No termination issues — nothing here traps the reader.")
        lines.append("")
    return lines


def _liability_section(review: FullReview) -> list[str]:
    """The liability check as a Markdown section."""
    report = review.liability
    lines = ["## Liability", ""]
    kind_labels = {
        "capped": "Liability capped",
        "uncapped": "Liability uncapped",
        "silent": "No liability clause",
        "unclear": "Liability clause unclear",
    }
    lines.append(
        f"Liability: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No liability clause found — the contract leaves "
            "liability to the background law."
        )
        lines.append("")
        return lines
    cap = (
        f"{report.cap_months:g} months of fees"
        if report.cap_months is not None
        else "Not stated in months"
    )
    lines.append(f"- **Cap:** {cap}")
    if report.cap_basis:
        lines.append(f"- **Cap basis:** {report.cap_basis}")
    lines.append(
        "- **Consequential damages waived:** "
        + ("Yes" if report.consequential_waiver else "No")
    )
    lines.append(
        "- **One-sided cap:** " + ("Yes" if report.one_sided else "No")
    )
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append("No liability issues — nothing here traps the reader.")
        lines.append("")
    return lines


def _disputes_section(review: FullReview) -> list[str]:
    """The disputes check as a Markdown section."""
    report = review.disputes
    lines = ["## Governing law and disputes", ""]
    kind_labels = {
        "present": "Disputes clause present",
        "silent": "No disputes clause",
    }
    lines.append(
        f"Disputes: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No disputes clause found — the contract leaves "
            "disputes to the background law."
        )
        lines.append("")
        return lines
    lines.append(f"- **Governing law:** {report.governing_law or 'Not stated'}")
    mechanism = {
        "arbitration": "Arbitration",
        "mediation": "Mediation",
        "litigation": "Litigation",
        "unstated": "Not stated",
    }.get(report.mechanism, report.mechanism)
    lines.append(f"- **Mechanism:** {mechanism}")
    lines.append(
        f"- **Arbitration seat:** {report.arbitration_seat or 'Not stated'}"
    )
    rules = (
        ", ".join(report.arbitration_rules)
        if report.arbitration_rules
        else "Not stated"
    )
    lines.append(f"- **Arbitration rules:** {rules}")
    lines.append(
        "- **Jury trial waived:** " + ("Yes" if report.jury_waiver else "No")
    )
    lines.append("")
    if report.issues:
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
    return lines


def _ip_section(review: FullReview) -> list[str]:
    """The IP check as a Markdown section."""
    report = review.ip
    lines = ["## Intellectual property", ""]
    kind_labels = {
        "present": "IP clause present",
        "silent": "No IP clause",
    }
    lines.append(
        f"Intellectual property: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No intellectual property clause found — the contract "
            "leaves IP to the background law."
        )
        lines.append("")
        return lines
    ownership = {
        "client": "Client",
        "provider": "Provider",
        "joint": "Joint",
        "unstated": "Not stated",
    }.get(report.ownership, report.ownership)
    lines.append(f"- **Ownership of work product:** {ownership}")
    licence = {
        "exclusive": "Exclusive",
        "non-exclusive": "Non-exclusive",
        "granted": "Granted (exclusivity not stated)",
        "none": "None granted",
        "not_applicable": "Not applicable (client owns the work)",
    }.get(report.licence, report.licence)
    lines.append(f"- **Licence to client:** {licence}")
    if report.licence not in ("none", "not_applicable"):
        lines.append(
            "- **Licence perpetual:** "
            + ("Yes" if report.licence_perpetual else "No")
        )
        lines.append(
            "- **Licence sublicensable:** "
            + ("Yes" if report.licence_sublicensable else "No")
        )
        lines.append(
            "- **Licence allows modification:** "
            + ("Yes" if report.licence_modify else "No")
        )
    lines.append(
        "- **Background IP carved out:** "
        + ("Yes" if report.background_ip_carveout else "No")
    )
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append(
            "No intellectual property issues — nothing here traps the reader."
        )
        lines.append("")
    return lines


def _indemnity_section(review: FullReview) -> list[str]:
    """The indemnity check as a Markdown section."""
    report = review.indemnity
    lines = ["## Indemnity", ""]
    kind_labels = {
        "present": "Indemnity clause present",
        "silent": "No indemnity clause",
    }
    lines.append(
        f"Indemnity: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No indemnity clause found — the contract leaves "
            "indemnity to the background law."
        )
        lines.append("")
        return lines
    direction = {
        "mutual": "Mutual (each party indemnifies the other)",
        "provider": "One-way (provider indemnifies the client)",
        "client": "One-way (client indemnifies the provider)",
        "unclear": "Not stated",
    }.get(report.direction, report.direction)
    lines.append(f"- **Direction:** {direction}")
    scope_labels = {
        "third_party": "Third-party claims",
        "ip_infringement": "IP infringement",
        "breach": "Breach of the agreement",
        "negligence": "Negligence or wilful misconduct",
    }
    scope = (
        ", ".join(scope_labels.get(item, item) for item in report.scope)
        or "None stated"
    )
    lines.append(f"- **Scope:** {scope}")
    cap = {
        "liability_cap": "Capped at the liability cap",
        "fixed": "Capped at a fixed sum",
        "uncapped": "Uncapped",
        "unstated": "Not stated",
    }.get(report.cap, report.cap)
    lines.append(f"- **Cap:** {cap}")
    lines.append(
        "- **Duty to defend:** " + ("Yes" if report.defense_duty else "No")
    )
    lines.append(
        "- **Notice required:** " + ("Yes" if report.notice_required else "No")
    )
    lines.append(
        "- **Cooperation required:** "
        + ("Yes" if report.cooperation_required else "No")
    )
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append("No indemnity issues — nothing here traps the reader.")
        lines.append("")
    return lines


def _warranty_section(review: FullReview) -> list[str]:
    """The warranty check as a Markdown section."""
    report = review.warranty
    lines = ["## Warranty", ""]
    kind_labels = {
        "present": "Warranty clause present",
        "silent": "No warranty clause",
    }
    lines.append(
        f"Warranty: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No warranty clause found — the contract leaves "
            "warranties to the background law."
        )
        lines.append("")
        return lines
    warrantor = {
        "mutual": "Mutual (each party warrants)",
        "provider": "Provider only",
        "client": "Client only",
        "none": "None stated",
    }.get(report.warrantor, report.warrantor)
    lines.append(f"- **Warrantor:** {warrantor}")
    scope_labels = {
        "professional_services": "Professional and workmanlike services",
        "conformance": "Conformance to the specifications",
        "non_infringement": "Non-infringement",
        "compliance_with_law": "Compliance with applicable law",
        "no_malware": "Free from malware",
        "authority": "Authority to enter into the agreement",
    }
    scope = (
        ", ".join(scope_labels.get(item, item) for item in report.scope)
        or "None stated"
    )
    lines.append(f"- **Express warranties:** {scope}")
    period = (
        f"{report.period_as_written} ({report.period_days} days)"
        if report.period_as_written
        else "Not stated"
    )
    lines.append(f"- **Warranty period:** {period}")
    disclaimer = {
        "all": "All warranties disclaimed (as is)",
        "implied": "Implied warranties disclaimed",
        "none": "None",
    }.get(report.disclaimer, report.disclaimer)
    lines.append(f"- **Disclaimer:** {disclaimer}")
    remedy = {
        "repair_replace_refund": "Repair, replace or re-perform, then refund",
        "repair_replace": "Repair, replace or re-perform",
        "refund": "Refund",
        "unstated": "Not stated",
    }.get(report.remedy, report.remedy)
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
    return lines


def _data_protection_section(review: FullReview) -> list[str]:
    """The data protection check as a Markdown section."""
    report = review.data_protection
    lines = ["## Data protection", ""]
    kind_labels = {
        "present": "Data protection clause present",
        "silent": "No data protection clause",
    }
    lines.append(
        f"Data protection: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No data protection clause found — the contract "
            "does not deal with personal data."
        )
        lines.append("")
        return lines
    roles = {
        "joint_controllers": "Joint controllers",
        "controller_processor": "Client is controller, provider is processor",
        "processor": "Processor (controller not named)",
        "controller": "Controller (processor not named)",
        "unstated": "Not stated",
    }.get(report.roles, report.roles)
    lines.append(f"- **Roles:** {roles}")
    lines.append(
        "- **Documented instructions only:** "
        + ("Yes" if report.instructions_only else "No")
    )
    security_labels = {
        "encryption": "Encryption",
        "access_controls": "Access controls",
        "pseudonymisation": "Pseudonymisation",
        "backups": "Backups",
        "regular_testing": "Regular testing",
    }
    security = (
        ", ".join(
            security_labels.get(item, item)
            for item in report.security_measures
        )
        or "None named"
    )
    lines.append(f"- **Security measures:** {security}")
    subprocessors = {
        "unrestricted": "Unrestricted (no consent needed)",
        "consent_required": "Prior written consent required",
        "notice_objection": "Notice with a right to object",
        "unstated": "Not stated",
    }.get(report.subprocessors, report.subprocessors)
    lines.append(f"- **Sub-processors:** {subprocessors}")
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
    lines.append(
        "- **Audit right:** " + ("Yes" if report.audit_right else "No")
    )
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append(
            "No data protection issues — nothing here traps the reader."
        )
        lines.append("")
    return lines


def _insurance_section(review: FullReview) -> list[str]:
    """The insurance check as a Markdown section."""
    report = review.insurance
    lines = ["## Insurance", ""]
    kind_labels = {
        "present": "Insurance clause present",
        "silent": "No insurance clause",
    }
    lines.append(
        f"Insurance: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No insurance clause found — the contract does "
            "not require any party to carry insurance."
        )
        lines.append("")
        return lines
    coverage_labels = {
        "general_liability": "General liability",
        "professional_liability": "Professional liability",
        "cyber": "Cyber liability",
        "workers_compensation": "Workers' compensation",
        "automobile": "Automobile liability",
        "property": "Property",
    }
    coverage = (
        ", ".join(
            coverage_labels.get(item, item)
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
    cancellation = (
        f"{report.cancellation_notice_days} days"
        if report.cancellation_notice_days is not None
        else "Not stated"
    )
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
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append(
            "No insurance issues — nothing here traps the reader."
        )
        lines.append("")
    return lines


def _notices_section(review: FullReview) -> list[str]:
    """The notices check as a Markdown section."""
    report = review.notices
    lines = ["## Notices", ""]
    kind_labels = {
        "present": "Notices clause present",
        "silent": "No notices clause",
    }
    lines.append(
        f"Notices: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No notices clause found — the contract does "
            "not say how notices under it must be given."
        )
        lines.append("")
        return lines
    method_labels = {
        "personal_delivery": "Personal delivery",
        "courier": "Courier",
        "registered_mail": "Registered mail",
        "post": "Post",
        "email": "Email",
        "fax": "Fax",
        "portal": "Portal",
    }
    methods = (
        ", ".join(
            method_labels.get(item, item) for item in report.methods
        )
        or "None named"
    )
    lines.append(
        "- **Must be in writing:** "
        + ("Yes" if report.writing_required else "No")
    )
    lines.append(
        "- **Oral notices allowed:** "
        + ("Yes" if report.oral_allowed else "No")
    )
    lines.append(f"- **Delivery methods:** {methods}")
    lines.append(
        "- **Notice addresses stated:** "
        + ("Yes" if report.addresses_stated else "No")
    )
    lines.append(
        "- **Deemed receipt rule:** "
        + ("Yes" if report.deemed_receipt else "No")
    )
    lines.append(
        "- **Deemed received when sent:** "
        + ("Yes" if report.deemed_on_sending else "No")
    )
    lines.append(
        "- **Email confirmation:** "
        + ("Yes" if report.email_confirmation else "No")
    )
    lines.append(
        "- **Email notices excluded:** "
        + ("Yes" if report.email_excluded else "No")
    )
    lines.append(
        "- **Address-change mechanism:** "
        + ("Yes" if report.address_change else "No")
    )
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append(
            "No notices issues — nothing here traps the reader."
        )
        lines.append("")
    return lines


def _non_solicitation_section(review: FullReview) -> list[str]:
    """The non-solicitation check as a Markdown section."""
    report = review.non_solicitation
    lines = ["## Non-solicitation", ""]
    kind_labels = {
        "present": "Non-solicitation clause present",
        "silent": "No non-solicitation clause",
    }
    lines.append(
        "Non-solicitation: "
        f"**{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No non-solicitation clause found — the contract "
            "does not restrict either party from soliciting "
            "the other party's people or customers."
        )
        lines.append("")
        return lines
    direction_labels = {
        "mutual": "Mutual",
        "one_way": "One-way",
        "unclear": "Unclear",
    }
    lines.append(
        "- **Direction:** "
        + direction_labels.get(report.direction, report.direction)
    )
    restricted_labels = {
        "employees": "Employees",
        "contractors": "Contractors",
        "customers": "Customers",
        "suppliers": "Suppliers",
    }
    restricted = (
        ", ".join(
            restricted_labels.get(item, item)
            for item in report.restricted
        )
        or "None named"
    )
    lines.append(f"- **Off limits:** {restricted}")
    duration = report.duration_as_written or "Not stated"
    if report.duration_months is not None:
        duration += f" ({report.duration_months} months)"
    lines.append(f"- **Duration:** {duration}")
    lines.append(
        "- **Bars hiring itself:** "
        + ("Yes" if report.covers_hiring else "No")
    )
    lines.append(
        "- **Covers indirect solicitation:** "
        + ("Yes" if report.indirect else "No")
    )
    carve_out_labels = {
        "general_advertising": "General advertising",
        "search_firms": "Search firms",
        "unsolicited": "Unsolicited applications",
        "former_employees": "Former employees",
        "consent": "Prior consent",
    }
    carve_outs = (
        ", ".join(
            carve_out_labels.get(item, item)
            for item in report.carve_outs
        )
        or "None stated"
    )
    lines.append(f"- **Carve-outs:** {carve_outs}")
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append(
            "No non-solicitation issues — nothing here traps "
            "the reader."
        )
        lines.append("")
    return lines


def _audit_rights_section(review: FullReview) -> list[str]:
    """The audit rights check as a Markdown section."""
    report = review.audit_rights
    lines = ["## Audit rights", ""]
    kind_labels = {
        "present": "Audit clause present",
        "silent": "No audit clause",
    }
    lines.append(
        "Audit rights: "
        f"**{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No audit clause found — the contract grants "
            "neither party a right to audit the other's "
            "books or records."
        )
        lines.append("")
        return lines
    scope_labels = {
        "records": "Books and records",
        "systems": "Systems",
        "premises": "Premises",
        "personnel": "Personnel",
        "subcontractors": "Subcontractors",
    }
    scope = (
        ", ".join(scope_labels.get(item, item) for item in report.scope)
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
    cost_labels = {
        "auditing_party": "Auditing party",
        "audited_party": "Audited party",
        "underpayment_shift": "Shifts on underpayment",
        "unstated": "Not stated",
    }
    cost = cost_labels.get(report.cost_bearer, report.cost_bearer)
    if report.underpayment_threshold_percent is not None:
        cost += f" (threshold {report.underpayment_threshold_percent:g}%)"
    lines.append(f"- **Audit cost borne by:** {cost}")
    lines.append(
        "- **Lookback:** " + (report.lookback_as_written or "Not stated")
    )
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append(
            "No audit rights issues — nothing here traps the reader."
        )
        lines.append("")
    return lines



def _service_levels_section(review: FullReview) -> list[str]:
    """The service levels check as a Markdown section."""
    report = review.service_levels
    lines = ["## Service levels", ""]
    kind_labels = {
        "present": "Service level clause present",
        "silent": "No service level clause",
    }
    lines.append(
        "Service levels: "
        f"**{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No service level clause found — the contract "
            "promises no availability and no service level."
        )
        lines.append("")
        return lines
    availability = report.availability_as_written or "Not stated"
    if report.target_only:
        availability += " (target only)"
    lines.append(f"- **Availability commitment:** {availability}")
    period_labels = {
        "monthly": "Monthly",
        "quarterly": "Quarterly",
        "annual": "Annual",
        "unstated": "Not stated",
    }
    lines.append(
        "- **Measurement period:** "
        + period_labels.get(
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
    exclusion_labels = {
        "scheduled_maintenance": "Scheduled maintenance",
        "emergency_maintenance": "Emergency maintenance",
        "force_majeure": "Force majeure",
        "customer_caused": "Customer-caused",
        "third_party": "Third-party services",
    }
    exclusions = (
        ", ".join(
            exclusion_labels.get(item, item) for item in report.exclusions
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
    return lines


def _subcontracting_section(review: FullReview) -> list[str]:
    """The subcontracting check as a Markdown section."""
    report = review.subcontracting
    lines = ["## Subcontracting", ""]
    kind_labels = {
        "present": "Subcontracting clause present",
        "silent": "No subcontracting clause",
    }
    lines.append(
        "Subcontracting: "
        f"**{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No subcontracting clause found — the contract "
            "never says who else may do the work."
        )
        lines.append("")
        return lines
    permission_labels = {
        "prohibited": "Prohibited",
        "consent_required": "Prior consent required",
        "notice_only": "Notice only",
        "unrestricted": "Unrestricted (no consent needed)",
        "unstated": "Not stated",
    }
    lines.append(
        "- **Permission:** "
        + permission_labels.get(report.permission, report.permission)
    )
    lines.append(
        "- **Notice period:** " + (report.notice_as_written or "Not stated")
    )
    lines.append(
        "- **Approved list only:** "
        + ("Yes" if report.approved_list else "No")
    )
    lines.append(
        "- **Objection right:** "
        + ("Yes" if report.objection_right else "No")
    )
    lines.append(
        "- **Flow-down of obligations:** "
        + ("Yes" if report.flow_down else "No")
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
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append(
            "No subcontracting issues — nothing here traps the reader."
        )
        lines.append("")
    return lines



def _exit_assistance_section(review: FullReview) -> list[str]:
    """The exit assistance check as a Markdown section."""
    report = review.exit_assistance
    lines = ["## Exit assistance", ""]
    kind_labels = {
        "present": "Exit assistance clause present",
        "silent": "No exit assistance clause",
    }
    lines.append(
        "Exit assistance: "
        f"**{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No exit assistance clause found — the contract "
            "never says what help the customer gets leaving."
        )
        lines.append("")
        return lines
    fees_labels = {
        "included": "Included in the fees",
        "stated": "Stated in the clause",
        "premium": "Premium or then-current rates",
        "unstated": "Not stated",
    }
    lines.append(
        "- **Assistance offered:** "
        + ("Yes" if report.assistance_offered else "No")
    )
    lines.append(
        "- **Assistance period:** "
        + (report.period_as_written or "Not stated")
    )
    lines.append("- **Fees:** " + fees_labels.get(report.fees, report.fees))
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
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append(
            "No exit assistance issues — nothing here traps the reader."
        )
        lines.append("")
    return lines

def _publicity_section(review: FullReview) -> list[str]:
    """The publicity check as a Markdown section."""
    report = review.publicity
    lines = ["## Publicity", ""]
    kind_labels = {
        "present": "Publicity clause present",
        "silent": "No publicity clause",
    }
    lines.append(
        "Publicity: " f"**{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No publicity clause found — the contract "
            "never says whether either party may use the "
            "other's name or logo in marketing."
        )
        lines.append("")
        return lines
    permission_labels = {
        "consent_required": "Prior consent required",
        "without_consent": "Use allowed without consent",
        "prohibited": "Publicity use prohibited",
        "unstated": "Not stated",
    }
    lines.append(
        "- **Permission:** "
        + permission_labels.get(report.permission, report.permission)
    )
    lines.append(
        "- **Covered uses:** "
        + (", ".join(report.covered_uses) if report.covered_uses else "Not stated")
    )
    lines.append(
        "- **Prior approval of materials:** "
        + ("Yes" if report.approval_required else "No")
    )
    lines.append(
        "- **Consent may be withdrawn:** "
        + ("Yes" if report.revocation_right else "No")
    )
    lines.append(
        "- **Removal duty:** " + ("Yes" if report.removal_duty else "No")
    )
    lines.append(
        "- **Removal period:** "
        + (report.removal_period_as_written or "Not stated")
    )
    lines.append(
        "- **Deemed consent:** " + ("Yes" if report.deemed_consent else "No")
    )
    lines.append(
        "- **Deemed approval:** " + ("Yes" if report.deemed_approval else "No")
    )
    lines.append(
        "- **Use survives termination:** "
        + ("Yes" if report.survives_termination else "No")
    )
    lines.append(
        "- **Endorsement may be implied:** "
        + ("Yes" if report.endorsement_allowed else "No")
    )
    lines.append("- **One-sided:** " + ("Yes" if report.one_sided else "No"))
    lines.append(
        "- **May disclose the deal:** "
        + ("Yes" if report.disclosure_allowed else "No")
    )
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append("No publicity issues — nothing here traps the reader.")
        lines.append("")
    return lines


def _general_provisions_section(review: FullReview) -> list[str]:
    """The general provisions check as a Markdown section."""
    report = review.general_provisions
    lines = ["## General Provisions", ""]
    kind_labels = {
        "present": "General provisions present",
        "silent": "No general provisions",
    }
    lines.append(
        "General provisions: "
        f"**{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No general provisions found — the contract "
            "carries no entire-agreement, severability, "
            "waiver, amendment or counterparts wording."
        )
        lines.append("")
        return lines
    lines.append(
        "- **Provisions present:** "
        + (", ".join(report.provisions) if report.provisions else "None")
    )
    lines.append(
        "- **Entire agreement:** "
        + ("Yes" if report.entire_agreement else "No")
    )
    lines.append(
        "- **Severability:** " + ("Yes" if report.severability else "No")
    )
    lines.append(
        "- **Court may rewrite a provision:** "
        + ("Yes" if report.severability_reformation else "No")
    )
    lines.append(
        "- **No-waiver protection:** "
        + ("Yes" if report.no_waiver else "No")
    )
    lines.append(
        "- **Amendment must be in signed writing:** "
        + ("Yes" if report.written_amendment_required else "No")
    )
    lines.append(
        "- **Oral amendment allowed:** "
        + ("Yes" if report.oral_amendment_allowed else "No")
    )
    lines.append(
        "- **Unilateral amendment:** "
        + ("Yes" if report.unilateral_amendment else "No")
    )
    lines.append(
        "- **Counterparts:** " + ("Yes" if report.counterparts else "No")
    )
    lines.append(
        "- **Electronic signatures count:** "
        + ("Yes" if report.electronic_signatures else "No")
    )
    lines.append(
        "- **Electronic signatures rejected:** "
        + ("Yes" if report.electronic_signatures_rejected else "No")
    )
    tpb_labels = {
        "none": "None — outsiders may not enforce",
        "granted": "Granted — outsiders may enforce",
        "unstated": "Not stated",
    }
    lines.append(
        "- **Third-party beneficiaries:** "
        + tpb_labels.get(
            report.third_party_beneficiaries,
            report.third_party_beneficiaries,
        )
    )
    lines.append(
        "- **Headings for convenience only:** "
        + ("Yes" if report.headings_for_convenience else "No")
    )
    lines.append(
        "- **Headings part of the agreement:** "
        + ("Yes" if report.headings_part_of_agreement else "No")
    )
    construction_labels = {
        "neutral": "Neutral — not against the drafter",
        "against_one_party": "Against one named party",
        "unstated": "Not stated",
    }
    lines.append(
        "- **Construction:** "
        + construction_labels.get(report.construction, report.construction)
    )
    lines.append(
        "- **Remedies cumulative:** "
        + ("Yes" if report.cumulative_remedies else "No")
    )
    lines.append(
        "- **Remedies exclusive:** "
        + ("Yes" if report.exclusive_remedies else "No")
    )
    lines.append(
        "- **Order of precedence:** "
        + ("Yes" if report.order_of_precedence else "No")
    )
    lines.append(
        "- **Provider terms prevail:** "
        + ("Yes" if report.provider_terms_prevail else "No")
    )
    lines.append("")
    if report.issues:
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append(
            "No general-provisions issues — nothing here "
            "traps the reader."
        )
        lines.append("")
    return lines



def _change_control_section(review: FullReview) -> list[str]:
    """The change control check as a Markdown section."""
    report = review.change_control
    lines = ["## Change Control", ""]
    kind_labels = {
        "present": "Change control present",
        "silent": "No change control",
    }
    lines.append(
        "Change control: "
        f"**{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No change control clause found — the contract "
            "carries no change request, change order or "
            "change control wording."
        )
        lines.append("")
        return lines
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
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append(
            "No change-control issues — nothing here "
            "traps the reader."
        )
        lines.append("")
    return lines



def _compliance_section(review: FullReview) -> list[str]:
    """The compliance check as a Markdown section."""
    report = review.compliance
    lines = ["## Compliance", ""]
    kind_labels = {
        "present": "Compliance present",
        "silent": "No compliance",
    }
    lines.append(
        "Compliance: "
        f"**{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No compliance clause found — the contract "
            "carries no compliance-with-laws, anti-bribery, "
            "sanctions or modern-slavery wording."
        )
        lines.append("")
        return lines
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
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append(
            "No compliance issues — nothing here "
            "traps the reader."
        )
        lines.append("")
    return lines


def _pii_section(review: FullReview) -> list[str]:
    """The PII findings as a Markdown section (values masked)."""
    lines = ["## Personal data", ""]
    if not review.pii:
        lines.append("No personal data found in the contract text.")
        lines.append("")
        return lines
    lines.append(
        f"Personal data found: **{len(review.pii)}** — run "
        "`redact` for a safe copy before sharing this contract."
    )
    lines.append("")
    for finding in review.pii:
        lines.append(
            f"- **{finding.kind}** in clause {finding.clause_index}: "
            f"{finding.clause_heading} "
            f"(masked as `{finding.placeholder}`)"
        )
    lines.append("")
    return lines


def _categories_section(review: FullReview) -> list[str]:
    """Clauses and findings per category, as a Markdown section.

    The risk report has this breakdown; the full review dropped it.
    It answers the "where is the risk concentrated?" question — a
    contract with all its findings in termination reads very
    differently from one spread across every category.
    """
    lines = ["## Clauses by category", ""]
    breakdown = review.review.category_breakdown
    if not breakdown:
        lines.append("No clauses classified.")
        lines.append("")
        return lines
    findings_by_category: dict[str, int] = {}
    for finding in review.review.findings:
        key = finding.category
        findings_by_category[key] = findings_by_category.get(key, 0) + 1
    lines.append("| Category | Clauses | Findings |")
    lines.append("| -------- | ------- | -------- |")
    for category in sorted(breakdown, key=lambda c: -breakdown[c]):
        lines.append(
            f"| {category} | {breakdown[category]} | "
            f"{findings_by_category.get(category, 0)} |"
        )
    lines.append("")
    return lines


def render_full_review_markdown(review: FullReview) -> str:
    """Render *review* as one Markdown report, all checks in order.

    Header and verdict first, then the executive summary, then the
    open-issues checklist, then one section per check. A contract with
    no findings in a section says so explicitly instead of skipping
    the section — silence would look like the check never ran.
    """
    summary = review.summary
    lines = [
        f"# Full Review: {Path(review.source).name if review.source else 'contract'}",
        "",
        f"Source: `{review.source}`" if review.source else "Source: (text)",
        "",
        f"**Verdict: {review.verdict}** — {review.open_issues} open issue(s)",
        "",
        f"Risk score: **{review.review.risk_score} "
        f"({review.review.risk_band})** across "
        f"{review.review.clauses_reviewed} clauses",
        "",
        "## At a glance",
        "",
        f"- **Parties:** {', '.join(summary.parties) if summary.parties else 'Not stated'}",
        f"- **Contract type:** {review.contract_type.label}"
        f" ({review.contract_type.confidence} confidence)"
        if review.contract_type.known
        else "- **Contract type:** Unknown",
        f"- **Effective date:** {_value(summary.effective_date)}",
        f"- **Term:** {_value(summary.term)}",
        f"- **Payment terms:** {_value(summary.payment_terms)}",
        f"- **Liability cap:** {_value(summary.liability_cap)}",
        f"- **Governing law:** {_value(summary.governing_law)}",
        "",
    ]
    lines.extend(_checklist(review))
    lines.extend(_risk_section(review))
    lines.extend(_categories_section(review))
    lines.extend(_obligations_section(review))
    lines.extend(_defined_terms_section(review))
    lines.extend(_xrefs_section(review))
    lines.extend(_conflicts_section(review))
    lines.extend(_missing_section(review))
    lines.extend(_signatures_section(review))
    lines.extend(_renewal_section(review))
    lines.extend(_assignment_section(review))
    lines.extend(_force_majeure_section(review))
    lines.extend(_confidentiality_section(review))
    lines.extend(_payment_section(review))
    lines.extend(_termination_section(review))
    lines.extend(_liability_section(review))
    lines.extend(_disputes_section(review))
    lines.extend(_ip_section(review))
    lines.extend(_indemnity_section(review))
    lines.extend(_warranty_section(review))
    lines.extend(_data_protection_section(review))
    lines.extend(_insurance_section(review))
    lines.extend(_notices_section(review))
    lines.extend(_non_solicitation_section(review))
    lines.extend(_audit_rights_section(review))
    lines.extend(_service_levels_section(review))
    lines.extend(_subcontracting_section(review))
    lines.extend(_exit_assistance_section(review))
    lines.extend(_publicity_section(review))
    lines.extend(_general_provisions_section(review))
    lines.extend(_change_control_section(review))
    lines.extend(_compliance_section(review))
    lines.extend(_pii_section(review))
    lines.append(_DISCLAIMER)
    lines.append("")
    return "\n".join(lines)

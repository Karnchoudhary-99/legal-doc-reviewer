"""Command-line interface: ``legal-doc-reviewer review <file>``.

Exit codes: 0 = review done (and, with ``--fail-on``, no finding at or
above the threshold); 1 = ``--fail-on`` tripped; 2 = usage / input error.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .assignment import (
    check_assignment,
    render_assignment_json,
    render_assignment_markdown,
)
from .audit_rights import (
    check_audit_rights,
    render_audit_rights_json,
    render_audit_rights_markdown,
)
from .batch import review_directory
from .clauses import split_clauses
from .custom_rules import CustomRuleError, load_custom_rules
from .data_protection import (
    check_data_protection,
    render_data_protection_json,
    render_data_protection_markdown,
)
from .config import ConfigError, load_config
from .conflicts import (
    check_conflicts,
    render_conflicts_json,
    render_conflicts_markdown,
)
from .confidentiality import (
    check_confidentiality,
    render_confidentiality_json,
    render_confidentiality_markdown,
)
from .contract_type import ContractType, from_slug
from .eval import evaluate, render_markdown as render_eval_markdown
from .definitions import (
    check_defined_terms,
    render_definitions_json,
    render_definitions_markdown,
)
from .diff import diff_documents, render_diff_json, render_diff_markdown
from .disputes import (
    check_disputes,
    render_disputes_json,
    render_disputes_markdown,
)
from .fixes import (
    apply_fixes,
    render_fix_json,
    render_fix_markdown,
)
from .force_majeure import (
    check_force_majeure,
    render_force_majeure_json,
    render_force_majeure_markdown,
)
from .full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)
from .ical import render_calendar
from .indemnity import (
    check_indemnity,
    render_indemnity_json,
    render_indemnity_markdown,
)
from .ingest import UnsupportedFormatError, load_text
from .insurance import (
    check_insurance,
    render_insurance_json,
    render_insurance_markdown,
)
from .ip import check_ip, render_ip_json, render_ip_markdown
from .liability import (
    check_liability,
    render_liability_json,
    render_liability_markdown,
)
from .missing import (
    check_missing_clauses,
    render_missing_json,
    render_missing_markdown,
)
from .non_solicitation import (
    check_non_solicitation,
    render_non_solicitation_json,
    render_non_solicitation_markdown,
)
from .notices import (
    check_notices,
    render_notices_json,
    render_notices_markdown,
)
from .obligations import (
    extract_obligations,
    render_obligations_json,
    render_obligations_markdown,
)
from .payment import (
    check_payment,
    render_payment_json,
    render_payment_markdown,
)
from .pii import redact_text, render_pii_json, render_pii_markdown
from .renewal import (
    check_renewal,
    render_renewal_json,
    render_renewal_markdown,
)
from .report import filter_findings, render_html, render_json, render_markdown
from .rules import RULES, SEVERITY_ORDER
from .service_levels import (
    check_service_levels,
    render_service_levels_json,
    render_service_levels_markdown,
)
from .scoring import DocumentReview, review_document
from .signatures import (
    check_signatures,
    render_signatures_json,
    render_signatures_markdown,
)
from .subcontracting import (
    check_subcontracting,
    render_subcontracting_json,
    render_subcontracting_markdown,
)
from .exit_assistance import (
    check_exit_assistance,
    render_exit_assistance_json,
    render_exit_assistance_markdown,
)
from .publicity import (
    check_publicity,
    render_publicity_json,
    render_publicity_markdown,
)
from .general_provisions import (
    check_general_provisions,
    render_general_provisions_json,
    render_general_provisions_markdown,
)
from .change_control import (
    check_change_control,
    render_change_control_json,
    render_change_control_markdown,
)
from .compliance import (
    check_compliance,
    render_compliance_json,
    render_compliance_markdown,
)
from .summary import (
    render_summary_json,
    render_summary_markdown,
    summarize_document,
)
from .termination import (
    check_termination,
    render_termination_json,
    render_termination_markdown,
)
from .warranty import (
    check_warranty,
    render_warranty_json,
    render_warranty_markdown,
)
from .xrefs import (
    check_cross_references,
    render_xrefs_json,
    render_xrefs_markdown,
)

_SEVERITY_MARK = {"high": "!!", "medium": " !", "low": "  "}
_SEVERITY_CHOICES = ("high", "medium", "low")


def _write_report(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def _load_rules(rules_path: Path | None) -> list | None:
    """Built-in rules plus the custom rules in *rules_path* (if given)."""
    if rules_path is None:
        return None
    return [*RULES, *load_custom_rules(rules_path)]


def _fail_on_tripped(review: DocumentReview, fail_on: str | None) -> bool:
    """True when *review* has a finding at or above the ``--fail-on`` level."""
    if fail_on is None:
        return False
    threshold = SEVERITY_ORDER[fail_on]
    return any(SEVERITY_ORDER[f.severity] <= threshold for f in review.findings)


def _cmd_fix(
    path: Path,
    output: Path | None,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
    rules: list | None = None,
    fail_on: str | None = None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = apply_fixes(text, rules=rules)
    if output is None:
        output = path.with_name(f"{path.stem}.fixed.txt")

    def note(message: str) -> None:
        # In --json mode stdout must stay parseable JSON; status notes
        # go to stderr instead.
        print(message, file=sys.stderr if as_json else sys.stdout)

    if as_json:
        print(render_fix_json(result, path))
    else:
        print(
            f"{path}: {len(result.before.findings)} finding(s) -> "
            f"{len(result.after.findings)}, risk "
            f"{result.before.risk_score} ({result.before.risk_band}) -> "
            f"{result.after.risk_score} ({result.after.risk_band})"
        )
        for fix in result.applied:
            heading = fix.clause_heading or f"Clause {fix.clause_index}"
            print(
                f"  [fixed] {fix.severity.upper()} — {fix.title} "
                f"(clause {fix.clause_index}: {heading})"
            )
        for fix in result.skipped:
            heading = fix.clause_heading or f"Clause {fix.clause_index}"
            print(
                f"  [manual] {fix.title} "
                f"(clause {fix.clause_index}: {heading}): {fix.reason}"
            )
        if result.new_findings:
            print("  warning: a fix introduced new finding(s):")
            for finding in result.new_findings:
                heading = finding.clause_heading or f"Clause {finding.clause_index}"
                print(
                    f"    [+] {finding.severity.upper()} — {finding.title} "
                    f"(clause {finding.clause_index}: {heading})"
                )
        if not result.applied and not result.skipped:
            print("  No risky clauses found — nothing to fix.")
    _write_report(output, result.revised_text)
    note(f"  revised draft written: {output}")
    if report_md is not None:
        _write_report(report_md, render_fix_markdown(result, path))
        note(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_fix_json(result, path))
        note(f"  report written: {report_json}")
    if fail_on is None:
        return 0
    threshold = SEVERITY_ORDER[fail_on]
    return (
        1
        if any(
            SEVERITY_ORDER[f.severity] <= threshold for f in result.after.findings
        )
        else 0
    )


def _cmd_redact(
    path: Path,
    output: Path | None,
    as_json: bool,
    report_md: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    redacted, findings = redact_text(text)
    if output is None:
        output = path.with_name(f"{path.stem}.redacted.txt")

    def note(message: str) -> None:
        # In --json mode stdout must stay parseable JSON; status notes
        # go to stderr instead.
        print(message, file=sys.stderr if as_json else sys.stdout)

    if as_json:
        print(render_pii_json(findings, path))
    else:
        print(f"{path}: {len(findings)} personal-data item(s) found")
        by_kind: dict[str, int] = {}
        for finding in findings:
            by_kind[finding.kind] = by_kind.get(finding.kind, 0) + 1
        for kind, count in sorted(by_kind.items()):
            print(f"  {count} {kind}")
        if not findings:
            print("  Nothing to redact.")
    _write_report(output, redacted)
    note(f"  redacted copy written: {output}")
    if report_md is not None:
        _write_report(report_md, render_pii_markdown(findings, path))
        note(f"  report written: {report_md}")
    return 0


def _cmd_obligations(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
    calendar: Path | None = None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    obligations = extract_obligations(text)

    if as_json:
        print(render_obligations_json(obligations, path))
    else:
        print(f"{path}: {len(obligations)} obligation(s)")
        for item in obligations:
            if item.date is not None:
                due = item.date
            elif item.days is not None:
                due = f"within {item.days} days"
            elif item.recurring is not None:
                due = item.recurring
            else:
                due = "no deadline"
            heading = item.clause_heading or f"Clause {item.clause_index}"
            print(f"  [{due}] {item.actor} (clause {item.clause_index}: "
                  f"{heading})")
            print(f"      {item.action}")
        if not obligations:
            print("  No obligations found.")
    if report_md is not None:
        _write_report(
            report_md, render_obligations_markdown(obligations, path)
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_obligations_json(obligations, path))
        print(f"  report written: {report_json}")
    if calendar is not None:
        _write_report(calendar, render_calendar(obligations, path))
        print(f"  calendar written: {calendar}")
    return 0


_CONTRACT_TYPE_CHOICES = ("nda", "msa", "services", "employment", "lease", "saas")


def _add_config_argument(parser) -> None:
    """Add the shared ``--config`` flag to a subcommand parser."""
    parser.add_argument(
        "--config", type=Path, default=None, metavar="PATH",
        help="Load defaults from a config file (default: discover "
        ".legal-doc-reviewer.toml or [tool.legal-doc-reviewer] in "
        "pyproject.toml). Flags on the command line win.",
    )


def _contract_type_override(slug: str | None) -> ContractType | None:
    """The user's ``--contract-type`` choice as a ContractType, or None."""
    if slug is None:
        return None
    return from_slug(slug)


def _cmd_summarize(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
    rules: list | None = None,
    contract_type: ContractType | None = None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    summary = summarize_document(text, rules=rules, contract_type=contract_type)

    if as_json:
        print(render_summary_json(summary))
    else:
        print(render_summary_markdown(summary), end="")
    if report_md is not None:
        _write_report(report_md, render_summary_markdown(summary))
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_summary_json(summary))
        print(f"  report written: {report_json}")
    return 0


def _cmd_defined_terms(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_defined_terms(text)

    if as_json:
        print(render_definitions_json(report))
    else:
        print(render_definitions_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_definitions_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_definitions_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_xrefs(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_cross_references(text)

    if as_json:
        print(render_xrefs_json(report))
    else:
        print(render_xrefs_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_xrefs_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_xrefs_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_conflicts(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_conflicts(text)

    if as_json:
        print(render_conflicts_json(report))
    else:
        print(render_conflicts_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_conflicts_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_conflicts_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_signatures(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    parties = tuple(summarize_document(text).parties)
    report = check_signatures(text, parties=parties)

    if as_json:
        print(render_signatures_json(report))
    else:
        print(render_signatures_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_signatures_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_signatures_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_assignment(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_assignment(text)

    if as_json:
        print(render_assignment_json(report))
    else:
        print(render_assignment_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_assignment_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_assignment_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_renewal(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_renewal(text)

    if as_json:
        print(render_renewal_json(report))
    else:
        print(render_renewal_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_renewal_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_renewal_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_force_majeure(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_force_majeure(text)

    if as_json:
        print(render_force_majeure_json(report))
    else:
        print(render_force_majeure_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_force_majeure_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_force_majeure_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_confidentiality(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_confidentiality(text)

    if as_json:
        print(render_confidentiality_json(report))
    else:
        print(render_confidentiality_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_confidentiality_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_confidentiality_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_payment(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_payment(text)

    if as_json:
        print(render_payment_json(report))
    else:
        print(render_payment_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_payment_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_payment_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_termination(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_termination(text)

    if as_json:
        print(render_termination_json(report))
    else:
        print(render_termination_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_termination_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_termination_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_liability(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_liability(text)

    if as_json:
        print(render_liability_json(report))
    else:
        print(render_liability_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_liability_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_liability_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_disputes(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_disputes(text)

    if as_json:
        print(render_disputes_json(report))
    else:
        print(render_disputes_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_disputes_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_disputes_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_indemnity(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_indemnity(text)

    if as_json:
        print(render_indemnity_json(report))
    else:
        print(render_indemnity_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_indemnity_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_indemnity_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_warranty(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_warranty(text)

    if as_json:
        print(render_warranty_json(report))
    else:
        print(render_warranty_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_warranty_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_warranty_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_data_protection(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_data_protection(text)

    if as_json:
        print(render_data_protection_json(report))
    else:
        print(render_data_protection_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_data_protection_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_data_protection_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_insurance(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_insurance(text)

    if as_json:
        print(render_insurance_json(report))
    else:
        print(render_insurance_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_insurance_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_insurance_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_notices(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_notices(text)

    if as_json:
        print(render_notices_json(report))
    else:
        print(render_notices_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_notices_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_notices_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_non_solicitation(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_non_solicitation(text)

    if as_json:
        print(render_non_solicitation_json(report))
    else:
        print(render_non_solicitation_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_non_solicitation_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_non_solicitation_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_audit_rights(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_audit_rights(text)

    if as_json:
        print(render_audit_rights_json(report))
    else:
        print(render_audit_rights_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_audit_rights_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_audit_rights_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_service_levels(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_service_levels(text)

    if as_json:
        print(render_service_levels_json(report))
    else:
        print(render_service_levels_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_service_levels_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_service_levels_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_subcontracting(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_subcontracting(text)

    if as_json:
        print(render_subcontracting_json(report))
    else:
        print(render_subcontracting_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_subcontracting_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_subcontracting_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_exit_assistance(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_exit_assistance(text)

    if as_json:
        print(render_exit_assistance_json(report))
    else:
        print(render_exit_assistance_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_exit_assistance_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_exit_assistance_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_publicity(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_publicity(text)

    if as_json:
        print(render_publicity_json(report))
    else:
        print(render_publicity_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_publicity_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_publicity_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_general_provisions(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_general_provisions(text)

    if as_json:
        print(render_general_provisions_json(report))
    else:
        print(
            render_general_provisions_markdown(report, str(path)),
            end="",
        )
    if report_md is not None:
        _write_report(
            report_md,
            render_general_provisions_markdown(report, str(path)),
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(
            report_json, render_general_provisions_json(report)
        )
        print(f"  report written: {report_json}")
    return 0


def _cmd_change_control(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_change_control(text)

    if as_json:
        print(render_change_control_json(report))
    else:
        print(
            render_change_control_markdown(report, str(path)),
            end="",
        )
    if report_md is not None:
        _write_report(
            report_md,
            render_change_control_markdown(report, str(path)),
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(
            report_json, render_change_control_json(report)
        )
        print(f"  report written: {report_json}")
    return 0


def _cmd_compliance(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_compliance(text)

    if as_json:
        print(render_compliance_json(report))
    else:
        print(
            render_compliance_markdown(report, str(path)),
            end="",
        )
    if report_md is not None:
        _write_report(
            report_md,
            render_compliance_markdown(report, str(path)),
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(
            report_json, render_compliance_json(report)
        )
        print(f"  report written: {report_json}")
    return 0


def _cmd_ip(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_ip(text)

    if as_json:
        print(render_ip_json(report))
    else:
        print(render_ip_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_ip_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_ip_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_missing_clauses(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
    contract_type: ContractType | None = None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = check_missing_clauses(text, contract_type=contract_type)

    if as_json:
        print(render_missing_json(report))
    else:
        print(render_missing_markdown(report, str(path)), end="")
    if report_md is not None:
        _write_report(
            report_md, render_missing_markdown(report, str(path))
        )
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_missing_json(report))
        print(f"  report written: {report_json}")
    return 0


def _cmd_full_review(
    path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
    report_html: Path | None,
    rules: list | None = None,
    fail_on: str | None = None,
    contract_type: ContractType | None = None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    full = run_full_review(
        text, source=str(path), rules=rules, contract_type=contract_type
    )

    if as_json:
        print(render_full_review_json(full))
    else:
        print(render_full_review_markdown(full), end="")
    if report_md is not None:
        _write_report(report_md, render_full_review_markdown(full))
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_full_review_json(full))
        print(f"  report written: {report_json}")
    if report_html is not None:
        _write_report(report_html, render_full_review_html(full))
        print(f"  report written: {report_html}")
    return 1 if _fail_on_tripped(full.review, fail_on) else 0


def _cmd_diff(
    old_path: Path,
    new_path: Path,
    as_json: bool,
    report_md: Path | None,
    report_json: Path | None,
    rules: list | None = None,
    fail_on: str | None = None,
) -> int:
    try:
        old_text = load_text(old_path)
        new_text = load_text(new_path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    diff = diff_documents(old_text, new_text, rules=rules)

    if as_json:
        print(render_diff_json(diff, old_path, new_path))
    else:
        print(
            f"{old_path} -> {new_path}: "
            f"{diff.old_review.clauses_reviewed} clause(s) -> "
            f"{diff.new_review.clauses_reviewed} clause(s), "
            f"risk {diff.old_review.risk_score} "
            f"({diff.old_review.risk_band}) -> "
            f"{diff.new_review.risk_score} "
            f"({diff.new_review.risk_band}), "
            f"change {diff.risk_change:+d}"
        )
        if diff.counts:
            summary = ", ".join(
                f"{n} {kind}" for kind, n in sorted(diff.counts.items())
            )
            print(f"  clauses: {summary}")
        for entry in diff.entries:
            heading = entry.heading or "(preamble)"
            old_no = str(entry.old_index) if entry.old_index is not None else "-"
            new_no = str(entry.new_index) if entry.new_index is not None else "-"
            print(f"  [{entry.kind:^9}] {old_no:>2} -> {new_no:<2} {heading}")
        if diff.findings_added:
            print("  new risks:")
            for finding in diff.findings_added:
                heading = finding.clause_heading or f"Clause {finding.clause_index}"
                print(
                    f"    [+] {finding.severity.upper()} — {finding.title} "
                    f"(clause {finding.clause_index}: {heading})"
                )
        if diff.findings_removed:
            print("  risks resolved:")
            for finding in diff.findings_removed:
                heading = finding.clause_heading or f"Clause {finding.clause_index}"
                print(
                    f"    [-] {finding.severity.upper()} — {finding.title} "
                    f"(clause {finding.clause_index}: {heading})"
                )
        if not diff.findings_added and not diff.findings_removed:
            print("  No findings appeared or disappeared.")
    if report_md is not None:
        _write_report(report_md, render_diff_markdown(diff, old_path, new_path))
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_diff_json(diff, old_path, new_path))
        print(f"  report written: {report_json}")
    if fail_on is None:
        return 0
    threshold = SEVERITY_ORDER[fail_on]
    return (
        1
        if any(
            SEVERITY_ORDER[f.severity] <= threshold for f in diff.findings_added
        )
        else 0
    )


def _emit_reports(
    review: DocumentReview,
    source: Path,
    report_md: Path | None,
    report_json: Path | None,
    report_html: Path | None = None,
) -> None:
    """Write the requested report files (Markdown, JSON and/or HTML)."""
    if report_md is not None:
        _write_report(report_md, render_markdown(review, source))
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, render_json(review, source))
        print(f"  report written: {report_json}")
    if report_html is not None:
        _write_report(report_html, render_html(review, source))
        print(f"  report written: {report_html}")


def _print_findings(review: DocumentReview, text: str, show_clauses: bool) -> None:
    if show_clauses:
        for i, (heading, body) in enumerate(split_clauses(text), 1):
            title = heading or f"Clause {i}"
            preview = body if len(body) <= 120 else body[:117] + "..."
            print(f"  {i}. {title}\n     {preview}")
    for finding in review.findings:
        mark = _SEVERITY_MARK[finding.severity]
        heading = finding.clause_heading or f"Clause {finding.clause_index}"
        print(f"\n[{mark}] {finding.severity.upper()} — {finding.title} "
              f"(clause {finding.clause_index}: {heading})")
        print(f"    matched: {finding.excerpt!r}")
        print(f"    why: {finding.explanation}")
        print(f"    fix: {finding.suggestion}")
    if not review.findings:
        print("  No risky clauses found. (This is a pattern check, not "
              "legal advice.)")


def _cmd_evaluate(min_f1: float, report_md: Path | None) -> int:
    report = evaluate()
    text = render_eval_markdown(report)
    print(text)
    if report_md is not None:
        _write_report(report_md, text)
        print(f"  report written: {report_md}")
    if report.f1 < min_f1:
        print(
            f"error: golden-set F1 {report.f1:.3f} is below the "
            f"{min_f1:.3f} threshold",
            file=sys.stderr,
        )
        return 1
    return 0


def _cmd_review(
    path: Path,
    show_clauses: bool,
    as_json: bool,
    min_severity: str | None,
    fail_on: str | None,
    report_md: Path | None,
    report_json: Path | None,
    rules: list | None = None,
    report_html: Path | None = None,
) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    review = review_document(text, rules=rules)
    if min_severity is not None:
        review = filter_findings(review, min_severity)

    if as_json:
        print(render_json(review, path))
    else:
        print(f"{path}: {review.clauses_reviewed} clause(s), "
              f"{len(review.findings)} finding(s), "
              f"risk {review.risk_score} ({review.risk_band})")
        if review.counts:
            summary = ", ".join(
                f"{n} {sev}" for sev, n in sorted(review.counts.items())
            )
            print(f"  severity: {summary}")
        if review.category_breakdown:
            breakdown = ", ".join(
                f"{n} {cat}"
                for cat, n in sorted(
                    review.category_breakdown.items(), key=lambda kv: -kv[1]
                )
            )
            print(f"  clauses: {breakdown}")
        _print_findings(review, text, show_clauses)
    _emit_reports(review, path, report_md, report_json, report_html)
    return 1 if _fail_on_tripped(review, fail_on) else 0


def _cmd_review_dir(
    directory: Path,
    min_severity: str | None,
    fail_on: str | None,
    report_md: Path | None,
    report_json: Path | None,
    rules: list | None = None,
    report_html: Path | None = None,
) -> int:
    batch = review_directory(directory, rules=rules)
    if min_severity is not None:
        batch = batch.filtered(min_severity)

    print(f"{directory}: {batch.files_reviewed} contract(s) reviewed, "
          f"{batch.files_skipped} skipped, "
          f"{batch.total_findings} finding(s) in total, "
          f"risk {batch.combined.risk_score} ({batch.combined.risk_band})")
    if batch.total_counts:
        summary = ", ".join(
            f"{n} {sev}" for sev, n in sorted(batch.total_counts.items())
        )
        print(f"  severity: {summary}")
    print()
    print(f"  {'file':<28} {'clauses':>7} {'high':>5} {'medium':>7} {'low':>4}")
    for result in batch.results:
        counts = result.review.counts
        print(
            f"  {result.path.name:<28} "
            f"{result.review.clauses_reviewed:>7} "
            f"{counts.get('high', 0):>5} "
            f"{counts.get('medium', 0):>7} "
            f"{counts.get('low', 0):>4}"
        )
    for skipped in batch.skipped:
        print(f"  (skipped {skipped.name}: unsupported format)", file=sys.stderr)
    for failed in batch.failed:
        print(f"  (could not read {failed.name})", file=sys.stderr)

    if report_md is not None:
        _write_report(report_md, batch.render_markdown())
        print(f"  report written: {report_md}")
    if report_json is not None:
        _write_report(report_json, batch.render_json())
        print(f"  report written: {report_json}")
    if report_html is not None:
        _write_report(report_html, batch.render_html())
        print(f"  report written: {report_html}")
    return 1 if _fail_on_tripped(batch.combined, fail_on) else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="legal-doc-reviewer",
        description="AI contract review flagging risky clauses.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    review = sub.add_parser(
        "review", help="Review a contract file (txt, PDF, or DOCX)."
    )
    review.add_argument("file", type=Path, help="Contract file.")
    review.add_argument(
        "--clauses", action="store_true",
        help="Also list every clause before the findings.",
    )
    review.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the review as JSON instead of text.",
    )
    review.add_argument(
        "--min-severity", choices=_SEVERITY_CHOICES, default=None,
        help="Show only findings at or above this severity.",
    )
    review.add_argument(
        "--fail-on", choices=_SEVERITY_CHOICES, default=None,
        help="Exit 1 if any finding at or above this severity exists.",
    )
    review.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the review as a Markdown report to PATH.",
    )
    review.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the review as a JSON report to PATH.",
    )
    review.add_argument(
        "--rules", type=Path, default=None, metavar="PATH",
        help="Also apply user-defined rules from a JSON file (see "
        "examples/custom-rules.json).",
    )
    review.add_argument(
        "--report-html", type=Path, default=None, metavar="PATH",
        help="Also write the review as a standalone HTML report to PATH.",
    )
    _add_config_argument(review)

    review_dir = sub.add_parser(
        "review-dir",
        help="Review every supported contract in a folder (non-recursive).",
    )
    review_dir.add_argument("directory", type=Path, help="Folder of contracts.")
    review_dir.add_argument(
        "--min-severity", choices=_SEVERITY_CHOICES, default=None,
        help="Show only findings at or above this severity.",
    )
    review_dir.add_argument(
        "--fail-on", choices=_SEVERITY_CHOICES, default=None,
        help="Exit 1 if any finding at or above this severity exists.",
    )
    review_dir.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Write a combined Markdown report for the folder to PATH.",
    )
    review_dir.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Write a combined JSON report for the folder to PATH.",
    )
    review_dir.add_argument(
        "--rules", type=Path, default=None, metavar="PATH",
        help="Also apply user-defined rules from a JSON file.",
    )
    review_dir.add_argument(
        "--report-html", type=Path, default=None, metavar="PATH",
        help="Write a combined HTML report for the folder to PATH.",
    )
    _add_config_argument(review_dir)

    evaluate_cmd = sub.add_parser(
        "evaluate",
        help="Score the rule library against the golden set (CI gate).",
    )
    evaluate_cmd.add_argument(
        "--min-f1", type=float, default=0.8,
        help="Exit 1 if the golden-set F1 falls below this (default 0.8).",
    )
    evaluate_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the evaluation as a Markdown report to PATH.",
    )

    diff_cmd = sub.add_parser(
        "diff",
        help="Diff two versions of a contract (old file, new file).",
    )
    diff_cmd.add_argument("old_file", type=Path, help="Old contract version.")
    diff_cmd.add_argument("new_file", type=Path, help="New contract version.")
    diff_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the diff as JSON instead of text.",
    )
    diff_cmd.add_argument(
        "--fail-on", choices=_SEVERITY_CHOICES, default=None,
        help="Exit 1 if the new version introduces a finding at or "
        "above this severity.",
    )
    diff_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the diff as a Markdown report to PATH.",
    )
    diff_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the diff as a JSON report to PATH.",
    )
    diff_cmd.add_argument(
        "--rules", type=Path, default=None, metavar="PATH",
        help="Also apply user-defined rules from a JSON file.",
    )

    obligations_cmd = sub.add_parser(
        "obligations",
        help="List who owes what, by when, in a contract.",
    )
    obligations_cmd.add_argument("file", type=Path, help="Contract file.")
    obligations_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the obligations as JSON instead of text.",
    )
    obligations_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the obligations as a Markdown report to PATH.",
    )
    obligations_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the obligations as a JSON report to PATH.",
    )
    obligations_cmd.add_argument(
        "--calendar", type=Path, default=None, metavar="PATH",
        help="Also write the obligations as an iCalendar (.ics) file to "
        "PATH: dated obligations become all-day events, the rest become "
        "to-dos.",
    )

    redact_cmd = sub.add_parser(
        "redact",
        help="Write a redacted copy of a contract with personal data "
        "replaced (email, phone, SSN, card, IBAN).",
    )
    redact_cmd.add_argument("file", type=Path, help="Contract file.")
    redact_cmd.add_argument(
        "--output", type=Path, default=None, metavar="PATH",
        help="Where to write the redacted copy (default: "
        "<name>.redacted.txt next to the source). The redacted copy is "
        "always plain text, even for PDF/DOCX input.",
    )
    redact_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the PII findings as JSON instead of text.",
    )
    redact_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the redaction report as Markdown to PATH.",
    )

    summarize_cmd = sub.add_parser(
        "summarize",
        help="Print a one-page executive summary of a contract "
        "(parties, dates, economics, risk, obligations).",
    )
    summarize_cmd.add_argument("file", type=Path, help="Contract file.")
    summarize_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the summary as JSON instead of text.",
    )
    summarize_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the summary as a Markdown report to PATH.",
    )
    summarize_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the summary as a JSON report to PATH.",
    )
    summarize_cmd.add_argument(
        "--rules", type=Path, default=None, metavar="PATH",
        help="Also apply user-defined rules from a JSON file.",
    )
    summarize_cmd.add_argument(
        "--contract-type", choices=_CONTRACT_TYPE_CHOICES, default=None,
        help="State the contract type instead of detecting it "
        "(nda, msa, services, employment, lease, saas).",
    )
    _add_config_argument(summarize_cmd)

    defined_terms_cmd = sub.add_parser(
        "defined-terms",
        help="Check a contract's defined terms: which terms are defined, "
        "which capitalised terms are used but never defined, and which "
        "definitions are never used.",
    )
    defined_terms_cmd.add_argument("file", type=Path, help="Contract file.")
    defined_terms_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the defined-terms report as JSON instead of text.",
    )
    defined_terms_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the defined-terms report as Markdown to PATH.",
    )
    defined_terms_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the defined-terms report as JSON to PATH.",
    )

    xrefs_cmd = sub.add_parser(
        "xrefs",
        help="Check a contract's cross-references: which section, clause "
        "or article references resolve, which dangle, and which attached "
        "exhibits or schedules are never referenced.",
    )
    xrefs_cmd.add_argument("file", type=Path, help="Contract file.")
    xrefs_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the cross-references report as JSON instead of text.",
    )
    xrefs_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the cross-references report as Markdown to PATH.",
    )
    xrefs_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the cross-references report as JSON to PATH.",
    )

    conflicts_cmd = sub.add_parser(
        "conflicts",
        help="Check a contract for internal contradictions: two clauses "
        "stating different termination notice periods, liability caps, "
        "governing laws or payment terms.",
    )
    conflicts_cmd.add_argument("file", type=Path, help="Contract file.")
    conflicts_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the conflicts report as JSON instead of text.",
    )
    conflicts_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the conflicts report as Markdown to PATH.",
    )
    conflicts_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the conflicts report as JSON to PATH.",
    )

    missing_cmd = sub.add_parser(
        "missing-clauses",
        help="Check which clauses a contract of its type is missing: "
        "an NDA with no return-of-materials clause, an MSA with no "
        "liability cap, a lease with no security deposit.",
    )
    missing_cmd.add_argument("file", type=Path, help="Contract file.")
    missing_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the missing-clauses report as JSON instead of text.",
    )
    missing_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the missing-clauses report as Markdown to PATH.",
    )
    missing_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the missing-clauses report as JSON to PATH.",
    )
    missing_cmd.add_argument(
        "--contract-type", choices=_CONTRACT_TYPE_CHOICES, default=None,
        help="State the contract type instead of detecting it "
        "(nda, msa, services, employment, lease, saas).",
    )

    signatures_cmd = sub.add_parser(
        "signatures",
        help="Check a contract's execution section: which parties "
        "have a signed signature block, and which are missing one "
        "or left the block blank.",
    )
    signatures_cmd.add_argument("file", type=Path, help="Contract file.")
    signatures_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the signatures report as JSON instead of text.",
    )
    signatures_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the signatures report as Markdown to PATH.",
    )
    signatures_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the signatures report as JSON to PATH.",
    )

    renewal_cmd = sub.add_parser(
        "renewal",
        help="Check a contract's renewal terms: automatic or by "
        "agreement, the initial and renewal terms, the opt-out "
        "notice window, and the traps (short window, no stated "
        "way to stop it, renewal longer than the initial term).",
    )
    renewal_cmd.add_argument("file", type=Path, help="Contract file.")
    renewal_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the renewal report as JSON instead of text.",
    )
    renewal_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the renewal report as Markdown to PATH.",
    )
    renewal_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the renewal report as JSON to PATH.",
    )

    assignment_cmd = sub.add_parser(
        "assignment",
        help="Check a contract's assignment terms: freely permitted, "
        "consent required, or prohibited — who may assign, whether "
        "consent must be reasonable, affiliate carve-outs, and "
        "change of control treated as an assignment.",
    )
    assignment_cmd.add_argument("file", type=Path, help="Contract file.")
    assignment_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the assignment report as JSON instead of text.",
    )
    assignment_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the assignment report as Markdown to PATH.",
    )
    assignment_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the assignment report as JSON to PATH.",
    )

    force_majeure_cmd = sub.add_parser(
        "force-majeure",
        help="Check a contract's force majeure terms: which events "
        "count, the duty to give notice, the exit if the event "
        "drags on, and the duty to mitigate.",
    )
    force_majeure_cmd.add_argument("file", type=Path, help="Contract file.")
    force_majeure_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the force majeure report as JSON instead of text.",
    )
    force_majeure_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the force majeure report as Markdown to PATH.",
    )
    force_majeure_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the force majeure report as JSON to PATH.",
    )

    confidentiality_cmd = sub.add_parser(
        "confidentiality",
        help="Check a contract's confidentiality terms: mutual or "
        "one-way, the survival period, the carve-outs, and the duty "
        "to return or destroy the material.",
    )
    confidentiality_cmd.add_argument("file", type=Path, help="Contract file.")
    confidentiality_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the confidentiality report as JSON instead of text.",
    )
    confidentiality_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the confidentiality report as Markdown to PATH.",
    )
    confidentiality_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the confidentiality report as JSON to PATH.",
    )

    payment_cmd = sub.add_parser(
        "payment",
        help="Check a contract's payment terms: the due period, "
        "late-payment interest, invoicing terms, and whether "
        "payment waits on acceptance.",
    )
    payment_cmd.add_argument("file", type=Path, help="Contract file.")
    payment_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the payment report as JSON instead of text.",
    )
    payment_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the payment report as Markdown to PATH.",
    )
    payment_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the payment report as JSON to PATH.",
    )

    termination_cmd = sub.add_parser(
        "termination",
        help="Check a contract's termination terms: termination for "
        "convenience, termination for cause, the cure period, and "
        "immediate termination.",
    )
    termination_cmd.add_argument("file", type=Path, help="Contract file.")
    termination_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the termination report as JSON instead of text.",
    )
    termination_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the termination report as Markdown to PATH.",
    )
    termination_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the termination report as JSON to PATH.",
    )

    liability_cmd = sub.add_parser(
        "liability",
        help="Check a contract's liability terms: the cap, whether "
        "consequential damages are waived, and whether the cap binds "
        "one side only.",
    )
    liability_cmd.add_argument("file", type=Path, help="Contract file.")
    liability_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the liability report as JSON instead of text.",
    )
    liability_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the liability report as Markdown to PATH.",
    )
    liability_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the liability report as JSON to PATH.",
    )

    disputes_cmd = sub.add_parser(
        "disputes",
        help="Check a contract's governing law and dispute terms: "
        "the governing law, the mechanism, the arbitration seat and "
        "rules, and any jury waiver.",
    )
    disputes_cmd.add_argument("file", type=Path, help="Contract file.")
    disputes_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the disputes report as JSON instead of text.",
    )
    disputes_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the disputes report as Markdown to PATH.",
    )
    disputes_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the disputes report as JSON to PATH.",
    )

    ip_cmd = sub.add_parser(
        "ip",
        help="Check a contract's intellectual property terms: "
        "who owns the work product, the licence granted to the "
        "client, and whether the provider's pre-existing IP is "
        "carved out.",
    )
    ip_cmd.add_argument("file", type=Path, help="Contract file.")
    ip_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the IP report as JSON instead of text.",
    )
    ip_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the IP report as Markdown to PATH.",
    )
    ip_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the IP report as JSON to PATH.",
    )

    indemnity_cmd = sub.add_parser(
        "indemnity",
        help="Check a contract's indemnity terms: who indemnifies "
        "whom, what the indemnity covers, whether it is capped, "
        "and whether it carries a duty to defend, notice and "
        "cooperation.",
    )
    indemnity_cmd.add_argument("file", type=Path, help="Contract file.")
    indemnity_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the indemnity report as JSON instead of text.",
    )
    indemnity_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the indemnity report as Markdown to PATH.",
    )
    indemnity_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the indemnity report as JSON to PATH.",
    )

    warranty_cmd = sub.add_parser(
        "warranty",
        help="Check a contract's warranty terms: who warrants "
        "what, the warranty period, any disclaimer, the remedy "
        "for breach and the claim notice window.",
    )
    warranty_cmd.add_argument("file", type=Path, help="Contract file.")
    warranty_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the warranty report as JSON instead of text.",
    )
    warranty_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the warranty report as Markdown to PATH.",
    )
    warranty_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the warranty report as JSON to PATH.",
    )

    data_protection_cmd = sub.add_parser(
        "data-protection",
        help="Check a contract's data protection terms: roles, "
        "documented instructions, security measures, "
        "sub-processors, breach notice, return or deletion "
        "and transfers abroad.",
    )
    data_protection_cmd.add_argument(
        "file", type=Path, help="Contract file."
    )
    data_protection_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the data protection report as JSON instead of text.",
    )
    data_protection_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the data protection report as Markdown to PATH.",
    )
    data_protection_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the data protection report as JSON to PATH.",
    )

    insurance_cmd = sub.add_parser(
        "insurance",
        help="Check a contract's insurance terms: coverage "
        "types, minimum limits, certificate of insurance, "
        "additional insured, cancellation notice, tail "
        "coverage and self-insurance.",
    )
    insurance_cmd.add_argument(
        "file", type=Path, help="Contract file."
    )
    insurance_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the insurance report as JSON instead of text.",
    )
    insurance_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the insurance report as Markdown to PATH.",
    )
    insurance_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the insurance report as JSON to PATH.",
    )


    notices_cmd = sub.add_parser(
        "notices",
        help="Check a contract's notices clause: writing "
        "requirement, delivery methods, notice addresses, "
        "deemed receipt, email confirmation and the "
        "address-change mechanism.",
    )
    notices_cmd.add_argument(
        "file", type=Path, help="Contract file."
    )
    notices_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the notices report as JSON instead of text.",
    )
    notices_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the notices report as Markdown to PATH.",
    )
    notices_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the notices report as JSON to PATH.",
    )

    non_solicitation_cmd = sub.add_parser(
        "non-solicitation",
        help="Check a contract's non-solicitation clause: direction, "
        "who is off limits, duration, hiring coverage and carve-outs.",
    )
    non_solicitation_cmd.add_argument(
        "file", type=Path, help="Contract file."
    )
    non_solicitation_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the non-solicitation report as JSON instead of text.",
    )
    non_solicitation_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the non-solicitation report as Markdown to PATH.",
    )
    non_solicitation_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the non-solicitation report as JSON to PATH.",
    )

    audit_rights_cmd = sub.add_parser(
        "audit-rights",
        help="Check a contract's audit clause: scope, notice, "
        "frequency, cost, confidentiality and lookback.",
    )
    audit_rights_cmd.add_argument(
        "file", type=Path, help="Contract file."
    )
    audit_rights_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the audit rights report as JSON instead of text.",
    )
    audit_rights_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the audit rights report as Markdown to PATH.",
    )
    audit_rights_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the audit rights report as JSON to PATH.",
    )

    service_levels_cmd = sub.add_parser(
        "service-levels",
        help="Check a contract's service level clause: availability "
        "commitment, measurement period, service credits and cap, "
        "claim window, chronic-failure exit and reporting.",
    )
    service_levels_cmd.add_argument(
        "file", type=Path, help="Contract file."
    )
    service_levels_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the service levels report as JSON instead of text.",
    )
    service_levels_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the service levels report as Markdown to PATH.",
    )
    service_levels_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the service levels report as JSON to PATH.",
    )

    subcontracting_cmd = sub.add_parser(
        "subcontracting",
        help="Check a contract's subcontracting clause: consent "
        "or notice before appointment, approved list, objection "
        "right, flow-down and retained liability.",
    )
    subcontracting_cmd.add_argument(
        "file", type=Path, help="Contract file."
    )
    subcontracting_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the subcontracting report as JSON instead of text.",
    )
    subcontracting_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the subcontracting report as Markdown to PATH.",
    )
    subcontracting_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the subcontracting report as JSON to PATH.",
    )

    exit_assistance_cmd = sub.add_parser(
        "exit-assistance",
        help="Check a contract's exit assistance clause: help "
        "migrating away on expiry or termination, its period "
        "and fees, data return and deletion, and cooperation "
        "with a successor.",
    )
    exit_assistance_cmd.add_argument(
        "file", type=Path, help="Contract file."
    )
    exit_assistance_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the exit assistance report as JSON instead of text.",
    )
    exit_assistance_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the exit assistance report as Markdown to PATH.",
    )
    exit_assistance_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the exit assistance report as JSON to PATH.",
    )

    publicity_cmd = sub.add_parser(
        "publicity",
        help="Check a contract's publicity clause: consent "
        "to use name and logo, approval of materials, "
        "revocation and removal, endorsement and "
        "one-sided use.",
    )
    publicity_cmd.add_argument(
        "file", type=Path, help="Contract file."
    )
    publicity_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the publicity report as JSON instead of text.",
    )
    publicity_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the publicity report as Markdown to PATH.",
    )
    publicity_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the publicity report as JSON to PATH.",
    )

    general_provisions_cmd = sub.add_parser(
        "general-provisions",
        help="Check a contract's general provisions: "
        "entire agreement, severability, waiver, "
        "amendment, counterparts, third-party "
        "beneficiaries and order of precedence.",
    )
    general_provisions_cmd.add_argument(
        "file", type=Path, help="Contract file."
    )
    general_provisions_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the general provisions report as JSON "
        "instead of text.",
    )
    general_provisions_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the general provisions report as "
        "Markdown to PATH.",
    )
    general_provisions_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the general provisions report as "
        "JSON to PATH.",
    )

    change_control_cmd = sub.add_parser(
        "change-control",
        help="Check a contract's change control terms: "
        "written requests, impact assessment, approval "
        "before work, deemed approval and oral changes.",
    )
    change_control_cmd.add_argument(
        "file", type=Path, help="Contract file."
    )
    change_control_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the change control report as JSON "
        "instead of text.",
    )
    change_control_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the change control report as "
        "Markdown to PATH.",
    )
    change_control_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the change control report as "
        "JSON to PATH.",
    )

    compliance_cmd = sub.add_parser(
        "compliance",
        help="Check a contract's compliance terms: "
        "compliance with laws, anti-bribery, sanctions, "
        "modern slavery, flow-down and reporting.",
    )
    compliance_cmd.add_argument(
        "file", type=Path, help="Contract file."
    )
    compliance_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the compliance report as JSON "
        "instead of text.",
    )
    compliance_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the compliance report as "
        "Markdown to PATH.",
    )
    compliance_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the compliance report as "
        "JSON to PATH.",
    )

    full_review_cmd = sub.add_parser(
        "full-review",
        help="Run every check on a contract and print one combined "
        "report with a sign-off verdict.",
    )
    full_review_cmd.add_argument("file", type=Path, help="Contract file.")
    full_review_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the full review as JSON instead of Markdown.",
    )
    full_review_cmd.add_argument(
        "--fail-on", choices=_SEVERITY_CHOICES, default=None,
        help="Exit 1 if any finding at or above this severity exists.",
    )
    full_review_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the full review as a Markdown report to PATH.",
    )
    full_review_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the full review as a JSON report to PATH.",
    )
    full_review_cmd.add_argument(
        "--report-html", type=Path, default=None, metavar="PATH",
        help="Also write the full review as a standalone HTML report to PATH.",
    )
    full_review_cmd.add_argument(
        "--rules", type=Path, default=None, metavar="PATH",
        help="Also apply user-defined rules from a JSON file.",
    )
    full_review_cmd.add_argument(
        "--contract-type", choices=_CONTRACT_TYPE_CHOICES, default=None,
        help="State the contract type instead of detecting it "
        "(nda, msa, services, employment, lease, saas).",
    )
    _add_config_argument(full_review_cmd)

    fix_cmd = sub.add_parser(
        "fix",
        help="Rewrite risky clauses with their suggested safer wording "
        "and write a revised draft (the original is never modified).",
    )
    fix_cmd.add_argument("file", type=Path, help="Contract file.")
    fix_cmd.add_argument(
        "--output", type=Path, default=None, metavar="PATH",
        help="Where to write the revised draft (default: "
        "<name>.fixed.txt next to the source). The draft is always "
        "plain text, even for PDF/DOCX input.",
    )
    fix_cmd.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the fix report as JSON instead of text.",
    )
    fix_cmd.add_argument(
        "--report-md", type=Path, default=None, metavar="PATH",
        help="Also write the fix report as Markdown to PATH.",
    )
    fix_cmd.add_argument(
        "--report-json", type=Path, default=None, metavar="PATH",
        help="Also write the fix report as JSON to PATH.",
    )
    fix_cmd.add_argument(
        "--rules", type=Path, default=None, metavar="PATH",
        help="Also apply user-defined rules from a JSON file.",
    )
    fix_cmd.add_argument(
        "--fail-on", choices=_SEVERITY_CHOICES, default=None,
        help="Exit 1 if any finding at or above this severity remains "
        "in the revised draft.",
    )

    args = parser.parse_args(argv)
    if args.command == "evaluate":
        return _cmd_evaluate(args.min_f1, args.report_md)
    try:
        config = load_config(getattr(args, "config", None))
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    try:
        rules = _load_rules(getattr(args, "rules", None) or config.rules)
    except CustomRuleError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"error: no such rules file: {exc.filename}", file=sys.stderr)
        return 2
    if args.command == "review":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_review(
            args.file,
            args.clauses,
            args.as_json,
            args.min_severity or config.min_severity,
            args.fail_on or config.fail_on,
            args.report_md,
            args.report_json,
            rules,
            args.report_html,
        )
    if args.command == "review-dir":
        if not args.directory.is_dir():
            print(f"error: no such directory: {args.directory}", file=sys.stderr)
            return 2
        return _cmd_review_dir(
            args.directory,
            args.min_severity or config.min_severity,
            args.fail_on or config.fail_on,
            args.report_md,
            args.report_json,
            rules,
            args.report_html,
        )
    if args.command == "diff":
        if not args.old_file.is_file():
            print(f"error: no such file: {args.old_file}", file=sys.stderr)
            return 2
        if not args.new_file.is_file():
            print(f"error: no such file: {args.new_file}", file=sys.stderr)
            return 2
        return _cmd_diff(
            args.old_file,
            args.new_file,
            args.as_json,
            args.report_md,
            args.report_json,
            rules,
            args.fail_on,
        )
    if args.command == "obligations":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_obligations(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
            args.calendar,
        )
    if args.command == "redact":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_redact(
            args.file,
            args.output,
            args.as_json,
            args.report_md,
        )
    if args.command == "summarize":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_summarize(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
            rules,
            _contract_type_override(
                args.contract_type or config.contract_type
            ),
        )
    if args.command == "defined-terms":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_defined_terms(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "xrefs":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_xrefs(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "conflicts":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_conflicts(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "missing-clauses":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_missing_clauses(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
            _contract_type_override(args.contract_type),
        )
    if args.command == "signatures":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_signatures(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "renewal":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_renewal(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "assignment":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_assignment(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "force-majeure":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_force_majeure(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "confidentiality":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_confidentiality(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "payment":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_payment(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "termination":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_termination(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "liability":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_liability(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "disputes":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_disputes(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "ip":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_ip(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "indemnity":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_indemnity(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "warranty":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_warranty(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "data-protection":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_data_protection(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "insurance":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_insurance(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "notices":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_notices(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "non-solicitation":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_non_solicitation(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "audit-rights":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_audit_rights(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "service-levels":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_service_levels(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "subcontracting":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_subcontracting(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "exit-assistance":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_exit_assistance(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "publicity":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_publicity(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "general-provisions":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_general_provisions(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "change-control":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_change_control(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "compliance":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_compliance(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
        )
    if args.command == "full-review":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_full_review(
            args.file,
            args.as_json,
            args.report_md,
            args.report_json,
            args.report_html,
            rules,
            args.fail_on or config.fail_on,
            _contract_type_override(
                args.contract_type or config.contract_type
            ),
        )
    if args.command == "fix":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_fix(
            args.file,
            args.output,
            args.as_json,
            args.report_md,
            args.report_json,
            rules,
            args.fail_on,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

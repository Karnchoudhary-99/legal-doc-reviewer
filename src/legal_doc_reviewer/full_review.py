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
cross-references, no undefined capitalised terms, and no PII left in
the text. Anything else is "Review before signing" — or "Do not sign
yet" when a high-severity finding is present. The verdict is a review
aid, not legal advice; every report carries that disclaimer.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .definitions import (
    DefinedTermsReport,
    check_defined_terms,
    render_definitions_json,
)
from .obligations import Obligation, extract_obligations, obligations_to_dict
from .pii import PIIFinding, detect_pii, pii_to_dict
from .report import review_to_dict
from .scoring import DocumentReview, review_document
from .summary import ContractSummary, render_summary_json, summarize_document
from .xrefs import CrossRefsReport, check_cross_references, render_xrefs_json

__all__ = [
    "FullReview",
    "full_review_to_dict",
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
    obligations: tuple[Obligation, ...] = ()
    defined_terms: DefinedTermsReport = field(default_factory=DefinedTermsReport)
    xrefs: CrossRefsReport = field(default_factory=CrossRefsReport)
    pii: tuple[PIIFinding, ...] = ()

    @property
    def open_issues(self) -> int:
        """Things a human still has to deal with before signing.

        High- and medium-severity findings, dangling references,
        capitalised terms used but never defined, definitions never
        used, attachments never referenced, and PII left in the text.
        Low-severity findings are noted in the report but do not count
        as open issues — they are polish, not blockers.
        """
        counts = self.review.counts
        return (
            counts.get("high", 0)
            + counts.get("medium", 0)
            + len(self.xrefs.dangling)
            + len(self.defined_terms.undefined)
            + len(self.defined_terms.unused)
            + len(self.xrefs.unreferenced)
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
    text: str, source: str | Path = "", rules: list | None = None
) -> FullReview:
    """Run every check over *text* and return the combined result.

    Each section is computed by the module that owns it, over the same
    text, so the full review can never disagree with the individual
    subcommands run on the same file.
    """
    review = review_document(text, rules=rules)
    summary = summarize_document(text, rules=rules)
    obligations = tuple(extract_obligations(text))
    defined_terms = check_defined_terms(text)
    xrefs = check_cross_references(text)
    pii = tuple(detect_pii(text))
    return FullReview(
        source=str(source),
        review=review,
        summary=summary,
        obligations=obligations,
        defined_terms=defined_terms,
        xrefs=xrefs,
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
        "risk": review_to_dict(review.review, review.source),
        "summary": json.loads(render_summary_json(review.summary)),
        "obligations": obligations_to_dict(
            list(review.obligations), review.source
        ),
        "defined_terms": json.loads(
            render_definitions_json(review.defined_terms)
        ),
        "cross_references": json.loads(render_xrefs_json(review.xrefs)),
        "pii": pii_to_dict(list(review.pii), review.source),
    }


def render_full_review_json(review: FullReview) -> str:
    """Render *review* as indented JSON."""
    return json.dumps(full_review_to_dict(review), indent=2)

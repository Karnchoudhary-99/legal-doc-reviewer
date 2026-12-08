"""Render a :class:`~legal_doc_reviewer.scoring.DocumentReview` as a report.

Two formats, same content: a Markdown report a human can read (and paste
into a review note) and a JSON report a pipeline can consume. Both carry
the source file, the clause count, per-severity counts, the document
risk score and band, the clause breakdown by category, and every finding
with its matched excerpt, plain-language explanation, and suggested
rewrite. Findings are listed worst-severity first, then in clause order —
the order :func:`~legal_doc_reviewer.scoring.review_document` produces.

A severity filter trims a review down to the findings that matter for a
given audience (``--min-severity high`` keeps only the deal-breakers).
Nothing here is legal advice; every report carries that disclaimer.
"""

from __future__ import annotations

import html as _html
import json
from pathlib import Path

from .rules import SEVERITY_ORDER
from .scoring import DocumentReview

__all__ = [
    "filter_findings",
    "render_html",
    "render_json",
    "render_markdown",
    "review_to_dict",
]

_DISCLAIMER = (
    "This is a pattern-based review aid, not legal advice. "
    "Have a lawyer read the contract before signing."
)

_SEVERITY_HEADING = {"high": "High severity", "medium": "Medium severity", "low": "Low severity"}


def filter_findings(review: DocumentReview, min_severity: str) -> DocumentReview:
    """Return *review* keeping only findings at or above *min_severity*.

    ``min_severity`` is one of ``"high"``, ``"medium"``, ``"low"``.
    ``"low"`` keeps everything; ``"high"`` keeps only the worst findings.
    Raises ``ValueError`` for an unknown severity.
    """
    if min_severity not in SEVERITY_ORDER:
        raise ValueError(f"unknown severity: {min_severity!r}")
    threshold = SEVERITY_ORDER[min_severity]
    kept = [f for f in review.findings if SEVERITY_ORDER[f.severity] <= threshold]
    return DocumentReview(
        clauses_reviewed=review.clauses_reviewed,
        findings=kept,
        category_breakdown=dict(review.category_breakdown),
    )


def review_to_dict(review: DocumentReview, source: str | Path) -> dict:
    """Serialize *review* (as written by ``--report-json`` / ``--json``)."""
    return {
        "file": str(source),
        "clauses": review.clauses_reviewed,
        "counts": review.counts,
        "risk_score": review.risk_score,
        "risk_band": review.risk_band,
        "categories": review.category_breakdown,
        "findings": [
            {
                "rule": f.rule_id,
                "title": f.title,
                "category": f.category,
                "severity": f.severity,
                "clause": f.clause_index,
                "clause_heading": f.clause_heading,
                "excerpt": f.excerpt,
                "explanation": f.explanation,
                "suggestion": f.suggestion,
            }
            for f in review.findings
        ],
    }


def render_json(review: DocumentReview, source: str | Path) -> str:
    """Render *review* as a JSON string (2-space indent)."""
    return json.dumps(review_to_dict(review, source), indent=2)


HTML_STYLE = """
body { font-family: system-ui, sans-serif; max-width: 760px; margin: 2em auto;
       padding: 0 1em; color: #1a1a1a; }
table { border-collapse: collapse; margin: 0.5em 0 1.5em; }
th, td { border: 1px solid #ccc; padding: 0.35em 0.8em; text-align: left; }
th { background: #f0f0f0; }
.finding { border-left: 4px solid #888; padding: 0.2em 0 0.2em 0.8em;
           margin: 1em 0; }
.finding.high { border-color: #c0392b; }
.finding.medium { border-color: #d98c00; }
.finding.low { border-color: #2e7d32; }
.badge { font-weight: bold; text-transform: uppercase; font-size: 0.85em; }
.disclaimer { color: #555; font-size: 0.9em; }
"""


def _esc(value: str) -> str:
    return _html.escape(value)


def render_html(review: DocumentReview, source: str | Path) -> str:
    """Render *review* as a standalone HTML page (no external assets).

    All contract-derived text is HTML-escaped, so a clause containing
    markup can never break out of the page.
    """
    name = _esc(Path(source).name)
    parts: list[str] = [
        "<!DOCTYPE html>",
        "<html lang=\"en\"><head><meta charset=\"utf-8\">",
        f"<title>Contract review: {name}</title>",
        f"<style>{HTML_STYLE}</style></head><body>",
        f"<h1>Contract review: {name}</h1>",
        f"<p>Source: <code>{_esc(str(source))}</code></p>",
        f"<p>Clauses reviewed: <strong>{review.clauses_reviewed}</strong> — "
        f"findings: <strong>{len(review.findings)}</strong> — "
        f"risk: <strong>{review.risk_score} ({review.risk_band})</strong></p>",
    ]
    if review.counts:
        parts.append("<h2>Summary</h2><table><tr><th>Severity</th><th>Findings</th></tr>")
        for severity in ("high", "medium", "low"):
            if severity in review.counts:
                parts.append(
                    f"<tr><td>{severity}</td><td>{review.counts[severity]}</td></tr>"
                )
        parts.append("</table>")
    if review.category_breakdown:
        parts.append(
            "<h2>Clauses by category</h2><table>"
            "<tr><th>Category</th><th>Clauses</th></tr>"
        )
        for category in (
            "liability", "indemnity", "termination", "payment",
            "confidentiality", "ip", "general",
        ):
            if category in review.category_breakdown:
                parts.append(
                    f"<tr><td>{category}</td>"
                    f"<td>{review.category_breakdown[category]}</td></tr>"
                )
        parts.append("</table>")
    if not review.findings:
        parts.append("<p>No risky clauses found.</p>")
    for severity in ("high", "medium", "low"):
        group = [f for f in review.findings if f.severity == severity]
        if not group:
            continue
        parts.append(f"<h2>{_SEVERITY_HEADING[severity]}</h2>")
        for finding in group:
            heading = finding.clause_heading or f"Clause {finding.clause_index}"
            parts.append(
                f"<div class=\"finding {severity}\">"
                f"<h3>{_esc(finding.title)} "
                f"(clause {finding.clause_index}: {_esc(heading)})</h3>"
                f"<p><span class=\"badge\">{severity}</span> "
                f"Rule: <code>{_esc(finding.rule_id)}</code> "
                f"({_esc(finding.category)})</p>"
                f"<p>Matched: <code>{_esc(finding.excerpt)}</code></p>"
                f"<p>Why it matters: {_esc(finding.explanation)}</p>"
                f"<p>Suggested rewrite: {_esc(finding.suggestion)}</p>"
                "</div>"
            )
    parts.append(f"<p class=\"disclaimer\">{_esc(_DISCLAIMER)}</p>")
    parts.append("</body></html>")
    return "\n".join(parts)


def render_markdown(review: DocumentReview, source: str | Path) -> str:
    """Render *review* as a Markdown report."""
    lines: list[str] = [f"# Contract review: {Path(source).name}", ""]
    lines.append(f"Source: `{source}`")
    lines.append(
        f"Clauses reviewed: **{review.clauses_reviewed}** — "
        f"findings: **{len(review.findings)}** — "
        f"risk: **{review.risk_score} ({review.risk_band})**"
    )
    lines.append("")
    if review.category_breakdown:
        lines.append("## Clauses by category")
        lines.append("")
        lines.append("| Category | Clauses |")
        lines.append("| -------- | ------: |")
        for category in (
            "liability",
            "indemnity",
            "termination",
            "payment",
            "confidentiality",
            "ip",
            "general",
        ):
            if category in review.category_breakdown:
                lines.append(
                    f"| {category} | {review.category_breakdown[category]} |"
                )
        lines.append("")
    if review.counts:
        lines.append("## Summary")
        lines.append("")
        lines.append("| Severity | Findings |")
        lines.append("| -------- | -------: |")
        for severity in ("high", "medium", "low"):
            if severity in review.counts:
                lines.append(f"| {severity} | {review.counts[severity]} |")
        lines.append("")
    if not review.findings:
        lines.append("No risky clauses found.")
        lines.append("")
    for severity in ("high", "medium", "low"):
        group = [f for f in review.findings if f.severity == severity]
        if not group:
            continue
        lines.append(f"## {_SEVERITY_HEADING[severity]}")
        lines.append("")
        for finding in group:
            heading = finding.clause_heading or f"Clause {finding.clause_index}"
            lines.append(
                f"### {finding.title} (clause {finding.clause_index}: {heading})"
            )
            lines.append("")
            lines.append(f"- **Rule:** `{finding.rule_id}` ({finding.category})")
            lines.append(f"- **Matched:** {finding.excerpt!r}")
            lines.append(f"- **Why it matters:** {finding.explanation}")
            lines.append(f"- **Suggested rewrite:** {finding.suggestion}")
            lines.append("")
    lines.append(f"> {_DISCLAIMER}")
    lines.append("")
    return "\n".join(lines)

"""Score a contract: run every rule over every clause, collect findings.

A :class:`Finding` ties a fired rule to the clause it fired on, with the
matched excerpt, a plain-language explanation, and a suggested rewrite.
Findings are sorted worst-severity first, then by clause order.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .clauses import split_clauses
from .rules import RULES, SEVERITY_ORDER, match_rule

__all__ = ["DocumentReview", "Finding", "review_clause", "review_document"]


@dataclass(frozen=True)
class Finding:
    """One rule fired on one clause."""

    rule_id: str
    title: str
    category: str
    severity: str  # "high" | "medium" | "low"
    clause_heading: str
    clause_index: int  # 1-based clause number
    excerpt: str
    explanation: str
    suggestion: str


@dataclass(frozen=True)
class DocumentReview:
    """The full review of one contract document."""

    clauses_reviewed: int
    findings: list[Finding] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        """Findings per severity (only severities that fired)."""
        out: dict[str, int] = {}
        for finding in self.findings:
            out[finding.severity] = out.get(finding.severity, 0) + 1
        return out

    @property
    def riskiest(self) -> list[Finding]:
        """High-severity findings, in clause order."""
        return [f for f in self.findings if f.severity == "high"]


def review_clause(heading: str, body: str, clause_index: int) -> list[Finding]:
    """Run every rule over one clause; findings sorted worst-first."""
    text = f"{heading} {body}".strip()
    findings: list[Finding] = []
    for rule in RULES:
        excerpt = match_rule(rule, text)
        if excerpt is None:
            continue
        findings.append(
            Finding(
                rule_id=rule.id,
                title=rule.title,
                category=rule.category,
                severity=rule.severity,
                clause_heading=heading,
                clause_index=clause_index,
                excerpt=excerpt,
                explanation=rule.explanation,
                suggestion=rule.suggestion,
            )
        )
    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.clause_index))
    return findings


def review_document(text: str) -> DocumentReview:
    """Split *text* into clauses and review each one."""
    findings: list[Finding] = []
    clauses = split_clauses(text)
    for index, (heading, body) in enumerate(clauses, 1):
        findings.extend(review_clause(heading, body, index))
    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.clause_index))
    return DocumentReview(clauses_reviewed=len(clauses), findings=findings)

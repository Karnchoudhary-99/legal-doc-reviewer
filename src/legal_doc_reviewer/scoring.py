"""Score a contract: run every rule over every clause, collect findings.

A :class:`Finding` ties a fired rule to the clause it fired on, with the
matched excerpt, a plain-language explanation, and a suggested rewrite.
Findings are sorted worst-severity first, then by clause order.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .categories import classify_clause
from .clauses import split_clauses
from .rules import RULES, SEVERITY_ORDER, Rule, match_rule

__all__ = ["DocumentReview", "Finding", "review_clause", "review_document"]

#: Finding weights for the document risk score: one high finding is
#: worth two-and-a-half medium ones; low findings barely move the dial.
_RISK_WEIGHTS = {"high": 10, "medium": 4, "low": 1}

#: (upper bound, band) — score is capped at 100.
_RISK_BANDS = ((9, "Low"), (24, "Moderate"), (49, "High"), (100, "Critical"))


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
    category_breakdown: dict[str, int] = field(default_factory=dict)
    """Clauses per topic category (``classify_clause`` per clause)."""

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

    @property
    def risk_score(self) -> int:
        """0–100 document risk score (weighted sum of findings, capped).

        High findings count 10, medium 4, low 1 — so a contract with a
        single high finding (10) already outranks one with two mediums
        (8), and a pile of lows can never masquerade as a real risk.
        The sample contract (2 medium + 1 low) scores 9.
        """
        total = sum(_RISK_WEIGHTS[f.severity] for f in self.findings)
        return min(100, total)

    @property
    def risk_band(self) -> str:
        """Plain-language band for :attr:`risk_score`."""
        for upper, band in _RISK_BANDS:
            if self.risk_score <= upper:
                return band
        return "Critical"  # unreachable: score is capped at 100


def review_clause(
    heading: str, body: str, clause_index: int, rules: list[Rule] | None = None
) -> list[Finding]:
    """Run every rule over one clause; findings sorted worst-first.

    *rules* defaults to the built-in library; pass ``[*RULES, *custom]``
    to include user-defined rules (see ``custom_rules``).
    """
    rules = RULES if rules is None else rules
    text = f"{heading} {body}".strip()
    findings: list[Finding] = []
    for rule in rules:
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


def review_document(text: str, rules: list[Rule] | None = None) -> DocumentReview:
    """Split *text* into clauses and review each one (see ``review_clause``)."""
    findings: list[Finding] = []
    clauses = split_clauses(text)
    breakdown: dict[str, int] = {}
    for index, (heading, body) in enumerate(clauses, 1):
        category = classify_clause(heading, body)
        breakdown[category] = breakdown.get(category, 0) + 1
        findings.extend(review_clause(heading, body, index, rules=rules))
    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.clause_index))
    return DocumentReview(
        clauses_reviewed=len(clauses),
        findings=findings,
        category_breakdown=breakdown,
    )

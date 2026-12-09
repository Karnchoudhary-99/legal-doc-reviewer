"""Apply suggested rewrites: turn a reviewed contract into a redline draft.

:func:`apply_fixes` takes a contract, reviews it, and rewrites every
clause a fixable rule fired on — substituting each rule's
``fix_replacement`` for the risky wording its ``fix_pattern`` matched.
The rewrite is *surgical*: fixes are spliced into the original text by
clause offset (see :mod:`legal_doc_reviewer.clauses`), so formatting,
line breaks and untouched clauses come out byte-for-byte identical.

The result is a **draft**, not a signed contract: the fix report lists
what changed, what still needs a human (rules with no automatic fix,
or a fix pattern that did not match the clause wording), and the
before/after risk scores from a fresh re-review of the revised text.
A fix that introduced a new finding would show up in that re-review
instead of being hidden — the report calls it out explicitly.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .clauses import split_clauses_with_spans
from .report import review_to_dict
from .rules import RULES, Rule, match_rule
from .scoring import DocumentReview, review_document

__all__ = [
    "AppliedFix",
    "FixResult",
    "SkippedFix",
    "apply_fixes",
    "render_fix_json",
    "render_fix_markdown",
]

_FIX_FLAGS = re.IGNORECASE | re.DOTALL

_DISCLAIMER = (
    "This is a pattern-based review aid, not legal advice. "
    "The revised text below is a draft: have a lawyer read it before "
    "using it."
)


@dataclass(frozen=True)
class AppliedFix:
    """One finding rewritten automatically."""

    rule_id: str
    title: str
    severity: str
    clause_index: int  # 1-based clause number
    clause_heading: str
    before: str  # the risky wording that was matched
    after: str  # the safer wording substituted for it


@dataclass(frozen=True)
class SkippedFix:
    """One finding that could not be fixed automatically."""

    rule_id: str
    title: str
    clause_index: int
    clause_heading: str
    reason: str


@dataclass(frozen=True)
class FixResult:
    """The outcome of :func:`apply_fixes`."""

    revised_text: str
    before: DocumentReview
    after: DocumentReview
    applied: list[AppliedFix] = field(default_factory=list)
    skipped: list[SkippedFix] = field(default_factory=list)

    @property
    def new_findings(self) -> list:
        """Findings in the revised text that were not in the original.

        A fix should never introduce a risk; if one ever does, it is
        listed here instead of being silently shipped.
        """
        before_keys = {(f.rule_id, f.clause_index) for f in self.before.findings}
        return [
            f
            for f in self.after.findings
            if (f.rule_id, f.clause_index) not in before_keys
        ]


def _rule_by_id(rule_id: str, rules: list[Rule]) -> Rule:
    for rule in rules:
        if rule.id == rule_id:
            return rule
    raise KeyError(f"unknown rule: {rule_id!r}")


def apply_fixes(text: str, rules: list[Rule] | None = None) -> FixResult:
    """Review *text* and rewrite every fixable finding (see module docstring).

    *rules* defaults to the built-in library; pass ``[*RULES, *custom]``
    to include user-defined rules. A rule without ``fix_pattern`` /
    ``fix_replacement`` is reported in ``skipped`` as manual-only.
    """
    rules = RULES if rules is None else rules
    before = review_document(text, rules=rules)
    spans = split_clauses_with_spans(text)
    if len(spans) != before.clauses_reviewed:
        # The two splitters must agree on clause boundaries; if they ever
        # drift, refuse rather than splice edits into the wrong clauses.
        raise ValueError(
            "clause splitter mismatch: "
            f"{len(spans)} spans vs {before.clauses_reviewed} clauses"
        )

    findings_by_clause: dict[int, list] = {}
    for finding in before.findings:
        findings_by_clause.setdefault(finding.clause_index, []).append(finding)

    applied: list[AppliedFix] = []
    skipped: list[SkippedFix] = []
    edits: list[tuple[int, int, str]] = []  # (start, end, new body)

    for index, span in enumerate(spans, 1):
        clause_findings = findings_by_clause.get(index, [])
        if not clause_findings:
            continue
        body = span.body
        for finding in clause_findings:
            rule = _rule_by_id(finding.rule_id, rules)
            heading = finding.clause_heading
            if not rule.auto_fixable:
                skipped.append(
                    SkippedFix(
                        rule_id=rule.id,
                        title=rule.title,
                        clause_index=index,
                        clause_heading=heading,
                        reason=(
                            "no automatic fix for this rule — the safe "
                            "rewrite needs a judgment call; apply manually"
                        ),
                    )
                )
                continue
            # An earlier fix in this clause may already have resolved
            # this finding (e.g. two rules sharing one phrase).
            if match_rule(rule, body) is None:
                continue
            new_body, count = re.subn(
                rule.fix_pattern, rule.fix_replacement, body,
                count=1, flags=_FIX_FLAGS,
            )
            if count == 0:
                skipped.append(
                    SkippedFix(
                        rule_id=rule.id,
                        title=rule.title,
                        clause_index=index,
                        clause_heading=heading,
                        reason=(
                            "fix pattern did not match the clause wording "
                            "— apply manually"
                        ),
                    )
                )
                continue
            applied.append(
                AppliedFix(
                    rule_id=rule.id,
                    title=rule.title,
                    severity=rule.severity,
                    clause_index=index,
                    clause_heading=heading,
                    before=finding.excerpt,
                    after=rule.fix_replacement,
                )
            )
            body = new_body
        if body != span.body:
            edits.append((span.body_start, span.body_end, body))

    revised = text
    for start, end, new_body in sorted(edits, reverse=True):
        revised = revised[:start] + new_body + revised[end:]
    after = review_document(revised, rules=rules)
    return FixResult(
        revised_text=revised,
        before=before,
        after=after,
        applied=applied,
        skipped=skipped,
    )


def fix_to_dict(result: FixResult, source: str | Path) -> dict:
    """Serialize *result* (as written by ``fix --report-json`` / ``--json``)."""
    return {
        "file": str(source),
        "before": review_to_dict(result.before, source),
        "after": review_to_dict(result.after, source),
        "applied": [
            {
                "rule": fix.rule_id,
                "title": fix.title,
                "severity": fix.severity,
                "clause": fix.clause_index,
                "clause_heading": fix.clause_heading,
                "before": fix.before,
                "after": fix.after,
            }
            for fix in result.applied
        ],
        "skipped": [
            {
                "rule": fix.rule_id,
                "title": fix.title,
                "clause": fix.clause_index,
                "clause_heading": fix.clause_heading,
                "reason": fix.reason,
            }
            for fix in result.skipped
        ],
        "new_findings": [
            {
                "rule": f.rule_id,
                "title": f.title,
                "severity": f.severity,
                "clause": f.clause_index,
                "clause_heading": f.clause_heading,
                "excerpt": f.excerpt,
            }
            for f in result.new_findings
        ],
    }


def render_fix_json(result: FixResult, source: str | Path) -> str:
    """Render *result* as a JSON string (2-space indent)."""
    return json.dumps(fix_to_dict(result, source), indent=2)


def render_fix_markdown(result: FixResult, source: str | Path) -> str:
    """Render *result* as a Markdown report."""
    lines: list[str] = [f"# Fix report: {Path(source).name}", ""]
    lines.append(f"Source: `{source}`")
    lines.append(
        f"Findings: **{len(result.before.findings)}** → "
        f"**{len(result.after.findings)}** — risk: "
        f"**{result.before.risk_score} ({result.before.risk_band})** → "
        f"**{result.after.risk_score} ({result.after.risk_band})**"
    )
    lines.append(
        f"Applied: **{len(result.applied)}** fix(es), "
        f"skipped: **{len(result.skipped)}**"
    )
    lines.append("")
    if result.applied:
        lines.append("## Applied fixes")
        lines.append("")
        for fix in result.applied:
            heading = fix.clause_heading or f"Clause {fix.clause_index}"
            lines.append(
                f"### {fix.title} (clause {fix.clause_index}: {heading})"
            )
            lines.append("")
            lines.append(f"- **Rule:** `{fix.rule_id}` ({fix.severity})")
            lines.append(f"- **Before:** {fix.before!r}")
            lines.append(f"- **After:** {fix.after!r}")
            lines.append("")
    if result.skipped:
        lines.append("## Still needs a human")
        lines.append("")
        for fix in result.skipped:
            heading = fix.clause_heading or f"Clause {fix.clause_index}"
            lines.append(
                f"- **{fix.title}** (clause {fix.clause_index}: {heading}): "
                f"{fix.reason}"
            )
        lines.append("")
    if result.new_findings:
        lines.append("## New findings introduced by a fix")
        lines.append("")
        for finding in result.new_findings:
            heading = finding.clause_heading or f"Clause {finding.clause_index}"
            lines.append(
                f"- **{finding.title}** (`{finding.rule_id}`, "
                f"{finding.severity}, clause {finding.clause_index}: "
                f"{heading}): {finding.excerpt!r}"
            )
        lines.append("")
    if not result.applied and not result.skipped:
        lines.append("No risky clauses found — nothing to fix.")
        lines.append("")
    lines.append(f"> {_DISCLAIMER}")
    lines.append("")
    return "\n".join(lines)

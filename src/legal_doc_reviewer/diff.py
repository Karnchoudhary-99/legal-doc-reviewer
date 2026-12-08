"""Diff two versions of a contract, clause by clause.

Redlines are where contract review actually happens: a counterparty sends
back version 2, and the question is not "what is risky" but "what changed,
and did any change make things worse". :func:`diff_clauses` pairs clauses
across the two versions and classifies each pair as added / removed /
changed / unchanged; :func:`diff_documents` adds the review of both
versions and reports which findings appeared or disappeared.

Matching is deliberately conservative and explainable:

* Clauses are paired first on their heading, with the leading number
  stripped — "2. Payment" matches "3. Payment" after a renumber, and
  "Section 2 — Payment" matches "Payment".
* A leftover clause is paired on body similarity (token Jaccard) when it
  is clearly the same clause reworded: similarity >= 0.5, best match wins,
  each clause used at most once.
* Anything still unmatched is added (new version only) or removed (old
  version only). No guessing: an unmatched clause is never silently
  paired with a lookalike.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .clauses import split_clauses
from .rules import Rule
from .scoring import DocumentReview, Finding, review_document

__all__ = ["ClauseDiff", "ContractDiff", "diff_clauses", "diff_documents"]

#: Minimum token-Jaccard similarity to pair two clauses by body text.
_SIMILARITY_THRESHOLD = 0.5

#: A heading with its leading number / "Section N" prefix stripped.
_HEADING_NUMBER = re.compile(
    r"^\s*(?:(?:section|article|clause)\s+[0-9ivx]+\.?|[0-9]+(?:\.[0-9.]+)?\.?)\s*",
    re.IGNORECASE,
)

_WORD = re.compile(r"[a-z0-9]+")


def _heading_key(heading: str) -> str:
    """Normalised heading: number prefix stripped, lower-cased, trimmed."""
    return _HEADING_NUMBER.sub("", heading).strip().lower()


def _tokens(text: str) -> frozenset[str]:
    return frozenset(_WORD.findall(text.lower()))


def _jaccard(left: str, right: str) -> float:
    """Token Jaccard similarity of two clause bodies (0.0–1.0)."""
    a, b = _tokens(left), _tokens(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


@dataclass(frozen=True)
class ClauseDiff:
    """One clause's fate between the old and new version."""

    kind: str  # "added" | "removed" | "changed" | "unchanged"
    heading: str
    old_index: int | None  # 1-based clause number in the old version
    new_index: int | None  # 1-based clause number in the new version
    old_body: str = ""
    new_body: str = ""


def diff_clauses(
    old_text: str, new_text: str
) -> list[ClauseDiff]:
    """Pair the clauses of two contract versions.

    Returns one :class:`ClauseDiff` per clause, in new-version order
    (added and changed/unchanged clauses first, in new order), followed
    by removed clauses in old-version order.
    """
    old = split_clauses(old_text)
    new = split_clauses(new_text)
    pairs: dict[int, int] = {}  # new index -> old index
    used_old: set[int] = set()

    # Pass 1 — same heading (number-insensitive), in new-version order.
    old_by_heading: dict[str, list[int]] = {}
    for index, (heading, _body) in enumerate(old):
        key = _heading_key(heading)
        if key:
            old_by_heading.setdefault(key, []).append(index)
    for new_index, (heading, _body) in enumerate(new):
        key = _heading_key(heading)
        if not key:
            continue
        candidates = [i for i in old_by_heading.get(key, []) if i not in used_old]
        if candidates:
            pairs[new_index] = candidates[0]
            used_old.add(candidates[0])

    # Pass 2 — body similarity for whatever is left, best match first.
    remaining_new = [i for i in range(len(new)) if i not in pairs]
    remaining_old = [i for i in range(len(old)) if i not in used_old]
    scored: list[tuple[float, int, int]] = []
    for new_index in remaining_new:
        for old_index in remaining_old:
            score = _jaccard(old[old_index][1], new[new_index][1])
            if score >= _SIMILARITY_THRESHOLD:
                scored.append((score, new_index, old_index))
    scored.sort(key=lambda item: -item[0])
    for _score, new_index, old_index in scored:
        if new_index in pairs or old_index in used_old:
            continue
        pairs[new_index] = old_index
        used_old.add(old_index)

    entries: list[ClauseDiff] = []
    for new_index, (heading, body) in enumerate(new):
        if new_index in pairs:
            old_index = pairs[new_index]
            old_body = old[old_index][1]
            kind = "changed" if old_body != body else "unchanged"
            entries.append(
                ClauseDiff(
                    kind=kind,
                    heading=heading,
                    old_index=old_index + 1,
                    new_index=new_index + 1,
                    old_body=old_body,
                    new_body=body,
                )
            )
        else:
            entries.append(
                ClauseDiff(
                    kind="added",
                    heading=heading,
                    old_index=None,
                    new_index=new_index + 1,
                    new_body=body,
                )
            )
    for old_index, (heading, body) in enumerate(old):
        if old_index not in used_old:
            entries.append(
                ClauseDiff(
                    kind="removed",
                    heading=heading,
                    old_index=old_index + 1,
                    new_index=None,
                    old_body=body,
                )
            )
    return entries


@dataclass(frozen=True)
class ContractDiff:
    """The full diff of two contract versions, with the risk delta.

    ``findings_added`` are findings the new version introduces (a new
    clause, or a reworded clause that now trips a rule); ``findings_removed``
    are findings the new version resolves. Comparing rule ids per clause —
    not whole-document counts — so a fix in one clause and a new risk in
    another do not cancel each other out in the report.
    """

    entries: list[ClauseDiff]
    old_review: DocumentReview
    new_review: DocumentReview
    findings_added: list[Finding] = field(default_factory=list)
    findings_removed: list[Finding] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        """Clauses per diff kind (only kinds that occur)."""
        out: dict[str, int] = {}
        for entry in self.entries:
            out[entry.kind] = out.get(entry.kind, 0) + 1
        return out

    @property
    def risk_change(self) -> int:
        """New risk score minus old risk score (negative = safer)."""
        return self.new_review.risk_score - self.old_review.risk_score


def _findings_by_clause(
    review: DocumentReview,
) -> dict[int, dict[str, Finding]]:
    """Findings grouped by clause index, keyed by rule id."""
    grouped: dict[int, dict[str, Finding]] = {}
    for finding in review.findings:
        grouped.setdefault(finding.clause_index, {})[finding.rule_id] = finding
    return grouped


def diff_documents(
    old_text: str, new_text: str, rules: list[Rule] | None = None
) -> ContractDiff:
    """Diff two contract versions: clause pairing + findings delta.

    *rules* defaults to the built-in library; pass a custom list (e.g.
    built-ins plus user rules from ``--rules``) to diff with the same
    rules the ``review`` command would use.
    """
    entries = diff_clauses(old_text, new_text)
    old_review = review_document(old_text, rules=rules)
    new_review = review_document(new_text, rules=rules)
    old_by_clause = _findings_by_clause(old_review)
    new_by_clause = _findings_by_clause(new_review)

    added: list[Finding] = []
    removed: list[Finding] = []
    for entry in entries:
        old_rules = (
            old_by_clause.get(entry.old_index, {})
            if entry.old_index is not None
            else {}
        )
        new_rules = (
            new_by_clause.get(entry.new_index, {})
            if entry.new_index is not None
            else {}
        )
        added.extend(
            finding
            for rule_id, finding in new_rules.items()
            if rule_id not in old_rules
        )
        removed.extend(
            finding
            for rule_id, finding in old_rules.items()
            if rule_id not in new_rules
        )
    return ContractDiff(
        entries=entries,
        old_review=old_review,
        new_review=new_review,
        findings_added=added,
        findings_removed=removed,
    )


def diff_to_dict(diff: ContractDiff, old_source: str | Path, new_source: str | Path) -> dict:
    """Serialize *diff* (as written by ``--report-json``)."""
    return {
        "old_file": str(old_source),
        "new_file": str(new_source),
        "old_risk_score": diff.old_review.risk_score,
        "old_risk_band": diff.old_review.risk_band,
        "new_risk_score": diff.new_review.risk_score,
        "new_risk_band": diff.new_review.risk_band,
        "risk_change": diff.risk_change,
        "counts": diff.counts,
        "entries": [
            {
                "kind": entry.kind,
                "heading": entry.heading,
                "old_clause": entry.old_index,
                "new_clause": entry.new_index,
            }
            for entry in diff.entries
        ],
        "findings_added": [
            {
                "rule": f.rule_id,
                "title": f.title,
                "severity": f.severity,
                "clause": f.clause_index,
                "clause_heading": f.clause_heading,
                "excerpt": f.excerpt,
            }
            for f in diff.findings_added
        ],
        "findings_removed": [
            {
                "rule": f.rule_id,
                "title": f.title,
                "severity": f.severity,
                "clause": f.clause_index,
                "clause_heading": f.clause_heading,
                "excerpt": f.excerpt,
            }
            for f in diff.findings_removed
        ],
    }


def render_diff_json(
    diff: ContractDiff, old_source: str | Path, new_source: str | Path
) -> str:
    """Render *diff* as a JSON string (2-space indent)."""
    return json.dumps(diff_to_dict(diff, old_source, new_source), indent=2)


def render_diff_markdown(
    diff: ContractDiff, old_source: str | Path, new_source: str | Path
) -> str:
    """Render *diff* as a Markdown report."""
    lines: list[str] = [
        f"# Contract diff: {Path(old_source).name} → {Path(new_source).name}",
        "",
        f"Old risk: **{diff.old_review.risk_score} "
        f"({diff.old_review.risk_band})** — new risk: "
        f"**{diff.new_review.risk_score} ({diff.new_review.risk_band})** — "
        f"change: **{diff.risk_change:+d}**",
        "",
    ]
    lines.append("## Clauses")
    lines.append("")
    lines.append("| Change | Clause | Old | New |")
    lines.append("| ------ | ------ | --: | --: |")
    for entry in diff.entries:
        heading = entry.heading or "(preamble)"
        old_no = str(entry.old_index) if entry.old_index is not None else "—"
        new_no = str(entry.new_index) if entry.new_index is not None else "—"
        lines.append(f"| {entry.kind} | {heading} | {old_no} | {new_no} |")
    lines.append("")
    if diff.findings_added:
        lines.append("## New risks introduced")
        lines.append("")
        for finding in diff.findings_added:
            heading = finding.clause_heading or f"Clause {finding.clause_index}"
            lines.append(
                f"- **{finding.severity.upper()}** {finding.title} "
                f"(clause {finding.clause_index}: {heading}) — "
                f"matched {finding.excerpt!r}"
            )
        lines.append("")
    if diff.findings_removed:
        lines.append("## Risks resolved")
        lines.append("")
        for finding in diff.findings_removed:
            heading = finding.clause_heading or f"Clause {finding.clause_index}"
            lines.append(
                f"- **{finding.severity.upper()}** {finding.title} "
                f"(clause {finding.clause_index}: {heading})"
            )
        lines.append("")
    if not diff.findings_added and not diff.findings_removed:
        lines.append("No findings appeared or disappeared.")
        lines.append("")
    lines.append(
        "> This is a pattern-based review aid, not legal advice. "
        "Have a lawyer read the contract before signing."
    )
    lines.append("")
    return "\n".join(lines)

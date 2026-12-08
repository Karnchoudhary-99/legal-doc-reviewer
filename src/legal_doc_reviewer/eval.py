"""Golden-set evaluation: precision / recall / F1 per rule.

Each golden case is one clause with the rules it should trigger. A rule
scores a true positive when it fires on a case that expects it, a false
positive when it fires on a case that does not expect it (including a
benign near-miss — or another rule's risky case), and a false negative
when it stays quiet on a case that expects it.

Scores are micro-averaged over all rules, so one over-greedy rule cannot
hide behind thirteen quiet ones. ``evaluate`` is also the CI gate:
``legal-doc-reviewer evaluate`` exits non-zero below the F1 threshold.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .golden import GOLD_CASES, GoldCase
from .rules import RULES
from .scoring import review_clause

__all__ = ["EvalReport", "RuleScore", "evaluate", "render_markdown"]


def _prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return precision, recall, f1


@dataclass(frozen=True)
class RuleScore:
    """Precision/recall/F1 for one rule over the golden set."""

    rule_id: str
    tp: int
    fp: int
    fn: int

    @property
    def precision(self) -> float:
        return _prf(self.tp, self.fp, self.fn)[0]

    @property
    def recall(self) -> float:
        return _prf(self.tp, self.fp, self.fn)[1]

    @property
    def f1(self) -> float:
        return _prf(self.tp, self.fp, self.fn)[2]


@dataclass(frozen=True)
class EvalReport:
    """The full golden-set evaluation."""

    cases: int
    per_rule: tuple[RuleScore, ...] = ()
    exact_match_cases: int = 0
    failures: tuple[str, ...] = field(default_factory=tuple)

    @property
    def precision(self) -> float:
        tp = sum(s.tp for s in self.per_rule)
        fp = sum(s.fp for s in self.per_rule)
        return _prf(tp, fp, 0)[0]

    @property
    def recall(self) -> float:
        tp = sum(s.tp for s in self.per_rule)
        fn = sum(s.fn for s in self.per_rule)
        return _prf(tp, 0, fn)[1]

    @property
    def f1(self) -> float:
        return _prf(
            sum(s.tp for s in self.per_rule),
            sum(s.fp for s in self.per_rule),
            sum(s.fn for s in self.per_rule),
        )[2]

    @property
    def exact_match_rate(self) -> float:
        return self.exact_match_cases / self.cases if self.cases else 1.0


def evaluate(cases: list[GoldCase] | None = None) -> EvalReport:
    """Score the rule library against *cases* (default: the golden set)."""
    cases = GOLD_CASES if cases is None else cases
    counts: dict[str, list[int]] = {rule.id: [0, 0, 0] for rule in RULES}
    exact = 0
    failures: list[str] = []
    for case in cases:
        # Empty heading: the case id is a label, not clause text — passing
        # it as the heading would let a rule match its own name.
        fired = {f.rule_id for f in review_clause("", case.text, 1)}
        expected = set(case.expected)
        if fired == expected:
            exact += 1
        else:
            missing = sorted(expected - fired)
            extra = sorted(fired - expected)
            detail = []
            if missing:
                detail.append(f"missed {missing}")
            if extra:
                detail.append(f"extra {extra}")
            failures.append(f"{case.id}: {'; '.join(detail)}")
        for rule_id in expected:
            if rule_id in fired:
                counts[rule_id][0] += 1
            else:
                counts[rule_id][2] += 1
        for rule_id in fired - expected:
            counts[rule_id][1] += 1
    per_rule = tuple(
        RuleScore(rule_id=rule.id, tp=c[0], fp=c[1], fn=c[2])
        for rule, c in ((r, counts[r.id]) for r in RULES)
    )
    return EvalReport(
        cases=len(cases),
        per_rule=per_rule,
        exact_match_cases=exact,
        failures=tuple(failures),
    )


def render_markdown(report: EvalReport) -> str:
    """Render an evaluation report as a Markdown table."""
    lines = [
        "# Golden-set evaluation",
        "",
        f"Cases: **{report.cases}** — exact match: "
        f"**{report.exact_match_cases}/{report.cases} "
        f"({report.exact_match_rate:.0%})**",
        f"Micro precision: **{report.precision:.3f}** — recall: "
        f"**{report.recall:.3f}** — F1: **{report.f1:.3f}**",
        "",
        "| Rule | TP | FP | FN | Precision | Recall | F1 |",
        "| ---- | -: | -: | -: | --------: | -----: | -: |",
    ]
    for score in report.per_rule:
        lines.append(
            f"| `{score.rule_id}` | {score.tp} | {score.fp} | {score.fn} | "
            f"{score.precision:.3f} | {score.recall:.3f} | {score.f1:.3f} |"
        )
    lines.append("")
    if report.failures:
        lines.append("## Failures")
        lines.append("")
        for failure in report.failures:
            lines.append(f"- {failure}")
        lines.append("")
    else:
        lines.append("No failures — every golden case matched exactly.")
        lines.append("")
    return "\n".join(lines)

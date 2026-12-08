"""Tests for golden-set evaluation (metrics + the evaluate CLI)."""

from __future__ import annotations

from legal_doc_reviewer.cli import main
from legal_doc_reviewer.eval import evaluate, render_markdown
from legal_doc_reviewer.golden import GOLD_CASES, GoldCase


def test_golden_set_covers_every_rule_once():
    risky = {c.id for c in GOLD_CASES if c.id.endswith("-risky")}
    benign = {c.id for c in GOLD_CASES if c.id.endswith("-benign")}
    negated = [
        c for c in GOLD_CASES
        if not c.id.endswith(("-risky", "-benign"))
    ]
    assert len(GOLD_CASES) == 33
    assert len(risky) == 14 and len(benign) == 14
    assert len(negated) == 5 and all(c.expected == () for c in negated)
    assert {c.id.rsplit("-", 1)[0] for c in GOLD_CASES
            if c.id.endswith(("-risky", "-benign"))} == {
        "unlimited-liability",
        "low-liability-cap",
        "uncapped-indemnity",
        "one-sided-indemnity",
        "termination-for-convenience",
        "short-termination-notice",
        "auto-renewal",
        "immediate-payment-on-termination",
        "steep-late-interest",
        "long-payment-terms",
        "perpetual-confidentiality",
        "broad-ip-assignment",
        "unilateral-amendment",
        "non-compete",
    }


def test_evaluate_golden_set_is_perfect():
    report = evaluate()
    assert report.cases == 33
    assert report.exact_match_cases == 33
    assert report.failures == ()
    assert report.precision == 1.0
    assert report.recall == 1.0
    assert report.f1 == 1.0
    assert all(s.f1 == 1.0 for s in report.per_rule)


def test_evaluate_counts_false_positive():
    # A benign clause that wrongly fires a rule: 1 FP, no FN.
    cases = [
        GoldCase(id="x", text="Late payment accrues interest at 1.5% per month.",
                 expected=()),
    ]
    report = evaluate(cases)
    steep = next(s for s in report.per_rule if s.rule_id == "steep-late-interest")
    assert (steep.tp, steep.fp, steep.fn) == (0, 1, 0)
    assert steep.precision == 0.0
    assert report.f1 == 0.0
    assert report.failures == ("x: extra ['steep-late-interest']",)


def test_evaluate_counts_false_negative():
    # A risky clause the rule misses: 1 FN, no FP.
    cases = [
        GoldCase(id="y", text="The vendor's liability shall be unlimited.",
                 expected=("low-liability-cap",)),
    ]
    report = evaluate(cases)
    low_cap = next(s for s in report.per_rule if s.rule_id == "low-liability-cap")
    assert (low_cap.tp, low_cap.fp, low_cap.fn) == (0, 0, 1)
    assert low_cap.recall == 0.0
    # ...and unlimited-liability fired as an extra, so it is an FP there.
    unlimited = next(
        s for s in report.per_rule if s.rule_id == "unlimited-liability"
    )
    assert unlimited.fp == 1


def test_render_markdown_has_table_and_scores():
    md = render_markdown(evaluate())
    assert md.startswith("# Golden-set evaluation")
    assert "33/33" in md
    assert "| `auto-renewal` | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |" in md
    assert "No failures" in md


def test_evaluate_cli_exits_0(capsys):
    assert main(["evaluate"]) == 0
    out = capsys.readouterr().out
    assert "Golden-set evaluation" in out
    assert "F1: **1.000**" in out


def test_evaluate_cli_min_f1_threshold_exits_1(capsys):
    # 1.0 F1 cannot clear a 1.01 threshold, so the gate must trip.
    assert main(["evaluate", "--min-f1", "1.01"]) == 1
    assert "below the 1.010 threshold" in capsys.readouterr().err


def test_evaluate_cli_report_written(tmp_path):
    report = tmp_path / "eval.md"
    assert main(["evaluate", "--report-md", str(report)]) == 0
    assert "Golden-set evaluation" in report.read_text(encoding="utf-8")

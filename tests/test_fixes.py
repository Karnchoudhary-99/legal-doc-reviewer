"""Tests for automatic fixes (fixes.py) and clause spans (clauses.py)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from legal_doc_reviewer.clauses import (
    split_clauses,
    split_clauses_with_spans,
)
from legal_doc_reviewer.fixes import (
    apply_fixes,
    render_fix_json,
    render_fix_markdown,
)
from legal_doc_reviewer.golden import GOLD_CASES
from legal_doc_reviewer.rules import RULES, Rule, get_rule

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE = (FIXTURES / "sample_contract.txt").read_text(encoding="utf-8")

MULTI_CLAUSE = """PREAMBLE

This agreement is between Acme and Beta.

1. Payment
Acme shall pay invoices within 90 days of receipt.
Late payment accrues interest at 1.5% per month.

2. Liability
The vendor's liability shall be unlimited and without any cap.

3. Renewal
This agreement shall automatically renew for successive one-year
terms unless either party gives notice.
"""


def test_spans_agree_with_split_clauses():
    for text in (SAMPLE, MULTI_CLAUSE):
        plain = split_clauses(text)
        spans = split_clauses_with_spans(text)
        assert len(spans) == len(plain)
        for (heading, body), span in zip(plain, spans):
            assert span.heading == heading
            assert " ".join(span.body.split()) == body
            assert text[span.body_start:span.body_end] == span.body


def test_spans_reconstruction_is_identity():
    # Splicing the spans back into the text changes nothing.
    for text in (SAMPLE, MULTI_CLAUSE):
        spans = split_clauses_with_spans(text)
        rebuilt = text
        for span in sorted(spans, reverse=True, key=lambda s: s.body_start):
            rebuilt = (
                rebuilt[:span.body_start] + span.body + rebuilt[span.body_end:]
            )
        assert rebuilt == text


def test_spans_skip_empty_clauses():
    text = "1. Empty\n\n2. Full\nSome body text.\n"
    spans = split_clauses_with_spans(text)
    assert [(s.heading, s.body) for s in spans] == [
        ("2. Full", "Some body text.")
    ]
    assert split_clauses(text) == [("2. Full", "Some body text.")]


@pytest.mark.parametrize(
    "case",
    [c for c in GOLD_CASES if c.expected],
    ids=[c.id for c in GOLD_CASES if c.expected],
)
def test_every_fixable_rule_clears_its_golden_risky_case(case):
    """Applying a fix must stop its own rule firing — or be manual-only."""
    rule = get_rule(case.expected[0])
    result = apply_fixes(case.text)
    assert not result.new_findings
    if rule.auto_fixable:
        assert rule.id not in {f.rule_id for f in result.after.findings}
        assert any(a.rule_id == rule.id for a in result.applied)
    else:
        # Manual-only rules: text untouched, finding reported as skipped.
        assert result.revised_text == case.text
        assert not result.applied
        assert any(s.rule_id == rule.id for s in result.skipped)
        assert "manual" in result.skipped[0].reason


def test_fixes_leave_benign_cases_untouched():
    for case in GOLD_CASES:
        if case.expected:
            continue
        result = apply_fixes(case.text)
        assert result.revised_text == case.text
        assert not result.applied
        assert not result.skipped


def test_sample_contract_fixed_to_zero_risk():
    result = apply_fixes(SAMPLE)
    assert len(result.before.findings) == 3
    assert result.before.risk_score == 9
    assert {a.rule_id for a in result.applied} == {
        "steep-late-interest",
        "termination-for-convenience",
        "immediate-payment-on-termination",
    }
    assert not result.skipped
    assert not result.new_findings
    assert len(result.after.findings) == 0
    assert result.after.risk_score == 0
    assert result.after.risk_band == "Low"
    assert "interest at 0.5% per month" in result.revised_text
    assert "for convenience" not in result.revised_text
    assert "immediately due" not in result.revised_text


def test_untouched_clauses_preserved_byte_for_byte():
    result = apply_fixes(SAMPLE)
    # The preamble, services clause and liability clause carry no
    # findings: they must survive the rewrite untouched.
    for fragment in (
        "MASTER SERVICES AGREEMENT",
        "This Master Services Agreement is entered into between Acme Corp and Beta Ltd.",
        "1. Services\nBeta shall provide the consulting services described in each Statement of Work.",
        "Neither party shall be liable for any indirect, incidental or consequential\n"
        "damages. Each party's total liability shall not exceed the fees paid in the\n"
        "twelve months before the claim.",
    ):
        assert fragment in result.revised_text


def test_two_findings_in_one_clause_both_fixed():
    text = (
        "1. Payment\n"
        "Acme shall pay invoices within 90 days of receipt. "
        "Late payment accrues interest at 1.5% per month.\n"
    )
    result = apply_fixes(text)
    assert {a.rule_id for a in result.applied} == {
        "long-payment-terms",
        "steep-late-interest",
    }
    assert not result.after.findings
    assert "within 30 days" in result.revised_text
    assert "interest at 0.5% per month" in result.revised_text


def test_fix_is_idempotent():
    first = apply_fixes(SAMPLE)
    second = apply_fixes(first.revised_text)
    assert not second.applied
    assert not second.skipped
    assert second.revised_text == first.revised_text
    assert not second.after.findings


def test_custom_rule_fix_applied():
    custom = Rule(
        id="no-arbitration-ca",
        title="Arbitration in California",
        category="general",
        severity="medium",
        patterns=(r"arbitrat\w+.{0,60}california",),
        explanation="Arbitration in California is inconvenient.",
        suggestion="Move arbitration to Delaware.",
        fix_pattern=r"arbitrat\w+.{0,60}california",
        fix_replacement="arbitration in Delaware",
    )
    text = "1. Disputes\nAll disputes go to arbitration in California.\n"
    result = apply_fixes(text, rules=[*RULES, custom])
    assert any(a.rule_id == "no-arbitration-ca" for a in result.applied)
    assert "arbitration in Delaware" in result.revised_text
    assert not result.after.findings


def test_fix_report_renderers():
    result = apply_fixes(SAMPLE)
    md = render_fix_markdown(result, "sample_contract.txt")
    assert md.startswith("# Fix report: sample_contract.txt")
    assert "Findings: **3** → **0**" in md
    assert "risk: **9 (Low)** → **0 (Low)**" in md
    assert "Steep late-payment interest" in md
    assert "not legal advice" in md
    data = json.loads(render_fix_json(result, "sample_contract.txt"))
    assert data["before"]["risk_score"] == 9
    assert data["after"]["risk_score"] == 0
    assert len(data["applied"]) == 3
    assert data["skipped"] == []
    assert data["new_findings"] == []
    assert data["applied"][0]["before"]
    assert data["applied"][0]["after"]


def test_rule_fix_fields_validated():
    with pytest.raises(ValueError, match="both fix_pattern and"):
        Rule(
            id="half-fix",
            title="Half a fix",
            category="general",
            severity="low",
            patterns=(r"foo",),
            fix_pattern=r"foo",
        )
    with pytest.raises(ValueError, match="invalid fix regex"):
        Rule(
            id="bad-fix",
            title="Bad fix regex",
            category="general",
            severity="low",
            patterns=(r"foo",),
            fix_pattern=r"foo(",
            fix_replacement="bar",
        )
    rule = get_rule("non-compete")
    assert not rule.auto_fixable
    assert get_rule("unlimited-liability").auto_fixable

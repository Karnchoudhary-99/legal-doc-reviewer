"""Tests for the risk rule library and the clause scorer.

Each rule gets a positive snippet (must fire) and a benign near-miss
(must not fire), so a pattern that is too greedy fails loudly here.
"""

from __future__ import annotations

import pytest

from legal_doc_reviewer.golden import GOLD_CASES
from legal_doc_reviewer.rules import RULES, get_rule, match_rule
from legal_doc_reviewer.scoring import (
    DocumentReview,
    Finding,
    review_clause,
    review_document,
)

# rule id -> (risky text, benign text), built from the golden set so the
# test pairs and the evaluation ground truth can never drift apart.
# Only the "-risky" / "-benign" pairs build the map; negation near-misses
# (ids ending in neither) are covered by test_negation_cases_stay_quiet.
CASES: dict[str, tuple[str, str]] = {}
for _case in GOLD_CASES:
    _rule_id, _kind = _case.id.rsplit("-", 1)
    if _kind not in ("risky", "benign"):
        continue
    _risky, _benign = CASES.get(_rule_id, ("", ""))
    CASES[_rule_id] = (
        _case.text if _kind == "risky" else _risky,
        _case.text if _kind == "benign" else _benign,
    )


def test_every_rule_has_cases():
    assert set(CASES) == {rule.id for rule in RULES}


@pytest.mark.parametrize("rule_id", sorted(CASES))
def test_rule_fires_on_risky_text(rule_id):
    risky, _ = CASES[rule_id]
    assert match_rule(get_rule(rule_id), risky) is not None


@pytest.mark.parametrize("rule_id", sorted(CASES))
def test_rule_quiet_on_benign_text(rule_id):
    _, benign = CASES[rule_id]
    assert match_rule(get_rule(rule_id), benign) is None


@pytest.mark.parametrize(
    "case",
    [c for c in GOLD_CASES if c.id.rsplit("-", 1)[1] not in ("risky", "benign")],
    ids=[c.id for c in GOLD_CASES if c.id.rsplit("-", 1)[1] not in ("risky", "benign")],
)
def test_negation_cases_stay_quiet(case):
    """Negated near-misses must not fire any rule at all."""
    assert review_clause("", case.text, 1) == []


def test_rule_ids_unique_and_severities_valid():
    ids = [rule.id for rule in RULES]
    assert len(ids) == len(set(ids))
    assert all(rule.severity in ("high", "medium", "low") for rule in RULES)


def test_unknown_rule_id_raises():
    with pytest.raises(KeyError):
        get_rule("no-such-rule")


def test_review_clause_sorts_worst_first():
    text = (
        "The supplier shall indemnify Acme against all losses without any "
        "limitation. Confidentiality obligations shall survive in perpetuity."
    )
    findings = review_clause("Clause X", text, 1)
    assert [f.severity for f in findings] == ["high", "low"]
    assert findings[0].rule_id == "uncapped-indemnity"


def test_review_document_on_sample_contract():
    from pathlib import Path

    text = (Path(__file__).parent / "fixtures" / "sample_contract.txt").read_text()
    review = review_document(text)
    assert review.clauses_reviewed == 5
    assert review.counts == {"medium": 2, "low": 1}
    assert {f.rule_id for f in review.findings} == {
        "steep-late-interest",
        "termination-for-convenience",
        "immediate-payment-on-termination",
    }
    assert review.riskiest == []


def test_review_document_empty_text():
    review = review_document("")
    assert review.clauses_reviewed == 0
    assert review.findings == []
    assert review.counts == {}


def test_risk_score_weights_and_bands():
    # Sample contract: 2 medium + 1 low -> 2*4 + 1 = 9, band Low.
    from pathlib import Path

    text = (Path(__file__).parent / "fixtures" / "sample_contract.txt").read_text()
    review = review_document(text)
    assert review.risk_score == 9
    assert review.risk_band == "Low"


def test_risk_score_empty_document_is_zero():
    review = review_document("")
    assert review.risk_score == 0
    assert review.risk_band == "Low"


def test_risk_band_thresholds():
    def review_with(*severities: str) -> "DocumentReview":
        findings = [
            Finding(
                rule_id=f"r{i}", title="t", category="general",
                severity=sev, clause_heading="", clause_index=1,
                excerpt="x", explanation="e", suggestion="s",
            )
            for i, sev in enumerate(severities)
        ]
        return DocumentReview(clauses_reviewed=1, findings=findings)

    assert review_with("high").risk_score == 10
    assert review_with("high").risk_band == "Moderate"
    assert review_with("high", "high", "medium", "low").risk_band == "High"
    assert review_with(*(["high"] * 5)).risk_band == "Critical"
    assert review_with(*(["high"] * 20)).risk_score == 100
    assert review_with("low", "low").risk_score == 2

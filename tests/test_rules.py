"""Tests for the risk rule library and the clause scorer.

Each rule gets a positive snippet (must fire) and a benign near-miss
(must not fire), so a pattern that is too greedy fails loudly here.
"""

from __future__ import annotations

import pytest

from legal_doc_reviewer.golden import GOLD_CASES
from legal_doc_reviewer.rules import RULES, get_rule, match_rule
from legal_doc_reviewer.scoring import review_clause, review_document

# rule id -> (risky text, benign text), built from the golden set so the
# test pairs and the evaluation ground truth can never drift apart.
CASES: dict[str, tuple[str, str]] = {}
for _case in GOLD_CASES:
    _rule_id, _kind = _case.id.rsplit("-", 1)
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

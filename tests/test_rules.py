"""Tests for the risk rule library and the clause scorer.

Each rule gets a positive snippet (must fire) and a benign near-miss
(must not fire), so a pattern that is too greedy fails loudly here.
"""

from __future__ import annotations

import pytest

from legal_doc_reviewer.rules import RULES, get_rule, match_rule
from legal_doc_reviewer.scoring import review_clause, review_document

# rule id -> (risky text, benign text)
CASES: dict[str, tuple[str, str]] = {
    "unlimited-liability": (
        "The vendor's liability shall be unlimited and without any cap.",
        "Each party's total liability shall not exceed the fees paid in "
        "the twelve months before the claim.",
    ),
    "low-liability-cap": (
        "Aggregate liability shall not exceed one month's fees.",
        "Aggregate liability shall not exceed the fees paid in the twelve "
        "months before the claim.",
    ),
    "uncapped-indemnity": (
        "The supplier shall indemnify Acme against all losses, damages and "
        "claims without any limitation.",
        "The supplier shall indemnify Acme for losses caused by the "
        "supplier's negligence, up to the liability cap.",
    ),
    "one-sided-indemnity": (
        "Beta shall indemnify and hold harmless Acme at its sole cost.",
        "Each party shall indemnify the other for third-party claims "
        "arising from its own breach.",
    ),
    "termination-for-convenience": (
        "Either party may terminate this agreement for convenience.",
        "Either party may terminate this agreement for material breach "
        "that is not cured within 30 days.",
    ),
    "short-termination-notice": (
        "Either party may terminate on 7 days' written notice.",
        "Either party may terminate on 90 days' written notice.",
    ),
    "auto-renewal": (
        "This agreement shall automatically renew for successive one-year "
        "terms unless either party gives notice.",
        "This agreement ends on the expiry date unless both parties agree "
        "in writing to renew it.",
    ),
    "immediate-payment-on-termination": (
        "On termination, all unpaid fees become immediately due.",
        "On termination, fees for work already delivered remain payable "
        "on their normal due dates.",
    ),
    "steep-late-interest": (
        "Late payment accrues interest at 1.5% per month.",
        "Late payment accrues interest at 0.5% per month.",
    ),
    "long-payment-terms": (
        "Acme shall pay invoices within 90 days of receipt.",
        "Acme shall pay all undisputed invoices within 30 days of receipt.",
    ),
    "perpetual-confidentiality": (
        "Confidentiality obligations shall survive in perpetuity.",
        "Confidentiality obligations survive for three years after "
        "disclosure.",
    ),
    "broad-ip-assignment": (
        "All right, title and interest in all work product shall be the "
        "sole property of Acme.",
        "Acme owns the deliverables created for this engagement; the "
        "contractor keeps its pre-existing IP.",
    ),
    "unilateral-amendment": (
        "Acme reserves the right to amend these terms at any time without "
        "notice.",
        "No amendment is valid unless agreed in writing by both parties.",
    ),
    "non-compete": (
        "The contractor shall not directly compete with Acme for 12 months.",
        "Nothing in this agreement restricts either party's general "
        "business.",
    ),
}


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

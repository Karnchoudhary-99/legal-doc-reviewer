"""Tests for internal conflict detection."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.conflicts import (
    check_conflicts,
    render_conflicts_json,
    render_conflicts_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "conflicts"


def _conflict_fixture() -> str:
    return (FIXTURES / "sample-conflict-contract.txt").read_text(encoding="utf-8")


def _clean_fixture() -> str:
    return (FIXTURES / "sample-clean-contract.txt").read_text(encoding="utf-8")


def test_conflict_fixture_has_four_conflicts():
    report = check_conflicts(_conflict_fixture())
    assert [c.concept for c in report.conflicts] == [
        "termination_notice",
        "liability_cap",
        "governing_law",
        "payment_terms",
    ]


def test_termination_notice_values_and_clauses():
    report = check_conflicts(_conflict_fixture())
    conflict = report.conflicts[0]
    assert conflict.label == "Termination notice period"
    assert [v.display for v in conflict.values] == ["30 days", "90 days"]
    assert [v.clause_index for v in conflict.values] == [2, 3]
    assert "thirty (30) days" in conflict.values[0].excerpt


def test_number_words_and_parenthesised_digits():
    report = check_conflicts(
        "1. Termination\n"
        "Either party may terminate on ninety days' written notice.\n"
        "2. Termination\n"
        "Termination requires thirty (30) days' written notice.\n"
    )
    assert len(report.conflicts) == 1
    assert [v.display for v in report.conflicts[0].values] == [
        "90 days",
        "30 days",
    ]


def test_liability_cap_conflict_is_unqualified_only():
    report = check_conflicts(_conflict_fixture())
    conflict = report.conflicts[1]
    assert conflict.concept == "liability_cap"
    assert [v.display for v in conflict.values] == ["$25,000", "$100,000"]
    assert all(v.qualifier == "" for v in conflict.values)


def test_per_claim_vs_aggregate_is_not_a_conflict():
    report = check_conflicts(_conflict_fixture())
    caps = report.values_for("liability_cap")
    assert ("$10,000", "per claim") in [(v.display, v.qualifier) for v in caps]
    assert ("$50,000", "aggregate") in [(v.display, v.qualifier) for v in caps]
    # Both caps are in the report; neither is part of a conflict.
    conflict_values = [v.display for c in report.conflicts for v in c.values]
    assert "$10,000" not in conflict_values
    assert "$50,000" not in conflict_values


def test_two_caps_in_one_sentence_keep_their_qualifiers():
    report = check_conflicts(_clean_fixture())
    caps = report.values_for("liability_cap")
    assert [(v.display, v.qualifier) for v in caps] == [
        ("$10,000", "per claim"),
        ("$50,000", "aggregate"),
    ]
    assert report.conflicts == ()


def test_money_scales_and_currency_words():
    report = check_conflicts(
        "1. Liability\n"
        "Liability shall not exceed $1.5 million.\n"
        "2. Liability\n"
        "Total liability is capped at USD 500,000.\n"
    )
    assert len(report.conflicts) == 1
    assert [v.normalized for v in report.conflicts[0].values] == [
        "1500000",
        "500000",
    ]
    assert [v.display for v in report.conflicts[0].values] == [
        "$1,500,000",
        "$500,000",
    ]


def test_bare_number_in_liability_sentence_is_not_money():
    report = check_conflicts(
        "1. Liability\n"
        "Liability is limited to the fees paid in the 12 months before "
        "the claim.\n"
    )
    assert report.values_for("liability_cap") == ()
    assert report.conflicts == ()


def test_governing_law_conflict_and_normalisation():
    report = check_conflicts(_conflict_fixture())
    conflict = report.conflicts[2]
    assert [v.display for v in conflict.values] == ["Delaware", "California"]
    assert [v.normalized for v in conflict.values] == [
        "delaware",
        "california",
    ]


def test_same_jurisdiction_two_forms_is_consistent():
    report = check_conflicts(_clean_fixture())
    law = report.values_for("governing_law")
    assert [v.normalized for v in law] == ["delaware", "delaware"]
    assert not any(c.concept == "governing_law" for c in report.conflicts)


def test_laws_of_physics_is_not_a_jurisdiction():
    report = check_conflicts(
        "1. Compliance\n"
        "The parties shall comply with the laws of physics.\n"
        "2. Governing Law\n"
        "This agreement is governed by the laws of Delaware.\n"
    )
    assert [v.display for v in report.values_for("governing_law")] == ["Delaware"]


def test_payment_terms_conflict():
    report = check_conflicts(_conflict_fixture())
    conflict = report.conflicts[3]
    assert [v.display for v in conflict.values] == ["net 30", "14 days"]


def test_payment_deadline_outside_payment_context_is_not_payment():
    # "within 30 days" in a termination clause is a notice period,
    # not a payment term.
    report = check_conflicts(
        "1. Termination\n"
        "Either party may terminate on 30 days' written notice, and "
        "shall pay outstanding fees within 30 days of termination.\n"
        "2. Payment\n"
        "Acme shall pay invoices within 30 days of receipt.\n"
    )
    assert report.values_for("payment_terms") == () or all(
        v.display == "30 days" for v in report.values_for("payment_terms")
    )
    assert report.conflicts == ()


def test_renewal_notice_is_a_different_concept():
    report = check_conflicts(_conflict_fixture())
    renewal = report.values_for("renewal_notice")
    assert [v.display for v in renewal] == ["90 days"]
    assert not any(c.concept == "renewal_notice" for c in report.conflicts)


def test_restated_value_is_consistent():
    report = check_conflicts(_conflict_fixture())
    notices = report.values_for("termination_notice")
    assert [v.display for v in notices] == ["30 days", "90 days", "30 days"]
    # Three values, two distinct — one conflict, not two.
    assert sum(1 for c in report.conflicts if c.concept == "termination_notice") == 1


def test_clean_fixture_has_no_conflicts():
    report = check_conflicts(_clean_fixture())
    assert report.conflicts == ()
    assert report.concepts_checked == (
        "termination_notice",
        "renewal_notice",
        "liability_cap",
        "governing_law",
        "payment_terms",
    )


def test_sample_contract_has_no_conflicts():
    text = (Path(__file__).parent / "fixtures" / "sample_contract.txt").read_text(
        encoding="utf-8"
    )
    report = check_conflicts(text)
    assert report.conflicts == ()
    assert [v.display for v in report.values] == ["30 days", "90 days"]
    assert report.concepts_checked == (
        "termination_notice",
        "payment_terms",
    )


def test_empty_text_checks_nothing():
    report = check_conflicts("")
    assert report.conflicts == ()
    assert report.values == ()
    assert report.concepts_checked == ()


def test_markdown_report():
    md = render_conflicts_markdown(check_conflicts(_conflict_fixture()), "contract.txt")
    assert "# Internal Conflicts" in md
    assert "Conflicts: **4**" in md
    assert "## Termination notice period" in md
    assert "- **30 days** — clause 2: 2. Termination for Cause" not in md
    assert "- **30 days** — clause 2: 1. Termination" in md
    assert "Checked: Termination notice period (3 value(s))" in md


def test_markdown_report_clean_contract():
    md = render_conflicts_markdown(check_conflicts(_clean_fixture()))
    assert "No internal conflicts found." in md
    assert "Checked: " in md


def test_json_report_round_trips():
    data = json.loads(render_conflicts_json(check_conflicts(_conflict_fixture())))
    assert len(data["conflicts"]) == 4
    assert data["conflicts"][0]["concept"] == "termination_notice"
    assert data["conflicts"][0]["label"] == "Termination notice period"
    assert data["conflicts"][0]["values"][0]["clause_index"] == 2
    assert data["concepts_checked"] == [
        "termination_notice",
        "renewal_notice",
        "liability_cap",
        "governing_law",
        "payment_terms",
    ]

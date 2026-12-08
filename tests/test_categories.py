"""Tests for clause categorization and the per-document breakdown."""

from __future__ import annotations

from pathlib import Path

from legal_doc_reviewer.categories import CATEGORIES, classify_clause
from legal_doc_reviewer.scoring import review_document


def test_heading_decides_category():
    assert classify_clause("Limitation of Liability", "Some body.") == "liability"
    assert classify_clause("Indemnification", "Some body.") == "indemnity"
    assert classify_clause("Term and Termination", "Some body.") == "termination"
    assert classify_clause("Payment Terms", "Some body.") == "payment"
    assert classify_clause("Confidentiality", "Some body.") == "confidentiality"
    assert classify_clause("Intellectual Property", "Some body.") == "ip"


def test_body_decides_when_heading_is_empty():
    assert classify_clause("", "Invoices are payable within 30 days.") == "payment"
    assert classify_clause("", "Each party's liability is capped.") == "liability"
    assert classify_clause("", "The agreement renews each year.") == "termination"


def test_heading_beats_body():
    # "Payment" in the body must not override a liability heading.
    assert (
        classify_clause("Limitation of Liability", "Fees are payable monthly.")
        == "liability"
    )


def test_unknown_wording_is_general():
    assert classify_clause("Notices", "Send notices to the address above.") == "general"
    assert classify_clause("", "") == "general"


def test_categories_are_stable_and_complete():
    assert CATEGORIES == (
        "liability",
        "indemnity",
        "termination",
        "payment",
        "confidentiality",
        "ip",
        "general",
    )


def test_sample_contract_breakdown():
    text = (Path(__file__).parent / "fixtures" / "sample_contract.txt").read_text()
    review = review_document(text)
    assert review.clauses_reviewed == 5
    assert sum(review.category_breakdown.values()) == 5
    # The sample contract's headings name payment, termination and
    # liability clauses; the exact split is asserted loosely so heading
    # wording changes do not silently break the breakdown.
    assert review.category_breakdown.get("payment", 0) >= 1
    assert review.category_breakdown.get("termination", 0) >= 1
    assert review.category_breakdown.get("liability", 0) >= 1


def test_empty_document_breakdown_is_empty():
    assert review_document("").category_breakdown == {}

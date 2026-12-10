"""Tests for the unified full review (full_review.py)."""

from __future__ import annotations

from pathlib import Path

from legal_doc_reviewer.full_review import run_full_review

FIXTURES = Path(__file__).parent / "fixtures"

CLEAN = (
    "MASTER SERVICES AGREEMENT\n"
    "\n"
    "This agreement is entered into between Acme Corp and Beta Ltd.\n"
    "\n"
    "1. Services\n"
    "Beta shall provide the consulting services.\n"
    "\n"
    "2. Payment\n"
    "Acme shall pay all undisputed invoices within 30 days of receipt.\n"
    "\n"
    "3. Term\n"
    "The initial term of this agreement is 2 years.\n"
    "\n"
    "4. Limitation of Liability\n"
    "Each party's total liability shall not exceed the fees paid in the\n"
    "twelve months before the claim.\n"
    "\n"
    "5. Termination\n"
    "Either party may terminate for material breach on 30 days' written\n"
    "notice.\n"
    "\n"
    "6. Governing Law\n"
    "This agreement is governed by the laws of Delaware.\n"
    "\n"
    "7. Intellectual Property\n"
    "All right, title and interest in the work product shall vest in\n"
    "the client on payment of the fees. Each party retains ownership\n"
    "of its pre-existing intellectual property.\n"
)

RISKY = (
    "1. Services\n"
    "Beta shall provide the services described in Section 9.\n"
    "Contact the vendor at jane@example.com for support.\n"
    "\n"
    "2. Liability\n"
    "The vendor's liability shall be unlimited and without any cap.\n"
    "\n"
    "3. Payment\n"
    "Acme shall pay within 30 days. The \"Payment Schedule\" sets the fees.\n"
)


def test_sample_contract_aggregates_every_section():
    text = (FIXTURES / "sample_contract.txt").read_text(encoding="utf-8")
    full = run_full_review(text, source="sample_contract.txt")
    assert full.source == "sample_contract.txt"
    assert len(full.review.findings) == 3
    assert full.summary.parties == ["Acme Corp", "Beta Ltd"]
    assert len(full.obligations) == 2
    assert [u.term for u in full.defined_terms.undefined] == [
        "Statement of Work"
    ]
    assert not full.xrefs.dangling
    assert not full.pii
    # The sample MSA is missing the governing-law and IP clauses its
    # type is expected to carry.
    assert [m.key for m in full.missing.missing] == [
        "governing_law",
        "ip",
    ]


def test_clean_contract_is_ready_to_sign():
    full = run_full_review(CLEAN)
    assert full.verdict == "Ready to sign"
    assert full.open_issues == 0
    assert full.summary.term == "2 years"
    assert full.summary.payment_days == 30


def test_high_finding_blocks_signing():
    full = run_full_review(RISKY)
    assert full.verdict == "Do not sign yet"
    assert full.review.counts["high"] == 1
    assert full.open_issues >= 1


def test_dangling_reference_and_pii_are_open_issues():
    full = run_full_review(RISKY)
    assert len(full.xrefs.dangling) == 1
    assert [f.kind for f in full.pii] == ["email"]
    # The dangling reference and the PII hit count as open issues even
    # though neither is a risk-rule finding.
    assert full.open_issues >= 3


def test_undefined_term_blocks_ready_verdict():
    full = run_full_review(RISKY)
    assert [u.term for u in full.defined_terms.undefined] == [
        "Payment Schedule"
    ]
    assert full.verdict != "Ready to sign"


def test_full_review_matches_individual_subcommands():
    """The aggregate must agree with each check run on its own."""
    from legal_doc_reviewer.definitions import check_defined_terms
    from legal_doc_reviewer.obligations import extract_obligations
    from legal_doc_reviewer.pii import detect_pii
    from legal_doc_reviewer.scoring import review_document
    from legal_doc_reviewer.summary import summarize_document
    from legal_doc_reviewer.xrefs import check_cross_references

    text = (FIXTURES / "sample_contract.txt").read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.review.findings == review_document(text).findings
    assert full.summary.parties == summarize_document(text).parties
    assert full.obligations == tuple(extract_obligations(text))
    assert full.defined_terms == check_defined_terms(text)
    assert full.xrefs == check_cross_references(text)
    assert full.pii == tuple(detect_pii(text))

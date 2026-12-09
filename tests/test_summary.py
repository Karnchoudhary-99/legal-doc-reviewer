"""Tests for the contract executive summary (summary.py)."""

from legal_doc_reviewer.summary import (
    render_summary_json,
    render_summary_markdown,
    summarize_document,
)

SAMPLE = """MASTER SERVICES AGREEMENT

This Master Services Agreement is entered into between Acme Corp and Beta Ltd.

1. Services
Beta shall provide the consulting services described in each Statement of Work.

2. Payment
Acme shall pay all undisputed invoices within 30 days of receipt. Late payment
accrues interest at 1.5% per month.

3. Limitation of Liability
Neither party shall be liable for any indirect, incidental or consequential
damages. Each party's total liability shall not exceed the fees paid in the
twelve months before the claim.

4. Termination
Either party may terminate this agreement for convenience on 90 days' written
notice. On termination, all unpaid fees become immediately due.
"""

FULL = """SERVICES AGREEMENT

This Services Agreement is entered into between Northwind Traders Inc and
Southgate LLC, effective as of 1 January 2027.

1. Term
The initial term of this agreement is 2 years.

2. Payment
Northwind shall pay all invoices within 45 days of receipt.

3. Limitation of Liability
Each party's total liability shall not exceed $50,000.

4. Governing Law
This agreement is governed by the laws of England.
"""


def test_sample_contract_parties():
    summary = summarize_document(SAMPLE)
    assert summary.parties == ["Acme Corp", "Beta Ltd"]


def test_sample_contract_payment():
    summary = summarize_document(SAMPLE)
    assert summary.payment_days == 30
    assert summary.payment_terms is not None
    assert "within 30 days" in summary.payment_terms


def test_sample_contract_liability_cap_lookback():
    summary = summarize_document(SAMPLE)
    assert summary.liability_cap is not None
    assert "fees paid in the twelve months" in summary.liability_cap


def test_sample_contract_risk_rollup():
    summary = summarize_document(SAMPLE)
    assert summary.clauses_reviewed == 5  # preamble + 4 numbered clauses
    assert summary.risk_score == 9
    assert summary.risk_band == "Low"
    assert summary.finding_counts == {"medium": 2, "low": 1}
    assert len(summary.top_findings) == 3
    assert summary.top_findings[0].severity == "medium"


def test_sample_contract_obligation_counts():
    summary = summarize_document(SAMPLE)
    assert summary.obligation_counts["total"] == 2
    assert summary.obligation_counts.get("relative-days") == 1
    assert summary.obligation_counts.get("none") == 1


def test_full_contract_extracts_everything():
    summary = summarize_document(FULL)
    assert summary.parties == ["Northwind Traders Inc", "Southgate LLC"]
    assert summary.effective_date == "2027-01-01"
    assert summary.term == "2 years"
    assert summary.payment_days == 45
    assert summary.liability_cap is not None
    assert "$50,000" in summary.liability_cap
    assert summary.governing_law == "England"


def test_missing_fields_are_none_not_guessed():
    summary = summarize_document("1. Services\nBeta shall provide services.\n")
    assert summary.parties == []
    assert summary.effective_date is None
    assert summary.term is None
    assert summary.payment_terms is None
    assert summary.payment_days is None
    assert summary.liability_cap is None
    assert summary.governing_law is None
    assert summary.risk_score == 0
    assert summary.risk_band == "Low"


def test_iso_effective_date():
    summary = summarize_document(
        "Agreement effective as of 2027-03-15.\n\n1. Services\nBeta shall provide services.\n"
    )
    assert summary.effective_date == "2027-03-15"


def test_month_name_effective_date_us_order():
    summary = summarize_document(
        "This agreement is effective January 1, 2027.\n\n1. Services\nBeta shall provide services.\n"
    )
    assert summary.effective_date == "2027-01-01"


def test_numeric_date_is_not_guessed():
    summary = summarize_document(
        "This agreement is effective 01/02/2027.\n\n1. Services\nBeta shall provide services.\n"
    )
    assert summary.effective_date is None


def test_markdown_marks_unstated_fields():
    summary = summarize_document(SAMPLE)
    text = render_summary_markdown(summary)
    assert "# Contract Summary" in text
    assert "Acme Corp, Beta Ltd" in text
    assert "Effective date:** Not stated" in text
    assert "Term:** Not stated" in text
    assert "Governing law:** Not stated" in text
    assert "Risk score:** 9 (Low)" in text
    assert "Top risks" in text
    assert "not guessed at" in text


def test_markdown_full_contract_has_no_not_stated():
    summary = summarize_document(FULL)
    text = render_summary_markdown(summary)
    # Every field is filled; "Not stated" survives only in the footer note.
    assert text.count("Not stated") == 1
    assert "- **Effective date:** 2027-01-01" in text
    assert "2 years" in text
    assert "England" in text


def test_json_round_trip():
    import json

    summary = summarize_document(SAMPLE)
    data = json.loads(render_summary_json(summary))
    assert data["parties"] == ["Acme Corp", "Beta Ltd"]
    assert data["payment_days"] == 30
    assert data["risk_score"] == 9
    assert data["obligation_counts"]["total"] == 2
    assert len(data["top_findings"]) == 3
    assert data["top_findings"][0]["severity"] == "medium"

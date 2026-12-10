"""Tests for the payment terms check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.payment import (
    check_payment,
    payment_to_dict,
    render_payment_json,
    render_payment_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "payment"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_complete_terms_are_clean():
    report = check_payment(_fixture("complete.txt"))
    assert report.kind == "present"
    assert report.checked is True
    assert report.due_days == 30
    assert report.late_interest_rate == "1.5%"
    assert report.invoicing is True
    assert report.acceptance_gated is False
    assert report.currency is None
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_currency_is_reported():
    text = (
        "1. Payment\n"
        "Acme shall pay all invoices within 30 days of receipt. "
        "All amounts are in USD."
    )
    report = check_payment(text)
    assert report.currency == "USD"
    assert report.issues == ()


def test_long_payment_term_is_one_issue():
    report = check_payment(_fixture("long-term.txt"))
    assert report.kind == "present"
    assert report.due_days == 90
    assert [issue.kind for issue in report.issues] == ["long_payment_term"]
    assert "90 days" in report.issues[0].message


def test_no_invoicing_terms_is_one_issue():
    report = check_payment(_fixture("no-invoicing.txt"))
    assert report.kind == "present"
    assert report.invoicing is False
    assert [issue.kind for issue in report.issues] == ["no_invoicing_terms"]


def test_acceptance_gated_without_deadline_is_one_issue():
    report = check_payment(_fixture("acceptance-gated.txt"))
    assert report.kind == "present"
    assert report.acceptance_gated is True
    assert report.acceptance_deadline_days is None
    assert [issue.kind for issue in report.issues] == [
        "acceptance_gated_no_deadline"
    ]


def test_acceptance_with_deemed_deadline_is_clean():
    report = check_payment(_fixture("acceptance-deemed.txt"))
    assert report.kind == "present"
    assert report.acceptance_gated is True
    assert report.acceptance_deadline_days == 10
    assert report.issues == ()


def test_silent_contract_reports_no_clause():
    report = check_payment(_fixture("silent.txt"))
    assert report.kind == "silent"
    assert report.checked is False
    assert report.issues == ()


def test_body_topic_without_heading_counts():
    report = check_payment(_fixture("body-topic.txt"))
    assert report.kind == "present"
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_passing_mention_does_not_count():
    report = check_payment(_fixture("passing-mention.txt"))
    assert report.kind == "silent"
    assert report.issues == ()


def test_json_round_trip():
    report = check_payment(_fixture("long-term.txt"))
    data = json.loads(render_payment_json(report))
    assert data == payment_to_dict(report)
    assert data["kind"] == "present"
    assert data["due_days"] == 90
    assert [issue["kind"] for issue in data["issues"]] == ["long_payment_term"]


def test_markdown_renders_issues():
    report = check_payment(_fixture("long-term.txt"))
    text = render_payment_markdown(report, "long-term.txt")
    assert "Payment terms: **Payment clause present**" in text
    assert "- **Payment term:** 90 days" in text
    assert "- **Late-payment interest:** 1.5%" in text
    assert "[long_payment_term]" in text


def test_markdown_silent_contract():
    report = check_payment(_fixture("silent.txt"))
    text = render_payment_markdown(report, "silent.txt")
    assert "Payment terms: **No payment clause**" in text
    assert "No payment clause found" in text

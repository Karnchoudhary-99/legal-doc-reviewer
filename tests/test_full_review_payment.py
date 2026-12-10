"""Tests for the payment terms section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "payment"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _long_term():
    text = (FIXTURES / "long-term.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="long-term.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_long_payment_term_is_an_open_issue():
    full = _long_term()
    assert full.payment.kind == "present"
    assert [issue.kind for issue in full.payment.issues] == [
        "long_payment_term"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    # The complete fixture is not a clean contract — the other
    # checks flag it (a medium late-interest finding, missing
    # clauses for an MSA). What matters here is that the payment
    # check itself adds nothing: the long-term twin has exactly
    # one more open issue.
    complete = _complete()
    assert complete.payment.kind == "present"
    assert complete.payment.issues == ()
    long_term = _long_term()
    assert long_term.open_issues == complete.open_issues + 1


def test_sample_contract_payment_is_clean():
    # The sample contract pays within 30 days with interest and
    # invoices, so the check adds no open issues — the count stays
    # at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.payment.kind == "present"
    assert full.payment.issues == ()
    assert full.open_issues == 5


def test_payment_in_checklist():
    md = render_full_review_markdown(_long_term())
    assert "- [ ] [payment] Payment is due within 90 days" in md


def test_markdown_payment_section():
    md = render_full_review_markdown(_long_term())
    section = md[md.index("## Payment terms") : md.index("## Personal data")]
    assert "Payment terms: **Payment clause present**" in section
    assert "- **Payment term:** 90 days" in section
    assert "[long_payment_term]" in section
    assert (
        md.index("## Confidentiality")
        < md.index("## Payment terms")
        < md.index("## Personal data")
    )


def test_markdown_complete_payment_section():
    md = render_full_review_markdown(_complete())
    section = md[md.index("## Payment terms") : md.index("## Personal data")]
    assert "No payment issues" in section


def test_json_carries_payment_section():
    data = json.loads(render_full_review_json(_long_term()))
    assert data["payment"]["kind"] == "present"
    assert data["payment"]["due_days"] == 90
    assert [issue["kind"] for issue in data["payment"]["issues"]] == [
        "long_payment_term"
    ]


def test_html_payment_section():
    html = render_full_review_html(_long_term())
    assert "Payment terms" in html
    assert "90 days" in html
    assert "long_payment_term" in html
    assert html.index("Payment terms") < html.index("Personal data")

"""Tests for the full-review HTML renderer (full_review.py)."""

from __future__ import annotations

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    run_full_review,
)
from test_full_review import CLEAN, FIXTURES, RISKY

_MARKUP = (
    "1. Services\n"
    "Beta shall provide the services. See <b>Exhibit A</b> for details.\n"
    "\n"
    "2. Payment\n"
    "Acme shall pay within 30 days. Contact <script>alert(1)</script>.\n"
)


def _html(text, source="x.txt"):
    return render_full_review_html(run_full_review(text, source=source))


def test_html_is_standalone_with_all_sections():
    text = (FIXTURES / "sample_contract.txt").read_text(encoding="utf-8")
    html = _html(text, source="sample_contract.txt")
    assert html.startswith("<!DOCTYPE html>")
    assert "<title>Full review: sample_contract.txt</title>" in html
    for section in (
        "Verdict: Review before signing",
        "At a glance",
        "Before signing",
        "Risk findings",
        "Obligations",
        "Defined terms",
        "Cross-references",
        "Personal data",
    ):
        assert section in html
    assert "No personal data found in the contract text." in html
    assert "not legal advice" in html


def test_html_clean_contract_has_no_open_issues():
    html = _html(CLEAN)
    assert "Verdict: Ready to sign" in html
    assert "No open issues" in html
    assert "No risky clauses found." in html


def test_html_escapes_contract_markup():
    html = _html(_MARKUP)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<b>Exhibit A</b>" not in html
    assert "&lt;b&gt;Exhibit A&lt;/b&gt;" in html


def test_html_pii_masked_and_risky_verdict():
    html = _html(RISKY)
    assert "jane@example.com" not in html
    assert "[REDACTED EMAIL]" in html
    assert "Verdict: Do not sign yet" in html
    assert "Dangling references" in html

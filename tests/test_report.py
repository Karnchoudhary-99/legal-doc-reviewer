"""Tests for the Markdown / JSON report renderers and severity filter."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from legal_doc_reviewer.report import (
    filter_findings,
    render_html,
    render_json,
    render_markdown,
    review_to_dict,
)
from legal_doc_reviewer.scoring import DocumentReview, Finding, review_document

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def sample_review():
    text = (FIXTURES / "sample_contract.txt").read_text(encoding="utf-8")
    return review_document(text)


def test_filter_low_keeps_everything(sample_review):
    assert len(filter_findings(sample_review, "low").findings) == 3


def test_filter_high_keeps_nothing_on_sample(sample_review):
    # The sample contract has 2 medium + 1 low finding, no high ones.
    assert filter_findings(sample_review, "high").findings == []


def test_filter_medium_drops_low(sample_review):
    filtered = filter_findings(sample_review, "medium")
    assert [f.rule_id for f in filtered.findings] == [
        "steep-late-interest",
        "termination-for-convenience",
    ]
    assert filtered.clauses_reviewed == 5
    assert filtered.counts == {"medium": 2}


def test_filter_unknown_severity_raises(sample_review):
    with pytest.raises(ValueError, match="unknown severity"):
        filter_findings(sample_review, "critical")


def test_review_to_dict_shape(sample_review):
    data = review_to_dict(sample_review, "contract.txt")
    assert data["file"] == "contract.txt"
    assert data["clauses"] == 5
    assert data["counts"] == {"medium": 2, "low": 1}
    first = data["findings"][0]
    assert first["rule"] == "steep-late-interest"
    # Clause 3: the preamble is clause 1, "1. Services" clause 2.
    assert first["clause"] == 3
    assert first["clause_heading"] == "2. Payment"
    assert "1.5% per month" in first["excerpt"]
    assert first["explanation"] and first["suggestion"]


def test_render_json_round_trips(sample_review):
    data = json.loads(render_json(sample_review, "contract.txt"))
    assert data["counts"] == {"medium": 2, "low": 1}
    assert len(data["findings"]) == 3


def test_render_markdown_sections(sample_review):
    md = render_markdown(sample_review, "contract.txt")
    assert md.startswith("# Contract review: contract.txt")
    assert "| medium | 2 |" in md
    assert "| low | 1 |" in md
    assert "## Medium severity" in md
    assert "## Low severity" in md
    assert "## High severity" not in md  # no high findings on the sample
    assert "Steep late-payment interest (1%+/month)" in md
    assert "Suggested rewrite" in md
    assert "not legal advice" in md


def test_render_markdown_clean_contract():
    review = review_document(
        "1. Services\nThe vendor shall deliver the work described.\n"
    )
    md = render_markdown(review, "clean.txt")
    assert "No risky clauses found." in md
    assert "## Summary" not in md
    assert "not legal advice" in md


def test_markdown_report_has_risk_and_categories(sample_review):
    md = render_markdown(sample_review, "contract.txt")
    assert "risk: **9 (Low)**" in md
    assert "## Clauses by category" in md
    assert "| payment |" in md


def test_json_report_has_risk_and_categories(sample_review):
    data = json.loads(render_json(sample_review, "contract.txt"))
    assert data["risk_score"] == 9
    assert data["risk_band"] == "Low"
    assert data["categories"]["payment"] >= 1
    assert sum(data["categories"].values()) == 5


def test_html_report_escapes_and_contains_risk(sample_review):
    md = render_html(sample_review, "contract.txt")
    assert "<!DOCTYPE html>" in md
    assert "risk: <strong>9 (Low)</strong>" in md
    assert "Clauses by category" in md
    assert "Steep late-payment interest" in md


def test_html_report_escapes_contract_markup():
    review = DocumentReview(
        clauses_reviewed=1,
        findings=[
            Finding(
                rule_id="r", title="T <b>", category="general", severity="high",
                clause_heading="H <script>", clause_index=1,
                excerpt="<img src=x>", explanation="e & f", suggestion="s",
            )
        ],
    )
    html_out = render_html(review, "c.txt")
    assert "<script>" not in html_out
    assert "&lt;script&gt;" in html_out
    assert "&lt;img src=x&gt;" in html_out
    assert "e &amp; f" in html_out


def test_html_report_clean_document(sample_review):
    clean = DocumentReview(clauses_reviewed=2, findings=[])
    html_out = render_html(clean, "clean.txt")
    assert "No risky clauses found." in html_out

"""Tests for the clauses-by-category section of the full review."""

from __future__ import annotations

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_markdown,
    run_full_review,
)
from test_full_review import CLEAN, FIXTURES, RISKY


def _sample():
    text = (FIXTURES / "sample_contract.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="sample_contract.txt")


def test_markdown_category_table_sample_contract():
    md = render_full_review_markdown(_sample())
    section = md[md.index("## Clauses by category") : md.index("## Obligations")]
    assert "| Category | Clauses | Findings |" in section
    assert "| termination | 1 | 2 |" in section
    assert "| payment | 1 | 1 |" in section
    assert "| general | 2 | 0 |" in section
    # Worst category first (most clauses), matching the risk report.
    assert section.index("| general |") < section.index("| termination |")


def test_markdown_category_section_comes_after_risk():
    md = render_full_review_markdown(_sample())
    assert md.index("## Risk findings") < md.index(
        "## Clauses by category"
    ) < md.index("## Obligations")


def test_html_category_table_sample_contract():
    html = render_full_review_html(_sample())
    assert "<h2>Clauses by category</h2>" in html
    assert "<tr><td>termination</td><td>1</td><td>2</td></tr>" in html
    assert "<tr><td>general</td><td>2</td><td>0</td></tr>" in html


def test_category_counts_match_risk_report():
    """The full review must agree with the risk report's breakdown."""
    from legal_doc_reviewer.report import review_to_dict

    full = _sample()
    assert full.review.category_breakdown == review_to_dict(
        full.review, "sample_contract.txt"
    )["categories"]


def test_clean_contract_categories_present():
    md = render_full_review_markdown(run_full_review(CLEAN))
    assert "## Clauses by category" in md
    assert "| general |" in md or "| payment |" in md


def test_risky_contract_categories_count_findings():
    md = render_full_review_markdown(run_full_review(RISKY))
    section = md[md.index("## Clauses by category") : md.index("## Obligations")]
    assert "| liability | 1 | 1 |" in section

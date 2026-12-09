"""Tests for the cross-reference check (xrefs.py)."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.xrefs import (
    check_cross_references,
    render_xrefs_json,
    render_xrefs_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures"


def _refs(report):
    return {(r.kind, r.target, r.resolved) for r in report.references}


def test_section_reference_resolves():
    text = (
        "1. Services\n"
        "Beta shall provide the services described in Section 2.\n"
        "\n"
        "2. Payment\n"
        "Acme shall pay within 30 days.\n"
    )
    report = check_cross_references(text)
    assert ("section", "2", True) in _refs(report)
    assert not report.dangling
    assert not report.has_problems


def test_missing_section_is_dangling():
    text = (
        "1. Services\n"
        "Beta shall provide the services described in Section 9.\n"
        "\n"
        "2. Payment\n"
        "Acme shall pay within 30 days.\n"
    )
    report = check_cross_references(text)
    assert len(report.dangling) == 1
    dangling = report.dangling[0]
    assert dangling.kind == "section"
    assert dangling.target == "9"
    assert dangling.clause_index == 0  # "1. Services" is clause 0 here
    assert "Section 9" in dangling.excerpt
    assert report.has_problems


def test_sub_numbered_clause_needs_exact_match():
    text = (
        "1. Scope\n"
        "The scope is set out in Section 1.2.\n"
        "\n"
        "1.2. Details\n"
        "Details follow. See Section 1.3 for the rest.\n"
    )
    report = check_cross_references(text)
    assert ("section", "1.2", True) in _refs(report)
    assert ("section", "1.3", False) in _refs(report)
    assert len(report.dangling) == 1
    assert report.dangling[0].target == "1.3"


def test_clause_reference_shares_numeric_namespace():
    text = (
        "4. Termination\n"
        "Either party may terminate. See Clause 4.1 for the fees.\n"
    )
    report = check_cross_references(text)
    assert ("clause", "4.1", False) in _refs(report)
    assert len(report.dangling) == 1


def test_article_roman_numerals():
    text = (
        "1. Liability\n"
        "The exclusions in Article II apply. Article IV does not exist.\n"
        "\n"
        "Article II — Exclusions\n"
        "Neither party is liable for indirect damages.\n"
    )
    report = check_cross_references(text)
    assert ("article", "II", True) in _refs(report)
    assert ("article", "IV", False) in _refs(report)
    assert len(report.dangling) == 1
    assert report.dangling[0].target == "IV"


def test_article_digit_form_matches_roman_heading():
    text = (
        "1. Liability\n"
        "The exclusions in Article 2 apply.\n"
        "\n"
        "Article II — Exclusions\n"
        "Neither party is liable for indirect damages.\n"
    )
    report = check_cross_references(text)
    assert ("article", "2", True) in _refs(report)
    assert not report.dangling


def test_plural_reference_continuations():
    text = (
        "1. Services\n"
        "See Sections 1, 2 and 9 for the details.\n"
        "\n"
        "2. Payment\n"
        "Acme shall pay within 30 days.\n"
    )
    report = check_cross_references(text)
    assert ("section", "1", True) in _refs(report)
    assert ("section", "2", True) in _refs(report)
    assert ("section", "9", False) in _refs(report)
    assert len(report.dangling) == 1


def test_external_references_are_never_dangling():
    text = (
        "1. Services\n"
        "Beta shall provide the services in Exhibit A. "
        "The fees are in Schedule 1.\n"
        "\n"
        "2. Payment\n"
        "Acme shall pay within 30 days.\n"
    )
    report = check_cross_references(text)
    assert not report.dangling
    assert {(e.kind, e.target) for e in report.external} == {
        ("exhibit", "A"),
        ("schedule", "1"),
    }
    assert not report.unreferenced
    assert not report.has_problems


def test_unreferenced_attachment_heading_is_flagged():
    text = (
        "1. Services\n"
        "Beta shall provide the services in Exhibit A.\n"
        "\n"
        "2. Payment\n"
        "Acme shall pay within 30 days.\n"
        "\n"
        "Exhibit B — Fee Schedule\n"
        "The fees are listed here.\n"
    )
    report = check_cross_references(text)
    assert len(report.unreferenced) == 1
    item = report.unreferenced[0]
    assert item.kind == "exhibit"
    assert item.target == "B"
    assert "Fee Schedule" in item.heading
    # The heading line itself must not count as a reference to Exhibit B.
    assert all(e.target != "B" for e in report.external)
    assert report.has_problems


def test_referenced_attachment_heading_is_not_unreferenced():
    text = (
        "1. Services\n"
        "Beta shall provide the services in Exhibit A.\n"
        "\n"
        "Exhibit A — Description of Services\n"
        "The services are listed here.\n"
    )
    report = check_cross_references(text)
    assert not report.unreferenced
    assert {(e.kind, e.target) for e in report.external} == {("exhibit", "A")}


def test_no_false_positives_from_numbers_and_plain_words():
    text = (
        "1. Payment\n"
        "Late payment accrues interest at 1.5% per month. "
        "This section sets out the payment terms.\n"
    )
    report = check_cross_references(text)
    assert not report.references
    assert not report.dangling
    assert not report.external


def test_reference_in_preamble_is_found():
    text = (
        "This agreement is governed by Section 2.\n"
        "\n"
        "1. Services\n"
        "Beta shall provide the services.\n"
        "\n"
        "2. Payment\n"
        "Acme shall pay within 30 days.\n"
    )
    report = check_cross_references(text)
    assert ("section", "2", True) in _refs(report)
    assert report.references[0].clause_index == 0
    assert report.references[0].clause_heading == ""


def test_fixture_contract_counts():
    text = (FIXTURES / "xrefs" / "xrefs_contract.txt").read_text(encoding="utf-8")
    report = check_cross_references(text)
    assert len(report.references) == 10
    assert len(report.dangling) == 3
    assert {(r.kind, r.target) for r in report.dangling} == {
        ("section", "9"),
        ("clause", "4.1"),
    }
    assert {(e.kind, e.target) for e in report.external} == {
        ("exhibit", "A"),
        ("schedule", "1"),
    }
    assert len(report.unreferenced) == 1
    assert report.unreferenced[0].kind == "exhibit"
    assert report.unreferenced[0].target == "B"
    assert report.has_problems


def test_sample_contract_has_no_references():
    text = (FIXTURES / "sample_contract.txt").read_text(encoding="utf-8")
    report = check_cross_references(text)
    assert not report.references
    assert not report.dangling
    assert not report.external
    assert not report.unreferenced


def test_json_round_trip():
    text = (FIXTURES / "xrefs" / "xrefs_contract.txt").read_text(encoding="utf-8")
    data = json.loads(render_xrefs_json(check_cross_references(text)))
    assert set(data) == {"references", "dangling", "external", "unreferenced"}
    assert len(data["dangling"]) == 3
    assert data["dangling"][0]["kind"] in {"section", "clause"}
    assert "resolved" in data["references"][0]
    assert "excerpt" in data["references"][0]


def test_markdown_report():
    text = (FIXTURES / "xrefs" / "xrefs_contract.txt").read_text(encoding="utf-8")
    md = render_xrefs_markdown(check_cross_references(text), "xrefs_contract.txt")
    assert "# Cross-References" in md
    assert "Dangling references (3)" in md
    assert "Section 9" in md
    assert "Clause 4.1" in md
    assert "External references (2)" in md
    assert "Exhibit A" in md
    assert "Attached but never referenced (1)" in md
    assert "Exhibit B" in md


def test_markdown_clean_contract():
    md = render_xrefs_markdown(
        check_cross_references("1. Services\nBeta shall provide services.\n")
    )
    assert "No dangling references found." in md

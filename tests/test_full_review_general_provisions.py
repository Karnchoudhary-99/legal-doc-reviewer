"""Tests for the general provisions section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "general_provisions"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _trap():
    text = (FIXTURES / "provider-terms-prevail.txt").read_text(
        encoding="utf-8"
    )
    return run_full_review(text, source="provider-terms-prevail.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_provider_terms_prevail_is_an_open_issue():
    full = _trap()
    assert full.general_provisions.kind == "present"
    assert [issue.kind for issue in full.general_provisions.issues] == [
        "provider_terms_prevail"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    complete = _complete()
    assert complete.general_provisions.kind == "present"
    assert complete.general_provisions.issues == ()
    assert _trap().open_issues == complete.open_issues + 1


def test_sample_contract_general_provisions_are_silent():
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.general_provisions.kind == "silent"
    assert full.general_provisions.issues == ()
    assert full.open_issues == 5


def test_general_provisions_in_checklist():
    md = render_full_review_markdown(_trap())
    assert "- [ ] [general-provisions] The provider's standard terms" in md


def test_markdown_general_provisions_section():
    md = render_full_review_markdown(_trap())
    section = md[
        md.index("## General Provisions") : md.index("## Personal data")
    ]
    assert "General provisions: **General provisions present**" in section
    assert "- **Entire agreement:** Yes" in section
    assert "[provider_terms_prevail]" in section


def test_json_general_provisions_section():
    data = json.loads(render_full_review_json(_trap()))
    assert data["general_provisions"]["kind"] == "present"
    assert data["general_provisions"]["provider_terms_prevail"] is True
    assert data["general_provisions"]["third_party_beneficiaries"] == "none"
    assert [
        issue["kind"] for issue in data["general_provisions"]["issues"]
    ] == ["provider_terms_prevail"]


def test_html_general_provisions_section():
    html = render_full_review_html(_trap())
    section = html[
        html.index("<h2>General Provisions</h2>") : html.index(
            "<h2>Personal data</h2>"
        )
    ]
    assert "General provisions present" in section
    assert "[provider_terms_prevail]" in section

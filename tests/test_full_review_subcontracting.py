"""Tests for the subcontracting section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "subcontracting"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _unrestricted():
    text = (FIXTURES / "unrestricted.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="unrestricted.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_unrestricted_is_an_open_issue():
    full = _unrestricted()
    assert full.subcontracting.kind == "present"
    assert [issue.kind for issue in full.subcontracting.issues] == [
        "unrestricted_subcontracting"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    complete = _complete()
    assert complete.subcontracting.kind == "present"
    assert complete.subcontracting.issues == ()
    assert _unrestricted().open_issues == complete.open_issues + 1


def test_sample_contract_subcontracting_is_silent():
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.subcontracting.kind == "silent"
    assert full.subcontracting.issues == ()
    assert full.open_issues == 5


def test_subcontracting_in_checklist():
    md = render_full_review_markdown(_unrestricted())
    assert "- [ ] [subcontracting] The provider may subcontract" in md


def test_markdown_subcontracting_section():
    md = render_full_review_markdown(_unrestricted())
    section = md[md.index("## Subcontracting") : md.index("## Personal data")]
    assert "Subcontracting: **Subcontracting clause present**" in section
    assert "- **Permission:** Unrestricted (no consent needed)" in section
    assert "[unrestricted_subcontracting]" in section


def test_json_subcontracting_section():
    data = json.loads(render_full_review_json(_unrestricted()))
    assert data["subcontracting"]["kind"] == "present"
    assert data["subcontracting"]["permission"] == "unrestricted"
    assert data["subcontracting"]["notice_days"] == 30
    assert [issue["kind"] for issue in data["subcontracting"]["issues"]] == [
        "unrestricted_subcontracting"
    ]


def test_html_subcontracting_section():
    html = render_full_review_html(_unrestricted())
    section = html[
        html.index("<h2>Subcontracting</h2>") : html.index("<h2>Personal data</h2>")
    ]
    assert "Subcontracting clause present" in section
    assert "Unrestricted (no consent needed)" in section
    assert "[unrestricted_subcontracting]" in section

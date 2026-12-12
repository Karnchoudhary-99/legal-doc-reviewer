"""Tests for the change control section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "change_control"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _trap():
    text = (FIXTURES / "deemed-approval.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="deemed-approval.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_deemed_approval_is_an_open_issue():
    full = _trap()
    assert full.change_control.kind == "present"
    assert [issue.kind for issue in full.change_control.issues] == [
        "deemed_approval"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    complete = _complete()
    assert complete.change_control.kind == "present"
    assert complete.change_control.issues == ()
    assert _trap().open_issues == complete.open_issues + 1


def test_sample_contract_change_control_is_silent():
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.change_control.kind == "silent"
    assert full.change_control.issues == ()
    assert full.open_issues == 5


def test_change_control_in_checklist():
    md = render_full_review_markdown(_trap())
    assert "- [ ] [change-control] Silence is treated as approval" in md


def test_markdown_change_control_section():
    md = render_full_review_markdown(_trap())
    section = md[md.index("## Change Control") : md.index("## Personal data")]
    assert "Change control: **Change control present**" in section
    assert "- **Written change request required:** Yes" in section
    assert "[deemed_approval]" in section


def test_json_change_control_section():
    data = json.loads(render_full_review_json(_trap()))
    assert data["change_control"]["kind"] == "present"
    assert data["change_control"]["deemed_approval"] is True
    assert data["change_control"]["deemed_approval_days"] == 5
    assert [issue["kind"] for issue in data["change_control"]["issues"]] == [
        "deemed_approval"
    ]


def test_html_change_control_section():
    html = render_full_review_html(_trap())
    section = html[
        html.index("<h2>Change Control</h2>") : html.index("<h2>Personal data</h2>")
    ]
    assert "Change control present" in section
    assert "[deemed_approval]" in section

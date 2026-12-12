"""Tests for the publicity section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "publicity"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _without_consent():
    text = (FIXTURES / "use-without-consent.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="use-without-consent.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_use_without_consent_is_an_open_issue():
    full = _without_consent()
    assert full.publicity.kind == "present"
    assert [issue.kind for issue in full.publicity.issues] == [
        "use_without_consent"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    complete = _complete()
    assert complete.publicity.kind == "present"
    assert complete.publicity.issues == ()
    assert _without_consent().open_issues == complete.open_issues + 1


def test_sample_contract_publicity_is_silent():
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.publicity.kind == "silent"
    assert full.publicity.issues == ()
    assert full.open_issues == 5


def test_publicity_in_checklist():
    md = render_full_review_markdown(_without_consent())
    assert "- [ ] [publicity] The provider may use" in md


def test_markdown_publicity_section():
    md = render_full_review_markdown(_without_consent())
    section = md[md.index("## Publicity") : md.index("## Personal data")]
    assert "Publicity: **Publicity clause present**" in section
    assert "- **Removal period:** thirty (30) days" in section
    assert "[use_without_consent]" in section


def test_json_publicity_section():
    data = json.loads(render_full_review_json(_without_consent()))
    assert data["publicity"]["kind"] == "present"
    assert data["publicity"]["permission"] == "without_consent"
    assert data["publicity"]["removal_period_days"] == 30
    assert [issue["kind"] for issue in data["publicity"]["issues"]] == [
        "use_without_consent"
    ]


def test_html_publicity_section():
    html = render_full_review_html(_without_consent())
    section = html[
        html.index("<h2>Publicity</h2>") : html.index("<h2>Personal data</h2>")
    ]
    assert "Publicity clause present" in section
    assert "thirty (30) days" in section
    assert "[use_without_consent]" in section

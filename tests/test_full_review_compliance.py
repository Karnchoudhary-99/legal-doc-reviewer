"""Tests for the compliance section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "compliance"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _trap():
    text = (FIXTURES / "one-sided.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="one-sided.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_one_sided_duty_is_an_open_issue():
    full = _trap()
    assert full.compliance.kind == "present"
    assert [issue.kind for issue in full.compliance.issues] == ["one_sided_duty"]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    complete = _complete()
    assert complete.compliance.kind == "present"
    assert complete.compliance.issues == ()
    assert _trap().open_issues == complete.open_issues + 1


def test_sample_contract_compliance_is_silent():
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.compliance.kind == "silent"
    assert full.compliance.issues == ()
    assert full.open_issues == 5


def test_compliance_in_checklist():
    md = render_full_review_markdown(_trap())
    assert "- [ ] [compliance] Only one party is expressly bound" in md


def test_markdown_compliance_section():
    md = render_full_review_markdown(_trap())
    section = md[md.index("## Compliance") : md.index("## Personal data")]
    assert "Compliance: **Compliance present**" in section
    assert "- **Compliance with applicable laws:** Yes" in section
    assert "[one_sided_duty]" in section


def test_json_compliance_section():
    data = json.loads(render_full_review_json(_trap()))
    assert data["compliance"]["kind"] == "present"
    assert data["compliance"]["one_sided_duty"] is True
    assert data["compliance"]["reporting_days"] == 5
    assert [issue["kind"] for issue in data["compliance"]["issues"]] == [
        "one_sided_duty"
    ]


def test_html_compliance_section():
    html = render_full_review_html(_trap())
    section = html[
        html.index("<h2>Compliance</h2>") : html.index("<h2>Personal data</h2>")
    ]
    assert "Compliance present" in section
    assert "[one_sided_duty]" in section

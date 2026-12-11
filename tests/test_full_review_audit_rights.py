"""Tests for the audit rights section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "audit_rights"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _unlimited():
    text = (FIXTURES / "unlimited-frequency.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="unlimited-frequency.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_unlimited_frequency_is_an_open_issue():
    full = _unlimited()
    assert full.audit_rights.kind == "present"
    assert [issue.kind for issue in full.audit_rights.issues] == [
        "unlimited_frequency"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    complete = _complete()
    assert complete.audit_rights.kind == "present"
    assert complete.audit_rights.issues == ()
    assert _unlimited().open_issues == complete.open_issues + 1


def test_sample_contract_audit_rights_is_silent():
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.audit_rights.kind == "silent"
    assert full.audit_rights.issues == ()
    assert full.open_issues == 5


def test_audit_rights_in_checklist():
    md = render_full_review_markdown(_unlimited())
    assert "- [ ] [audit-rights] Nothing caps how often audits may run" in md


def test_markdown_audit_rights_section():
    md = render_full_review_markdown(_unlimited())
    section = md[md.index("## Audit rights") : md.index("## Personal data")]
    assert "Audit rights: **Audit clause present**" in section
    assert "- **Frequency:** Unlimited" in section
    assert "[unlimited_frequency]" in section


def test_json_audit_rights_section():
    data = json.loads(render_full_review_json(_unlimited()))
    assert data["audit_rights"]["kind"] == "present"
    assert data["audit_rights"]["notice_days"] == 10
    assert data["audit_rights"]["cost_bearer"] == "underpayment_shift"
    assert [issue["kind"] for issue in data["audit_rights"]["issues"]] == [
        "unlimited_frequency"
    ]


def test_html_audit_rights_section():
    html = render_full_review_html(_unlimited())
    section = html[
        html.index("<h2>Audit rights</h2>") : html.index("<h2>Personal data</h2>")
    ]
    assert "Audit clause present" in section
    assert "Books and records" in section
    assert "[unlimited_frequency]" in section

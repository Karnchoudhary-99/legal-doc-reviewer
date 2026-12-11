"""Tests for the notices section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "notices"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _deemed():
    text = (FIXTURES / "deemed-on-sending.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="deemed-on-sending.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_deemed_on_sending_is_one_open_issue():
    full = _deemed()
    assert full.notices.kind == "present"
    assert [issue.kind for issue in full.notices.issues] == [
        "deemed_on_sending"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    # The complete fixture is not a clean contract — the other
    # checks flag missing clauses for an MSA. What matters here
    # is that the notices check itself adds nothing: the
    # deemed-on-sending twin has exactly one more open issue.
    complete = _complete()
    assert complete.notices.kind == "present"
    assert complete.notices.issues == ()
    assert _deemed().open_issues == complete.open_issues + 1


def test_sample_contract_notices_is_silent():
    # The sample contract's termination clause sets a notice
    # period but has no notices clause, so the check adds no
    # open issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.notices.kind == "silent"
    assert full.notices.issues == ()
    assert full.open_issues == 5


def test_notices_in_checklist():
    md = render_full_review_markdown(_deemed())
    assert "- [ ] [notices] A notice is deemed received when sent" in md


def test_markdown_notices_section():
    md = render_full_review_markdown(_deemed())
    section = md[md.index("## Notices") : md.index("## Personal data")]
    assert "Notices: **Notices clause present**" in section
    assert "- **Delivery methods:** Personal delivery, Courier" in section
    assert "- **Deemed received when sent:** Yes" in section
    assert "[deemed_on_sending]" in section


def test_json_notices_section():
    data = json.loads(render_full_review_json(_deemed()))
    assert data["notices"]["kind"] == "present"
    assert data["notices"]["deemed_on_sending"] is True
    assert data["notices"]["methods"] == [
        "personal_delivery",
        "courier",
        "registered_mail",
        "email",
    ]
    assert [issue["kind"] for issue in data["notices"]["issues"]] == [
        "deemed_on_sending"
    ]


def test_html_notices_section():
    html = render_full_review_html(_deemed())
    section = html[
        html.index("<h2>Notices</h2>") : html.index("<h2>Personal data</h2>")
    ]
    assert "Notices clause present" in section
    assert "Personal delivery, Courier" in section
    assert "[deemed_on_sending]" in section

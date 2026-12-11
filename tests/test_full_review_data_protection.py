"""Tests for the data protection section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "data_protection"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _slow_breach():
    text = (FIXTURES / "slow-breach-notice.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="slow-breach-notice.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_slow_breach_is_one_open_issue():
    full = _slow_breach()
    assert full.data_protection.kind == "present"
    assert [issue.kind for issue in full.data_protection.issues] == [
        "slow_breach_notice"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    # The complete fixture is not a clean contract — the other
    # checks flag missing clauses for an MSA. What matters here
    # is that the data protection check itself adds nothing:
    # the slow-breach twin has exactly one more open issue.
    complete = _complete()
    assert complete.data_protection.kind == "present"
    assert complete.data_protection.issues == ()
    slow = _slow_breach()
    assert slow.open_issues == complete.open_issues + 1


def test_sample_contract_data_protection_is_silent():
    # The sample contract has no data protection clause, so the
    # check adds no open issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.data_protection.kind == "silent"
    assert full.data_protection.issues == ()
    assert full.open_issues == 5


def test_data_protection_in_checklist():
    md = render_full_review_markdown(_slow_breach())
    assert "- [ ] [data-protection] Breach notice may take" in md


def test_markdown_data_protection_section():
    md = render_full_review_markdown(_slow_breach())
    section = md[md.index("## Data protection") : md.index("## Personal data")]
    assert "Data protection: **Data protection clause present**" in section
    assert "- **Roles:** Client is controller, provider is processor" in (section)
    assert "- **Breach notice:** Yes, within 168 hours" in section
    assert "[slow_breach_notice]" in section


def test_json_data_protection_section():
    data = json.loads(render_full_review_json(_slow_breach()))
    assert data["data_protection"]["kind"] == "present"
    assert data["data_protection"]["breach_notice_hours"] == 168
    assert data["data_protection"]["subprocessors"] == "consent_required"
    assert [issue["kind"] for issue in data["data_protection"]["issues"]] == [
        "slow_breach_notice"
    ]


def test_html_data_protection_section():
    html = render_full_review_html(_slow_breach())
    section = html[
        html.index("<h2>Data protection</h2>") : html.index("<h2>Personal data</h2>")
    ]
    assert "Data protection clause present" in section
    assert "Client is controller, provider is processor" in section
    assert "[slow_breach_notice]" in section

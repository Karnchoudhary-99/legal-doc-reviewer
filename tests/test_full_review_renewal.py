"""Tests for the renewal section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "renewal"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _short_notice():
    text = (FIXTURES / "auto-short-notice.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="auto-short-notice.txt")


def _generous():
    text = (FIXTURES / "auto-generous-notice.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="auto-generous-notice.txt")


def test_short_notice_renewal_is_an_open_issue():
    full = _short_notice()
    assert full.renewal.kind == "auto"
    assert [issue.kind for issue in full.renewal.issues] == ["short_notice"]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_generous_notice_adds_no_open_issue():
    # The generous fixture is not a clean contract — the other
    # checks flag it (a medium auto-renewal risk finding, an
    # undefined "Effective Date", missing services clauses). What
    # matters here is that the renewal check itself adds nothing:
    # the short-notice twin has exactly one more open issue.
    generous = _generous()
    assert generous.renewal.kind == "auto"
    assert generous.renewal.issues == ()
    short = _short_notice()
    assert short.open_issues == generous.open_issues + 1


def test_sample_contract_renewal_is_silent():
    # The sample contract has no renewal clause, so the check adds
    # no open issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.renewal.kind == "none"
    assert full.renewal.issues == ()
    assert full.open_issues == 5


def test_renewal_in_checklist():
    md = render_full_review_markdown(_short_notice())
    assert "- [ ] [renewal] Auto-renewal with only 10 days to opt out" in md


def test_markdown_renewal_section():
    md = render_full_review_markdown(_short_notice())
    section = md[md.index("## Renewal") : md.index("## Personal data")]
    assert "Renewal: **Automatic renewal**" in section
    assert "- **Initial term:** 12 months" in section
    assert "- **Opt-out notice window:** 10 days" in section
    assert "[short_notice]" in section
    assert (
        md.index("## Signatures")
        < md.index("## Renewal")
        < md.index("## Personal data")
    )


def test_markdown_generous_renewal_section():
    md = render_full_review_markdown(_generous())
    section = md[md.index("## Renewal") : md.index("## Personal data")]
    assert "No renewal issues" in section


def test_json_carries_renewal_section():
    data = json.loads(render_full_review_json(_short_notice()))
    assert data["renewal"]["kind"] == "auto"
    assert data["renewal"]["notice_days"] == 10
    assert [issue["kind"] for issue in data["renewal"]["issues"]] == [
        "short_notice"
    ]


def test_html_renewal_section():
    html = render_full_review_html(_short_notice())
    assert "Automatic renewal" in html
    assert "10 days" in html
    assert "short_notice" in html
    assert html.index("Renewal") < html.index("Personal data")

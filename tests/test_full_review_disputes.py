"""Tests for the disputes section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "disputes"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _no_seat():
    text = (FIXTURES / "no-seat.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="no-seat.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_arbitration_without_seat_is_an_open_issue():
    full = _no_seat()
    assert full.disputes.kind == "present"
    assert [issue.kind for issue in full.disputes.issues] == [
        "arbitration_no_seat"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    # The complete fixture is not a clean contract — the other
    # checks flag it (an undefined "ICC", missing clauses for an
    # MSA). What matters here is that the disputes check itself
    # adds nothing: the no-seat twin has exactly one more open
    # issue.
    complete = _complete()
    assert complete.disputes.kind == "present"
    assert complete.disputes.issues == ()
    no_seat = _no_seat()
    assert no_seat.open_issues == complete.open_issues + 1


def test_sample_contract_disputes_is_silent():
    # The sample contract has no disputes clause, so the check
    # adds no open issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.disputes.kind == "silent"
    assert full.disputes.issues == ()
    assert full.open_issues == 5


def test_disputes_in_checklist():
    md = render_full_review_markdown(_no_seat())
    assert (
        "- [ ] [disputes] This contract requires binding arbitration "
        "but never says where" in md
    )


def test_markdown_disputes_section():
    md = render_full_review_markdown(_no_seat())
    section = md[md.index("## Governing law and disputes") : md.index("## Personal data")]
    assert "Disputes: **Disputes clause present**" in section
    assert "- **Governing law:** Delaware" in section
    assert "- **Mechanism:** Arbitration" in section
    assert "[arbitration_no_seat]" in section
    assert (
        md.index("## Liability")
        < md.index("## Governing law and disputes")
        < md.index("## Personal data")
    )


def test_markdown_complete_disputes_section():
    md = render_full_review_markdown(_complete())
    section = md[md.index("## Governing law and disputes") : md.index("## Personal data")]
    assert "No disputes issues" in section


def test_json_carries_disputes_section():
    data = json.loads(render_full_review_json(_no_seat()))
    assert data["disputes"]["kind"] == "present"
    assert data["disputes"]["governing_law"] == "Delaware"
    assert data["disputes"]["arbitration_seat"] is None
    assert [issue["kind"] for issue in data["disputes"]["issues"]] == [
        "arbitration_no_seat"
    ]


def test_html_disputes_section():
    html = render_full_review_html(_no_seat())
    assert "Governing law and disputes" in html
    assert "Delaware" in html
    assert "arbitration_no_seat" in html
    assert html.index("Governing law and disputes") < html.index("Personal data")

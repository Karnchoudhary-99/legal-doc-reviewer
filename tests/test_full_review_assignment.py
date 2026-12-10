"""Tests for the assignment section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "assignment"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _consent_trap():
    text = (FIXTURES / "consent-no-reasonableness.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="consent-no-reasonableness.txt")


def _consent_reasonable():
    text = (FIXTURES / "consent-reasonable.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="consent-reasonable.txt")


def test_consent_without_reasonableness_is_an_open_issue():
    full = _consent_trap()
    assert full.assignment.kind == "consent"
    assert [issue.kind for issue in full.assignment.issues] == [
        "consent_no_reasonableness"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_reasonable_consent_adds_no_open_issue():
    # The reasonable fixture is not a clean contract — the other
    # checks flag it (an undefined "Effective Date", missing
    # services clauses). What matters here is that the assignment
    # check itself adds nothing: the trap twin has exactly one
    # more open issue.
    reasonable = _consent_reasonable()
    assert reasonable.assignment.kind == "consent"
    assert reasonable.assignment.issues == ()
    trap = _consent_trap()
    assert trap.open_issues == reasonable.open_issues + 1


def test_sample_contract_assignment_is_silent():
    # The sample contract has no assignment clause, so the check
    # adds no open issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.assignment.kind == "silent"
    assert full.assignment.issues == ()
    assert full.open_issues == 5


def test_assignment_in_checklist():
    md = render_full_review_markdown(_consent_trap())
    assert (
        "- [ ] [assignment] Assignment needs the other party's consent, "
        "but nothing says that consent must not be unreasonably withheld" in md
    )


def test_markdown_assignment_section():
    md = render_full_review_markdown(_consent_trap())
    section = md[md.index("## Assignment") : md.index("## Personal data")]
    assert "Assignment: **Assignment requires consent**" in section
    assert "- **Consent must be reasonable:** No — not stated" in section
    assert "[consent_no_reasonableness]" in section
    assert (
        md.index("## Renewal")
        < md.index("## Assignment")
        < md.index("## Personal data")
    )


def test_markdown_silent_assignment_section():
    text = SAMPLE.read_text(encoding="utf-8")
    md = render_full_review_markdown(run_full_review(text))
    section = md[md.index("## Assignment") : md.index("## Personal data")]
    assert "Assignment: **No assignment clause**" in section
    assert "leaves assignment to the background law" in section


def test_json_carries_assignment_section():
    data = json.loads(render_full_review_json(_consent_trap()))
    assert data["assignment"]["kind"] == "consent"
    assert data["assignment"]["consent_reasonableness"] is False
    assert [issue["kind"] for issue in data["assignment"]["issues"]] == [
        "consent_no_reasonableness"
    ]


def test_html_assignment_section():
    html = render_full_review_html(_consent_trap())
    assert "Assignment requires consent" in html
    assert "consent_no_reasonableness" in html
    assert html.index("Assignment") < html.index("Personal data")

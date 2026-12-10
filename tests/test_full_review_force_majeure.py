"""Tests for the force majeure section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "force_majeure"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _narrow():
    text = (FIXTURES / "narrow.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="narrow.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_narrow_force_majeure_is_open_issues():
    full = _narrow()
    assert full.force_majeure.kind == "present"
    assert [issue.kind for issue in full.force_majeure.issues] == [
        "narrow_definition",
        "no_notice",
        "no_termination_right",
        "no_mitigation",
    ]
    assert full.open_issues >= 4
    assert full.verdict == "Review before signing"


def test_complete_clause_adds_no_open_issue():
    # The complete fixture is not a clean contract — the other
    # checks flag it (missing governing-law and IP clauses for an
    # MSA). What matters here is that the force majeure check
    # itself adds nothing: the narrow twin has exactly four more
    # open issues from this check.
    complete = _complete()
    assert complete.force_majeure.kind == "present"
    assert complete.force_majeure.issues == ()
    narrow = _narrow()
    assert (
        narrow.open_issues - complete.open_issues
        == len(narrow.force_majeure.issues)
    )


def test_sample_contract_force_majeure_is_silent():
    # The sample contract has no force majeure clause, so the check
    # adds no open issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.force_majeure.kind == "silent"
    assert full.force_majeure.issues == ()
    assert full.open_issues == 5


def test_force_majeure_in_checklist():
    md = render_full_review_markdown(_narrow())
    assert (
        "- [ ] [force-majeure] This force majeure clause is narrowly drawn"
        in md
    )


def test_markdown_force_majeure_section():
    md = render_full_review_markdown(_narrow())
    section = md[md.index("## Force majeure") : md.index("## Personal data")]
    assert "Force majeure: **Force majeure clause present**" in section
    assert "- **Events covered:** natural_disaster" in section
    assert "- **Notice required:** No" in section
    assert "[narrow_definition]" in section
    assert (
        md.index("## Assignment")
        < md.index("## Force majeure")
        < md.index("## Personal data")
    )


def test_markdown_complete_force_majeure_section():
    md = render_full_review_markdown(_complete())
    section = md[md.index("## Force majeure") : md.index("## Personal data")]
    assert "No force majeure issues" in section


def test_json_carries_force_majeure_section():
    data = json.loads(render_full_review_json(_narrow()))
    assert data["force_majeure"]["kind"] == "present"
    assert data["force_majeure"]["events"] == ["natural_disaster"]
    assert [issue["kind"] for issue in data["force_majeure"]["issues"]] == [
        "narrow_definition",
        "no_notice",
        "no_termination_right",
        "no_mitigation",
    ]


def test_html_force_majeure_section():
    html = render_full_review_html(_narrow())
    assert "Force majeure" in html
    assert "natural_disaster" in html
    assert "narrow_definition" in html
    assert html.index("Force majeure") < html.index("Personal data")

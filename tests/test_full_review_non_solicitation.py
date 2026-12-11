"""Tests for the non-solicitation section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "non_solicitation"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _hiring_ban():
    text = (FIXTURES / "hiring-ban.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="hiring-ban.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_hiring_ban_is_two_open_issues():
    full = _hiring_ban()
    assert full.non_solicitation.kind == "present"
    assert [issue.kind for issue in full.non_solicitation.issues] == [
        "hiring_ban",
        "all_employees",
    ]
    assert full.open_issues >= 2
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    # The complete fixture is not a clean contract — the other
    # checks flag missing clauses for an MSA. What matters here
    # is that the non-solicitation check itself adds nothing:
    # the hiring-ban twin has exactly two more open issues.
    complete = _complete()
    assert complete.non_solicitation.kind == "present"
    assert complete.non_solicitation.issues == ()
    assert _hiring_ban().open_issues == complete.open_issues + 2


def test_sample_contract_non_solicitation_is_silent():
    # The sample contract has no non-solicitation clause, so
    # the check adds no open issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.non_solicitation.kind == "silent"
    assert full.non_solicitation.issues == ()
    assert full.open_issues == 5


def test_non_solicitation_in_checklist():
    md = render_full_review_markdown(_hiring_ban())
    assert "- [ ] [non-solicitation] The clause bars hiring itself" in md


def test_markdown_non_solicitation_section():
    md = render_full_review_markdown(_hiring_ban())
    section = md[md.index("## Non-solicitation") : md.index("## Personal data")]
    assert "Non-solicitation: **Non-solicitation clause present**" in section
    assert "- **Direction:** Mutual" in section
    assert "- **Bars hiring itself:** Yes" in section
    assert "[hiring_ban]" in section


def test_json_non_solicitation_section():
    data = json.loads(render_full_review_json(_hiring_ban()))
    assert data["non_solicitation"]["kind"] == "present"
    assert data["non_solicitation"]["direction"] == "mutual"
    assert data["non_solicitation"]["duration_months"] == 12
    assert [issue["kind"] for issue in data["non_solicitation"]["issues"]] == [
        "hiring_ban",
        "all_employees",
    ]


def test_html_non_solicitation_section():
    html = render_full_review_html(_hiring_ban())
    section = html[
        html.index("<h2>Non-solicitation</h2>") : html.index("<h2>Personal data</h2>")
    ]
    assert "Non-solicitation clause present" in section
    assert "Employees" in section
    assert "[hiring_ban]" in section

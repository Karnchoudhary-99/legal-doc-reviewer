"""Tests for the indemnity section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "indemnity"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _one_sided():
    text = (FIXTURES / "one-sided.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="one-sided.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_one_sided_is_one_open_issue():
    full = _one_sided()
    assert full.indemnity.kind == "present"
    assert [issue.kind for issue in full.indemnity.issues] == [
        "one_sided_indemnity",
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    # The complete fixture is not a clean contract — the other
    # checks flag it (an undefined "Work Product", missing clauses
    # for an MSA). What matters here is that the indemnity check
    # itself adds nothing: the one-sided twin has exactly one
    # more open issue.
    complete = _complete()
    assert complete.indemnity.kind == "present"
    assert complete.indemnity.issues == ()
    one_sided = _one_sided()
    assert one_sided.open_issues == complete.open_issues + 1


def test_sample_contract_indemnity_is_silent():
    # The sample contract has no indemnity clause, so the check
    # adds no open issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.indemnity.kind == "silent"
    assert full.indemnity.issues == ()
    assert full.open_issues == 5


def test_indemnity_in_checklist():
    md = render_full_review_markdown(_one_sided())
    assert (
        "- [ ] [indemnity] Only the provider indemnifies the client"
        in md
    )


def test_markdown_indemnity_section():
    md = render_full_review_markdown(_one_sided())
    section = md[md.index("## Indemnity") : md.index("## Personal data")]
    assert "Indemnity: **Indemnity clause present**" in section
    assert "- **Direction:** One-way (provider indemnifies the client)" in section
    assert "- **Cap:** Capped at the liability cap" in section
    assert "- **Duty to defend:** Yes" in section
    assert "[one_sided_indemnity]" in section


def test_json_indemnity_section():
    data = json.loads(render_full_review_json(_one_sided()))
    assert data["indemnity"]["kind"] == "present"
    assert data["indemnity"]["direction"] == "provider"
    assert data["indemnity"]["cap"] == "liability_cap"
    assert [issue["kind"] for issue in data["indemnity"]["issues"]] == [
        "one_sided_indemnity",
    ]


def test_html_indemnity_section():
    html = render_full_review_html(_one_sided())
    section = html[html.index("<h2>Indemnity</h2>") : html.index("<h2>Personal data</h2>")]
    assert "Indemnity clause present" in section
    assert "One-way (provider indemnifies the client)" in section
    assert "[one_sided_indemnity]" in section

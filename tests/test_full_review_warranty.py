"""Tests for the warranty section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "warranty"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _short_period():
    text = (FIXTURES / "short-period.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="short-period.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_short_period_is_one_open_issue():
    full = _short_period()
    assert full.warranty.kind == "present"
    assert [issue.kind for issue in full.warranty.issues] == ["short_warranty_period"]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    # The complete fixture is not a clean contract — the other
    # checks flag missing clauses for an MSA. What matters here
    # is that the warranty check itself adds nothing: the
    # short-period twin has exactly one more open issue.
    complete = _complete()
    assert complete.warranty.kind == "present"
    assert complete.warranty.issues == ()
    short = _short_period()
    assert short.open_issues == complete.open_issues + 1


def test_sample_contract_warranty_is_silent():
    # The sample contract has no warranty clause, so the check
    # adds no open issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.warranty.kind == "silent"
    assert full.warranty.issues == ()
    assert full.open_issues == 5


def test_warranty_in_checklist():
    md = render_full_review_markdown(_short_period())
    assert "- [ ] [warranty] The warranty period is only" in md


def test_markdown_warranty_section():
    md = render_full_review_markdown(_short_period())
    section = md[md.index("## Warranty") : md.index("## Personal data")]
    assert "Warranty: **Warranty clause present**" in section
    assert "- **Warrantor:** Mutual (each party warrants)" in section
    assert "- **Warranty period:** thirty (30) days (30 days)" in section
    assert "[short_warranty_period]" in section


def test_json_warranty_section():
    data = json.loads(render_full_review_json(_short_period()))
    assert data["warranty"]["kind"] == "present"
    assert data["warranty"]["period_days"] == 30
    assert data["warranty"]["disclaimer"] == "implied"
    assert [issue["kind"] for issue in data["warranty"]["issues"]] == [
        "short_warranty_period"
    ]


def test_html_warranty_section():
    html = render_full_review_html(_short_period())
    section = html[
        html.index("<h2>Warranty</h2>") : html.index("<h2>Personal data</h2>")
    ]
    assert "Warranty clause present" in section
    assert "Mutual (each party warrants)" in section
    assert "[short_warranty_period]" in section

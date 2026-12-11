"""Tests for the insurance section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "insurance"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _low_limit():
    text = (FIXTURES / "low-minimum-limit.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="low-minimum-limit.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_low_limit_is_one_open_issue():
    full = _low_limit()
    assert full.insurance.kind == "present"
    assert [issue.kind for issue in full.insurance.issues] == [
        "low_minimum_limit"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    # The complete fixture is not a clean contract — the other
    # checks flag missing clauses for an MSA. What matters here
    # is that the insurance check itself adds nothing: the
    # low-limit twin has exactly one more open issue.
    complete = _complete()
    assert complete.insurance.kind == "present"
    assert complete.insurance.issues == ()
    low = _low_limit()
    assert low.open_issues == complete.open_issues + 1


def test_sample_contract_insurance_is_silent():
    # The sample contract has no insurance clause, so the
    # check adds no open issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.insurance.kind == "silent"
    assert full.insurance.issues == ()
    assert full.open_issues == 5


def test_insurance_in_checklist():
    md = render_full_review_markdown(_low_limit())
    assert "- [ ] [insurance] The smallest stated limit is" in md


def test_markdown_insurance_section():
    md = render_full_review_markdown(_low_limit())
    section = md[md.index("## Insurance") : md.index("## Personal data")]
    assert "Insurance: **Insurance clause present**" in section
    assert "- **Minimum limit:** 500,000" in section
    assert "- **Tail coverage:** 24 months after termination" in section
    assert "[low_minimum_limit]" in section


def test_json_insurance_section():
    data = json.loads(render_full_review_json(_low_limit()))
    assert data["insurance"]["kind"] == "present"
    assert data["insurance"]["minimum_limit"] == 500_000
    assert data["insurance"]["certificate"] is True
    assert [issue["kind"] for issue in data["insurance"]["issues"]] == [
        "low_minimum_limit"
    ]


def test_html_insurance_section():
    html = render_full_review_html(_low_limit())
    section = html[
        html.index("<h2>Insurance</h2>") : html.index("<h2>Personal data</h2>")
    ]
    assert "Insurance clause present" in section
    assert "500,000" in section
    assert "[low_minimum_limit]" in section

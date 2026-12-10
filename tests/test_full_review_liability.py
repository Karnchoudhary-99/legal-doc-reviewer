"""Tests for the liability section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "liability"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _one_sided():
    text = (FIXTURES / "one-sided.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="one-sided.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_one_sided_cap_is_an_open_issue():
    full = _one_sided()
    assert full.liability.kind == "capped"
    assert [issue.kind for issue in full.liability.issues] == ["one_sided_cap"]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_cap_adds_no_open_issue():
    # The complete fixture is not a clean contract — the other
    # checks flag it (missing clauses for an MSA). What matters
    # here is that the liability check itself adds nothing: the
    # one-sided twin has exactly one more open issue.
    complete = _complete()
    assert complete.liability.kind == "capped"
    assert complete.liability.issues == ()
    one_sided = _one_sided()
    assert one_sided.open_issues == complete.open_issues + 1


def test_sample_contract_liability_is_clean():
    # The sample contract caps each party at twelve months of
    # fees and waives consequential damages, so the check adds no
    # open issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.liability.kind == "capped"
    assert full.liability.issues == ()
    assert full.open_issues == 5


def test_liability_in_checklist():
    md = render_full_review_markdown(_one_sided())
    assert (
        "- [ ] [liability] Only one party's liability is capped" in md
    )


def test_markdown_liability_section():
    md = render_full_review_markdown(_one_sided())
    section = md[md.index("## Liability") : md.index("## Personal data")]
    assert "Liability: **Liability capped**" in section
    assert "- **Cap:** 12 months of fees" in section
    assert "- **One-sided cap:** Yes" in section
    assert "[one_sided_cap]" in section
    assert (
        md.index("## Termination")
        < md.index("## Liability")
        < md.index("## Personal data")
    )


def test_markdown_complete_liability_section():
    md = render_full_review_markdown(_complete())
    section = md[md.index("## Liability") : md.index("## Personal data")]
    assert "No liability issues" in section


def test_json_carries_liability_section():
    data = json.loads(render_full_review_json(_one_sided()))
    assert data["liability"]["kind"] == "capped"
    assert data["liability"]["cap_months"] == 12.0
    assert data["liability"]["one_sided"] is True
    assert [issue["kind"] for issue in data["liability"]["issues"]] == [
        "one_sided_cap"
    ]


def test_html_liability_section():
    html = render_full_review_html(_one_sided())
    assert "Liability" in html
    assert "12 months of fees" in html
    assert "one_sided_cap" in html
    assert html.index("Liability") < html.index("Personal data")

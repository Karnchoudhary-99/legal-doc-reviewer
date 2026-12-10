"""Tests for the termination section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "termination"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _one_sided():
    text = (FIXTURES / "one-sided.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="one-sided.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_one_sided_convenience_is_an_open_issue():
    full = _one_sided()
    assert full.termination.kind == "present"
    assert [issue.kind for issue in full.termination.issues] == [
        "one_sided_convenience"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    # The complete fixture is not a clean contract — the other
    # checks flag it (a medium termination-for-convenience finding,
    # missing clauses for an MSA). What matters here is that the
    # termination check itself adds nothing: the one-sided twin
    # has exactly one more open issue.
    complete = _complete()
    assert complete.termination.kind == "present"
    assert complete.termination.issues == ()
    one_sided = _one_sided()
    assert one_sided.open_issues == complete.open_issues + 1


def test_sample_contract_termination_is_clean():
    # The sample contract lets either party terminate for
    # convenience on 90 days' notice, so the check adds no open
    # issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.termination.kind == "present"
    assert full.termination.issues == ()
    assert full.open_issues == 5


def test_termination_in_checklist():
    md = render_full_review_markdown(_one_sided())
    assert (
        "- [ ] [termination] Only one party may terminate this "
        "agreement for convenience" in md
    )


def test_markdown_termination_section():
    md = render_full_review_markdown(_one_sided())
    section = md[md.index("## Termination") : md.index("## Personal data")]
    assert "Termination: **Termination clause present**" in section
    assert "- **Termination for convenience:** One party only" in section
    assert "[one_sided_convenience]" in section
    assert (
        md.index("## Payment terms")
        < md.index("## Termination")
        < md.index("## Personal data")
    )


def test_markdown_complete_termination_section():
    md = render_full_review_markdown(_complete())
    section = md[md.index("## Termination") : md.index("## Personal data")]
    assert "No termination issues" in section


def test_json_carries_termination_section():
    data = json.loads(render_full_review_json(_one_sided()))
    assert data["termination"]["kind"] == "present"
    assert data["termination"]["convenience"] == "one"
    assert [issue["kind"] for issue in data["termination"]["issues"]] == [
        "one_sided_convenience"
    ]


def test_html_termination_section():
    html = render_full_review_html(_one_sided())
    assert "Termination" in html
    assert "One party only" in html
    assert "one_sided_convenience" in html
    assert html.index("Termination") < html.index("Personal data")

"""Tests for the confidentiality section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "confidentiality"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _no_carveouts():
    text = (FIXTURES / "no-carveouts.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="no-carveouts.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_no_carveouts_is_an_open_issue():
    full = _no_carveouts()
    assert full.confidentiality.kind == "mutual"
    assert [issue.kind for issue in full.confidentiality.issues] == [
        "no_carveouts"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_clause_adds_no_open_issue():
    # The complete fixture is not a clean contract — the other
    # checks flag it (an undefined "Confidential Information",
    # missing clauses for an MSA). What matters here is that the
    # confidentiality check itself adds nothing: the
    # no-carve-outs twin has exactly one more open issue.
    complete = _complete()
    assert complete.confidentiality.kind == "mutual"
    assert complete.confidentiality.issues == ()
    no_carveouts = _no_carveouts()
    assert no_carveouts.open_issues == complete.open_issues + 1


def test_sample_contract_confidentiality_is_silent():
    # The sample contract has no confidentiality clause, so the
    # check adds no open issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.confidentiality.kind == "silent"
    assert full.confidentiality.issues == ()
    assert full.open_issues == 5


def test_confidentiality_in_checklist():
    md = render_full_review_markdown(_no_carveouts())
    assert (
        "- [ ] [confidentiality] This confidentiality clause has no "
        "carve-outs" in md
    )


def test_markdown_confidentiality_section():
    md = render_full_review_markdown(_no_carveouts())
    section = md[md.index("## Confidentiality") : md.index("## Personal data")]
    assert "Confidentiality: **Mutual confidentiality**" in section
    assert "- **Survival period:** 3 years" in section
    assert "- **Carve-outs:** None stated" in section
    assert "[no_carveouts]" in section
    assert (
        md.index("## Force majeure")
        < md.index("## Confidentiality")
        < md.index("## Personal data")
    )


def test_markdown_complete_confidentiality_section():
    md = render_full_review_markdown(_complete())
    section = md[md.index("## Confidentiality") : md.index("## Personal data")]
    assert "No confidentiality issues" in section


def test_json_carries_confidentiality_section():
    data = json.loads(render_full_review_json(_no_carveouts()))
    assert data["confidentiality"]["kind"] == "mutual"
    assert data["confidentiality"]["duration_years"] == 3.0
    assert data["confidentiality"]["carveouts"] == []
    assert [issue["kind"] for issue in data["confidentiality"]["issues"]] == [
        "no_carveouts"
    ]


def test_html_confidentiality_section():
    html = render_full_review_html(_no_carveouts())
    assert "Mutual confidentiality" in html
    assert "3 years" in html
    assert "no_carveouts" in html
    assert html.index("Confidentiality") < html.index("Personal data")

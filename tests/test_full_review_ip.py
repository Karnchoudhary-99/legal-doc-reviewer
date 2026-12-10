"""Tests for the IP section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "ip"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _retained():
    text = (FIXTURES / "retained-licence.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="retained-licence.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_provider_retains_is_three_open_issues():
    full = _retained()
    assert full.ip.kind == "present"
    assert [issue.kind for issue in full.ip.issues] == [
        "provider_retains_work_product",
        "licence_no_modify",
        "licence_ends_at_termination",
    ]
    assert full.open_issues >= 3
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    # The complete fixture is not a clean contract — the other
    # checks flag it (an undefined "Work Product", missing clauses
    # for an MSA). What matters here is that the IP check itself
    # adds nothing: the retained twin has exactly three more open
    # issues.
    complete = _complete()
    assert complete.ip.kind == "present"
    assert complete.ip.issues == ()
    retained = _retained()
    assert retained.open_issues == complete.open_issues + 3


def test_sample_contract_ip_is_silent():
    # The sample contract has no IP clause, so the check adds no
    # open issues — the count stays at 5.
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.ip.kind == "silent"
    assert full.ip.issues == ()
    assert full.open_issues == 5


def test_ip_in_checklist():
    md = render_full_review_markdown(_retained())
    assert (
        "- [ ] [ip] The provider keeps ownership of the "
        "deliverables the client paid to have built" in md
    )


def test_markdown_ip_section():
    md = render_full_review_markdown(_retained())
    section = md[md.index("## Intellectual property") : md.index("## Personal data")]
    assert "Intellectual property: **IP clause present**" in section
    assert "- **Ownership of work product:** Provider" in section
    assert "- **Licence to client:** Non-exclusive" in section
    assert "[provider_retains_work_product]" in section
    assert "[licence_no_modify]" in section
    assert "[licence_ends_at_termination]" in section
    assert (
        md.index("## Governing law and disputes")
        < md.index("## Intellectual property")
        < md.index("## Personal data")
    )


def test_markdown_complete_ip_section():
    md = render_full_review_markdown(_complete())
    section = md[md.index("## Intellectual property") : md.index("## Personal data")]
    assert "No intellectual property issues" in section


def test_json_carries_ip_section():
    data = json.loads(render_full_review_json(_retained()))
    assert data["ip"]["kind"] == "present"
    assert data["ip"]["ownership"] == "provider"
    assert data["ip"]["licence"] == "non-exclusive"
    assert data["ip"]["licence_perpetual"] is False
    assert data["ip"]["licence_modify"] is False
    assert [issue["kind"] for issue in data["ip"]["issues"]] == [
        "provider_retains_work_product",
        "licence_no_modify",
        "licence_ends_at_termination",
    ]


def test_html_ip_section():
    html = render_full_review_html(_retained())
    assert "Intellectual property" in html
    assert "Provider" in html
    assert "provider_retains_work_product" in html
    assert html.index("Intellectual property") < html.index("Personal data")

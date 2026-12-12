"""Tests for the service levels section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "service_levels"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _sole_remedy():
    text = (FIXTURES / "sole-remedy.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="sole-remedy.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_sole_remedy_is_an_open_issue():
    full = _sole_remedy()
    assert full.service_levels.kind == "present"
    assert [issue.kind for issue in full.service_levels.issues] == [
        "sole_remedy_credits"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    complete = _complete()
    assert complete.service_levels.kind == "present"
    assert complete.service_levels.issues == ()
    assert _sole_remedy().open_issues == complete.open_issues + 1


def test_sample_contract_service_levels_is_silent():
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.service_levels.kind == "silent"
    assert full.service_levels.issues == ()
    assert full.open_issues == 5


def test_service_levels_in_checklist():
    md = render_full_review_markdown(_sole_remedy())
    assert "- [ ] [service-levels] The service credits are" in md


def test_markdown_service_levels_section():
    md = render_full_review_markdown(_sole_remedy())
    section = md[md.index("## Service levels") : md.index("## Personal data")]
    assert "Service levels: **Service level clause present**" in section
    assert "- **Availability commitment:** 99.9%" in section
    assert "[sole_remedy_credits]" in section


def test_json_service_levels_section():
    data = json.loads(render_full_review_json(_sole_remedy()))
    assert data["service_levels"]["kind"] == "present"
    assert data["service_levels"]["availability_percent"] == 99.9
    assert data["service_levels"]["credit_cap_percent"] == 50.0
    assert [
        issue["kind"] for issue in data["service_levels"]["issues"]
    ] == ["sole_remedy_credits"]


def test_html_service_levels_section():
    html = render_full_review_html(_sole_remedy())
    section = html[
        html.index("<h2>Service levels</h2>")
        : html.index("<h2>Personal data</h2>")
    ]
    assert "Service level clause present" in section
    assert "99.9%" in section
    assert "[sole_remedy_credits]" in section

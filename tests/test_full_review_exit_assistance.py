"""Tests for the exit assistance section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)

FIXTURES = Path(__file__).parent / "fixtures" / "exit_assistance"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _withholding():
    text = (FIXTURES / "withholding-pending-payment.txt").read_text(
        encoding="utf-8"
    )
    return run_full_review(text, source="withholding-pending-payment.txt")


def _complete():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="complete.txt")


def test_withholding_is_an_open_issue():
    full = _withholding()
    assert full.exit_assistance.kind == "present"
    assert [issue.kind for issue in full.exit_assistance.issues] == [
        "data_withheld_pending_payment"
    ]
    assert full.open_issues >= 1
    assert full.verdict == "Review before signing"


def test_complete_terms_add_no_open_issue():
    complete = _complete()
    assert complete.exit_assistance.kind == "present"
    assert complete.exit_assistance.issues == ()
    assert _withholding().open_issues == complete.open_issues + 1


def test_sample_contract_exit_assistance_is_silent():
    text = SAMPLE.read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.exit_assistance.kind == "silent"
    assert full.exit_assistance.issues == ()
    assert full.open_issues == 5


def test_exit_assistance_in_checklist():
    md = render_full_review_markdown(_withholding())
    assert "- [ ] [exit-assistance] The provider may withhold" in md


def test_markdown_exit_assistance_section():
    md = render_full_review_markdown(_withholding())
    section = md[md.index("## Exit assistance") : md.index("## Personal data")]
    assert "Exit assistance: **Exit assistance clause present**" in section
    assert "- **Assistance period:** ninety (90) days" in section
    assert "[data_withheld_pending_payment]" in section


def test_json_exit_assistance_section():
    data = json.loads(render_full_review_json(_withholding()))
    assert data["exit_assistance"]["kind"] == "present"
    assert data["exit_assistance"]["assistance_offered"] is True
    assert data["exit_assistance"]["period_days"] == 90
    assert [issue["kind"] for issue in data["exit_assistance"]["issues"]] == [
        "data_withheld_pending_payment"
    ]


def test_html_exit_assistance_section():
    html = render_full_review_html(_withholding())
    section = html[
        html.index("<h2>Exit assistance</h2>") : html.index("<h2>Personal data</h2>")
    ]
    assert "Exit assistance clause present" in section
    assert "ninety (90) days" in section
    assert "[data_withheld_pending_payment]" in section

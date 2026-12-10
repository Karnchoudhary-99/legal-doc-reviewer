"""Tests for the renewal / auto-renewal check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.renewal import (
    check_renewal,
    render_renewal_json,
    render_renewal_markdown,
    renewal_to_dict,
)

FIXTURES = Path(__file__).parent / "fixtures" / "renewal"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_auto_short_notice_is_one_issue():
    report = check_renewal(_fixture("auto-short-notice.txt"))
    assert report.kind == "auto"
    assert report.initial_term == "12 months"
    assert report.initial_term_months == 12
    assert report.renewal_term == "one-year"
    assert report.renewal_term_months == 12
    assert report.notice_days == 10
    assert report.clause_indices == (3,)
    assert [issue.kind for issue in report.issues] == ["short_notice"]
    assert "10 days" in report.issues[0].message
    assert report.issues[0].clause_index == 3


def test_auto_generous_notice_is_clean():
    report = check_renewal(_fixture("auto-generous-notice.txt"))
    assert report.kind == "auto"
    assert report.notice_days == 90
    assert report.renewal_term == "one-year"
    assert report.issues == ()


def test_auto_no_notice_window_is_an_issue():
    report = check_renewal(_fixture("auto-no-notice.txt"))
    assert report.kind == "auto"
    assert report.notice_days is None
    assert [issue.kind for issue in report.issues] == ["no_notice_window"]


def test_auto_no_renewal_term_is_an_issue():
    report = check_renewal(_fixture("auto-no-term.txt"))
    assert report.kind == "auto"
    assert report.notice_days == 60
    assert report.renewal_term is None
    assert [issue.kind for issue in report.issues] == ["unstated_renewal_term"]


def test_auto_longer_renewal_than_initial_is_an_issue():
    report = check_renewal(_fixture("auto-longer-renewal.txt"))
    assert report.kind == "auto"
    assert report.initial_term_months == 6
    assert report.renewal_term_months == 24
    assert [issue.kind for issue in report.issues] == ["longer_renewal"]
    assert "two-year" in report.issues[0].message
    assert "6 months" in report.issues[0].message


def test_manual_renewal_is_clean():
    report = check_renewal(_fixture("manual-renewal.txt"))
    assert report.kind == "manual"
    assert report.renewal_term == "12 months"
    assert report.issues == ()


def test_explicit_no_renewal():
    report = check_renewal(_fixture("no-renewal.txt"))
    assert report.kind == "none"
    assert report.explicit_no_renewal is True
    assert report.issues == ()


def test_unclear_renewal_clause():
    report = check_renewal(_fixture("unclear-renewal.txt"))
    assert report.kind == "unclear"
    assert report.issues == ()


def test_no_renewal_clause_at_all():
    report = check_renewal(
        "1. Services\nBeta shall provide the services.\n"
        "2. Payment\nAcme shall pay within 30 days.\n"
    )
    assert report.kind == "none"
    assert report.checked is False
    assert report.issues == ()


def test_number_words_and_parenthesised_digits():
    report = check_renewal(
        "1. Term\n"
        "The initial term of this agreement is one (1) year.\n"
        "2. Renewal\n"
        "This agreement shall automatically renew for successive "
        "one-year terms unless either party gives written notice at "
        "least ninety (90) days prior to the end of the term.\n"
    )
    assert report.kind == "auto"
    assert report.initial_term_months == 12
    assert report.notice_days == 90
    assert report.issues == ()


def test_thirty_day_notice_is_the_floor_not_a_flag():
    report = check_renewal(
        "1. Renewal\n"
        "This agreement shall automatically renew for successive "
        "one-year terms unless either party gives written notice at "
        "least 30 days before the end of the term.\n"
    )
    assert report.notice_days == 30
    assert report.issues == ()


def test_termination_clause_mention_is_not_a_renewal_clause():
    # "fees survive renewal" in a termination clause is a mention,
    # not a renewal clause — the check must stay silent.
    report = check_renewal(
        "1. Termination\n"
        "Either party may terminate on 90 days' notice. Fees due "
        "on renewal survive termination.\n"
    )
    assert report.kind == "none"
    assert report.issues == ()


def test_manual_by_agreement_beats_shall_renew():
    report = check_renewal(
        "1. Renewal\n"
        "This agreement shall renew by mutual written agreement of "
        "the parties for an additional term of 12 months.\n"
    )
    assert report.kind == "manual"
    assert report.issues == ()


def test_json_round_trip():
    report = check_renewal(_fixture("auto-short-notice.txt"))
    data = json.loads(render_renewal_json(report))
    assert data == renewal_to_dict(report)
    assert data["kind"] == "auto"
    assert data["notice_days"] == 10
    assert [issue["kind"] for issue in data["issues"]] == ["short_notice"]


def test_markdown_renders_terms_and_issues():
    out = render_renewal_markdown(
        check_renewal(_fixture("auto-short-notice.txt")),
        "auto-short-notice.txt",
    )
    assert "Renewal: **Automatic renewal**" in out
    assert "- **Initial term:** 12 months" in out
    assert "- **Renewal term:** one-year" in out
    assert "- **Opt-out notice window:** 10 days" in out
    assert "[short_notice]" in out


def test_markdown_no_renewal_clause():
    out = render_renewal_markdown(check_renewal("1. Services\nNo renewal here.\n"))
    assert "No renewal clause found" in out

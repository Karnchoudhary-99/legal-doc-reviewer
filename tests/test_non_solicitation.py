"""Tests for the non-solicitation check."""

from __future__ import annotations

from pathlib import Path

from legal_doc_reviewer.non_solicitation import (
    check_non_solicitation,
    non_solicitation_to_dict,
    render_non_solicitation_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "non_solicitation"


def _check(name: str):
    return check_non_solicitation((FIXTURES / name).read_text(encoding="utf-8"))


def _kinds(report) -> list[str]:
    return [issue.kind for issue in report.issues]


def test_complete_clause_has_no_issues():
    report = _check("complete.txt")
    assert report.kind == "present"
    assert report.direction == "mutual"
    assert report.restricted == ("employees",)
    assert report.duration_months == 12
    assert report.duration_as_written == "12 months"
    assert report.covers_hiring is False
    assert report.indirect is True
    assert report.carve_outs == (
        "general_advertising",
        "search_firms",
        "unsolicited",
    )
    assert report.issues == ()


def test_one_sided_clause_is_flagged():
    report = _check("one-sided.txt")
    assert report.direction == "one_way"
    assert _kinds(report) == ["one_sided"]


def test_long_duration_is_flagged_in_months():
    report = _check("long-duration.txt")
    assert report.duration_months == 36
    assert report.duration_as_written == "three (3) years"
    assert _kinds(report) == ["long_duration"]


def test_no_duration_is_flagged():
    report = _check("no-duration.txt")
    assert report.duration_months is None
    assert report.duration_as_written is None
    assert _kinds(report) == ["no_duration"]


def test_hiring_ban_and_all_employees_are_flagged():
    report = _check("hiring-ban.txt")
    assert report.covers_hiring is True
    assert _kinds(report) == ["hiring_ban", "all_employees"]


def test_direction_unclear_is_flagged():
    report = _check("direction-unclear.txt")
    assert report.direction == "unclear"
    assert _kinds(report) == ["direction_unclear"]


def test_customers_need_no_advertising_carveout():
    report = _check("customers.txt")
    assert report.restricted == ("customers",)
    assert report.issues == ()


def test_passing_mentions_and_non_compete_are_silent():
    report = _check("passing-mention.txt")
    assert report.kind == "silent"
    assert report.checked is False
    assert report.issues == ()


def test_search_firm_restriction_is_not_a_carveout():
    report = _check("search-firm-restricted.txt")
    assert "search_firms" not in report.carve_outs
    assert report.issues == ()


def test_consent_route_is_a_carveout():
    report = _check("consent-route.txt")
    assert "consent" in report.carve_outs
    assert report.issues == ()


def test_two_named_roles_are_mutual():
    text = (
        "1. Non-solicitation\n"
        "The client shall not, for 12 months following "
        "termination, solicit any employee of the provider who "
        "was involved in the services. The provider shall not, "
        "for 12 months following termination, solicit any "
        "employee of the client who was involved in the "
        "services. This clause does not prevent general "
        "advertising.\n"
    )
    report = check_non_solicitation(text)
    assert report.direction == "mutual"
    assert report.issues == ()


def test_former_employee_window_is_not_the_duration():
    text = (
        "1. Non-solicitation\n"
        "Neither party shall solicit any employee of the other "
        "party who was involved in the services. This clause "
        "does not prevent general advertising or hiring a "
        "person who left the other party more than six months "
        "ago.\n"
    )
    report = check_non_solicitation(text)
    assert report.duration_months is None
    assert "former_employees" in report.carve_outs
    assert _kinds(report) == ["no_duration"]


def test_missing_advertising_carveout_is_flagged():
    text = (
        "1. Non-solicitation\n"
        "Neither party shall, for 12 months following "
        "termination, solicit any employee of the other party "
        "who was involved in the services.\n"
    )
    report = check_non_solicitation(text)
    assert _kinds(report) == ["no_general_advertising_carveout"]


def test_dict_and_markdown_shapes():
    report = _check("complete.txt")
    data = non_solicitation_to_dict(report)
    assert data["kind"] == "present"
    assert data["direction"] == "mutual"
    assert data["duration_months"] == 12
    assert data["issues"] == []
    markdown = render_non_solicitation_markdown(report, "complete.txt")
    assert "Non-solicitation: **Non-solicitation clause present**" in markdown
    assert "- **Duration:** 12 months (12 months)" in markdown
    assert "No non-solicitation issues" in markdown


def test_silent_markdown_says_so():
    report = _check("passing-mention.txt")
    markdown = render_non_solicitation_markdown(report)
    assert "Non-solicitation: **No non-solicitation clause**" in markdown

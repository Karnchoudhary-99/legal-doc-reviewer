"""Tests for the intellectual property check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.ip import (
    check_ip,
    ip_to_dict,
    render_ip_json,
    render_ip_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "ip"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_client_owned_with_carveout_is_clean():
    report = check_ip(_fixture("complete.txt"))
    assert report.kind == "present"
    assert report.checked is True
    assert report.ownership == "client"
    assert report.licence == "not_applicable"
    assert report.background_ip_carveout is True
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_unclear_ownership_is_one_issue():
    report = check_ip(_fixture("unclear.txt"))
    assert report.kind == "present"
    assert report.ownership == "unstated"
    assert [issue.kind for issue in report.issues] == ["ownership_unclear"]


def test_provider_retains_with_no_licence_is_two_issues():
    report = check_ip(_fixture("retained-no-licence.txt"))
    assert report.kind == "present"
    assert report.ownership == "provider"
    assert report.licence == "none"
    assert [issue.kind for issue in report.issues] == [
        "provider_retains_work_product",
        "no_licence_to_use",
    ]


def test_provider_retains_with_term_licence_is_three_issues():
    report = check_ip(_fixture("retained-licence.txt"))
    assert report.kind == "present"
    assert report.ownership == "provider"
    assert report.licence == "non-exclusive"
    assert report.licence_perpetual is False
    assert report.licence_modify is False
    assert [issue.kind for issue in report.issues] == [
        "provider_retains_work_product",
        "licence_no_modify",
        "licence_ends_at_termination",
    ]


def test_provider_retains_with_good_licence_is_one_issue():
    report = check_ip(_fixture("retained-good-licence.txt"))
    assert report.kind == "present"
    assert report.ownership == "provider"
    assert report.licence == "exclusive"
    assert report.licence_perpetual is True
    assert report.licence_sublicensable is True
    assert report.licence_modify is True
    assert [issue.kind for issue in report.issues] == [
        "provider_retains_work_product",
    ]


def test_client_owned_without_carveout_is_one_issue():
    report = check_ip(_fixture("no-carveout.txt"))
    assert report.kind == "present"
    assert report.ownership == "client"
    assert report.background_ip_carveout is False
    assert [issue.kind for issue in report.issues] == [
        "no_background_ip_carveout",
    ]


def test_joint_ownership_is_clean():
    report = check_ip(_fixture("joint.txt"))
    assert report.kind == "present"
    assert report.ownership == "joint"
    assert report.licence == "not_applicable"
    assert report.issues == ()


def test_passing_mention_is_silent():
    report = check_ip(_fixture("passing-mention.txt"))
    assert report.kind == "silent"
    assert report.checked is False
    assert report.issues == ()


def test_no_ip_clause_is_silent():
    report = check_ip(_fixture("silent.txt"))
    assert report.kind == "silent"
    assert report.ownership == "unstated"
    assert report.licence == "not_applicable"
    assert report.issues == ()


def test_ip_report_serialises_to_dict_and_json():
    report = check_ip(_fixture("retained-licence.txt"))
    data = ip_to_dict(report)
    assert data["kind"] == "present"
    assert data["ownership"] == "provider"
    assert data["licence"] == "non-exclusive"
    assert data["licence_perpetual"] is False
    assert data["licence_modify"] is False
    assert data["background_ip_carveout"] is False
    assert data["clause_indices"] == [3]
    assert [issue["kind"] for issue in data["issues"]] == [
        "provider_retains_work_product",
        "licence_no_modify",
        "licence_ends_at_termination",
    ]
    assert json.loads(render_ip_json(report)) == data


def test_ip_report_renders_markdown():
    report = check_ip(_fixture("retained-licence.txt"))
    text = render_ip_markdown(report, "contract.txt")
    assert "# Intellectual Property" in text
    assert "Source: `contract.txt`" in text
    assert "Ownership of work product:** Provider" in text
    assert "Licence to client:** Non-exclusive" in text
    assert "[provider_retains_work_product]" in text
    assert "[licence_no_modify]" in text
    assert "[licence_ends_at_termination]" in text


def test_silent_report_renders_markdown():
    text = render_ip_markdown(check_ip(_fixture("silent.txt")))
    assert "No IP clause" in text
    assert "leaves IP to the background law" in text


def test_clean_report_renders_no_issues_line():
    text = render_ip_markdown(check_ip(_fixture("complete.txt")))
    assert "No intellectual property issues" in text
    assert "Ownership of work product:** Client" in text
    assert "Background IP carved out:** Yes" in text

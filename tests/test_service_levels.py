"""Tests for the service levels check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.service_levels import (
    check_service_levels,
    render_service_levels_json,
    render_service_levels_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "service_levels"


def _report(name: str):
    return check_service_levels(
        (FIXTURES / name).read_text(encoding="utf-8")
    )


def _kinds(name: str) -> list[str]:
    return [issue.kind for issue in _report(name).issues]


def test_complete_terms_have_no_issues():
    report = _report("complete.txt")
    assert report.kind == "present"
    assert report.checked
    assert report.issues == ()


def test_complete_terms_extracted_as_written():
    report = _report("complete.txt")
    assert report.availability_percent == 99.9
    assert report.availability_as_written == "99.9%"
    assert not report.target_only
    assert report.measurement_period == "monthly"
    assert report.service_credits
    assert report.max_credit_percent == 25.0
    assert report.credit_cap_percent == 50.0
    assert not report.sole_remedy
    assert report.claim_window_days == 60
    assert report.claim_window_as_written == "sixty (60) days"
    assert report.exclusions == ("scheduled_maintenance", "force_majeure")
    assert report.chronic_failure_termination
    assert report.reporting


def test_no_availability_commitment_flagged():
    assert _kinds("no-commitment.txt") == ["no_availability_commitment"]
    assert _report("no-commitment.txt").availability_percent is None


def test_low_availability_flagged():
    assert _kinds("low-availability.txt") == ["low_availability"]


def test_target_only_flagged():
    report = _report("target-only.txt")
    assert [issue.kind for issue in report.issues] == [
        "target_not_commitment"
    ]
    assert report.target_only
    assert report.availability_percent == 99.9


def test_no_measurement_period_flagged():
    assert _kinds("no-measurement-period.txt") == ["no_measurement_period"]
    assert _report("no-measurement-period.txt").measurement_period == (
        "unstated"
    )


def test_no_service_credits_flagged():
    report = _report("no-credits.txt")
    assert [issue.kind for issue in report.issues] == ["no_service_credits"]
    assert not report.service_credits
    assert report.max_credit_percent is None


def test_low_credit_cap_flagged():
    assert _kinds("low-credit-cap.txt") == ["low_credit_cap"]
    assert _report("low-credit-cap.txt").credit_cap_percent == 10.0


def test_sole_remedy_flagged():
    assert _kinds("sole-remedy.txt") == ["sole_remedy_credits"]
    assert _report("sole-remedy.txt").sole_remedy


def test_short_claim_window_flagged():
    assert _kinds("short-claim-window.txt") == ["short_claim_window"]
    assert _report("short-claim-window.txt").claim_window_days == 10


def test_no_chronic_failure_exit_flagged():
    assert _kinds("no-chronic-exit.txt") == ["no_chronic_failure_exit"]


def test_no_reporting_flagged():
    assert _kinds("no-reporting.txt") == ["no_reporting"]


def test_silent_contract_reported_not_flagged():
    report = _report("silent.txt")
    assert report.kind == "silent"
    assert not report.checked
    assert report.issues == ()


def test_passing_mention_is_not_an_sla():
    report = _report("passing-mention.txt")
    assert report.kind == "silent"
    assert report.issues == ()


def test_credit_percent_is_not_the_commitment():
    text = (
        "1. Service Levels\n"
        "If the service level is missed the customer earns a "
        "service credit of 25% of the fees.\n"
    )
    report = check_service_levels(text)
    assert report.availability_percent is None
    assert "no_availability_commitment" in [
        issue.kind for issue in report.issues
    ]


def test_quarterly_measurement_period():
    text = (
        "1. Availability\n"
        "The provider shall maintain availability of 99.95% "
        "measured quarterly.\n"
    )
    assert check_service_levels(text).measurement_period == "quarterly"


def test_json_rendering():
    data = json.loads(render_service_levels_json(_report("complete.txt")))
    assert data["kind"] == "present"
    assert data["availability_percent"] == 99.9
    assert data["exclusions"] == ["scheduled_maintenance", "force_majeure"]
    assert data["issues"] == []


def test_markdown_rendering_complete():
    out = render_service_levels_markdown(
        _report("complete.txt"), "complete.txt"
    )
    assert "Service levels: **Service level clause present**" in out
    assert "- **Availability commitment:** 99.9%" in out
    assert "No service level issues" in out


def test_markdown_rendering_silent():
    out = render_service_levels_markdown(_report("silent.txt"))
    assert "Service levels: **No service level clause**" in out
    assert "promises no availability" in out

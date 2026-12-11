"""Tests for the indemnity check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.indemnity import (
    check_indemnity,
    indemnity_to_dict,
    render_indemnity_json,
    render_indemnity_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "indemnity"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_mutual_capped_with_defence_is_clean():
    report = check_indemnity(_fixture("complete.txt"))
    assert report.kind == "present"
    assert report.checked is True
    assert report.direction == "mutual"
    assert report.scope == (
        "third_party",
        "ip_infringement",
        "breach",
        "negligence",
    )
    assert report.cap == "liability_cap"
    assert report.defense_duty is True
    assert report.notice_required is True
    assert report.cooperation_required is True
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_one_sided_is_one_issue():
    report = check_indemnity(_fixture("one-sided.txt"))
    assert report.kind == "present"
    assert report.direction == "provider"
    assert report.scope == (
        "third_party",
        "ip_infringement",
        "breach",
        "negligence",
    )
    assert report.cap == "liability_cap"
    assert [issue.kind for issue in report.issues] == ["one_sided_indemnity"]


def test_uncapped_is_one_issue():
    report = check_indemnity(_fixture("uncapped.txt"))
    assert report.kind == "present"
    assert report.direction == "mutual"
    assert report.cap == "uncapped"
    assert [issue.kind for issue in report.issues] == ["uncapped_indemnity"]


def test_no_defense_duty_is_one_issue():
    report = check_indemnity(_fixture("no-defend.txt"))
    assert report.kind == "present"
    assert report.direction == "mutual"
    assert report.defense_duty is False
    assert [issue.kind for issue in report.issues] == ["no_defense_duty"]


def test_no_ip_cover_is_one_issue():
    report = check_indemnity(_fixture("no-ip.txt"))
    assert report.kind == "present"
    assert report.direction == "mutual"
    assert report.scope == ("third_party", "breach", "negligence")
    assert [issue.kind for issue in report.issues] == ["no_ip_indemnity"]


def test_no_notice_or_cooperation_is_one_issue():
    report = check_indemnity(_fixture("no-notice.txt"))
    assert report.kind == "present"
    assert report.direction == "mutual"
    assert report.notice_required is False
    assert report.cooperation_required is False
    assert [issue.kind for issue in report.issues] == ["no_notice_cooperation"]


def test_unclear_direction_is_one_issue():
    report = check_indemnity(_fixture("unclear-direction.txt"))
    assert report.kind == "present"
    assert report.direction == "unclear"
    assert report.cap == "liability_cap"
    assert report.defense_duty is True
    assert [issue.kind for issue in report.issues] == ["direction_unclear"]


def test_passing_mention_is_silent():
    report = check_indemnity(_fixture("passing-mention.txt"))
    assert report.kind == "silent"
    assert report.checked is False
    assert report.issues == ()


def test_sample_contract_is_silent():
    report = check_indemnity(SAMPLE.read_text(encoding="utf-8"))
    assert report.kind == "silent"
    assert report.issues == ()


def test_json_round_trip():
    report = check_indemnity(_fixture("one-sided.txt"))
    data = json.loads(render_indemnity_json(report))
    assert data == indemnity_to_dict(report)
    assert data["kind"] == "present"
    assert data["direction"] == "provider"
    assert data["scope"] == [
        "third_party",
        "ip_infringement",
        "breach",
        "negligence",
    ]
    assert data["cap"] == "liability_cap"
    assert data["defense_duty"] is True
    assert data["notice_required"] is True
    assert data["cooperation_required"] is True
    assert data["clause_indices"] == [3]
    assert [issue["kind"] for issue in data["issues"]] == ["one_sided_indemnity"]


def test_markdown_clean_report():
    md = render_indemnity_markdown(check_indemnity(_fixture("complete.txt")))
    assert "Indemnity: **Indemnity clause present**" in md
    assert "- **Direction:** Mutual (each party indemnifies the other)" in md
    assert (
        "- **Scope:** Third-party claims, IP infringement, "
        "Breach of the agreement, Negligence or wilful misconduct"
        in md
    )
    assert "- **Cap:** Capped at the liability cap" in md
    assert "- **Duty to defend:** Yes" in md
    assert "No indemnity issues — nothing here traps the reader." in md


def test_markdown_silent_report():
    md = render_indemnity_markdown(
        check_indemnity(_fixture("passing-mention.txt"))
    )
    assert "Indemnity: **No indemnity clause**" in md
    assert "leaves indemnity to the background law" in md

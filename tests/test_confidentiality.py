"""Tests for the confidentiality check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.confidentiality import (
    check_confidentiality,
    confidentiality_to_dict,
    render_confidentiality_json,
    render_confidentiality_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "confidentiality"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_complete_clause_is_clean():
    report = check_confidentiality(_fixture("complete.txt"))
    assert report.kind == "mutual"
    assert report.checked is True
    assert report.duration_years == 3.0
    assert report.carveouts == (
        "public_domain",
        "independently_developed",
        "legally_required",
        "prior_knowledge",
    )
    assert report.return_or_destroy is True
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_no_carveouts_is_one_issue():
    report = check_confidentiality(_fixture("no-carveouts.txt"))
    assert report.kind == "mutual"
    assert report.carveouts == ()
    assert [issue.kind for issue in report.issues] == ["no_carveouts"]


def test_no_survival_is_one_issue():
    report = check_confidentiality(_fixture("no-survival.txt"))
    assert report.kind == "mutual"
    assert report.duration_years is None
    assert [issue.kind for issue in report.issues] == ["no_survival"]


def test_no_return_destroy_is_one_issue():
    report = check_confidentiality(_fixture("no-return.txt"))
    assert report.kind == "mutual"
    assert report.return_or_destroy is False
    assert [issue.kind for issue in report.issues] == ["no_return_destroy"]


def test_one_way_clause_classified():
    report = check_confidentiality(_fixture("one-way.txt"))
    assert report.kind == "one_way"
    assert report.duration_years == 3.0
    assert report.issues == ()


def test_silent_contract_reports_no_clause():
    report = check_confidentiality(_fixture("silent.txt"))
    assert report.kind == "silent"
    assert report.checked is False
    assert report.issues == ()


def test_body_topic_without_heading_counts():
    report = check_confidentiality(_fixture("body-topic.txt"))
    assert report.kind == "mutual"
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_passing_mention_does_not_count():
    report = check_confidentiality(_fixture("passing-mention.txt"))
    assert report.kind == "silent"
    assert report.issues == ()


def test_json_round_trip():
    report = check_confidentiality(_fixture("complete.txt"))
    data = json.loads(render_confidentiality_json(report))
    assert data == confidentiality_to_dict(report)
    assert data["kind"] == "mutual"
    assert data["duration_years"] == 3.0
    assert data["issues"] == []


def test_markdown_renders_issues():
    report = check_confidentiality(_fixture("no-carveouts.txt"))
    text = render_confidentiality_markdown(report, "no-carveouts.txt")
    assert "Confidentiality: **Mutual confidentiality**" in text
    assert "- **Survival period:** 3 years" in text
    assert "- **Carve-outs:** None stated" in text
    assert "[no_carveouts]" in text


def test_markdown_silent_contract():
    report = check_confidentiality(_fixture("silent.txt"))
    text = render_confidentiality_markdown(report, "silent.txt")
    assert "Confidentiality: **No confidentiality clause**" in text
    assert "No confidentiality clause found" in text

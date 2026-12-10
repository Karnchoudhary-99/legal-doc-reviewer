"""CLI tests for the assignment subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "assignment"


def test_assignment_consent_contract(capsys):
    assert (
        main(
            [
                "assignment",
                str(FIXTURES / "consent-no-reasonableness.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Assignment: **Assignment requires consent**" in out
    assert "Assignment clause(s): clause 3" in out
    assert "- **Consent must be reasonable:** No — not stated" in out
    assert "[consent_no_reasonableness]" in out


def test_assignment_free_contract(capsys):
    assert (
        main(
            [
                "assignment",
                str(FIXTURES / "free-either.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Assignment: **Assignment freely permitted**" in out
    assert "- **Freely assignable by:** Either party" in out
    assert "No assignment issues" in out


def test_assignment_json_output(capsys):
    assert (
        main(
            [
                "assignment",
                "--json",
                str(FIXTURES / "one-sided.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "free"
    assert data["freely_assignable_by"] == "one"
    assert [issue["kind"] for issue in data["issues"]] == ["one_sided"]


def test_assignment_report_md_written(tmp_path, capsys):
    report = tmp_path / "assignment.md"
    assert (
        main(
            [
                "assignment",
                "--report-md",
                str(report),
                str(FIXTURES / "prohibited-carveout.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    text = report.read_text(encoding="utf-8")
    assert "Assignment: **Assignment prohibited**" in text
    assert "- **Affiliate / successor carve-out:** Yes" in text


def test_assignment_report_json_written(tmp_path):
    report = tmp_path / "assignment.json"
    assert (
        main(
            [
                "assignment",
                "--report-json",
                str(report),
                str(FIXTURES / "change-of-control.txt"),
            ]
        )
        == 0
    )
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["kind"] == "consent"
    assert data["change_of_control"] is True
    assert [issue["kind"] for issue in data["issues"]] == [
        "consent_no_reasonableness",
        "change_of_control_consent",
    ]


def test_assignment_missing_file_is_error(capsys):
    assert main(["assignment", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

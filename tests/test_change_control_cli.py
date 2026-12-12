"""CLI tests for the change-control subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "change_control"


def test_change_control_complete_contract(capsys):
    assert main(["change-control", str(FIXTURES / "complete.txt")]) == 0
    out = capsys.readouterr().out
    assert "Change control: **Change control present**" in out
    assert "- **Written change request required:** Yes" in out
    assert "No change-control issues" in out


def test_change_control_trap_contract(capsys):
    name = "deemed-approval.txt"
    assert main(["change-control", str(FIXTURES / name)]) == 0
    assert "[deemed_approval]" in capsys.readouterr().out


def test_change_control_json_output(capsys):
    name = "oral-changes.txt"
    assert main(["change-control", "--json", str(FIXTURES / name)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["oral_changes_allowed"] is True
    assert [issue["kind"] for issue in data["issues"]] == [
        "oral_changes_allowed"
    ]


def test_change_control_report_md_written(tmp_path, capsys):
    report = tmp_path / "change-control.md"
    assert (
        main(
            [
                "change-control",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Change control present" in report.read_text(encoding="utf-8")


def test_change_control_report_json_written(tmp_path, capsys):
    report = tmp_path / "change-control.json"
    assert (
        main(
            [
                "change-control",
                "--report-json",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["kind"] == "present"
    assert data["issues"] == []


def test_change_control_missing_file(capsys):
    assert main(["change-control", "no-such-contract.txt"]) == 2
    assert "no such file" in capsys.readouterr().err

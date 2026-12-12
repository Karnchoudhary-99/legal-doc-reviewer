"""CLI tests for the exit-assistance subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "exit_assistance"


def test_exit_assistance_complete_contract(capsys):
    assert main(["exit-assistance", str(FIXTURES / "complete.txt")]) == 0
    out = capsys.readouterr().out
    assert "Exit assistance: **Exit assistance clause present**" in out
    assert "- **Assistance period:** ninety (90) days" in out
    assert "No exit assistance issues" in out


def test_exit_assistance_withholding_contract(capsys):
    assert (
        main(["exit-assistance", str(FIXTURES / "withholding-pending-payment.txt")])
        == 0
    )
    assert "[data_withheld_pending_payment]" in capsys.readouterr().out


def test_exit_assistance_json_output(capsys):
    assert (
        main(["exit-assistance", "--json", str(FIXTURES / "short-period.txt")]) == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["assistance_offered"] is True
    assert data["period_days"] == 30
    assert [issue["kind"] for issue in data["issues"]] == [
        "short_assistance_period"
    ]


def test_exit_assistance_report_md_written(tmp_path, capsys):
    report = tmp_path / "exit-assistance.md"
    assert (
        main(
            [
                "exit-assistance",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Exit assistance clause present" in report.read_text(encoding="utf-8")


def test_exit_assistance_report_json_written(tmp_path, capsys):
    report = tmp_path / "exit-assistance.json"
    assert (
        main(
            [
                "exit-assistance",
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


def test_exit_assistance_missing_file(capsys):
    assert main(["exit-assistance", "no-such-contract.txt"]) == 2
    assert "no such file" in capsys.readouterr().err

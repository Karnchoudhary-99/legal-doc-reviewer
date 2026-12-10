"""CLI tests for the liability subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "liability"


def test_liability_complete_contract(capsys):
    assert (
        main(
            [
                "liability",
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Liability: **Liability capped**" in out
    assert "- **Cap:** 12 months of fees" in out
    assert "- **Consequential damages waived:** Yes" in out
    assert "No liability issues" in out


def test_liability_uncapped_contract(capsys):
    assert (
        main(
            [
                "liability",
                str(FIXTURES / "uncapped.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "[uncapped]" in out
    assert "unlimited" in out


def test_liability_json_output(capsys):
    assert (
        main(
            [
                "liability",
                "--json",
                str(FIXTURES / "low-cap.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "capped"
    assert data["cap_months"] == 1.0
    assert [issue["kind"] for issue in data["issues"]] == ["low_cap"]


def test_liability_report_md_written(tmp_path, capsys):
    report = tmp_path / "liability.md"
    assert (
        main(
            [
                "liability",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert (
        "Liability: **Liability capped**" in report.read_text(encoding="utf-8")
    )


def test_liability_missing_file_is_error(capsys):
    assert main(["liability", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

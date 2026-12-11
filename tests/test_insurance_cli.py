"""CLI tests for the insurance subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "insurance"


def test_insurance_complete_contract(capsys):
    assert main(["insurance", str(FIXTURES / "complete.txt")]) == 0
    out = capsys.readouterr().out
    assert "Insurance: **Insurance clause present**" in out
    assert "- **Minimum limit:** 1,000,000" in out
    assert "- **Tail coverage:** 24 months after termination" in out
    assert "No insurance issues" in out


def test_insurance_low_limit_contract(capsys):
    assert main(["insurance", str(FIXTURES / "low-minimum-limit.txt")]) == 0
    out = capsys.readouterr().out
    assert "[low_minimum_limit]" in out


def test_insurance_json_output(capsys):
    assert (
        main(
            [
                "insurance",
                "--json",
                str(FIXTURES / "self-insurance.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["self_insurance_allowed"] is True
    assert [issue["kind"] for issue in data["issues"]] == [
        "self_insurance_allowed"
    ]


def test_insurance_report_md_written(tmp_path, capsys):
    report = tmp_path / "insurance.md"
    assert (
        main(
            [
                "insurance",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Insurance: **Insurance clause present**" in (
        report.read_text(encoding="utf-8")
    )


def test_insurance_missing_file_is_error(capsys):
    assert main(["insurance", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

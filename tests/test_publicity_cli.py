"""CLI tests for the publicity subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "publicity"


def test_publicity_complete_contract(capsys):
    assert main(["publicity", str(FIXTURES / "complete.txt")]) == 0
    out = capsys.readouterr().out
    assert "Publicity: **Publicity clause present**" in out
    assert "- **Removal period:** thirty (30) days" in out
    assert "No publicity issues" in out


def test_publicity_without_consent_contract(capsys):
    assert main(["publicity", str(FIXTURES / "use-without-consent.txt")]) == 0
    assert "[use_without_consent]" in capsys.readouterr().out


def test_publicity_json_output(capsys):
    assert main(["publicity", "--json", str(FIXTURES / "slow-removal.txt")]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["permission"] == "consent_required"
    assert data["removal_period_days"] == 90
    assert [issue["kind"] for issue in data["issues"]] == ["slow_removal"]


def test_publicity_report_md_written(tmp_path, capsys):
    report = tmp_path / "publicity.md"
    assert (
        main(
            [
                "publicity",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Publicity clause present" in report.read_text(encoding="utf-8")


def test_publicity_report_json_written(tmp_path, capsys):
    report = tmp_path / "publicity.json"
    assert (
        main(
            [
                "publicity",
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


def test_publicity_missing_file(capsys):
    assert main(["publicity", "no-such-contract.txt"]) == 2
    assert "no such file" in capsys.readouterr().err

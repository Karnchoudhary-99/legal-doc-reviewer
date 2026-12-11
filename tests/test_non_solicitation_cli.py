"""CLI tests for the non-solicitation subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "non_solicitation"


def test_non_solicitation_complete_contract(capsys):
    assert main(["non-solicitation", str(FIXTURES / "complete.txt")]) == 0
    out = capsys.readouterr().out
    assert "Non-solicitation: **Non-solicitation clause present**" in out
    assert "- **Direction:** Mutual" in out
    assert "No non-solicitation issues" in out


def test_non_solicitation_hiring_ban_contract(capsys):
    assert main(["non-solicitation", str(FIXTURES / "hiring-ban.txt")]) == 0
    out = capsys.readouterr().out
    assert "[hiring_ban]" in out
    assert "[all_employees]" in out


def test_non_solicitation_json_output(capsys):
    assert (
        main(
            [
                "non-solicitation",
                "--json",
                str(FIXTURES / "one-sided.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["direction"] == "one_way"
    assert data["duration_months"] == 12
    assert [issue["kind"] for issue in data["issues"]] == ["one_sided"]


def test_non_solicitation_report_md_written(tmp_path, capsys):
    report = tmp_path / "non-solicitation.md"
    assert (
        main(
            [
                "non-solicitation",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Non-solicitation clause present" in report.read_text(encoding="utf-8")


def test_non_solicitation_missing_file_is_error(capsys):
    assert main(["non-solicitation", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

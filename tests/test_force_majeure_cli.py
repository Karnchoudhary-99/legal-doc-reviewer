"""CLI tests for the force-majeure subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "force_majeure"


def test_force_majeure_complete_contract(capsys):
    assert (
        main(
            [
                "force-majeure",
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Force majeure: **Force majeure clause present**" in out
    assert "- **Events covered:** natural_disaster, pandemic, war, " in out
    assert "- **Notice required:** 10 days" in out
    assert "- **Termination right:** after 90 days" in out
    assert "No force majeure issues" in out


def test_force_majeure_narrow_contract(capsys):
    assert (
        main(
            [
                "force-majeure",
                str(FIXTURES / "narrow.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "[narrow_definition]" in out
    assert "[no_notice]" in out
    assert "natural disasters" in out


def test_force_majeure_json_output(capsys):
    assert (
        main(
            [
                "force-majeure",
                "--json",
                str(FIXTURES / "no-notice.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["notice_required"] is False
    assert [issue["kind"] for issue in data["issues"]] == ["no_notice"]


def test_force_majeure_report_md_written(tmp_path, capsys):
    report = tmp_path / "force-majeure.md"
    assert (
        main(
            [
                "force-majeure",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert (
        "Force majeure: **Force majeure clause present**"
        in report.read_text(encoding="utf-8")
    )


def test_force_majeure_missing_file_is_error(capsys):
    assert main(["force-majeure", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

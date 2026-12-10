"""CLI tests for the termination subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "termination"


def test_termination_complete_contract(capsys):
    assert (
        main(
            [
                "termination",
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Termination: **Termination clause present**" in out
    assert "- **Termination for convenience:** Either party" in out
    assert "- **Convenience notice period:** 90 days" in out
    assert "- **Cure period:** 30 days" in out
    assert "No termination issues" in out


def test_termination_short_cure_contract(capsys):
    assert (
        main(
            [
                "termination",
                str(FIXTURES / "short-cure.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "[short_cure]" in out
    assert "7 days" in out


def test_termination_json_output(capsys):
    assert (
        main(
            [
                "termination",
                "--json",
                str(FIXTURES / "immediate.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["immediate"] is True
    assert [issue["kind"] for issue in data["issues"]] == ["immediate_no_cure"]


def test_termination_report_md_written(tmp_path, capsys):
    report = tmp_path / "termination.md"
    assert (
        main(
            [
                "termination",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert (
        "Termination: **Termination clause present**"
        in report.read_text(encoding="utf-8")
    )


def test_termination_missing_file_is_error(capsys):
    assert main(["termination", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

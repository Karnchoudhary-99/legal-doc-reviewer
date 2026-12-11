"""CLI tests for the indemnity subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "indemnity"


def test_indemnity_complete_contract(capsys):
    assert (
        main(
            [
                "indemnity",
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Indemnity: **Indemnity clause present**" in out
    assert "- **Direction:** Mutual (each party indemnifies the other)" in out
    assert "- **Cap:** Capped at the liability cap" in out
    assert "- **Duty to defend:** Yes" in out
    assert "- **Notice required:** Yes" in out
    assert "- **Cooperation required:** Yes" in out
    assert "No indemnity issues" in out


def test_indemnity_one_sided_contract(capsys):
    assert (
        main(
            [
                "indemnity",
                str(FIXTURES / "one-sided.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "[one_sided_indemnity]" in out


def test_indemnity_json_output(capsys):
    assert (
        main(
            [
                "indemnity",
                "--json",
                str(FIXTURES / "uncapped.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["direction"] == "mutual"
    assert data["cap"] == "uncapped"
    assert [issue["kind"] for issue in data["issues"]] == [
        "uncapped_indemnity",
    ]


def test_indemnity_report_md_written(tmp_path, capsys):
    report = tmp_path / "indemnity.md"
    assert (
        main(
            [
                "indemnity",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Indemnity: **Indemnity clause present**" in report.read_text(
        encoding="utf-8"
    )


def test_indemnity_missing_file_is_error(capsys):
    assert main(["indemnity", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

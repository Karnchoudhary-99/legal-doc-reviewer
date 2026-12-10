"""CLI tests for the confidentiality subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "confidentiality"


def test_confidentiality_complete_contract(capsys):
    assert (
        main(
            [
                "confidentiality",
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Confidentiality: **Mutual confidentiality**" in out
    assert "- **Survival period:** 3 years" in out
    assert "No confidentiality issues" in out


def test_confidentiality_no_carveouts_contract(capsys):
    assert (
        main(
            [
                "confidentiality",
                str(FIXTURES / "no-carveouts.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "[no_carveouts]" in out
    assert "no carve-outs" in out


def test_confidentiality_json_output(capsys):
    assert (
        main(
            [
                "confidentiality",
                "--json",
                str(FIXTURES / "no-survival.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "mutual"
    assert data["duration_years"] is None
    assert [issue["kind"] for issue in data["issues"]] == ["no_survival"]


def test_confidentiality_report_md_written(tmp_path, capsys):
    report = tmp_path / "confidentiality.md"
    assert (
        main(
            [
                "confidentiality",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert (
        "Confidentiality: **Mutual confidentiality**"
        in report.read_text(encoding="utf-8")
    )


def test_confidentiality_missing_file_is_error(capsys):
    assert main(["confidentiality", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

"""CLI tests for the general-provisions subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "general_provisions"


def test_general_provisions_complete_contract(capsys):
    assert main(["general-provisions", str(FIXTURES / "complete.txt")]) == 0
    out = capsys.readouterr().out
    assert "General provisions: **General provisions present**" in out
    assert "- **Entire agreement:** Yes" in out
    assert "No general-provisions issues" in out


def test_general_provisions_trap_contract(capsys):
    name = "provider-terms-prevail.txt"
    assert main(["general-provisions", str(FIXTURES / name)]) == 0
    assert "[provider_terms_prevail]" in capsys.readouterr().out


def test_general_provisions_json_output(capsys):
    name = "oral-amendment.txt"
    assert main(["general-provisions", "--json", str(FIXTURES / name)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["oral_amendment_allowed"] is True
    assert [issue["kind"] for issue in data["issues"]] == [
        "oral_amendment_allowed"
    ]


def test_general_provisions_report_md_written(tmp_path, capsys):
    report = tmp_path / "general-provisions.md"
    assert (
        main(
            [
                "general-provisions",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "General provisions present" in report.read_text(
        encoding="utf-8"
    )


def test_general_provisions_report_json_written(tmp_path, capsys):
    report = tmp_path / "general-provisions.json"
    assert (
        main(
            [
                "general-provisions",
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


def test_general_provisions_missing_file(capsys):
    assert main(["general-provisions", "no-such-contract.txt"]) == 2
    assert "no such file" in capsys.readouterr().err

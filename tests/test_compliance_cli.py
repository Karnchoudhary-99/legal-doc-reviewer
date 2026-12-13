"""CLI tests for the compliance subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "compliance"


def test_compliance_complete_contract(capsys):
    assert main(["compliance", str(FIXTURES / "complete.txt")]) == 0
    out = capsys.readouterr().out
    assert "Compliance: **Compliance present**" in out
    assert "- **Compliance with applicable laws:** Yes" in out
    assert "No compliance issues" in out


def test_compliance_trap_contract(capsys):
    name = "one-sided.txt"
    assert main(["compliance", str(FIXTURES / name)]) == 0
    assert "[one_sided_duty]" in capsys.readouterr().out


def test_compliance_json_output(capsys):
    name = "one-sided.txt"
    assert main(["compliance", "--json", str(FIXTURES / name)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["one_sided_duty"] is True
    assert [issue["kind"] for issue in data["issues"]] == ["one_sided_duty"]


def test_compliance_report_md_written(tmp_path, capsys):
    report = tmp_path / "compliance.md"
    assert (
        main(
            [
                "compliance",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Compliance present" in report.read_text(encoding="utf-8")


def test_compliance_report_json_written(tmp_path, capsys):
    report = tmp_path / "compliance.json"
    assert (
        main(
            [
                "compliance",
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


def test_compliance_missing_file(capsys):
    assert main(["compliance", "no-such-contract.txt"]) == 2
    assert "no such file" in capsys.readouterr().err

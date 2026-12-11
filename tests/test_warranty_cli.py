"""CLI tests for the warranty subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "warranty"


def test_warranty_complete_contract(capsys):
    assert main(["warranty", str(FIXTURES / "complete.txt")]) == 0
    out = capsys.readouterr().out
    assert "Warranty: **Warranty clause present**" in out
    assert "- **Warrantor:** Mutual (each party warrants)" in out
    assert "- **Warranty period:** twelve (12) months (360 days)" in out
    assert "- **Disclaimer:** Implied warranties disclaimed" in out
    assert "No warranty issues" in out


def test_warranty_as_is_contract(capsys):
    assert main(["warranty", str(FIXTURES / "as-is.txt")]) == 0
    out = capsys.readouterr().out
    assert "[all_warranties_disclaimed]" in out


def test_warranty_json_output(capsys):
    assert main(["warranty", "--json", str(FIXTURES / "short-period.txt")]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["period_days"] == 30
    assert [issue["kind"] for issue in data["issues"]] == ["short_warranty_period"]


def test_warranty_report_md_written(tmp_path, capsys):
    report = tmp_path / "warranty.md"
    assert (
        main(
            [
                "warranty",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Warranty: **Warranty clause present**" in report.read_text(encoding="utf-8")


def test_warranty_missing_file_is_error(capsys):
    assert main(["warranty", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

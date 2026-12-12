"""CLI tests for the subcontracting subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "subcontracting"


def test_subcontracting_complete_contract(capsys):
    assert main(["subcontracting", str(FIXTURES / "complete.txt")]) == 0
    out = capsys.readouterr().out
    assert "Subcontracting: **Subcontracting clause present**" in out
    assert "- **Permission:** Prior consent required" in out
    assert "No subcontracting issues" in out


def test_subcontracting_unrestricted_contract(capsys):
    assert main(["subcontracting", str(FIXTURES / "unrestricted.txt")]) == 0
    assert "[unrestricted_subcontracting]" in capsys.readouterr().out


def test_subcontracting_json_output(capsys):
    assert (
        main(["subcontracting", "--json", str(FIXTURES / "short-notice.txt")])
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["permission"] == "consent_required"
    assert data["notice_days"] == 7
    assert [issue["kind"] for issue in data["issues"]] == ["short_notice_period"]


def test_subcontracting_report_md_written(tmp_path, capsys):
    report = tmp_path / "subcontracting.md"
    assert (
        main(
            [
                "subcontracting",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Subcontracting clause present" in report.read_text(encoding="utf-8")


def test_subcontracting_missing_file(capsys):
    assert main(["subcontracting", "no-such-contract.txt"]) == 2
    assert "no such file" in capsys.readouterr().err

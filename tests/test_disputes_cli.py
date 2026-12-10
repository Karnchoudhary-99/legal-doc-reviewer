"""CLI tests for the disputes subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "disputes"


def test_disputes_complete_contract(capsys):
    assert (
        main(
            [
                "disputes",
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Disputes: **Disputes clause present**" in out
    assert "- **Governing law:** Delaware" in out
    assert "- **Mechanism:** Arbitration" in out
    assert "- **Arbitration seat:** London" in out
    assert "No disputes issues" in out


def test_disputes_no_seat_contract(capsys):
    assert (
        main(
            [
                "disputes",
                str(FIXTURES / "no-seat.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "[arbitration_no_seat]" in out
    assert "never says where" in out


def test_disputes_json_output(capsys):
    assert (
        main(
            [
                "disputes",
                "--json",
                str(FIXTURES / "jury-waiver.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["jury_waiver"] is True
    assert [issue["kind"] for issue in data["issues"]] == ["jury_waiver"]


def test_disputes_report_md_written(tmp_path, capsys):
    report = tmp_path / "disputes.md"
    assert (
        main(
            [
                "disputes",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert (
        "Disputes: **Disputes clause present**"
        in report.read_text(encoding="utf-8")
    )


def test_disputes_missing_file_is_error(capsys):
    assert main(["disputes", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

"""CLI tests for the renewal subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "renewal"


def test_renewal_short_notice_contract(capsys):
    assert (
        main(
            [
                "renewal",
                str(FIXTURES / "auto-short-notice.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Renewal: **Automatic renewal**" in out
    assert "- **Initial term:** 12 months" in out
    assert "- **Renewal term:** one-year" in out
    assert "- **Opt-out notice window:** 10 days" in out
    assert "[short_notice]" in out
    assert "only 10 days to opt out" in out


def test_renewal_generous_notice_contract(capsys):
    assert (
        main(
            [
                "renewal",
                str(FIXTURES / "auto-generous-notice.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Renewal: **Automatic renewal**" in out
    assert "- **Opt-out notice window:** 90 days" in out
    assert "No renewal issues" in out


def test_renewal_json_output(capsys):
    assert (
        main(
            [
                "renewal",
                "--json",
                str(FIXTURES / "auto-no-notice.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "auto"
    assert data["notice_days"] is None
    assert [issue["kind"] for issue in data["issues"]] == ["no_notice_window"]


def test_renewal_report_md_written(tmp_path, capsys):
    report = tmp_path / "renewal.md"
    assert (
        main(
            [
                "renewal",
                "--report-md",
                str(report),
                str(FIXTURES / "manual-renewal.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Renewal: **Renewal by agreement**" in report.read_text(
        encoding="utf-8"
    )


def test_renewal_missing_file_is_error(capsys):
    assert main(["renewal", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

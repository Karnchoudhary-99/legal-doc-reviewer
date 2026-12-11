"""CLI tests for the notices subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "notices"


def test_notices_complete_contract(capsys):
    assert main(["notices", str(FIXTURES / "complete.txt")]) == 0
    out = capsys.readouterr().out
    assert "Notices: **Notices clause present**" in out
    assert "- **Delivery methods:** Personal delivery, Courier" in out
    assert "No notices issues" in out


def test_notices_deemed_on_sending_contract(capsys):
    assert main(["notices", str(FIXTURES / "deemed-on-sending.txt")]) == 0
    out = capsys.readouterr().out
    assert "[deemed_on_sending]" in out


def test_notices_json_output(capsys):
    assert (
        main(
            [
                "notices",
                "--json",
                str(FIXTURES / "email-not-valid.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["email_excluded"] is True
    assert "email" not in data["methods"]
    assert [issue["kind"] for issue in data["issues"]] == [
        "email_not_valid"
    ]


def test_notices_report_md_written(tmp_path, capsys):
    report = tmp_path / "notices.md"
    assert (
        main(
            [
                "notices",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Notices: **Notices clause present**" in (
        report.read_text(encoding="utf-8")
    )


def test_notices_missing_file_is_error(capsys):
    assert main(["notices", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

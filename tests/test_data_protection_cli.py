"""CLI tests for the data-protection subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "data_protection"


def test_data_protection_complete_contract(capsys):
    assert main(["data-protection", str(FIXTURES / "complete.txt")]) == 0
    out = capsys.readouterr().out
    assert "Data protection: **Data protection clause present**" in out
    assert "- **Roles:** Client is controller, provider is processor" in out
    assert "- **Breach notice:** Yes, within 48 hours" in out
    assert "No data protection issues" in out


def test_data_protection_slow_breach_contract(capsys):
    assert main(["data-protection", str(FIXTURES / "slow-breach-notice.txt")]) == 0
    out = capsys.readouterr().out
    assert "[slow_breach_notice]" in out


def test_data_protection_json_output(capsys):
    assert (
        main(
            [
                "data-protection",
                "--json",
                str(FIXTURES / "unrestricted-subprocessors.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["subprocessors"] == "unrestricted"
    assert [issue["kind"] for issue in data["issues"]] == ["unrestricted_subprocessors"]


def test_data_protection_report_md_written(tmp_path, capsys):
    report = tmp_path / "data-protection.md"
    assert (
        main(
            [
                "data-protection",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Data protection: **Data protection clause present**" in (
        report.read_text(encoding="utf-8")
    )


def test_data_protection_missing_file_is_error(capsys):
    assert main(["data-protection", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

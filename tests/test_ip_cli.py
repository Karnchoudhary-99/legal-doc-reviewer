"""CLI tests for the ip subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "ip"


def test_ip_complete_contract(capsys):
    assert (
        main(
            [
                "ip",
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Intellectual property: **IP clause present**" in out
    assert "- **Ownership of work product:** Client" in out
    assert "- **Licence to client:** Not applicable" in out
    assert "- **Background IP carved out:** Yes" in out
    assert "No intellectual property issues" in out


def test_ip_retained_licence_contract(capsys):
    assert (
        main(
            [
                "ip",
                str(FIXTURES / "retained-licence.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "[provider_retains_work_product]" in out
    assert "[licence_no_modify]" in out
    assert "[licence_ends_at_termination]" in out


def test_ip_json_output(capsys):
    assert (
        main(
            [
                "ip",
                "--json",
                str(FIXTURES / "retained-no-licence.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["ownership"] == "provider"
    assert data["licence"] == "none"
    assert [issue["kind"] for issue in data["issues"]] == [
        "provider_retains_work_product",
        "no_licence_to_use",
    ]


def test_ip_report_md_written(tmp_path, capsys):
    report = tmp_path / "ip.md"
    assert (
        main(
            [
                "ip",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert (
        "Intellectual property: **IP clause present**"
        in report.read_text(encoding="utf-8")
    )


def test_ip_missing_file_is_error(capsys):
    assert main(["ip", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

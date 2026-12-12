"""CLI tests for the service-levels subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "service_levels"


def test_service_levels_complete_contract(capsys):
    assert main(["service-levels", str(FIXTURES / "complete.txt")]) == 0
    out = capsys.readouterr().out
    assert "Service levels: **Service level clause present**" in out
    assert "- **Availability commitment:** 99.9%" in out
    assert "No service level issues" in out


def test_service_levels_sole_remedy_contract(capsys):
    assert main(["service-levels", str(FIXTURES / "sole-remedy.txt")]) == 0
    assert "[sole_remedy_credits]" in capsys.readouterr().out


def test_service_levels_json_output(capsys):
    assert (
        main(["service-levels", "--json", str(FIXTURES / "low-credit-cap.txt")])
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["credit_cap_percent"] == 10.0
    assert data["claim_window_days"] == 60
    assert [issue["kind"] for issue in data["issues"]] == ["low_credit_cap"]


def test_service_levels_report_md_written(tmp_path, capsys):
    report = tmp_path / "service-levels.md"
    assert (
        main(
            [
                "service-levels",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Service level clause present" in report.read_text(
        encoding="utf-8"
    )


def test_service_levels_missing_file(capsys):
    assert main(["service-levels", "no-such-contract.txt"]) == 2
    assert "no such file" in capsys.readouterr().err

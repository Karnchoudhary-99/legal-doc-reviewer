"""CLI tests for the payment subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "payment"


def test_payment_complete_contract(capsys):
    assert (
        main(
            [
                "payment",
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Payment terms: **Payment clause present**" in out
    assert "- **Payment term:** 30 days" in out
    assert "- **Late-payment interest:** 1.5%" in out
    assert "No payment issues" in out


def test_payment_long_term_contract(capsys):
    assert (
        main(
            [
                "payment",
                str(FIXTURES / "long-term.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "[long_payment_term]" in out
    assert "90 days" in out


def test_payment_json_output(capsys):
    assert (
        main(
            [
                "payment",
                "--json",
                str(FIXTURES / "acceptance-gated.txt"),
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["acceptance_gated"] is True
    assert [issue["kind"] for issue in data["issues"]] == [
        "acceptance_gated_no_deadline"
    ]


def test_payment_report_md_written(tmp_path, capsys):
    report = tmp_path / "payment.md"
    assert (
        main(
            [
                "payment",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert (
        "Payment terms: **Payment clause present**"
        in report.read_text(encoding="utf-8")
    )


def test_payment_missing_file_is_error(capsys):
    assert main(["payment", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

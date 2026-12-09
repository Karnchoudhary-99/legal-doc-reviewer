"""CLI tests for the conflicts subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"


def test_conflicts_text_output(capsys):
    assert (
        main(
            [
                "conflicts",
                str(FIXTURES / "conflicts" / "sample-conflict-contract.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Conflicts: **4**" in out
    assert "## Termination notice period" in out
    assert "## Liability cap" in out
    assert "## Governing law" in out
    assert "## Payment terms" in out
    assert "- **30 days** — clause 2: 1. Termination" in out
    assert "- **$25,000** — clause 6: 5. Liability Limit" in out


def test_conflicts_clean_contract(capsys):
    assert (
        main(
            [
                "conflicts",
                str(FIXTURES / "conflicts" / "sample-clean-contract.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "No internal conflicts found." in out
    assert "Checked: " in out


def test_conflicts_sample_contract(capsys):
    assert main(["conflicts", str(FIXTURES / "sample_contract.txt")]) == 0
    out = capsys.readouterr().out
    assert "No internal conflicts found." in out
    assert "Checked: Termination notice period (1 value(s)), " in out
    assert "Payment terms (1 value(s))" in out


def test_conflicts_json_output(capsys):
    assert (
        main(
            [
                "conflicts",
                str(FIXTURES / "conflicts" / "sample-conflict-contract.txt"),
                "--json",
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert set(data) == {"conflicts", "values", "concepts_checked"}
    assert len(data["conflicts"]) == 4
    assert [c["concept"] for c in data["conflicts"]] == [
        "termination_notice",
        "liability_cap",
        "governing_law",
        "payment_terms",
    ]
    assert len(data["values"]) == 12


def test_conflicts_report_files(tmp_path):
    report_md = tmp_path / "conflicts.md"
    report_json = tmp_path / "conflicts.json"
    assert (
        main(
            [
                "conflicts",
                str(FIXTURES / "conflicts" / "sample-conflict-contract.txt"),
                "--report-md",
                str(report_md),
                "--report-json",
                str(report_json),
            ]
        )
        == 0
    )
    assert "Conflicts: **4**" in report_md.read_text(encoding="utf-8")
    data = json.loads(report_json.read_text(encoding="utf-8"))
    assert len(data["conflicts"]) == 4


def test_conflicts_missing_file(capsys):
    assert main(["conflicts", "no-such-contract.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

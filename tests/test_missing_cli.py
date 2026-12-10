"""CLI tests for the missing-clauses subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"


def test_missing_clauses_text_output(capsys):
    assert (
        main(
            [
                "missing-clauses",
                str(FIXTURES / "missing" / "nda-missing-return.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Contract type: **Non-Disclosure Agreement**" in out
    assert "Expected clauses: **4** (3 present, 1 missing)" in out
    assert "## Missing" in out
    assert "- **Return of materials** — Without it the receiving party" in out
    assert "- **Confidentiality** — clause 2: 1. Confidentiality" in out


def test_missing_clauses_complete_contract(capsys):
    assert (
        main(
            [
                "missing-clauses",
                str(FIXTURES / "missing" / "nda-complete.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Expected clauses: **4** (4 present, 0 missing)" in out
    assert "No clauses missing" in out


def test_missing_clauses_sample_contract(capsys):
    assert main(["missing-clauses", str(FIXTURES / "sample_contract.txt")]) == 0
    out = capsys.readouterr().out
    assert "Contract type: **Master Services Agreement**" in out
    assert "Expected clauses: **6** (4 present, 2 missing)" in out
    assert "- **Governing law** — Without it a dispute" in out
    assert "- **Intellectual property** — Without it nobody owns" in out


def test_missing_clauses_unknown_type(capsys):
    assert (
        main(
            [
                "missing-clauses",
                str(FIXTURES / "conflicts" / "sample-clean-contract.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Contract type: **Unknown**" in out
    assert "contract type is unknown, so this check cannot run" in out


def test_missing_clauses_type_override(capsys):
    # The clean conflict fixture has no detectable type; stating one
    # runs the check against that type's expectations.
    assert (
        main(
            [
                "missing-clauses",
                str(FIXTURES / "conflicts" / "sample-clean-contract.txt"),
                "--contract-type",
                "nda",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Contract type: **Non-Disclosure Agreement**" in out
    assert "Expected clauses: **4** (0 present, 4 missing)" in out


def test_missing_clauses_json_output(capsys):
    assert (
        main(
            [
                "missing-clauses",
                str(FIXTURES / "missing" / "nda-missing-return.txt"),
                "--json",
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert set(data) == {
        "contract_type",
        "checked",
        "expected",
        "present",
        "missing",
    }
    assert data["contract_type"]["type"] == "nda"
    assert data["checked"] is True
    assert data["expected"] == 4
    assert [item["key"] for item in data["missing"]] == ["return_of_materials"]


def test_missing_clauses_report_files(tmp_path):
    report_md = tmp_path / "missing.md"
    report_json = tmp_path / "missing.json"
    assert (
        main(
            [
                "missing-clauses",
                str(FIXTURES / "missing" / "nda-missing-return.txt"),
                "--report-md",
                str(report_md),
                "--report-json",
                str(report_json),
            ]
        )
        == 0
    )
    assert "Return of materials" in report_md.read_text(encoding="utf-8")
    data = json.loads(report_json.read_text(encoding="utf-8"))
    assert data["missing"][0]["key"] == "return_of_materials"


def test_missing_clauses_missing_file(capsys):
    assert main(["missing-clauses", "no-such-contract.txt"]) == 2
    assert "no such file" in capsys.readouterr().err

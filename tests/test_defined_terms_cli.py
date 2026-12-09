"""Tests for the ``defined-terms`` CLI subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"
DEFINED = FIXTURES / "definitions" / "defined_terms_contract.txt"


def test_defined_terms_text_output(capsys):
    assert main(["defined-terms", str(DEFINED)]) == 0
    out = capsys.readouterr().out
    assert "## Defined terms (5)" in out
    assert "## Used but never defined (3)" in out
    assert "Statement of Work" in out
    assert "## Defined but never used (1)" in out
    assert "Confidential Information" in out


def test_defined_terms_sample_contract(capsys):
    # The bundled sample contract defines nothing and uses one
    # capitalised term it never defines.
    assert main(["defined-terms", str(FIXTURES / "sample_contract.txt")]) == 0
    out = capsys.readouterr().out
    assert "No terms are defined in this contract." in out
    assert "## Used but never defined (1)" in out
    assert "Statement of Work" in out
    assert "No undefined terms found." not in out


def test_defined_terms_json_is_parseable(capsys):
    assert main(["defined-terms", str(DEFINED), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert [t["term"] for t in data["defined"]] == [
        "Acme",
        "Beta",
        "Confidential Information",
        "Deliverables",
        "Services",
    ]
    assert [u["term"] for u in data["undefined"]] == [
        "Acceptance Criteria",
        "Project Plan",
        "Statement of Work",
    ]
    assert [t["term"] for t in data["unused"]] == ["Confidential Information"]


def test_defined_terms_reports(tmp_path, capsys):
    report_md = tmp_path / "defined-terms.md"
    report_json = tmp_path / "defined-terms.json"
    assert (
        main(
            [
                "defined-terms",
                str(DEFINED),
                "--report-md",
                str(report_md),
                "--report-json",
                str(report_json),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert f"report written: {report_md}" in out
    assert f"report written: {report_json}" in out
    assert "Statement of Work" in report_md.read_text(encoding="utf-8")
    data = json.loads(report_json.read_text(encoding="utf-8"))
    assert len(data["defined"]) == 5
    assert len(data["undefined"]) == 3


def test_defined_terms_missing_file(capsys):
    assert main(["defined-terms", "no-such-contract.txt"]) == 2
    assert "no such file" in capsys.readouterr().err

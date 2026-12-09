"""CLI tests for the xrefs subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"


def test_xrefs_text_output(capsys):
    assert main(["xrefs", str(FIXTURES / "xrefs" / "xrefs_contract.txt")]) == 0
    out = capsys.readouterr().out
    assert "Dangling references (3)" in out
    assert "Section 9" in out
    assert "Clause 4.1" in out
    assert "External references (2)" in out
    assert "Exhibit A" in out
    assert "Attached but never referenced (1)" in out
    assert "Exhibit B" in out


def test_xrefs_clean_contract(capsys):
    assert main(["xrefs", str(FIXTURES / "sample_contract.txt")]) == 0
    out = capsys.readouterr().out
    assert "No dangling references found." in out


def test_xrefs_json_output(capsys):
    assert main(["xrefs", str(FIXTURES / "xrefs" / "xrefs_contract.txt"), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert set(data) == {"references", "dangling", "external", "unreferenced"}
    assert len(data["references"]) == 10
    assert len(data["dangling"]) == 3
    assert len(data["external"]) == 2
    assert len(data["unreferenced"]) == 1


def test_xrefs_report_files(tmp_path):
    report_md = tmp_path / "xrefs.md"
    report_json = tmp_path / "xrefs.json"
    assert (
        main(
            [
                "xrefs",
                str(FIXTURES / "xrefs" / "xrefs_contract.txt"),
                "--report-md",
                str(report_md),
                "--report-json",
                str(report_json),
            ]
        )
        == 0
    )
    assert "Dangling references (3)" in report_md.read_text(encoding="utf-8")
    data = json.loads(report_json.read_text(encoding="utf-8"))
    assert len(data["dangling"]) == 3


def test_xrefs_missing_file(capsys):
    assert main(["xrefs", "no-such-contract.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

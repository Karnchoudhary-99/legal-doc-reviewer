"""Tests for the ``fix`` CLI subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE = FIXTURES / "sample_contract.txt"


def test_fix_writes_revised_draft(tmp_path, capsys):
    output = tmp_path / "fixed.txt"
    assert main(["fix", str(SAMPLE), "--output", str(output)]) == 0
    out = capsys.readouterr().out
    assert "3 finding(s) -> 0" in out
    assert "risk 9 (Low) -> 0 (Low)" in out
    assert "[fixed] MEDIUM — Steep late-payment interest" in out
    assert "[fixed] MEDIUM — Termination for convenience" in out
    assert "[fixed] LOW — All fees become immediately due on termination" in out
    text = output.read_text(encoding="utf-8")
    assert "interest at 0.5% per month" in text
    assert "for convenience" not in text
    assert "immediately due" not in text
    # The original is never modified.
    assert "interest at 1.5% per month" in SAMPLE.read_text(encoding="utf-8")
    # Untouched clauses survive byte-for-byte.
    assert "1. Services\nBeta shall provide the consulting services" in text


def test_fix_default_output_path(tmp_path, capsys):
    contract = tmp_path / "contract.txt"
    contract.write_text(SAMPLE.read_text(encoding="utf-8"))
    assert main(["fix", str(contract)]) == 0
    out = capsys.readouterr().out
    assert "revised draft written:" in out
    fixed = tmp_path / "contract.fixed.txt"
    assert fixed.is_file()
    assert "interest at 0.5% per month" in fixed.read_text(encoding="utf-8")


def test_fix_json_output(tmp_path, capsys):
    output = tmp_path / "fixed.txt"
    assert main(["fix", str(SAMPLE), "--output", str(output), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["before"]["risk_score"] == 9
    assert data["after"]["risk_score"] == 0
    assert len(data["applied"]) == 3
    assert data["skipped"] == []
    assert data["new_findings"] == []
    assert output.read_text(encoding="utf-8").startswith(
        "MASTER SERVICES AGREEMENT"
    )


def test_fix_report_md_and_json(tmp_path, capsys):
    output = tmp_path / "fixed.txt"
    report_md = tmp_path / "fix-report.md"
    report_json = tmp_path / "fix-report.json"
    assert (
        main([
            "fix", str(SAMPLE), "--output", str(output),
            "--report-md", str(report_md), "--report-json", str(report_json),
        ])
        == 0
    )
    md = report_md.read_text(encoding="utf-8")
    assert md.startswith("# Fix report: sample_contract.txt")
    assert "Findings: **3** → **0**" in md
    assert "Steep late-payment interest" in md
    data = json.loads(report_json.read_text(encoding="utf-8"))
    assert len(data["applied"]) == 3


def test_fix_clean_contract(tmp_path, capsys):
    clean = tmp_path / "clean.txt"
    clean.write_text("1. Services\nBeta shall provide the services.\n")
    output = tmp_path / "fixed.txt"
    assert main(["fix", str(clean), "--output", str(output)]) == 0
    out = capsys.readouterr().out
    assert "0 finding(s) -> 0" in out
    assert "nothing to fix" in out
    assert output.read_text(encoding="utf-8") == clean.read_text(
        encoding="utf-8"
    )


def test_fix_manual_only_rule_reported(tmp_path, capsys):
    contract = tmp_path / "contract.txt"
    contract.write_text(
        "1. IP\n"
        "All right, title and interest in all work product shall be "
        "the sole property of Acme.\n"
    )
    output = tmp_path / "fixed.txt"
    assert main(["fix", str(contract), "--output", str(output)]) == 0
    out = capsys.readouterr().out
    assert "1 finding(s) -> 1" in out
    assert "[manual] Broad IP assignment" in out
    assert "judgment call" in out
    assert output.read_text(encoding="utf-8") == contract.read_text(
        encoding="utf-8"
    )


def test_fix_fail_on(tmp_path, capsys):
    contract = tmp_path / "contract.txt"
    contract.write_text(
        "1. IP\n"
        "All right, title and interest in all work product shall be "
        "the sole property of Acme.\n"
    )
    output = tmp_path / "fixed.txt"
    # The high finding survives (manual-only) -> gate trips.
    assert (
        main([
            "fix", str(contract), "--output", str(output),
            "--fail-on", "high",
        ])
        == 1
    )
    # The sample contract fixes cleanly -> gate passes.
    output2 = tmp_path / "fixed2.txt"
    assert (
        main([
            "fix", str(SAMPLE), "--output", str(output2),
            "--fail-on", "high",
        ])
        == 0
    )


def test_fix_missing_file(capsys):
    assert main(["fix", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

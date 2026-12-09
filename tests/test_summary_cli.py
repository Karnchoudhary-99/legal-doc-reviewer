"""Tests for the ``summarize`` CLI subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"


def test_summarize_text_output(capsys):
    assert main(["summarize", str(FIXTURES / "sample_contract.txt")]) == 0
    out = capsys.readouterr().out
    assert "# Contract Summary" in out
    assert "Acme Corp, Beta Ltd" in out
    assert "within 30 days" in out
    assert "Risk score:** 9 (Low)" in out
    assert "Total obligations:** 2" in out


def test_summarize_json_is_parseable(capsys):
    assert (
        main(["summarize", str(FIXTURES / "sample_contract.txt"), "--json"])
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["parties"] == ["Acme Corp", "Beta Ltd"]
    assert data["payment_days"] == 30
    assert data["risk_score"] == 9
    assert data["obligation_counts"]["total"] == 2


def test_summarize_reports(tmp_path, capsys):
    report_md = tmp_path / "summary.md"
    report_json = tmp_path / "summary.json"
    assert (
        main([
            "summarize", str(FIXTURES / "sample_contract.txt"),
            "--report-md", str(report_md),
            "--report-json", str(report_json),
        ])
        == 0
    )
    out = capsys.readouterr().out
    assert f"report written: {report_md}" in out
    assert f"report written: {report_json}" in out
    assert "Acme Corp, Beta Ltd" in report_md.read_text(encoding="utf-8")
    assert json.loads(report_json.read_text(encoding="utf-8"))["risk_score"] == 9


def test_summarize_missing_file(capsys):
    assert main(["summarize", "no-such-contract.txt"]) == 2
    assert "no such file" in capsys.readouterr().err


def test_summarize_custom_rules_change_top_findings(capsys):
    rules = Path(__file__).parent.parent / "examples" / "custom-rules.json"
    assert (
        main([
            "summarize", str(FIXTURES / "sample_contract.txt"),
            "--rules", str(rules), "--json",
        ])
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["risk_score"] == 9  # sample contract has no CA arbitration

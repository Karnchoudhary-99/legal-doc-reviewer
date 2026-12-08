"""Tests for the review CLI (text, JSON, flags, errors)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"


def test_review_txt_prints_findings(capsys):
    assert main(["review", str(FIXTURES / "sample_contract.txt")]) == 0
    out = capsys.readouterr().out
    assert "5 clause(s), 3 finding(s)" in out
    assert "Steep late-payment interest" in out
    assert "Termination for convenience" in out
    assert "All fees become immediately due" in out


@pytest.mark.parametrize("name", ["sample_contract.pdf", "sample_contract.docx"])
def test_review_binary_formats_same_findings(name, capsys):
    assert main(["review", str(FIXTURES / name)]) == 0
    out = capsys.readouterr().out
    assert "5 clause(s), 3 finding(s)" in out


def test_review_json_is_parseable(capsys):
    assert main(["review", str(FIXTURES / "sample_contract.txt"), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["clauses"] == 5
    assert data["counts"] == {"medium": 2, "low": 1}
    assert [f["rule"] for f in data["findings"]] == [
        "steep-late-interest",
        "termination-for-convenience",
        "immediate-payment-on-termination",
    ]
    assert data["findings"][0]["explanation"]
    assert data["findings"][0]["suggestion"]


def test_review_clauses_flag_lists_clauses(capsys):
    assert main(["review", str(FIXTURES / "sample_contract.txt"), "--clauses"]) == 0
    out = capsys.readouterr().out
    assert "1. Services" in out
    assert "3. Limitation of Liability" in out


def test_review_clean_contract_reports_no_findings(tmp_path, capsys):
    path = tmp_path / "clean.txt"
    path.write_text(
        "1. Services\nThe vendor shall deliver the work described.\n\n"
        "2. Payment\nPayment is due within 30 days of invoice.\n",
        encoding="utf-8",
    )
    assert main(["review", str(path)]) == 0
    assert "0 finding(s)" in capsys.readouterr().out


def test_review_missing_file_exits_2(capsys):
    assert main(["review", "no-such-file.txt"]) == 2
    assert "no such file" in capsys.readouterr().err


def test_review_unsupported_format_exits_2(tmp_path, capsys):
    path = tmp_path / "contract.rtf"
    path.write_text("{\\rtf1}", encoding="utf-8")
    assert main(["review", str(path)]) == 2
    assert "unsupported contract format" in capsys.readouterr().err


def test_review_header_shows_risk_and_clause_breakdown(capsys):
    assert main(["review", str(FIXTURES / "sample_contract.txt")]) == 0
    out = capsys.readouterr().out
    assert "risk 9 (Low)" in out
    assert "clauses: " in out
    assert "payment" in out


def test_review_custom_rules_flag(tmp_path, capsys):
    rules = tmp_path / "rules.json"
    rules.write_text(json.dumps({
        "rules": [{
            "id": "no-arbitration-ca",
            "title": "Arbitration in California",
            "category": "general",
            "severity": "high",
            "patterns": [r"arbitrat\w+.{0,60}california"],
            "explanation": "e", "suggestion": "s",
        }]
    }), encoding="utf-8")
    contract = tmp_path / "c.txt"
    contract.write_text(
        "1. Disputes\nDisputes shall be resolved by arbitration in California.\n",
        encoding="utf-8",
    )
    assert main(["review", str(contract), "--rules", str(rules)]) == 0
    out = capsys.readouterr().out
    assert "Arbitration in California" in out
    assert "risk 10 (Moderate)" in out


def test_review_bad_rules_file_exits_2(tmp_path, capsys):
    rules = tmp_path / "bad.json"
    rules.write_text('{"rules": [{"id": "auto-renewal"}]}', encoding="utf-8")
    assert main([
        "review", str(FIXTURES / "sample_contract.txt"),
        "--rules", str(rules),
    ]) == 2
    assert "collides" in capsys.readouterr().err


def test_review_missing_rules_file_exits_2(capsys):
    assert main([
        "review", str(FIXTURES / "sample_contract.txt"),
        "--rules", "no-such-rules.json",
    ]) == 2
    assert "no such rules file" in capsys.readouterr().err

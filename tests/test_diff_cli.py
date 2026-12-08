"""Tests for the ``diff`` CLI subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"

V2 = """MASTER SERVICES AGREEMENT

This Master Services Agreement is entered into between Acme Corp and Beta Ltd.

1. Services
Beta shall provide the consulting services described in each Statement of Work.

2. Payment
Acme shall pay all undisputed invoices within 30 days of receipt. Late payment
accrues interest at 0.5% per month.

3. Limitation of Liability
Neither party shall be liable for any indirect, incidental or consequential
damages. Each party's total liability shall not exceed the fees paid in the
twelve months before the claim.

4. Termination
Either party may terminate this agreement for convenience on 90 days' written
notice. On termination, all unpaid fees become immediately due.

5. Renewal
This agreement automatically renews for successive one-year terms unless
either party gives written notice at least 30 days before expiry.
"""


def _v2_file(tmp_path: Path) -> Path:
    path = tmp_path / "sample_contract_v2.txt"
    path.write_text(V2, encoding="utf-8")
    return path


def test_diff_text_output(tmp_path, capsys):
    v2 = _v2_file(tmp_path)
    assert main(["diff", str(FIXTURES / "sample_contract.txt"), str(v2)]) == 0
    out = capsys.readouterr().out
    assert "risk 9 (Low) -> 9 (Low)" in out  # -4 interest fix, +4 renewal
    assert "1 added, 1 changed, 4 unchanged" in out
    assert "Auto-renewal" in out  # new risk
    assert "Steep late-payment interest" in out  # resolved risk


def test_diff_identical_versions(tmp_path, capsys):
    assert (
        main(["diff", str(FIXTURES / "sample_contract.txt"),
              str(FIXTURES / "sample_contract.txt")]) == 0
    )
    out = capsys.readouterr().out
    assert "5 unchanged" in out
    assert "No findings appeared or disappeared." in out


def test_diff_json_is_parseable(tmp_path, capsys):
    v2 = _v2_file(tmp_path)
    assert (
        main(["diff", str(FIXTURES / "sample_contract.txt"), str(v2), "--json"])
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["old_risk_score"] == 9
    assert data["new_risk_score"] == 9
    assert data["risk_change"] == 0
    assert data["counts"] == {"unchanged": 4, "changed": 1, "added": 1}
    assert [f["rule"] for f in data["findings_added"]] == ["auto-renewal"]
    assert [f["rule"] for f in data["findings_removed"]] == [
        "steep-late-interest"
    ]


def test_diff_fail_on_new_medium_finding(tmp_path, capsys):
    v2 = _v2_file(tmp_path)
    # The renewal clause adds a medium finding -> exit 1.
    assert (
        main([
            "diff", str(FIXTURES / "sample_contract.txt"), str(v2),
            "--fail-on", "medium",
        ])
        == 1
    )
    # A fix-only redline (interest lowered, nothing added) passes the gate.
    fixed = tmp_path / "fixed.txt"
    fixed.write_text(
        (FIXTURES / "sample_contract.txt")
        .read_text(encoding="utf-8")
        .replace("1.5% per month", "0.5% per month"),
        encoding="utf-8",
    )
    assert (
        main([
            "diff", str(FIXTURES / "sample_contract.txt"), str(fixed),
            "--fail-on", "medium",
        ])
        == 0
    )


def test_diff_missing_file_exits_2(tmp_path, capsys):
    assert (
        main(["diff", str(FIXTURES / "sample_contract.txt"),
              str(tmp_path / "nope.txt")])
        == 2
    )
    assert "no such file" in capsys.readouterr().err


def test_diff_report_files(tmp_path, capsys):
    v2 = _v2_file(tmp_path)
    report_md = tmp_path / "diff.md"
    report_json = tmp_path / "diff.json"
    assert (
        main([
            "diff", str(FIXTURES / "sample_contract.txt"), str(v2),
            "--report-md", str(report_md),
            "--report-json", str(report_json),
        ])
        == 0
    )
    assert "New risks introduced" in report_md.read_text(encoding="utf-8")
    assert "Risks resolved" in report_md.read_text(encoding="utf-8")
    data = json.loads(report_json.read_text(encoding="utf-8"))
    assert data["risk_change"] == 0

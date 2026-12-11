"""CLI tests for the audit-rights subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "audit_rights"


def test_audit_rights_complete_contract(capsys):
    assert main(["audit-rights", str(FIXTURES / "complete.txt")]) == 0
    out = capsys.readouterr().out
    assert "Audit rights: **Audit clause present**" in out
    assert "- **Notice:** ten (10) business days" in out
    assert "No audit rights issues" in out


def test_audit_rights_unlimited_contract(capsys):
    assert main(["audit-rights", str(FIXTURES / "unlimited-frequency.txt")]) == 0
    assert "[unlimited_frequency]" in capsys.readouterr().out


def test_audit_rights_json_output(capsys):
    assert main(["audit-rights", "--json", str(FIXTURES / "audited-pays.txt")]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "present"
    assert data["cost_bearer"] == "audited_party"
    assert data["notice_days"] == 10
    assert [issue["kind"] for issue in data["issues"]] == ["audited_party_pays"]


def test_audit_rights_report_md_written(tmp_path, capsys):
    report = tmp_path / "audit-rights.md"
    assert (
        main(
            [
                "audit-rights",
                "--report-md",
                str(report),
                str(FIXTURES / "complete.txt"),
            ]
        )
        == 0
    )
    assert "report written" in capsys.readouterr().out
    assert "Audit clause present" in report.read_text(encoding="utf-8")


def test_audit_rights_missing_file(capsys):
    assert main(["audit-rights", "no-such-contract.txt"]) == 2
    assert "no such file" in capsys.readouterr().err

"""CLI tests for the signatures subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"


def test_signatures_signed_contract(capsys):
    assert (
        main(
            [
                "signatures",
                str(FIXTURES / "signatures" / "signed-contract.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Signature blocks: **2** (2 signed" in out
    assert "- **ACME CORP** — signed — signer Alice Chen" in out
    assert "- **BETA LTD** — signed — signer Bob Patel" in out
    assert "Every party has a signed signature block." in out


def test_signatures_partial_contract(capsys):
    assert (
        main(
            [
                "signatures",
                str(FIXTURES / "signatures" / "partial-contract.txt"),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Signature blocks: **2** (1 signed" in out
    assert "- **BETA LTD** — blank — not signed" in out
    assert "- **Beta Ltd** — signature block is blank" in out


def test_signatures_unsigned_draft(capsys):
    assert main(["signatures", str(FIXTURES / "sample_contract.txt")]) == 0
    out = capsys.readouterr().out
    assert "No signature blocks found" in out
    assert "unsigned" in out


def test_signatures_json_output(capsys):
    assert (
        main(
            [
                "signatures",
                str(FIXTURES / "signatures" / "partial-contract.txt"),
                "--json",
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert set(data) == {
        "parties",
        "checked",
        "blocks",
        "missing",
        "unmatched",
    }
    assert data["parties"] == ["Acme Corp", "Beta Ltd"]
    assert data["checked"] is True
    assert data["missing"][0]["party"] == "Beta Ltd"


def test_signatures_report_files(tmp_path):
    report_md = tmp_path / "signatures.md"
    report_json = tmp_path / "signatures.json"
    assert (
        main(
            [
                "signatures",
                str(FIXTURES / "signatures" / "signed-contract.txt"),
                "--report-md",
                str(report_md),
                "--report-json",
                str(report_json),
            ]
        )
        == 0
    )
    assert "Every party has a signed signature block." in report_md.read_text(
        encoding="utf-8"
    )
    data = json.loads(report_json.read_text(encoding="utf-8"))
    assert data["missing"] == []


def test_signatures_missing_file(capsys):
    assert main(["signatures", "no-such-contract.txt"]) == 2
    assert "no such file" in capsys.readouterr().err

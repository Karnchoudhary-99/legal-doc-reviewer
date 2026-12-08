"""Tests for the ``redact`` CLI subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"
PII_CONTRACT = FIXTURES / "pii" / "pii_contract.txt"


def test_redact_writes_redacted_copy(tmp_path, capsys):
    output = tmp_path / "clean.txt"
    assert main(["redact", str(PII_CONTRACT), "--output", str(output)]) == 0
    out = capsys.readouterr().out
    assert "5 personal-data item(s) found" in out
    assert "1 credit_card" in out
    assert "1 email" in out
    assert "1 iban" in out
    assert "1 phone" in out
    assert "1 ssn" in out
    text = output.read_text(encoding="utf-8")
    for secret in (
        "legal@example.com",
        "123-45-6789",
        "4111 1111 1111 1111",
        "GB29NWBK60161331926819",
    ):
        assert secret not in text
    for placeholder in (
        "[REDACTED EMAIL]",
        "[REDACTED PHONE]",
        "[REDACTED SSN]",
        "[REDACTED CARD]",
        "[REDACTED IBAN]",
    ):
        assert placeholder in text
    assert "All notices shall be sent to" in text


def test_redact_default_output_path(tmp_path, capsys):
    contract = tmp_path / "contract.txt"
    contract.write_text(PII_CONTRACT.read_text(encoding="utf-8"))
    assert main(["redact", str(contract)]) == 0
    out = capsys.readouterr().out
    assert "redacted copy written:" in out
    redacted = tmp_path / "contract.redacted.txt"
    assert redacted.is_file()
    assert "legal@example.com" not in redacted.read_text(encoding="utf-8")


def test_redact_json_output(tmp_path, capsys):
    output = tmp_path / "clean.txt"
    assert (
        main([
            "redact", str(PII_CONTRACT),
            "--output", str(output), "--json",
        ])
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["findings"] == 5
    assert data["by_kind"] == {
        "credit_card": 1,
        "email": 1,
        "iban": 1,
        "phone": 1,
        "ssn": 1,
    }
    # Masked values must not re-expose the secrets.
    for item in data["items"]:
        assert "legal@example.com" not in item["masked_value"]
        assert "4111 1111 1111 1111" not in item["masked_value"]
        assert item["clause"] == 2


def test_redact_report_md(tmp_path, capsys):
    output = tmp_path / "clean.txt"
    report = tmp_path / "report.md"
    assert (
        main([
            "redact", str(PII_CONTRACT),
            "--output", str(output), "--report-md", str(report),
        ])
        == 0
    )
    md = report.read_text(encoding="utf-8")
    assert md.startswith("# Redaction report: pii_contract.txt")
    assert "| email | `l***m` |" in md
    assert "legal@example.com" not in md


def test_redact_clean_contract(tmp_path, capsys):
    output = tmp_path / "clean.txt"
    assert (
        main([
            "redact", str(FIXTURES / "sample_contract.txt"),
            "--output", str(output),
        ])
        == 0
    )
    out = capsys.readouterr().out
    assert "0 personal-data item(s) found" in out
    assert "Nothing to redact." in out
    assert output.read_text(encoding="utf-8") == (
        FIXTURES / "sample_contract.txt"
    ).read_text(encoding="utf-8")


def test_redact_missing_file(capsys):
    assert main(["redact", "no-such-file.txt"]) == 2
    assert "error: no such file" in capsys.readouterr().err

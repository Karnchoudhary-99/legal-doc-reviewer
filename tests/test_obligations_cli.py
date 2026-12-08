"""Tests for the ``obligations`` CLI subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"


def test_obligations_text_output(capsys):
    assert (
        main(["obligations", str(FIXTURES / "sample_contract.txt")]) == 0
    )
    out = capsys.readouterr().out
    assert "2 obligation(s)" in out
    assert "[within 30 days] Acme" in out
    assert "[no deadline] Beta" in out
    # Dated obligation first, undated last.
    assert out.index("within 30 days") < out.index("no deadline")


def test_obligations_json_is_parseable(capsys):
    assert (
        main([
            "obligations", str(FIXTURES / "sample_contract.txt"), "--json",
        ])
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["obligations"] == 2
    first, second = data["items"]
    assert first["actor"] == "Acme"
    assert first["deadline_kind"] == "relative-days"
    assert first["days"] == 30
    assert second["actor"] == "Beta"
    assert second["deadline_kind"] == "none"


def test_obligations_calendar_file(tmp_path, capsys):
    calendar = tmp_path / "deadlines.ics"
    assert (
        main([
            "obligations", str(FIXTURES / "sample_contract.txt"),
            "--calendar", str(calendar),
        ])
        == 0
    )
    out = capsys.readouterr().out
    assert f"calendar written: {calendar}" in out
    text = calendar.read_bytes().decode("utf-8")  # keep CRLF intact
    assert text.startswith("BEGIN:VCALENDAR\r\n")
    assert "BEGIN:VTODO" in text  # both fixture obligations are undated
    assert "BEGIN:VEVENT" not in text
    assert "within 30 days" in text
    assert text.endswith("END:VCALENDAR\r\n")


def test_obligations_calendar_with_dated_obligation(tmp_path):
    contract = tmp_path / "contract.txt"
    contract.write_text(
        "1. Delivery\n"
        "Acme shall deliver the report by 1 January 2027.\n"
    )
    calendar = tmp_path / "deadlines.ics"
    assert (
        main(["obligations", str(contract), "--calendar", str(calendar)])
        == 0
    )
    text = calendar.read_text(encoding="utf-8")
    assert "BEGIN:VEVENT" in text
    assert "DTSTART;VALUE=DATE:20270101" in text


def test_obligations_report_files(tmp_path, capsys):
    report_md = tmp_path / "obligations.md"
    report_json = tmp_path / "obligations.json"
    assert (
        main([
            "obligations", str(FIXTURES / "sample_contract.txt"),
            "--report-md", str(report_md),
            "--report-json", str(report_json),
        ])
        == 0
    )
    md = report_md.read_text(encoding="utf-8")
    assert md.startswith("# Obligations: sample_contract.txt")
    assert "| within 30 days | Acme |" in md
    assert "| no deadline | Beta |" in md
    data = json.loads(report_json.read_text(encoding="utf-8"))
    assert data["obligations"] == 2


def test_obligations_missing_file_exits_2(tmp_path, capsys):
    assert main(["obligations", str(tmp_path / "nope.txt")]) == 2
    assert "no such file" in capsys.readouterr().err

"""CLI tests for the full-review subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE = FIXTURES / "sample_contract.txt"


def test_full_review_text_output(capsys):
    assert main(["full-review", str(SAMPLE)]) == 0
    out = capsys.readouterr().out
    assert "# Full Review: sample_contract.txt" in out
    assert "**Verdict: Review before signing**" in out
    assert "## Before signing" in out
    assert "## Risk findings" in out
    assert "## Obligations" in out
    assert "## Defined terms" in out
    assert "## Cross-references" in out
    assert "## Personal data" in out


def test_full_review_json_output(capsys):
    assert main(["full-review", str(SAMPLE), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["verdict"] == "Review before signing"
    assert data["open_issues"] == 3
    assert data["risk"]["risk_score"] == 9
    assert data["summary"]["parties"] == ["Acme Corp", "Beta Ltd"]


def test_full_review_fail_on_medium(capsys):
    assert main(["full-review", str(SAMPLE), "--fail-on", "medium"]) == 1
    assert main(["full-review", str(SAMPLE), "--fail-on", "high"]) == 0


def test_full_review_report_files(tmp_path):
    report_md = tmp_path / "full.md"
    report_json = tmp_path / "full.json"
    report_html = tmp_path / "full.html"
    assert (
        main(
            [
                "full-review",
                str(SAMPLE),
                "--report-md",
                str(report_md),
                "--report-json",
                str(report_json),
                "--report-html",
                str(report_html),
            ]
        )
        == 0
    )
    assert "**Verdict: Review before signing**" in report_md.read_text(
        encoding="utf-8"
    )
    data = json.loads(report_json.read_text(encoding="utf-8"))
    assert data["open_issues"] == 3
    html = report_html.read_text(encoding="utf-8")
    assert "<title>Full review: sample_contract.txt</title>" in html
    assert "Verdict: Review before signing" in html


def test_full_review_missing_file(capsys):
    assert main(["full-review", "no-such-contract.txt"]) == 2
    assert "no such file" in capsys.readouterr().err

"""Tests for the new CLI flags and the review-dir batch subcommand."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from legal_doc_reviewer.batch import review_directory
from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE = FIXTURES / "sample_contract.txt"


# ---- review flags ------------------------------------------------------
def test_review_report_md_written(tmp_path, capsys):
    report = tmp_path / "review.md"
    assert main(["review", str(SAMPLE), "--report-md", str(report)]) == 0
    text = report.read_text(encoding="utf-8")
    assert text.startswith("# Contract review: sample_contract.txt")
    assert "Steep late-payment interest" in text
    assert "report written" in capsys.readouterr().out


def test_review_report_json_written(tmp_path):
    report = tmp_path / "review.json"
    assert main(["review", str(SAMPLE), "--report-json", str(report)]) == 0
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["counts"] == {"medium": 2, "low": 1}
    assert len(data["findings"]) == 3


def test_review_min_severity_high_hides_all_on_sample(capsys):
    assert main(["review", str(SAMPLE), "--min-severity", "high"]) == 0
    out = capsys.readouterr().out
    assert "0 finding(s)" in out
    assert "Steep late-payment interest" not in out


def test_review_min_severity_medium_drops_low(capsys):
    assert main(["review", str(SAMPLE), "--min-severity", "medium"]) == 0
    out = capsys.readouterr().out
    assert "2 finding(s)" in out
    assert "All fees become immediately due" not in out


def test_review_min_severity_applies_to_json_report(tmp_path):
    report = tmp_path / "review.json"
    assert (
        main(["review", str(SAMPLE), "--min-severity", "medium",
              "--report-json", str(report)])
        == 0
    )
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["counts"] == {"medium": 2}
    assert len(data["findings"]) == 2


def test_review_fail_on_medium_exits_1():
    # Sample contract has 2 medium findings.
    assert main(["review", str(SAMPLE), "--fail-on", "medium"]) == 1


def test_review_fail_on_high_exits_0_on_sample():
    assert main(["review", str(SAMPLE), "--fail-on", "high"]) == 0


def test_review_fail_on_low_exits_1_on_sample():
    assert main(["review", str(SAMPLE), "--fail-on", "low"]) == 1


def test_review_fail_on_clean_contract_exits_0(tmp_path):
    path = tmp_path / "clean.txt"
    path.write_text(
        "1. Services\nThe vendor shall deliver the work described.\n",
        encoding="utf-8",
    )
    assert main(["review", str(path), "--fail-on", "high"]) == 0


# ---- batch -------------------------------------------------------------
def test_review_directory_sample_fixture():
    batch = review_directory(FIXTURES)
    assert batch.files_reviewed == 3  # .txt + .pdf + .docx of one contract
    assert batch.total_findings == 9  # 3 findings x 3 formats
    assert batch.total_counts == {"medium": 6, "low": 3}
    assert batch.files_skipped == 0


def test_review_directory_skips_unsupported(tmp_path):
    good = tmp_path / "a.txt"
    good.write_text("1. Payment\nPayment is due within 30 days.\n", encoding="utf-8")
    (tmp_path / "notes.rtf").write_text("{\\rtf1}", encoding="utf-8")
    (tmp_path / "readme.md").write_text("# notes\n", encoding="utf-8")
    batch = review_directory(tmp_path)
    assert batch.files_reviewed == 2
    assert [p.name for p in batch.skipped] == ["notes.rtf"]


def test_review_directory_missing_raises(tmp_path):
    with pytest.raises(NotADirectoryError):
        review_directory(tmp_path / "no-such-dir")


def test_review_directory_bad_docx_is_failed_not_fatal(tmp_path):
    good = tmp_path / "a.txt"
    good.write_text("1. Payment\nPayment is due within 30 days.\n", encoding="utf-8")
    (tmp_path / "broken.docx").write_text("not a zip", encoding="utf-8")
    batch = review_directory(tmp_path)
    assert batch.files_reviewed == 1
    assert [p.name for p in batch.failed] == ["broken.docx"]


def test_batch_markdown_and_json(tmp_path):
    batch = review_directory(FIXTURES)
    md = batch.render_markdown()
    assert md.startswith("# Batch contract review: fixtures")
    assert "## File: sample_contract.txt" in md
    assert "| medium | 6 |" in md
    data = json.loads(batch.render_json())
    assert data["files_reviewed"] == 3
    assert data["total_findings"] == 9
    assert [f["file"] for f in data["files"]] == [
        str(FIXTURES / "sample_contract.docx"),
        str(FIXTURES / "sample_contract.pdf"),
        str(FIXTURES / "sample_contract.txt"),
    ]


def test_batch_filtered_min_severity():
    batch = review_directory(FIXTURES).filtered("medium")
    assert batch.total_findings == 6
    assert batch.total_counts == {"medium": 6}


# ---- review-dir CLI ----------------------------------------------------
def test_review_dir_cli_table_and_exit(tmp_path, capsys):
    (tmp_path / "a.txt").write_text(
        "1. Termination\nEither party may terminate for convenience.\n",
        encoding="utf-8",
    )
    assert main(["review-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "1 contract(s) reviewed" in out
    assert "a.txt" in out
    assert "1 finding(s) in total" in out


def test_review_dir_cli_missing_dir_exits_2(capsys):
    assert main(["review-dir", "no-such-dir"]) == 2
    assert "no such directory" in capsys.readouterr().err


def test_review_dir_cli_reports_and_fail_on(tmp_path):
    (tmp_path / "a.txt").write_text(
        "1. Termination\nEither party may terminate for convenience.\n",
        encoding="utf-8",
    )
    md = tmp_path / "batch.md"
    assert main(["review-dir", str(tmp_path), "--report-md", str(md),
                 "--fail-on", "medium"]) == 1
    assert "## File: a.txt" in md.read_text(encoding="utf-8")

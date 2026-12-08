"""Tests for contract ingestion (txt / PDF / DOCX)."""

from __future__ import annotations

from pathlib import Path

import pytest

from legal_doc_reviewer.clauses import split_clauses
from legal_doc_reviewer.ingest import (
    UnsupportedFormatError,
    load_text,
    supported_suffixes,
)

FIXTURES = Path(__file__).parent / "fixtures"


def test_supported_suffixes_cover_all_formats():
    assert {".txt", ".md", ".pdf", ".docx"} <= supported_suffixes()


def test_txt_loads_sample_contract():
    text = load_text(FIXTURES / "sample_contract.txt")
    assert "MASTER SERVICES AGREEMENT" in text
    assert len(split_clauses(text)) == 5


@pytest.mark.parametrize("name", ["sample_contract.pdf", "sample_contract.docx"])
def test_binary_formats_match_plain_text(name):
    text = load_text(FIXTURES / name)
    plain = load_text(FIXTURES / "sample_contract.txt")
    # Same contract: same clauses, same key terms. (Whitespace/newlines
    # may differ slightly between formats.)
    assert [h for h, _ in split_clauses(text)] == [
        h for h, _ in split_clauses(plain)
    ]
    assert "Limitation of Liability" in text
    assert "90 days" in text


def test_docx_paragraphs_survive_round_trip():
    text = load_text(FIXTURES / "sample_contract.docx")
    assert "Neither party shall be liable for any indirect" in text
    assert "1.5% per month" in text


def test_pdf_text_is_not_empty_per_page():
    text = load_text(FIXTURES / "sample_contract.pdf")
    assert len(text.strip()) > 500


def test_unsupported_suffix_raises(tmp_path):
    path = tmp_path / "contract.rtf"
    path.write_text("{\\rtf1}", encoding="utf-8")
    with pytest.raises(UnsupportedFormatError, match="unsupported contract format"):
        load_text(path)


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_text(tmp_path / "nope.txt")


def test_corrupt_docx_raises(tmp_path):
    path = tmp_path / "broken.docx"
    path.write_bytes(b"not a zip at all")
    with pytest.raises(ValueError, match="not a valid .docx"):
        load_text(path)


def test_empty_txt_loads_empty(tmp_path):
    path = tmp_path / "empty.txt"
    path.write_text("", encoding="utf-8")
    assert load_text(path) == ""

"""Load contract text from plain-text, PDF, and DOCX files.

Dispatch is by file suffix. PDF extraction uses ``pypdf``; DOCX extraction
is stdlib-only (a ``.docx`` is a zip of XML — paragraphs are read straight
out of ``word/document.xml``), so no extra dependency is needed for it.
"""

from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

__all__ = ["UnsupportedFormatError", "load_text", "supported_suffixes"]

_TEXT_SUFFIXES = frozenset({".txt", ".md", ".markdown"})
_PDF_SUFFIXES = frozenset({".pdf"})
_DOCX_SUFFIXES = frozenset({".docx"})

# WordprocessingML namespace used in word/document.xml.
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class UnsupportedFormatError(ValueError):
    """Raised when a file's suffix has no loader (e.g. ``.rtf``)."""


def supported_suffixes() -> frozenset[str]:
    """All file suffixes :func:`load_text` understands."""
    return _TEXT_SUFFIXES | _PDF_SUFFIXES | _DOCX_SUFFIXES


def load_text(path: str | Path) -> str:
    """Return the plain text of the contract at *path*.

    Raises:
        FileNotFoundError: if *path* does not exist.
        UnsupportedFormatError: if the suffix has no loader.
        ValueError: if a PDF is encrypted and cannot be opened.
    """
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in _TEXT_SUFFIXES:
        return path.read_text(encoding="utf-8")
    if suffix in _PDF_SUFFIXES:
        return _load_pdf(path)
    if suffix in _DOCX_SUFFIXES:
        return _load_docx(path)
    raise UnsupportedFormatError(
        f"unsupported contract format: {path.suffix!r} "
        f"(supported: {', '.join(sorted(supported_suffixes()))})"
    )


def _load_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - import-time guard
        raise ImportError(
            "PDF support needs the 'pypdf' package: pip install pypdf"
        ) from exc
    reader = PdfReader(str(path))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:
            raise ValueError(f"cannot open encrypted PDF: {path}") from exc
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return "\n".join(pages)


def _load_docx(path: Path) -> str:
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile as exc:
        raise ValueError(f"not a valid .docx file: {path}") from exc
    with archive:
        try:
            document_xml = archive.read("word/document.xml")
        except KeyError as exc:
            raise ValueError(f"not a valid .docx file (no document.xml): {path}") from exc
    root = ET.fromstring(document_xml)
    paragraphs: list[str] = []
    for para in root.iter(f"{_W}p"):
        runs: list[str] = []
        for node in para.iter():
            if node.tag == f"{_W}t":
                runs.append(node.text or "")
            elif node.tag == f"{_W}tab":
                runs.append("\t")
            elif node.tag == f"{_W}br":
                runs.append("\n")
        text = "".join(runs)
        # Collapse runs of whitespace inside a paragraph; keep the
        # paragraph break itself as the line boundary.
        text = re.sub(r"[ \t]+", " ", text).strip()
        if text:
            paragraphs.append(text)
    return "\n".join(paragraphs)

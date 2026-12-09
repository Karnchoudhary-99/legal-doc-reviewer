"""Split a contract document into numbered clauses.

A clause starts at a line that looks like a heading — ``1.``, ``1.2.``,
``Section 3``, ``ARTICLE IV`` — and runs until the next heading. Blank lines
are paragraph breaks inside a clause, not clause boundaries. The result is a
list of ``(heading, body)`` pairs; the heading is "" for a leading preamble.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING = re.compile(
    r"^\s*(?:"
    r"(?:section|article|clause)\s+[0-9ivx]+\.?"
    r"|[0-9]+\.[0-9.]*\s+\S"
    r"|[0-9]+\.\s+\S"
    r")",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ClauseSpan:
    """One clause plus where its body lives in the source text.

    ``body`` is the raw slice ``text[body_start:body_end]`` — line breaks
    intact, leading/trailing blank lines stripped — so an edit can be
    spliced back into the original document without reformatting it.
    """

    heading: str
    body: str
    body_start: int
    body_end: int


def split_clauses(text: str) -> list[tuple[str, str]]:
    """Split *text* into clauses.

    Returns a list of ``(heading, body)`` tuples. Blank lines end a
    paragraph; a heading line starts a new clause.
    """
    clauses: list[tuple[str, str]] = []
    heading = ""
    body_lines: list[str] = []

    def flush() -> None:
        nonlocal heading, body_lines
        body = " ".join(line.strip() for line in body_lines if line.strip())
        if body:
            clauses.append((heading, body))
        heading, body_lines = "", []

    for line in text.splitlines():
        if _HEADING.match(line):
            flush()
            heading = line.strip()
        else:
            body_lines.append(line)
    flush()
    return clauses


def split_clauses_with_spans(text: str) -> list[ClauseSpan]:
    """Split *text* into clauses, keeping each body's source offsets.

    Same clause boundaries as :func:`split_clauses` — the two agree on
    headings, order, and the body text once line breaks are folded to
    spaces — but the body here is the raw slice, so a caller can splice
    an edited body back into *text* without touching anything else.
    """
    spans: list[ClauseSpan] = []
    heading = ""
    body_start = 0  # offset of the first body line of the current clause
    body_end = 0  # offset just past the last body line of the clause
    offset = 0  # offset of the start of the line being read
    pending_start: int | None = None  # first body line seen so far

    def flush() -> None:
        nonlocal heading, pending_start, body_end
        if pending_start is not None:
            spans.append(
                ClauseSpan(
                    heading=heading,
                    body=text[pending_start:body_end],
                    body_start=pending_start,
                    body_end=body_end,
                )
            )
        heading, pending_start, body_end = "", None, 0

    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if _HEADING.match(line):
            flush()
            heading = stripped
        elif stripped:
            if pending_start is None:
                pending_start = offset
            body_end = offset + len(line.rstrip("\r\n"))
        offset += len(line)
    flush()
    return spans

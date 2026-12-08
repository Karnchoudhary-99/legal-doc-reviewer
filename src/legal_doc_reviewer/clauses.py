"""Split a contract document into numbered clauses.

A clause starts at a line that looks like a heading — ``1.``, ``1.2.``,
``Section 3``, ``ARTICLE IV`` — or after a blank line that separates two
paragraphs. Everything else joins the current clause. The result is a list
of ``(heading, body)`` pairs; the heading is "" for a leading preamble.
"""

from __future__ import annotations

import re

_HEADING = re.compile(
    r"^\s*(?:"
    r"(?:section|article|clause)\s+[0-9ivx]+\.?"
    r"|[0-9]+\.[0-9.]*\s+\S"
    r"|[0-9]+\.\s+\S"
    r")",
    re.IGNORECASE,
)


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
        elif not line.strip():
            flush()
        else:
            body_lines.append(line)
    flush()
    return clauses

"""Export extracted obligations as an iCalendar (.ics) file.

A contract's deadlines are only useful if they land in the calendar
where the work is tracked. This module turns the output of
:func:`legal_doc_reviewer.obligations.extract_obligations` into a
standards-compliant (RFC 5545) calendar:

* an obligation with an absolute date (``by 1 January 2027``) becomes
  a ``VEVENT`` on that date — an all-day event, so no timezone is
  guessed at;
* a relative deadline (``within 30 days``), a recurring obligation
  (``every month``) and an undated obligation become ``VTODO`` items:
  they have no anchor date to put on a calendar, so they are listed as
  tasks with the deadline as written in the description rather than
  silently dropped or, worse, given a made-up date.

Text is escaped per RFC 5545 (backslash, semicolon, comma, newline)
and lines are folded at 75 octets. UIDs are stable hashes of the
source + clause + action, so re-exporting the same contract produces
the same UIDs and a calendar app updates the items instead of
duplicating them. Only the standard library is used.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

from .obligations import Obligation

__all__ = ["render_calendar"]

_PRODID = "-//legal-doc-reviewer//Obligations//EN"


def _escape(text: str) -> str:
    """Escape *text* for an iCalendar property value (RFC 5545 §3.3.11)."""
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _fold(line: str) -> list[str]:
    """Fold *line* to 75-octet chunks (continuation lines start with a space)."""
    encoded = line.encode("utf-8")
    if len(encoded) <= 75:
        return [line]
    chunks: list[str] = []
    current = b""
    for char in line:
        encoded_char = char.encode("utf-8")
        if len(current) + len(encoded_char) > 75:
            chunks.append(current.decode("utf-8"))
            current = b" "
        current += encoded_char
    chunks.append(current.decode("utf-8"))
    return chunks


def _uid(obligation: Obligation, source: str | Path) -> str:
    """Stable UID for one obligation (same input → same UID)."""
    digest = hashlib.sha1(
        f"{source}|{obligation.clause_index}|{obligation.action}".encode("utf-8")
    ).hexdigest()
    return f"{digest}@legal-doc-reviewer"


def _summary(obligation: Obligation) -> str:
    """Short event title: actor + the obligation, capped at 100 chars."""
    text = f"{obligation.actor}: {obligation.action}"
    return text if len(text) <= 100 else text[:97] + "..."


def _description(obligation: Obligation) -> str:
    """Full detail: the obligation, its clause, and its deadline."""
    heading = obligation.clause_heading or f"Clause {obligation.clause_index}"
    detail = (
        f"{obligation.action}\n"
        f"Clause {obligation.clause_index}: {heading}"
    )
    if obligation.deadline_text:
        detail += f"\nDeadline as written: {obligation.deadline_text}"
    return detail


def _event(obligation: Obligation, source: str | Path, stamp: str) -> list[str]:
    """A VEVENT for an obligation with an absolute date."""
    date = obligation.date.replace("-", "")
    return [
        "BEGIN:VEVENT",
        f"UID:{_uid(obligation, source)}",
        f"DTSTAMP:{stamp}",
        f"DTSTART;VALUE=DATE:{date}",
        f"SUMMARY:{_escape(_summary(obligation))}",
        f"DESCRIPTION:{_escape(_description(obligation))}",
        "END:VEVENT",
    ]


def _todo(obligation: Obligation, source: str | Path, stamp: str) -> list[str]:
    """A VTODO for an obligation with no absolute date.

    The deadline as written is kept in the description; no DUE is
    invented, because a relative deadline has no anchor date.
    """
    return [
        "BEGIN:VTODO",
        f"UID:{_uid(obligation, source)}",
        f"DTSTAMP:{stamp}",
        f"SUMMARY:{_escape(_summary(obligation))}",
        f"DESCRIPTION:{_escape(_description(obligation))}",
        "END:VTODO",
    ]


def render_calendar(
    obligations: list[Obligation], source: str | Path
) -> str:
    """Render *obligations* as an iCalendar string (CRLF line endings)."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{_PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:Obligations — {Path(source).name}",
    ]
    for obligation in obligations:
        component = (
            _event(obligation, source, stamp)
            if obligation.date is not None
            else _todo(obligation, source, stamp)
        )
        lines.extend(component)
    lines.append("END:VCALENDAR")
    folded = [folded for line in lines for folded in _fold(line)]
    return "\r\n".join(folded) + "\r\n"

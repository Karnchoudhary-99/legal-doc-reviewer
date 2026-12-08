"""Tests for the iCalendar export (src/legal_doc_reviewer/ical.py)."""

import re

from legal_doc_reviewer.ical import render_calendar
from legal_doc_reviewer.obligations import extract_obligations

DATED_CONTRACT = """\
1. Delivery
Acme shall deliver the report by 1 January 2027. Beta shall pay all
invoices within 30 days of receipt. Beta shall send a status update
every month. Gamma shall review the draft.
"""

TRICKY_CONTRACT = """\
1. Payment
Acme, Inc. shall pay $1,000; Beta shall confirm receipt by 15 March 2027.
"""


def _calendar(text: str) -> str:
    return render_calendar(extract_obligations(text), "contract.txt")


def test_dated_obligation_is_an_event():
    text = _calendar(DATED_CONTRACT)
    assert text.count("BEGIN:VEVENT") == 1
    assert "DTSTART;VALUE=DATE:20270101" in text
    assert "SUMMARY:Acme: Acme shall deliver the report by 1 January 2027." in text


def test_other_obligations_are_todos():
    text = _calendar(DATED_CONTRACT)
    assert text.count("BEGIN:VTODO") == 3
    assert "within 30 days" in text
    assert "every month" in text
    # No DUE is invented for a relative deadline.
    assert "DUE:" not in text


def test_uids_are_stable():
    first = _calendar(DATED_CONTRACT)
    second = _calendar(DATED_CONTRACT)
    uids_first = sorted(re.findall(r"UID:(\S+)", first))
    uids_second = sorted(re.findall(r"UID:(\S+)", second))
    assert uids_first == uids_second
    assert len(set(uids_first)) == 4  # one per obligation


def _unfold(text: str) -> str:
    """Join folded iCalendar lines back into logical lines."""
    return text.replace("\r\n ", "")


def test_text_is_escaped():
    text = _unfold(_calendar(TRICKY_CONTRACT))
    # One sentence, one obligation: the actor matcher picks the nearest
    # party phrase ("Inc"), which is pre-existing obligations behaviour.
    assert "SUMMARY:Inc: Acme\\, Inc. shall pay $1\\,000" in text
    assert "shall pay $1\\,000\\; Beta shall confirm" in text


def test_lines_folded_at_75_octets():
    text = _calendar(DATED_CONTRACT)
    for line in text.split("\r\n"):
        assert len(line.encode("utf-8")) <= 76  # 75 + 1 leading space
    folded = [line for line in text.split("\r\n") if line.startswith(" ")]
    assert folded  # at least one long line was actually folded


def test_calendar_structure():
    text = _calendar(DATED_CONTRACT)
    assert text.startswith("BEGIN:VCALENDAR\r\n")
    assert text.endswith("END:VCALENDAR\r\n")
    assert "VERSION:2.0" in text
    assert "PRODID:-//legal-doc-reviewer//Obligations//EN" in text
    assert re.search(r"DTSTAMP:\d{8}T\d{6}Z", text)


def test_empty_obligations_is_valid_calendar():
    text = render_calendar([], "contract.txt")
    assert "BEGIN:VCALENDAR" in text
    assert "BEGIN:VEVENT" not in text
    assert "BEGIN:VTODO" not in text
    assert text.endswith("END:VCALENDAR\r\n")

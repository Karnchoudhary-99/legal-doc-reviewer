"""Detect and redact personal data (PII) in a contract.

Contracts routinely carry the very data a reviewer should not be
pasting into chat tools or forwarding around: personal email addresses,
phone numbers, social security numbers, card numbers, bank accounts.
This module finds them so a redacted copy can be shared safely.

Detectors (all stdlib regex, no external lists):

* ``email`` — ``name@example.com``;
* ``phone`` — 10-digit North-American style numbers, with or without
  country code, separators and parentheses;
* ``ssn`` — ``NNN-NN-NNNN`` with the SSA's invalid groups rejected
  (``000``, ``666``, ``900-999`` area; ``00`` group; ``0000`` serial);
* ``credit_card`` — 13–19 digits, any separators, that pass the Luhn
  checksum (a random 16-digit invoice number does not);
* ``iban`` — two-letter country code + check digits + account, verified
  with the ISO 13616 mod-97 check.

Findings are reported per clause (clause number + heading, from
:func:`legal_doc_reviewer.clauses.split_clauses`), so the redaction
report says *where* the data sits. Overlaps are resolved in favour of
the more specific detector (a card number is never also reported as a
phone number). Detection is deliberately conservative: a value that
fails its checksum is not PII, and a date is not a phone number.

Nothing here is a legal determination — it is a pattern-based review
aid. A redacted copy must still be eyeballed before it leaves the
building.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .clauses import split_clauses

__all__ = ["PIIFinding", "detect_pii", "redact_text"]

#: Detector run order = specificity order; an earlier detector wins an
#: overlap (a card number must not also be reported as a phone number).
_KIND_ORDER = ("credit_card", "ssn", "iban", "email", "phone")

#: Redaction placeholder per kind, used in the redacted copy.
_PLACEHOLDER = {
    "email": "[REDACTED EMAIL]",
    "phone": "[REDACTED PHONE]",
    "ssn": "[REDACTED SSN]",
    "credit_card": "[REDACTED CARD]",
    "iban": "[REDACTED IBAN]",
}


@dataclass(frozen=True)
class PIIFinding:
    """One piece of personal data found in a contract."""

    kind: str  # "email" | "phone" | "ssn" | "credit_card" | "iban"
    value: str  # the value as written in the document
    clause_index: int  # 1-based clause number
    clause_heading: str
    start: int  # offset of the value inside the clause body
    end: int

    @property
    def placeholder(self) -> str:
        """The string that replaces the value in a redacted copy."""
        return _PLACEHOLDER[self.kind]


_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

_PHONE = re.compile(
    r"(?<![0-9A-Za-z])"  # never start mid-number (IBAN/card tail)
    r"(?:\+?1[-.\s]?)?"
    r"(?:\(?\d{3}\)?[-.\s]?)"
    r"\d{3}[-.\s]?\d{4}\b"
)

_SSN = re.compile(r"\b(\d{3})-(\d{2})-(\d{4})\b")

#: 13–19 digits with optional single separators between them.
_CARD_DIGITS = re.compile(r"\b(?:\d[ -]?){13,19}\b")

_IBAN = re.compile(r"\b([A-Z]{2}\d{2}[A-Z0-9]{11,30})\b")


def _luhn_ok(digits: str) -> bool:
    """True when *digits* (digits only) passes the Luhn checksum."""
    total = 0
    for i, char in enumerate(reversed(digits)):
        digit = int(char)
        if i % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def _iban_ok(value: str) -> bool:
    """True when *value* passes the ISO 13616 mod-97 check."""
    rearranged = value[4:] + value[:4]
    numeric = "".join(
        str(int(char, 36)) if char.isalpha() else char for char in rearranged
    )
    return int(numeric) % 97 == 1


def _ssn_ok(match: re.Match[str]) -> bool:
    """True when an SSN-shaped match is not in an invalid SSA group."""
    area, group, serial = match.group(1), match.group(2), match.group(3)
    if area in {"000", "666"} or 900 <= int(area) <= 999:
        return False
    if group == "00" or serial == "0000":
        return False
    return True


def _find_in_text(text: str) -> list[tuple[int, int, str, str]]:
    """All PII matches in *text* as ``(start, end, kind, value)``.

    Checksummed kinds are validated before they are accepted, and
    overlapping matches resolve to the most specific detector.
    """
    found: list[tuple[int, int, str, str]] = []

    for match in _CARD_DIGITS.finditer(text):
        digits = re.sub(r"\D", "", match.group(0))
        if 13 <= len(digits) <= 19 and _luhn_ok(digits):
            found.append((*match.span(), "credit_card", match.group(0)))
    for match in _SSN.finditer(text):
        if _ssn_ok(match):
            found.append((*match.span(), "ssn", match.group(0)))
    for match in _IBAN.finditer(text):
        if _iban_ok(match.group(1)):
            found.append((*match.span(), "iban", match.group(0)))
    for match in _EMAIL.finditer(text):
        found.append((*match.span(), "email", match.group(0)))
    for match in _PHONE.finditer(text):
        found.append((*match.span(), "phone", match.group(0)))

    # Resolve overlaps: earliest start wins; at the same start the
    # longest match wins; ties go to the more specific kind.
    found.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    accepted: list[tuple[int, int, str, str]] = []
    for item in found:
        if any(item[0] < end and start < item[1] for start, end, _, _ in accepted):
            continue
        accepted.append(item)
    return accepted


def detect_pii(text: str) -> list[PIIFinding]:
    """Find every piece of personal data in *text*, clause by clause.

    Results are in document order (clause number, then offset).
    """
    findings: list[PIIFinding] = []
    for index, (heading, body) in enumerate(split_clauses(text), 1):
        for start, end, kind, value in _find_in_text(body):
            findings.append(
                PIIFinding(
                    kind=kind,
                    value=value,
                    clause_index=index,
                    clause_heading=heading,
                    start=start,
                    end=end,
                )
            )
    return findings


def redact_text(text: str) -> tuple[str, list[PIIFinding]]:
    """Return ``(redacted_text, findings)`` with PII replaced.

    Each value is replaced by its kind's placeholder (``[REDACTED
    EMAIL]`` and friends); everything else is byte-for-byte identical.
    The findings list the values that were removed, in document order.
    """
    findings = detect_pii(text)
    if not findings:
        return text, findings

    # Re-find matches against the raw text (clause bodies are the text
    # joined with spaces, so offsets differ); redact by span instead.
    spans = sorted(
        ((start, end, kind) for start, end, kind, _ in _find_in_text(text)),
        reverse=True,
    )
    redacted = text
    for start, end, kind in spans:
        redacted = redacted[:start] + _PLACEHOLDER[kind] + redacted[end:]
    return redacted, findings


def _masked_value(finding: PIIFinding) -> str:
    """A value with its middle hidden (``l***@example.com``).

    The report must show *which* value was redacted without re-exposing
    it: the first and last characters plus the kind are enough to
    recognise it in the source document.
    """
    value = finding.value
    if len(value) <= 4:
        return "*" * len(value)
    return f"{value[0]}***{value[-1]}"


def pii_to_dict(findings: list[PIIFinding], source: str | Path) -> dict:
    """Serialize *findings* (as written by ``redact --report-json``)."""
    by_kind: dict[str, int] = {}
    for finding in findings:
        by_kind[finding.kind] = by_kind.get(finding.kind, 0) + 1
    return {
        "file": str(source),
        "findings": len(findings),
        "by_kind": by_kind,
        "items": [
            {
                "kind": f.kind,
                "masked_value": _masked_value(f),
                "placeholder": f.placeholder,
                "clause": f.clause_index,
                "clause_heading": f.clause_heading,
            }
            for f in findings
        ],
    }


def render_pii_json(findings: list[PIIFinding], source: str | Path) -> str:
    """Render *findings* as a JSON string (2-space indent)."""
    return json.dumps(pii_to_dict(findings, source), indent=2)


def render_pii_markdown(findings: list[PIIFinding], source: str | Path) -> str:
    """Render *findings* as a Markdown redaction report."""
    lines: list[str] = [
        f"# Redaction report: {Path(source).name}",
        "",
        f"Source: `{source}`",
        f"Personal data found: **{len(findings)}**",
        "",
    ]
    if not findings:
        lines.append("No personal data found — nothing was redacted.")
        lines.append("")
    else:
        lines.append("| Kind | Value (masked) | Clause |")
        lines.append("| ---- | -------------- | ------ |")
        for finding in findings:
            heading = finding.clause_heading or f"Clause {finding.clause_index}"
            lines.append(
                f"| {finding.kind} | `{_masked_value(finding)}` | "
                f"{finding.clause_index}: {heading} |"
            )
        lines.append("")
        lines.append(
            "Values are masked here on purpose: the report itself must "
            "be safe to share. Compare the masked values against the "
            "source document to check each redaction."
        )
        lines.append("")
    return "\n".join(lines)

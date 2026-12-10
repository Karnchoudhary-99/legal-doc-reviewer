"""Limitation-of-liability check for a contract.

A liability clause puts a ceiling on what a claim can cost — and
three things in that clause routinely trap a reader:

* *No cap at all* — liability is unlimited, so a single claim can
  exceed everything the contract is worth.
* *A very low cap* — the ceiling is one month's fees, which is
  effectively no protection at all once a real claim lands.
* *A one-sided cap* — only one party's liability is capped, so
  the other side faces unlimited exposure while its counterparty
  risks a month of fees.

Three guards keep the check honest:

* *A mention is not a liability clause.* A clause counts only
  when its heading names liability or limitation, or its body
  talks about capping liability ("total liability shall not
  exceed", "liability is unlimited", "consequential damages") —
  a passing "the liability for late delivery is set out in the
  Statement of Work" in an unrelated clause does not count.
* *The cap is reported as written.* The cap basis ("the fees
  paid in the twelve months before the claim") and its length in
  months are taken from the clause's own words — digits or number
  words — and reported with the clause they came from. A cap that
  cannot be measured in months (a fixed sum, a multiple of fees
  with no period) is reported as written, not guessed.
* *Nothing is invented.* Whether consequential damages are
  waived and whether the cap binds one side or both are reported
  exactly as written. A contract with no liability clause says so
  instead of guessing — silence is reported, not flagged.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "LiabilityIssue",
    "LiabilityReport",
    "check_liability",
    "liability_to_dict",
    "render_liability_json",
    "render_liability_markdown",
]

#: A cap of this many months of fees or fewer is effectively no
#: protection at all.
MIN_CAP_MONTHS = 1

#: Uncapped signals — liability has no ceiling.
_UNCAPPED_PATTERNS = (
    r"unlimited liability",
    r"liability (?:is|shall be|will be) unlimited",
    r"liability (?:is|shall be|will be) not (?:limited|capped)",
    r"without any cap",
    r"no cap on (?:.* )?liability",
)

#: Consequential-damages waiver signals.
_WAIVER_PATTERNS = (
    r"consequential damages.{0,60}?(?:shall not be liable|excluded|waiv)",
    r"(?:shall not be liable|in no event).{0,60}?consequential damages",
    r"neither party shall be liable for any indirect, incidental or consequential",
)

#: Number words, for cap periods written out
#: ("the twelve months before the claim").
_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "eighteen": 18,
    "twenty-four": 24,
    "twenty four": 24,
}

_WORDS = (
    "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
    "|thirteen|fourteen|fifteen|eighteen|twenty-four|twenty four"
)

_COUNT = rf"(?:(?P<num>\d+|{_WORDS})(?:\s*\(\s*(?P<paren>\d+)\s*\))?)"


def _count_value(match: re.Match) -> int:
    """The integer a count match stands for (parenthetical digits win)."""
    if match.group("paren"):
        return int(match.group("paren"))
    raw = match.group("num")
    if raw.isdigit():
        return int(raw)
    return _NUMBER_WORDS[raw.lower()]


def _parse_cap_months(text: str) -> tuple[float | None, str | None]:
    """The liability cap in months of fees, if one is stated.

    "The fees paid in the twelve months before the claim", "one
    month's fees" — the number is the cap. Returns the months and
    the cap phrase as written, or (None, None) when no
    months-of-fees cap is stated.
    """
    match = re.search(
        rf"fees paid (?:in )?(?:the )?(?:preceding |previous )?"
        rf"{_COUNT}[\s-]+months?",
        text,
        re.IGNORECASE,
    )
    if match:
        return float(_count_value(match)), match.group(0).strip()
    match = re.search(
        rf"{_COUNT}[\s-]+months?['\u2019]?\s+fees",
        text,
        re.IGNORECASE,
    )
    if match:
        return float(_count_value(match)), match.group(0).strip()
    match = re.search(
        rf"{_COUNT}[\s-]+months? (?:of )?fees",
        text,
        re.IGNORECASE,
    )
    if match:
        return float(_count_value(match)), match.group(0).strip()
    return None, None


@dataclass(frozen=True)
class LiabilityIssue:
    """One thing about the liability terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class LiabilityReport:
    """The liability check over one contract.

    ``kind`` is "capped" (liability has a ceiling), "uncapped"
    (liability has no ceiling), "silent" (no liability clause) or
    "unclear" (a liability clause the check could not classify).
    ``cap_months`` is the cap in months of fees, or None when the
    cap is not stated in months; ``cap_basis`` is the cap phrase
    as written. ``consequential_waiver`` is whether indirect and
    consequential damages are excluded; ``one_sided`` is whether
    the cap binds only one party.
    """

    kind: str = "silent"
    cap_months: float | None = None
    cap_basis: str | None = None
    consequential_waiver: bool = False
    one_sided: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[LiabilityIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a liability clause was found at all."""
        return self.kind != "silent"


def _is_liability_topic(heading: str, body: str) -> bool:
    """Whether a clause is about limiting liability.

    A heading that names liability or limitation always counts.
    Otherwise the body must talk about capping liability — a
    passing "the liability for late delivery" in an unrelated
    clause does not count.
    """
    heading_lower = heading.lower()
    if re.search(r"liab", heading_lower):
        return True
    if re.search(r"limitation", heading_lower):
        return True
    text = body.lower()
    return bool(
        re.search(r"liability shall not exceed", text)
        or re.search(r"total liability", text)
        or re.search(r"liability (?:is|shall be|will be) unlimited", text)
        or re.search(r"unlimited liability", text)
        or re.search(r"consequential damages", text)
    )


def _is_one_sided(text: str) -> bool:
    """Whether the cap binds only one party.

    "Each party's", "either party's" and "neither party's" caps
    bind both sides. "Only the vendor's liability shall not
    exceed", or one named party's liability capped with no
    symmetric phrase, binds one side only.
    """
    if re.search(
        r"(?:each|either|neither|both) part(?:y|ies)['\u2019]?",
        text,
        re.IGNORECASE,
    ):
        return False
    if re.search(
        r"only (?:the )?[\w ]+?['\u2019]s liability",
        text,
        re.IGNORECASE,
    ):
        return True
    match = re.search(
        r"(?:the )?([A-Za-z][\w ]*?)['\u2019]s (?:total )?liability "
        r"shall not exceed",
        text,
    )
    return match is not None


def check_liability(text: str) -> LiabilityReport:
    """Check the liability terms of *text*.

    Liability clauses are found by heading or body. The cap, the
    consequential-damages waiver and one-sidedness are taken from
    those clauses, in document order. With no liability clause the
    report is kind "silent" with no issues — many contracts simply
    leave liability to the background law.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_liability_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return LiabilityReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    uncapped = bool(
        any(re.search(p, joined, re.IGNORECASE) for p in _UNCAPPED_PATTERNS)
    )
    cap_months, cap_basis = _parse_cap_months(joined)
    waiver = bool(any(re.search(p, joined, re.IGNORECASE) for p in _WAIVER_PATTERNS))
    one_sided = _is_one_sided(joined) if not uncapped else False
    kind = "uncapped" if uncapped else "capped"
    if not uncapped and cap_months is None and cap_basis is None:
        # A liability clause that states no cap in months and no
        # uncapped language — it talks about liability but the
        # ceiling cannot be measured; report it as unclear.
        kind = "unclear"
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[LiabilityIssue] = []
    if uncapped:
        issues.append(
            LiabilityIssue(
                kind="uncapped",
                message=(
                    "Liability is unlimited — a single claim can "
                    "exceed everything the contract is worth."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if cap_months is not None and cap_months <= MIN_CAP_MONTHS:
        issues.append(
            LiabilityIssue(
                kind="low_cap",
                message=(
                    f"The liability cap is only {cap_months:g} month(s) "
                    "of fees — effectively no protection at all once "
                    "a real claim lands."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if one_sided:
        issues.append(
            LiabilityIssue(
                kind="one_sided_cap",
                message=(
                    "Only one party's liability is capped — the "
                    "other side faces unlimited exposure while its "
                    "counterparty risks a capped amount."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    return LiabilityReport(
        kind=kind,
        cap_months=cap_months,
        cap_basis=cap_basis,
        consequential_waiver=waiver,
        one_sided=one_sided,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def liability_to_dict(report: LiabilityReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "cap_months": report.cap_months,
        "cap_basis": report.cap_basis,
        "consequential_waiver": report.consequential_waiver,
        "one_sided": report.one_sided,
        "clause_indices": list(report.clause_indices),
        "issues": [
            {
                "kind": issue.kind,
                "message": issue.message,
                "clause_index": issue.clause_index,
                "clause_heading": issue.clause_heading,
            }
            for issue in report.issues
        ],
    }


def render_liability_json(report: LiabilityReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(liability_to_dict(report), indent=2)


def render_liability_markdown(report: LiabilityReport, source: str = "") -> str:
    """Render *report* as a Markdown liability report."""
    lines = ["# Liability", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "capped": "Liability capped",
        "uncapped": "Liability uncapped",
        "silent": "No liability clause",
        "unclear": "Liability clause unclear",
    }
    lines.append(f"Liability: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No liability clause found — the contract leaves "
            "liability to the background law."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Liability clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    cap = (
        f"{report.cap_months:g} months of fees"
        if report.cap_months is not None
        else "Not stated in months"
    )
    lines.append(f"- **Cap:** {cap}")
    if report.cap_basis:
        lines.append(f"- **Cap basis:** {report.cap_basis}")
    lines.append(
        "- **Consequential damages waived:** "
        + ("Yes" if report.consequential_waiver else "No")
    )
    lines.append("- **One-sided cap:** " + ("Yes" if report.one_sided else "No"))
    lines.append("")
    if report.issues:
        lines.append("## Issues")
        lines.append("")
        for issue in report.issues:
            heading = issue.clause_heading or f"Clause {issue.clause_index}"
            lines.append(
                f"- **[{issue.kind}]** {issue.message} "
                f"(clause {issue.clause_index}: {heading})"
            )
        lines.append("")
    else:
        lines.append("No liability issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

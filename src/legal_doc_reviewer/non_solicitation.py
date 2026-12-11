"""Non-solicitation check for a contract.

A non-solicitation clause stops one side poaching the other
side's people (or customers) — reasonable in itself, but the
details routinely trap a reader:

* *One-sided* — only one party is restricted, so the other
  may freely poach while this side may not.
* *Direction unclear* — the clause bans solicitation without
  ever saying who is bound, so nobody can tell whose conduct
  it governs.
* *No duration* — no period is stated, so the restriction
  reads as perpetual.
* *Long duration* — the restriction runs for more than
  24 months after the contract ends, long past the point
  where the relationship it protects has faded.
* *No general-advertising carve-out* — employees or
  contractors are covered but nothing preserves ordinary
  recruitment advertising, so even a public job posting
  that an employee happens to answer is arguably a breach.
* *Hiring ban* — the clause bars hiring itself, not just
  soliciting, and preserves no route for a person who
  applies entirely on their own initiative.
* *All employees* — every employee of the other party is
  covered, not just the people involved in the work, so
  staff the restricted party never met are off limits.

Guards keep the check honest:

* *A mention is not a non-solicitation clause.* A clause
  counts only when its heading names non-solicitation, or
  its body restricts soliciting, recruiting, enticing or
  hiring the other side's employees, contractors or
  customers. Soliciting feedback, bids or proposals is not
  this clause, and neither is a non-compete that never
  mentions soliciting people or customers.
* *Carve-outs are read as carve-outs.* General advertising,
  search firms, unsolicited applications, former employees
  and a consent route count only where the clause preserves
  them; "shall not use a search firm to solicit" is a
  restriction, not a carve-out.
* *Nothing is invented.* Direction, who is covered, the
  duration (as written, and in months), indirect coverage
  and the carve-outs are reported exactly as written. A
  contract with no non-solicitation clause says so instead
  of guessing — silence is reported, not flagged.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "NonSolicitationIssue",
    "NonSolicitationReport",
    "check_non_solicitation",
    "non_solicitation_to_dict",
    "render_non_solicitation_json",
    "render_non_solicitation_markdown",
]

#: Who a non-solicitation clause can put off limits.
_RESTRICTED_PATTERNS = {
    "employees": (r"\bemployees?\b", r"\bpersonnel\b", r"\bstaff\b"),
    "contractors": (r"\bcontractors?\b", r"\bconsultants?\b"),
    "customers": (r"\bcustomers?\b", r"\bclients?\b"),
    "suppliers": (r"\bsuppliers?\b",),
}

#: Role words that can be the party a restriction binds.
_ROLES = (
    "client",
    "provider",
    "customer",
    "supplier",
    "company",
    "employer",
    "consultant",
    "vendor",
    "purchaser",
    "buyer",
    "seller",
    "licensor",
    "licensee",
    "discloser",
    "recipient",
)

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
    "eighteen": 18,
    "twenty-four": 24,
    "twenty four": 24,
    "thirty-six": 36,
    "thirty six": 36,
}

_NUMBER = (
    r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten"
    r"|eleven|twelve|eighteen|twenty[- ]four|thirty[- ]six)"
    r"(?:\s*\(\d+\))?"
)

_RESTRICTION = (
    r"(?:shall not|will not|must not|may not|agrees? not to"
    r"|undertakes? not to|is prohibited from|are prohibited from"
    r"|neither party shall|no party shall)"
)

#: Things solicited that are not people or customers.
_NOT_PEOPLE = r"(?:feedback|bids?|proposals?|quotations?|tenders?|input|comments?)"

_SOLICIT = r"(?:solicit\w*|recruit\w*|entice\w*|poach\w*|hire|hiring|employ\w*)"

_PEOPLE = (
    r"(?:employees?|personnel|staff|contractors?|consultants?"
    r"|customers?|clients?|suppliers?)"
)


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.;])\s+", text) if part.strip()]


def _is_restriction_sentence(sentence: str) -> bool:
    lowered = sentence.lower()
    if re.search(rf"\bsolicit\w*\s+(?:\w+\s+){{0,2}}{_NOT_PEOPLE}\b", lowered):
        return False
    return bool(re.search(_RESTRICTION, lowered)) and bool(
        re.search(rf"\b{_SOLICIT}\b", lowered)
    )


def _direction(text: str) -> str:
    """Who the restriction binds: mutual, one_way or unclear.

    "Neither party" and friends bind both sides, as do two
    different named roles each carrying their own restriction.
    A single named role is one-way. Anything else is unclear —
    reported, never guessed.
    """
    lowered = text.lower()
    if (
        re.search(r"\b(?:neither|no) party shall\b", lowered)
        or re.search(
            r"\b(?:each|both|either) part(?:y|ies)\b[^.]*" + _RESTRICTION,
            lowered,
        )
        or re.search(r"\bthe parties\b[^.]*" + _RESTRICTION, lowered)
    ):
        return "mutual"
    bound: set[str] = set()
    for sentence in _sentences(text):
        if not _is_restriction_sentence(sentence):
            continue
        lowered_sentence = sentence.lower()
        for role in _ROLES:
            if re.search(
                rf"\bthe {role}\b[^.]*" + _RESTRICTION,
                lowered_sentence,
            ):
                bound.add(role)
    if len(bound) >= 2:
        return "mutual"
    if len(bound) == 1:
        return "one_way"
    return "unclear"


def _restricted(text: str) -> tuple[str, ...]:
    lowered = text.lower()
    found: list[str] = []
    for group, patterns in _RESTRICTED_PATTERNS.items():
        if any(re.search(pattern, lowered) for pattern in patterns):
            found.append(group)
    return tuple(found)


def _parse_duration(text: str) -> tuple[int | None, str | None]:
    """The restriction period, in months and as written.

    Only a period tied to the restriction counts: one stated
    as running from termination/expiry, or in the sentence
    that imposes the restriction. A carve-out's "left more
    than six months ago" is not the duration.
    """
    candidates: list[tuple[int, str]] = []

    def add(match: re.Match) -> None:
        raw = match.group(1).strip()
        unit = match.group(2).lower()
        digits = re.search(r"\((\d+)\)", raw)
        if digits:
            value = int(digits.group(1))
        elif raw.isdigit():
            value = int(raw)
        else:
            value = _NUMBER_WORDS[raw.lower()]
        months = value * 12 if unit.startswith("year") else value
        candidates.append((months, f"{raw} {unit}"))

    anchored = re.compile(
        rf"\b({_NUMBER})\s+(months?|years?)\s+"
        r"(?:following|after|from|thereafter)\b",
        re.IGNORECASE,
    )
    for match in anchored.finditer(text):
        add(match)
    if not candidates:
        period = re.compile(
            rf"\b(?:for (?:a period of )?|period of )"
            rf"({_NUMBER})\s+(months?|years?)\b(?!\s+ago)",
            re.IGNORECASE,
        )
        for sentence in _sentences(text):
            if not _is_restriction_sentence(sentence):
                continue
            for match in period.finditer(sentence):
                add(match)
    if not candidates:
        return None, None
    months, written = max(candidates)
    return months, written


def _covers_hiring(text: str) -> bool:
    """Whether the restriction bars hiring, not just soliciting."""
    for sentence in _sentences(text):
        if not _is_restriction_sentence(sentence):
            continue
        if re.search(r"\b(?:hire|hiring|employ)\b", sentence.lower()):
            return True
    return False


def _indirect(text: str) -> bool:
    for sentence in _sentences(text):
        if not _is_restriction_sentence(sentence):
            continue
        if re.search(r"\bindirectly\b", sentence.lower()):
            return True
    return False


def _all_employees(text: str) -> bool:
    """Every employee covered, with no involvement limit."""
    lowered = text.lower()
    if not re.search(
        r"\b(?:any|all|each|every)\s+(?:of\s+the\s+)?"
        r"(?:other\s+party'?s\s+)?(?:employees?|personnel|staff)\b",
        lowered,
    ):
        return False
    return not re.search(
        r"involved in|worked (?:on|with)|dealt with|with whom"
        r"|assigned to|engaged in the (?:services|project)"
        r"|key employees|named employees",
        lowered,
    )


_CARVE_OUT_CONTEXT = (
    r"(?:does not|do not|nothing|not prevent\w*|except"
    r"|other than|permitted|may\b|shall not prevent)"
)


def _carve_outs(text: str) -> tuple[str, ...]:
    """The routes the clause expressly preserves.

    A carve-out counts only in a preserving context, so
    "shall not use a search firm to solicit" does not read
    as preserving search firms. A consent route is the one
    exception: "shall not solicit without prior written
    consent" preserves consent by naming it as the way out.
    """
    found: list[str] = []
    patterns = {
        "general_advertising": (
            r"general (?:advertising|advertisements?|recruitment)"
            r"|advertisements? not (?:specifically )?targeted"
            r"|public (?:advertisement|job posting)"
            r"|general job (?:posting|board)"
        ),
        "search_firms": r"search firms?|recruitment agenc\w+|headhunters?",
        "unsolicited": (
            r"unsolicited|responds? to|independent application"
            r"|own initiative|own accord"
            r"|approaches .* of (?:their|his|her) own"
        ),
        "former_employees": (
            r"no longer employed|not been employed"
            r"|former employees?|left .* (?:months?|years?) ago"
        ),
    }
    for name, pattern in patterns.items():
        for sentence in _sentences(text):
            lowered = sentence.lower()
            if re.search(pattern, lowered) and re.search(_CARVE_OUT_CONTEXT, lowered):
                found.append(name)
                break
    if re.search(
        r"(?:without|except with|other than with|unless)"
        r"[^.]*\b(?:prior )?(?:written )?(?:consent|permission)\b",
        text.lower(),
    ):
        found.append("consent")
    return tuple(found)


@dataclass(frozen=True)
class NonSolicitationIssue:
    """One thing about the non-solicitation terms to fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class NonSolicitationReport:
    """The non-solicitation check over one contract.

    ``kind`` is "present" or "silent" (no non-solicitation
    clause — reported, not flagged). ``direction`` is
    "mutual", "one_way" or "unclear"; ``restricted`` lists
    who is off limits; ``duration_months`` and
    ``duration_as_written`` state the period exactly as
    written; ``carve_outs`` lists the preserved routes.
    """

    kind: str = "silent"
    direction: str = "unclear"
    restricted: tuple[str, ...] = ()
    duration_months: int | None = None
    duration_as_written: str | None = None
    covers_hiring: bool = False
    indirect: bool = False
    carve_outs: tuple[str, ...] = ()
    clause_indices: tuple[int, ...] = ()
    issues: tuple[NonSolicitationIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a non-solicitation clause was found at all."""
        return self.kind != "silent"


def _is_topic(heading: str, body: str) -> bool:
    """Whether a clause is the non-solicitation clause.

    A heading that names non-solicitation always counts.
    Otherwise the body must restrict soliciting, recruiting,
    enticing or hiring the other side's people or customers.
    Soliciting feedback or bids does not count, and neither
    does a non-compete that never mentions soliciting.
    """
    if re.search(r"non[- ]solicit", heading.lower()):
        return True
    for sentence in _sentences(body):
        lowered = sentence.lower()
        if _is_restriction_sentence(sentence) and re.search(rf"\b{_PEOPLE}\b", lowered):
            return True
    return bool(re.search(r"\bnon[- ]solicitation\b", body.lower()))


def check_non_solicitation(text: str) -> NonSolicitationReport:
    """Check the non-solicitation terms of *text*.

    Non-solicitation clauses are found by heading or body.
    Direction, who is covered, duration and carve-outs are
    taken from those clauses, in document order. With no
    such clause the report is kind "silent" with no issues.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return NonSolicitationReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    direction = _direction(joined)
    restricted = _restricted(joined)
    duration_months, duration_written = _parse_duration(joined)
    covers_hiring = _covers_hiring(joined)
    indirect = _indirect(joined)
    carve_outs = _carve_outs(joined)
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[NonSolicitationIssue] = []

    def issue(kind: str, message: str) -> None:
        issues.append(
            NonSolicitationIssue(
                kind=kind,
                message=message,
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )

    if direction == "one_way":
        issue(
            "one_sided",
            "Only one party is restricted from soliciting, "
            "so the other may freely poach while this side "
            "may not.",
        )
    elif direction == "unclear":
        issue(
            "direction_unclear",
            "The clause bans solicitation without saying "
            "who is bound, so nobody can tell whose conduct "
            "it governs.",
        )
    if duration_months is None:
        issue(
            "no_duration",
            "No period is stated for the restriction, so it reads as perpetual.",
        )
    elif duration_months > 24:
        issue(
            "long_duration",
            f"The restriction runs for {duration_written} "
            f"({duration_months} months), long past the "
            "point where the relationship it protects has "
            "faded.",
        )
    people_covered = bool({"employees", "contractors"} & set(restricted))
    if people_covered and "general_advertising" not in carve_outs:
        issue(
            "no_general_advertising_carveout",
            "Employees or contractors are covered but "
            "nothing preserves ordinary recruitment "
            "advertising, so even a public job posting an "
            "employee happens to answer is arguably a "
            "breach.",
        )
    if covers_hiring and "unsolicited" not in carve_outs:
        issue(
            "hiring_ban",
            "The clause bars hiring itself, not just "
            "soliciting, and preserves no route for a "
            "person who applies entirely on their own "
            "initiative.",
        )
    if _all_employees(joined):
        issue(
            "all_employees",
            "Every employee of the other party is covered, "
            "not just the people involved in the work, so "
            "staff the restricted party never met are off "
            "limits.",
        )
    return NonSolicitationReport(
        kind="present",
        direction=direction,
        restricted=restricted,
        duration_months=duration_months,
        duration_as_written=duration_written,
        covers_hiring=covers_hiring,
        indirect=indirect,
        carve_outs=carve_outs,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def non_solicitation_to_dict(report: NonSolicitationReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "direction": report.direction,
        "restricted": list(report.restricted),
        "duration_months": report.duration_months,
        "duration_as_written": report.duration_as_written,
        "covers_hiring": report.covers_hiring,
        "indirect": report.indirect,
        "carve_outs": list(report.carve_outs),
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


def render_non_solicitation_json(report: NonSolicitationReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(non_solicitation_to_dict(report), indent=2)


_RESTRICTED_LABELS = {
    "employees": "Employees",
    "contractors": "Contractors",
    "customers": "Customers",
    "suppliers": "Suppliers",
}

_CARVE_OUT_LABELS = {
    "general_advertising": "General advertising",
    "search_firms": "Search firms",
    "unsolicited": "Unsolicited applications",
    "former_employees": "Former employees",
    "consent": "Prior consent",
}

_DIRECTION_LABELS = {
    "mutual": "Mutual",
    "one_way": "One-way",
    "unclear": "Unclear",
}


def render_non_solicitation_markdown(
    report: NonSolicitationReport, source: str = ""
) -> str:
    """Render *report* as a Markdown non-solicitation report."""
    lines = ["# Non-solicitation", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Non-solicitation clause present",
        "silent": "No non-solicitation clause",
    }
    lines.append(f"Non-solicitation: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No non-solicitation clause found — the contract "
            "does not restrict either party from soliciting "
            "the other party's people or customers."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Non-solicitation clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    lines.append(
        "- **Direction:** " + _DIRECTION_LABELS.get(report.direction, report.direction)
    )
    restricted = (
        ", ".join(_RESTRICTED_LABELS.get(item, item) for item in report.restricted)
        or "None named"
    )
    lines.append(f"- **Off limits:** {restricted}")
    duration = report.duration_as_written or "Not stated"
    if report.duration_months is not None:
        duration += f" ({report.duration_months} months)"
    lines.append(f"- **Duration:** {duration}")
    lines.append(
        "- **Bars hiring itself:** " + ("Yes" if report.covers_hiring else "No")
    )
    lines.append(
        "- **Covers indirect solicitation:** " + ("Yes" if report.indirect else "No")
    )
    carve_outs = (
        ", ".join(_CARVE_OUT_LABELS.get(item, item) for item in report.carve_outs)
        or "None stated"
    )
    lines.append(f"- **Carve-outs:** {carve_outs}")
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
        lines.append("No non-solicitation issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

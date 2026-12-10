"""Confidentiality check for a contract.

A confidentiality clause decides what happens to the secrets the
parties share — the pricing, the roadmap, the customer list. Three
things in that clause routinely trap a reader:

* *No carve-outs* — the clause says everything is confidential,
  with no exception for information that is already public, was
  independently developed, or must be disclosed by law. Taken
  literally, it forbids the receiving party from using knowledge
  it already had.
* *No survival* — the obligations end when the contract ends, so
  the day after termination either side may publish the other's
  secrets. Confidentiality that dies with the contract protects
  nothing after the relationship is over.
* *No return or destroy duty* — nothing says the receiving party
  must give back or delete the confidential material when the
  contract ends, so copies linger on laptops and servers long
  after the work is done.

Three guards keep the check honest:

* *A mention is not a confidentiality clause.* A clause counts
  only when its heading names confidentiality or non-disclosure,
  or its body defines confidential information or imposes a duty
  to keep it confidential ("shall keep confidential", "shall not
  disclose") — a passing "the confidentiality of the pricing" in
  an unrelated clause does not count.
* *Survival is reported as written.* The survival period is taken
  from the clause's own words ("shall survive for 3 years after
  termination") — digits or number words — and reported with the
  clause it came from. A period that cannot be extracted is
  reported as unstated, not guessed.
* *Nothing is invented.* Whether the clause is mutual or one-way,
  which carve-outs it carries, and whether it demands return or
  destruction are reported exactly as written. A contract with no
  confidentiality clause says so instead of guessing — silence is
  reported, not flagged, because many contracts simply leave
  confidentiality to a separate NDA.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "ConfidentialityIssue",
    "ConfidentialityReport",
    "check_confidentiality",
    "confidentiality_to_dict",
    "render_confidentiality_json",
    "render_confidentiality_markdown",
]

#: Carve-outs and the wording that counts for each. A carve-out
#: is only counted when its wording actually appears.
_CARVEOUT_PATTERNS: dict[str, tuple[str, ...]] = {
    "public_domain": (
        r"publicly available",
        r"public domain",
        r"becomes? public",
        r"already public",
        r"general public",
    ),
    "independently_developed": (
        r"independently developed",
        r"developed independently",
        r"independently developed by",
    ),
    "legally_required": (
        r"required by law",
        r"legally required",
        r"court order",
        r"required to disclose by (?:law|legal process)",
        r"required to be disclosed by (?:law|legal process)",
        r"disclosure required by (?:law|legal process)",
    ),
    "prior_knowledge": (
        r"already known",
        r"prior knowledge",
        r"in its possession",
        r"already in (?:its|the) possession",
    ),
}

#: Return-or-destroy signals — the material must come back or be
#: deleted when the contract ends.
_RETURN_PATTERNS = (
    r"return or destroy",
    r"return or delete",
    r"return all (?:confidential )?information",
    r"destroy all (?:confidential )?information",
    r"return (?:all )?(?:confidential )?information",
    r"destroy (?:all )?(?:confidential )?information",
)

#: Explicit end of obligations at termination — the clause says
#: confidentiality dies with the contract.
_END_PATTERNS = (
    r"obligations? (?:shall )?cease (?:upon|on|at) (?:termination|expir)",
    r"obligations? (?:shall )?expire (?:upon|on|at) (?:termination|expir)",
    r"obligations? (?:shall )?end (?:upon|on|at) (?:termination|expir)",
    r"confidentiality obligations? (?:shall )?cease",
)

#: Survival signals — the obligations outlive the contract.
_SURVIVAL_PATTERNS = (
    r"survive (?:for )?(?:a period of )?",
    r"shall survive (?:termination|expir)",
    r"survives? (?:termination|expir)",
    r"remain (?:in effect|confidential) for",
)

#: Number words, for survival periods written out
#: ("five (5) years").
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
    "twenty": 20,
    "thirty": 30,
}

_WORDS = (
    "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
    "|thirteen|fourteen|fifteen|twenty|thirty"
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


def _parse_duration_years(text: str) -> float | None:
    """The survival period in years, if one is stated.

    "Shall survive for 3 years after termination", "remain
    confidential for five (5) years following disclosure" — the
    number is the period. Returns None when no period is stated.
    """
    patterns = (
        rf"survive (?:for )?(?:a period of )?{_COUNT}[\s-]+years?",
        rf"remain (?:in effect|confidential) for {_COUNT}[\s-]+years?",
        rf"for (?:a period of )?{_COUNT}[\s-]+years? (?:after|following)",
        rf"obligations? (?:shall )?continue for {_COUNT}[\s-]+years?",
    )
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return float(_count_value(match))
    return None


@dataclass(frozen=True)
class ConfidentialityIssue:
    """One thing about the confidentiality terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class ConfidentialityReport:
    """The confidentiality check over one contract.

    ``kind`` is "mutual" (both sides owe confidentiality), "one_way"
    (only one side does), "silent" (no confidentiality clause) or
    "unclear" (a confidentiality clause the check could not
    classify). ``duration_years`` is the survival period after
    termination or disclosure, or None when unstated.
    ``carveouts`` lists the exceptions the clause carries;
    ``return_or_destroy`` is whether the material must come back
    or be deleted when the contract ends.
    """

    kind: str = "silent"
    duration_years: float | None = None
    carveouts: tuple[str, ...] = ()
    return_or_destroy: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[ConfidentialityIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a confidentiality clause was found at all."""
        return self.kind != "silent"


def _is_confidentiality_topic(heading: str, body: str) -> bool:
    """Whether a clause is about confidentiality.

    A heading that names confidentiality or non-disclosure always
    counts. Otherwise the body must define confidential information
    or impose a duty to keep it confidential — a passing "the
    confidentiality of the pricing" in an unrelated clause does
    not count.
    """
    heading_lower = heading.lower()
    if re.search(r"confidential", heading_lower):
        return True
    if re.search(r"non[\s-]?disclosure", heading_lower):
        return True
    text = body.lower()
    return bool(
        re.search(r"confidential information", text)
        or re.search(
            r"keep (?:the )?(?:other party'?s )?(?:information )?confidential", text
        )
        or re.search(r"shall not disclose", text)
        or re.search(r"non[\s-]?disclosure", text)
    )


def _classify(heading: str, body: str) -> str:
    """Classify one confidentiality clause as mutual or one-way.

    "Mutual", "each party" or "both parties" is mutual. A single
    named receiving party with no mutual language is one-way.
    Anything else is unclear, not guessed.
    """
    text = f"{heading} {body}".lower()
    if re.search(r"\bmutual\b", text):
        return "mutual"
    if re.search(r"each party (?:shall )?keep", text):
        return "mutual"
    if re.search(r"both parties (?:shall )?keep", text):
        return "mutual"
    if re.search(r"receiving party", text):
        return "one_way"
    return "unclear"


def _carveouts(text: str) -> tuple[str, ...]:
    """The carve-outs the confidentiality clause carries."""
    lowered = text.lower()
    return tuple(
        name
        for name, patterns in _CARVEOUT_PATTERNS.items()
        if any(re.search(pattern, lowered) for pattern in patterns)
    )


def check_confidentiality(text: str) -> ConfidentialityReport:
    """Check the confidentiality terms of *text*.

    Confidentiality clauses are found by heading or body. Each is
    classified; mutual wins over one-way when a contract somehow
    states both. With no confidentiality clause the report is kind
    "silent" with no issues — many contracts leave confidentiality
    to a separate NDA.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_confidentiality_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return ConfidentialityReport(kind="silent")
    kinds = [_classify(heading, body) for _, heading, body in topic]
    if "mutual" in kinds:
        kind = "mutual"
    elif "one_way" in kinds:
        kind = "one_way"
    else:
        kind = "unclear"
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    duration = _parse_duration_years(joined)
    carveouts = _carveouts(joined)
    return_or_destroy = bool(
        any(re.search(p, joined, re.IGNORECASE) for p in _RETURN_PATTERNS)
    )
    ends_at_termination = bool(
        any(re.search(p, joined, re.IGNORECASE) for p in _END_PATTERNS)
    )
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[ConfidentialityIssue] = []
    if not carveouts:
        issues.append(
            ConfidentialityIssue(
                kind="no_carveouts",
                message=(
                    "This confidentiality clause has no carve-outs — "
                    "nothing excepts information that is already "
                    "public, was independently developed, or must be "
                    "disclosed by law. Taken literally, it forbids "
                    "the receiving party from using knowledge it "
                    "already had."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if ends_at_termination and duration is None:
        issues.append(
            ConfidentialityIssue(
                kind="no_survival",
                message=(
                    "The confidentiality obligations end when the "
                    "contract ends, with no survival period — the "
                    "day after termination either side may publish "
                    "the other's secrets."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if not return_or_destroy:
        issues.append(
            ConfidentialityIssue(
                kind="no_return_destroy",
                message=(
                    "Nothing says the receiving party must return or "
                    "destroy the confidential material when the "
                    "contract ends — copies can linger on laptops "
                    "and servers long after the work is done."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    return ConfidentialityReport(
        kind=kind,
        duration_years=duration,
        carveouts=carveouts,
        return_or_destroy=return_or_destroy,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def confidentiality_to_dict(report: ConfidentialityReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "duration_years": report.duration_years,
        "carveouts": list(report.carveouts),
        "return_or_destroy": report.return_or_destroy,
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


def render_confidentiality_json(report: ConfidentialityReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(confidentiality_to_dict(report), indent=2)


def render_confidentiality_markdown(
    report: ConfidentialityReport, source: str = ""
) -> str:
    """Render *report* as a Markdown confidentiality report."""
    lines = ["# Confidentiality", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "mutual": "Mutual confidentiality",
        "one_way": "One-way confidentiality",
        "silent": "No confidentiality clause",
        "unclear": "Confidentiality clause unclear",
    }
    lines.append(f"Confidentiality: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No confidentiality clause found — the contract leaves "
            "confidentiality to a separate NDA."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Confidentiality clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    duration = (
        f"{report.duration_years:g} years"
        if report.duration_years is not None
        else "Not stated"
    )
    lines.append(f"- **Survival period:** {duration}")
    carveouts = ", ".join(report.carveouts) if report.carveouts else "None stated"
    lines.append(f"- **Carve-outs:** {carveouts}")
    lines.append(
        "- **Return or destroy:** " + ("Yes" if report.return_or_destroy else "No")
    )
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
        lines.append("No confidentiality issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

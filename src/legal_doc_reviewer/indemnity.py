"""Indemnity check for a contract.

In a services contract the indemnity clause decides who pays when
a third party sues — and five things in that clause routinely trap
a reader:

* *One-sided indemnity* — only one party indemnifies the other,
  so one side carries the whole third-party risk while the other
  carries none.
* *Uncapped indemnity* — the indemnity is stated "without
  limitation" or "unlimited", so one third-party claim can cost
  far more than the whole contract is worth, whatever the
  liability cap says elsewhere.
* *No duty to defend* — the indemnifier must pay but need not
  defend the claim, so the indemnified party litigates alone and
  recovers its costs only afterwards, if at all.
* *No IP indemnity* — the indemnity covers third-party claims
  generally but never says infringement of intellectual property,
  so the claim a software or services contract is most likely to
  face — a third party saying the deliverables infringe its IP —
  is the one claim not covered.
* *No notice or cooperation* — the indemnified party need not
  tell the indemnifier about the claim or help defend it, so the
  indemnifier first hears about a claim it must pay for when the
  bill arrives.
* *Direction unstated* — the clause talks about an indemnifying
  party and an indemnified party but never says which side is
  which, so the parties discover the gap only when a claim
  arrives.

Four guards keep the check honest:

* *A mention is not an indemnity clause.* A clause counts only
  when its heading names indemnity or indemnification, or its
  body states an indemnity duty ("shall indemnify", "agrees to
  indemnify", "indemnify and hold harmless") — a passing "fees
  exclude any indemnity amounts" in a payment clause does not
  count.
* *IP cover only matters when third-party claims are covered.*
  A clause that indemnifies only against breach of the agreement
  is not flagged for missing IP cover — the gap matters when
  third-party claims are in scope, because that is when an IP
  infringement claim arrives.
* *A cap is reported as written.* Capped at the liability cap,
  capped at a fixed sum, explicitly uncapped, or unstated — the
  words in the clause decide, and an unstated cap is reported,
  not guessed. (An unstated cap is not flagged: many contracts
  leave the cap to the liability clause.)
* *Nothing is invented.* Direction, scope, cap, the duty to
  defend, notice and cooperation are reported exactly as written.
  A contract with no indemnity clause says so instead of
  guessing — silence is reported, not flagged, because many
  contracts simply leave indemnity to the background law.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "IndemnityIssue",
    "IndemnityReport",
    "check_indemnity",
    "indemnity_to_dict",
    "render_indemnity_json",
    "render_indemnity_markdown",
]

#: Who indemnifies whom — the provider (Beta / the vendor), the
#: client (Acme / the customer), or each other.
_PROVIDER_WORDS = r"(?:provider|beta|vendor|supplier|contractor|service provider)"
_CLIENT_WORDS = r"(?:client|acme|customer)"

#: Scope categories an indemnity can cover.
_SCOPE_PATTERNS = {
    "third_party": (
        r"third-part(?:y|ies) (?:claims?|actions?|proceedings?|demands?)",
        r"claims? (?:brought |made )?by (?:a |any )?third part",
        r"third-part(?:y|ies)\b",
    ),
    "ip_infringement": (
        r"infringement of (?:any )?(?:intellectual property|patent|copyright|trademark|trade secret)",
        r"intellectual property infringement",
        r"alleged infringement",
        r"infringe(?:ment|s|d)? (?:any )?(?:intellectual property|patent|copyright|trademark)",
    ),
    "breach": (
        r"breach of (?:this agreement|the agreement|its obligations|this contract)",
        r"breach of (?:any )?(?:warrant|represent|covenant)",
    ),
    "negligence": (
        r"negligence",
        r"wilful misconduct",
        r"willful misconduct",
    ),
}


def _parse_direction(text: str) -> str:
    """Who indemnifies whom, as written.

    "mutual" (each party indemnifies the other), "provider"
    (the provider indemnifies the client), "client" (the client
    indemnifies the provider), or "unclear" (the clause names an
    indemnifying party but never says which side it is).
    """
    lowered = text.lower()
    if re.search(
        r"each party (?:\(the \"indemnifying party\"\) )?shall indemnify",
        lowered,
    ):
        return "mutual"
    if re.search(r"mutual indemnif", lowered):
        return "mutual"
    if re.search(r"both parties shall indemnify", lowered):
        return "mutual"
    if re.search(
        rf"(?:the )?{_PROVIDER_WORDS} shall indemnify",
        lowered,
    ):
        return "provider"
    if re.search(
        rf"(?:the )?{_CLIENT_WORDS} shall indemnify",
        lowered,
    ):
        return "client"
    if re.search(
        rf"indemnify (?:and hold harmless )?(?:the )?{_CLIENT_WORDS}\b",
        lowered,
    ) and not re.search(
        rf"(?:the )?{_CLIENT_WORDS} shall indemnify",
        lowered,
    ):
        return "provider"
    if re.search(
        rf"indemnify (?:and hold harmless )?(?:the )?{_PROVIDER_WORDS}\b",
        lowered,
    ) and not re.search(
        rf"(?:the )?{_PROVIDER_WORDS} shall indemnify",
        lowered,
    ):
        return "client"
    return "unclear"


def _parse_scope(text: str) -> tuple[str, ...]:
    """The scope categories the indemnity covers, as written."""
    lowered = text.lower()
    found: list[str] = []
    for category, patterns in _SCOPE_PATTERNS.items():
        if any(re.search(pattern, lowered) for pattern in patterns):
            found.append(category)
    return tuple(found)


def _parse_cap(text: str) -> str:
    """The cap on the indemnity, as written.

    "liability_cap" (up to the liability cap), "fixed" (a stated
    sum), "uncapped" (without limitation / unlimited), or
    "unstated".
    """
    lowered = text.lower()
    if re.search(
        r"up to (?:the )?liability cap",
        lowered,
    ) or re.search(
        r"(?:subject to|limited to|shall not exceed) (?:the )?liability cap",
        lowered,
    ):
        return "liability_cap"
    if re.search(
        r"(?:shall not exceed|capped at|limited to) \$[\d,]+(?:\.\d{2})?",
        lowered,
    ):
        return "fixed"
    if re.search(r"without (?:any )?(?:limit|limitation|cap)", lowered):
        return "uncapped"
    if re.search(r"\bunlimited\b", lowered):
        return "uncapped"
    return "unstated"


def _has_defense_duty(text: str) -> bool:
    """Whether the indemnifier must defend the claim."""
    lowered = text.lower()
    return bool(
        re.search(r"(?:shall|must|will) (?:indemnify, )?defend\b", lowered)
        or re.search(r"duty to defend", lowered)
        or re.search(r"obligation to defend", lowered)
    )


def _has_notice(text: str) -> bool:
    """Whether the indemnified party must tell the indemnifier."""
    lowered = text.lower()
    return bool(
        re.search(r"promptly notify", lowered)
        or re.search(r"give (?:prompt )?notice", lowered)
        or re.search(r"notify .* of (?:any )?(?:claim|action|proceeding)", lowered)
        or re.search(r"notice of (?:any )?(?:claim|action|proceeding)", lowered)
    )


def _has_cooperation(text: str) -> bool:
    """Whether the indemnified party must help defend the claim."""
    lowered = text.lower()
    return bool(
        re.search(r"cooperat", lowered)
        or re.search(r"reasonable assistance", lowered)
        or re.search(r"assist(?:ance)? (?:in )?(?:the )?defen[cs]e", lowered)
    )


@dataclass(frozen=True)
class IndemnityIssue:
    """One thing about the indemnity terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class IndemnityReport:
    """The indemnity check over one contract.

    ``kind`` is "present" (an indemnity clause was found) or
    "silent" (no such clause — reported, not flagged).
    ``direction`` is "mutual", "provider", "client" or
    "unclear"; ``scope`` lists the covered categories
    ("third_party", "ip_infringement", "breach", "negligence");
    ``cap`` is "liability_cap", "fixed", "uncapped" or
    "unstated"; ``defense_duty``, ``notice_required`` and
    ``cooperation_required`` are whether the clause states them.
    """

    kind: str = "silent"
    direction: str = "unclear"
    scope: tuple[str, ...] = ()
    cap: str = "unstated"
    defense_duty: bool = False
    notice_required: bool = False
    cooperation_required: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[IndemnityIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether an indemnity clause was found at all."""
        return self.kind != "silent"


def _is_indemnity_topic(heading: str, body: str) -> bool:
    """Whether a clause is about indemnity.

    A heading that names indemnity or indemnification always
    counts. Otherwise the body must state an indemnity duty —
    a passing "fees exclude any indemnity amounts" in an
    unrelated clause does not count.
    """
    heading_lower = heading.lower()
    if re.search(r"indemnif", heading_lower):
        return True
    text = body.lower()
    return bool(
        re.search(r"shall indemnify", text)
        or re.search(r"agrees? to indemnify", text)
        or re.search(r"indemnify and hold harmless", text)
    )


def check_indemnity(text: str) -> IndemnityReport:
    """Check the indemnity terms of *text*.

    Indemnity clauses are found by heading or body. Direction,
    scope, cap, the duty to defend, notice and cooperation are
    taken from those clauses, in document order. With no
    indemnity clause the report is kind "silent" with no issues
    — many contracts simply leave indemnity to the background
    law.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_indemnity_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return IndemnityReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    direction = _parse_direction(joined)
    scope = _parse_scope(joined)
    cap = _parse_cap(joined)
    defense_duty = _has_defense_duty(joined)
    notice_required = _has_notice(joined)
    cooperation_required = _has_cooperation(joined)
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[IndemnityIssue] = []
    if direction == "unclear":
        issues.append(
            IndemnityIssue(
                kind="direction_unclear",
                message=(
                    "This contract talks about an indemnifying "
                    "party and an indemnified party but never says "
                    "which side is which — the parties discover "
                    "the gap only when a claim arrives."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if direction in ("provider", "client"):
        one_sided = "provider" if direction == "provider" else "client"
        other = "client" if direction == "provider" else "provider"
        issues.append(
            IndemnityIssue(
                kind="one_sided_indemnity",
                message=(
                    f"Only the {one_sided} indemnifies the {other}, "
                    "so one side carries the whole third-party "
                    "risk while the other carries none."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if cap == "uncapped":
        issues.append(
            IndemnityIssue(
                kind="uncapped_indemnity",
                message=(
                    "The indemnity is stated without limitation, "
                    "so one third-party claim can cost far more "
                    "than the whole contract is worth, whatever "
                    "the liability cap says elsewhere."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if not defense_duty:
        issues.append(
            IndemnityIssue(
                kind="no_defense_duty",
                message=(
                    "The indemnifier must pay but need not defend "
                    "the claim, so the indemnified party litigates "
                    "alone and recovers its costs only afterwards, "
                    "if at all."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if "third_party" in scope and "ip_infringement" not in scope:
        issues.append(
            IndemnityIssue(
                kind="no_ip_indemnity",
                message=(
                    "The indemnity covers third-party claims but "
                    "never says infringement of intellectual "
                    "property, so the claim a services contract "
                    "is most likely to face — a third party saying "
                    "the deliverables infringe its IP — is the "
                    "one claim not covered."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if not notice_required and not cooperation_required:
        issues.append(
            IndemnityIssue(
                kind="no_notice_cooperation",
                message=(
                    "The indemnified party need not tell the "
                    "indemnifier about the claim or help defend "
                    "it, so the indemnifier first hears about a "
                    "claim it must pay for when the bill arrives."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    return IndemnityReport(
        kind="present",
        direction=direction,
        scope=scope,
        cap=cap,
        defense_duty=defense_duty,
        notice_required=notice_required,
        cooperation_required=cooperation_required,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def indemnity_to_dict(report: IndemnityReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "direction": report.direction,
        "scope": list(report.scope),
        "cap": report.cap,
        "defense_duty": report.defense_duty,
        "notice_required": report.notice_required,
        "cooperation_required": report.cooperation_required,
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


def render_indemnity_json(report: IndemnityReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(indemnity_to_dict(report), indent=2)


def render_indemnity_markdown(report: IndemnityReport, source: str = "") -> str:
    """Render *report* as a Markdown indemnity report."""
    lines = ["# Indemnity", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Indemnity clause present",
        "silent": "No indemnity clause",
    }
    lines.append(
        f"Indemnity: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No indemnity clause found — the contract leaves "
            "indemnity to the background law."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Indemnity clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    direction = {
        "mutual": "Mutual (each party indemnifies the other)",
        "provider": "One-way (provider indemnifies the client)",
        "client": "One-way (client indemnifies the provider)",
        "unclear": "Not stated",
    }.get(report.direction, report.direction)
    lines.append(f"- **Direction:** {direction}")
    scope_labels = {
        "third_party": "Third-party claims",
        "ip_infringement": "IP infringement",
        "breach": "Breach of the agreement",
        "negligence": "Negligence or wilful misconduct",
    }
    scope = (
        ", ".join(scope_labels.get(item, item) for item in report.scope)
        or "None stated"
    )
    lines.append(f"- **Scope:** {scope}")
    cap = {
        "liability_cap": "Capped at the liability cap",
        "fixed": "Capped at a fixed sum",
        "uncapped": "Uncapped",
        "unstated": "Not stated",
    }.get(report.cap, report.cap)
    lines.append(f"- **Cap:** {cap}")
    lines.append(
        "- **Duty to defend:** " + ("Yes" if report.defense_duty else "No")
    )
    lines.append(
        "- **Notice required:** " + ("Yes" if report.notice_required else "No")
    )
    lines.append(
        "- **Cooperation required:** "
        + ("Yes" if report.cooperation_required else "No")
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
        lines.append("No indemnity issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

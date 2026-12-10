"""Intellectual property check for a contract.

In a services contract the IP clause decides who owns what was
built — and five things in that clause routinely trap a reader:

* *Ownership unstated* — the clause talks about intellectual
  property but never says who owns the work product, so the
  parties discover the gap only when one of them tries to reuse
  it, sell it, or stop the other using it.
* *Provider keeps the work product* — the provider retains all
  right, title and interest in the deliverables the client paid
  to have built, and the client gets only a licence. The client
  paid for a product and received a permission slip.
* *No licence at all* — the provider retains ownership and
  grants no licence, so the client paid for deliverables it
  cannot legally use.
* *No background-IP carve-out* — the provider assigns all IP to
  the client with no carve-out for its pre-existing tools,
  libraries and know-how, so it can no longer reuse its own
  toolkit on the next job.
* *A licence that cannot be adapted or does not survive* — the
  licence gives no right to modify or adapt the deliverables,
  or it ends when the agreement ends, so the client cannot
  maintain what it paid for or keep using it after the
  relationship ends.

Four guards keep the check honest:

* *A mention is not an IP clause.* A clause counts only when
  its heading names intellectual property, ownership, work
  product or licensing, or its body states who owns the work
  product or grants a licence ("all right, title and interest",
  "hereby assigns", "grants a licence") — a passing "the
  Services may involve intellectual property belonging to third
  parties" in an unrelated clause does not count.
* *Licence questions only matter when the provider keeps the
  work.* When the client owns the deliverables, the licence
  scope is moot — the client does not need permission to use
  what it owns — so licence issues are never raised for
  client-owned work.
* *Ownership is reported as written.* Client, provider, joint
  or unstated — the words in the clause decide, and an unstated
  ownership is reported, not guessed.
* *Nothing is invented.* The licence exclusivity, duration,
  sublicence and modification rights are reported exactly as
  written. A contract with no IP clause says so instead of
  guessing — silence is reported, not flagged, because many
  contracts simply leave IP to the background law.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "IpIssue",
    "IpReport",
    "check_ip",
    "ip_to_dict",
    "render_ip_json",
    "render_ip_markdown",
]

#: Licence grants — the client's only route to use the work when
#: the provider keeps ownership.
_LICENCE_PATTERNS = (
    r"grants? (?:the )?client (?:a|an|a non-exclusive|a perpetual)[^.;]*licen[cs]e",
    r"licen[cs]e (?:is )?(?:hereby )?granted to (?:the )?client",
    r"client (?:is )?(?:hereby )?granted (?:a )?(?:non-exclusive |exclusive )?licen[cs]e",
)


def _parse_ownership(text: str) -> str:
    """Who owns the work product, as written.

    "All right, title and interest in the Deliverables shall vest
    in the Client", "the Deliverables are works made for hire",
    "Provider retains all right, title and interest", "jointly
    owned" — the words decide. Anything else is unstated, not
    guessed.
    """
    lowered = text.lower()
    if re.search(r"jointly owned|owned jointly|joint ownership", lowered):
        return "joint"
    if re.search(
        r"all right, title and interest in (?:the )?(?:work product|deliverables)"
        r"[^.;]{0,80}vest in (?:the )?client",
        lowered,
    ):
        return "client"
    if re.search(
        r"hereby assigns? (?:all right, title and interest in )?"
        r"(?:the )?(?:work product|deliverables)[^.;]{0,80}to (?:the )?client",
        lowered,
    ):
        return "client"
    if re.search(
        r"(?:work product|deliverables) (?:are|shall be|is) (?:the )?"
        r"(?:sole )?(?:property|owned)[^.;]{0,40}(?:of|by) (?:the )?client",
        lowered,
    ):
        return "client"
    if re.search(r"works? made for hire", lowered):
        return "client"
    if re.search(
        r"client retains all right, title and interest",
        lowered,
    ):
        return "client"
    if re.search(
        r"retains all right, title and interest",
        lowered,
    ):
        return "provider"
    if re.search(
        r"all (?:right, title and interest in )?(?:intellectual property in )?"
        r"(?:the )?(?:work product|deliverables)[^.;]{0,80}"
        r"(?:remains?|shall remain) (?:the )?(?:sole )?property of (?:the )?client",
        lowered,
    ):
        return "client"
    if re.search(
        r"all (?:right, title and interest in )?(?:intellectual property in )?"
        r"(?:the )?(?:work product|deliverables)[^.;]{0,80}"
        r"(?:remains?|shall remain) (?:the )?(?:sole )?property of",
        lowered,
    ):
        return "provider"
    if re.search(
        r"(?:work product|deliverables) (?:are|shall be|is) (?:the )?"
        r"(?:sole )?(?:property|owned)[^.;]{0,40}(?:of|by) (?:the )?provider",
        lowered,
    ):
        return "provider"
    return "unstated"


def _parse_licence(text: str) -> str:
    """The licence granted to the client, if one is granted.

    "Exclusive", "non-exclusive", "granted" (a licence is granted
    but its exclusivity is not stated), "none" (no licence is
    granted at all), or "not_applicable" (no licence question —
    the client owns the work, or no IP clause was found).
    """
    lowered = text.lower()
    if not any(re.search(p, lowered) for p in _LICENCE_PATTERNS):
        return "none"
    if re.search(r"non-exclusive[^.;]{0,40}licen[cs]e", lowered):
        return "non-exclusive"
    if re.search(r"exclusive[^.;]{0,40}licen[cs]e", lowered):
        return "exclusive"
    return "granted"


def _licence_perpetual(text: str) -> bool:
    """Whether the licence is perpetual."""
    return bool(re.search(r"perpetual[^.;]{0,40}licen[cs]e", text.lower()))


def _licence_sublicensable(text: str) -> bool:
    """Whether the licence may be sublicensed."""
    lowered = text.lower()
    return bool(
        re.search(r"sublicens", lowered)
        and not re.search(r"without (?:the )?right to sublicens", lowered)
    )


def _licence_modify(text: str) -> bool:
    """Whether the licence lets the client modify or adapt the work."""
    lowered = text.lower()
    return bool(
        re.search(r"\bmodify\b", lowered)
        or re.search(r"\badapt\b", lowered)
        or re.search(r"derivative works?", lowered)
    )


def _licence_survives(text: str) -> bool:
    """Whether the licence survives termination."""
    lowered = text.lower()
    return bool(
        re.search(r"licen[cs]e[^.;]{0,60}survive[sd]? (?:termination|expir)", lowered)
        or re.search(r"survive[sd]? termination", lowered)
    )


def _licence_term_limited(text: str) -> bool:
    """Whether the licence is limited to the term of the agreement."""
    lowered = text.lower()
    return bool(
        re.search(r"licen[cs]e[^.;]{0,60}(?:for|during) the term", lowered)
        or re.search(
            r"licen[cs]e[^.;]{0,60}terminates? (?:on|upon) termination", lowered
        )
    )


def _background_ip_carveout(text: str) -> bool:
    """Whether the provider's pre-existing IP is carved out.

    "Pre-existing intellectual property", "background IP",
    "Provider's pre-existing materials remain the sole property
    of Provider" — the provider keeps its own toolkit.
    """
    lowered = text.lower()
    return bool(
        re.search(r"pre-existing (?:intellectual property|materials|tools)", lowered)
        or re.search(r"background (?:intellectual property|ip)\b", lowered)
        or re.search(
            r"provider'?s (?:pre-existing )?(?:materials|tools|know-how)"
            r"[^.;]{0,60}remain (?:the )?(?:sole )?property of (?:the )?provider",
            lowered,
        )
    )


@dataclass(frozen=True)
class IpIssue:
    """One thing about the IP terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class IpReport:
    """The IP check over one contract.

    ``kind`` is "present" (an IP clause was found) or "silent"
    (no such clause — reported, not flagged). ``ownership`` is
    "client", "provider", "joint" or "unstated"; ``licence`` is
    "exclusive", "non-exclusive", "granted", "none" or
    "not_applicable"; the licence booleans describe a licence
    that was granted; ``background_ip_carveout`` is whether the
    provider's pre-existing IP is carved out of any assignment.
    """

    kind: str = "silent"
    ownership: str = "unstated"
    licence: str = "not_applicable"
    licence_perpetual: bool = False
    licence_sublicensable: bool = False
    licence_modify: bool = False
    background_ip_carveout: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[IpIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether an IP clause was found at all."""
        return self.kind != "silent"


def _is_ip_topic(heading: str, body: str) -> bool:
    """Whether a clause is about intellectual property.

    A heading that names intellectual property, ownership, work
    product or licensing always counts. Otherwise the body must
    state who owns the work product or grant a licence — a
    passing "the Services may involve intellectual property
    belonging to third parties" in an unrelated clause does not
    count.
    """
    heading_lower = heading.lower()
    if re.search(r"intellectual property", heading_lower):
        return True
    if re.search(r"\bownership\b", heading_lower):
        return True
    if re.search(r"work product", heading_lower):
        return True
    if re.search(r"licen[cs]e", heading_lower):
        return True
    if re.search(r"proprietary rights", heading_lower):
        return True
    text = body.lower()
    return bool(
        re.search(r"all right, title and interest", text)
        or re.search(r"hereby assigns?", text)
        or re.search(r"works? made for hire", text)
        or re.search(r"grants? (?:the )?client (?:a|an)[^.;]{0,40}licen[cs]e", text)
        or re.search(r"licen[cs]e (?:is )?(?:hereby )?granted", text)
        or re.search(
            r"(?:work product|deliverables) (?:are|shall be|is) (?:the )?"
            r"(?:sole )?(?:property|owned)",
            text,
        )
    )


def check_ip(text: str) -> IpReport:
    """Check the intellectual property terms of *text*.

    IP clauses are found by heading or body. Ownership, the
    licence and the background-IP carve-out are taken from those
    clauses, in document order. With no IP clause the report is
    kind "silent" with no issues — many contracts simply leave
    IP to the background law.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_ip_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return IpReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    ownership = _parse_ownership(joined)
    if ownership in ("client", "joint"):
        licence = "not_applicable"
    else:
        licence = _parse_licence(joined)
    perpetual = (
        _licence_perpetual(joined)
        if licence not in ("none", "not_applicable")
        else False
    )
    sublicensable = (
        _licence_sublicensable(joined)
        if licence not in ("none", "not_applicable")
        else False
    )
    modify = (
        _licence_modify(joined) if licence not in ("none", "not_applicable") else False
    )
    survives = _licence_survives(joined)
    term_limited = _licence_term_limited(joined)
    carveout = _background_ip_carveout(joined)
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[IpIssue] = []
    if ownership == "unstated":
        issues.append(
            IpIssue(
                kind="ownership_unclear",
                message=(
                    "This contract talks about intellectual "
                    "property but never says who owns the work "
                    "product — the parties discover the gap only "
                    "when one of them tries to reuse it, sell it, "
                    "or stop the other using it."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if ownership == "provider":
        issues.append(
            IpIssue(
                kind="provider_retains_work_product",
                message=(
                    "The provider keeps ownership of the "
                    "deliverables the client paid to have built — "
                    "the client paid for a product and received a "
                    "permission slip."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
        if licence == "none":
            issues.append(
                IpIssue(
                    kind="no_licence_to_use",
                    message=(
                        "The provider keeps ownership of the "
                        "deliverables and grants no licence, so the "
                        "client paid for work it cannot legally use."
                    ),
                    clause_index=first_index,
                    clause_heading=first_heading,
                )
            )
        else:
            if not modify:
                issues.append(
                    IpIssue(
                        kind="licence_no_modify",
                        message=(
                            "The licence gives the client no right "
                            "to modify or adapt the deliverables, so "
                            "the client cannot maintain what it paid "
                            "for."
                        ),
                        clause_index=first_index,
                        clause_heading=first_heading,
                    )
                )
            if term_limited and not perpetual and not survives:
                issues.append(
                    IpIssue(
                        kind="licence_ends_at_termination",
                        message=(
                            "The licence ends when the agreement "
                            "ends, so the client cannot keep using "
                            "the deliverables after the relationship "
                            "ends."
                        ),
                        clause_index=first_index,
                        clause_heading=first_heading,
                    )
                )
    if ownership == "client" and not carveout:
        issues.append(
            IpIssue(
                kind="no_background_ip_carveout",
                message=(
                    "All intellectual property is assigned to the "
                    "client with no carve-out for the provider's "
                    "pre-existing tools, libraries and know-how, "
                    "so the provider can no longer reuse its own "
                    "toolkit on the next job."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    return IpReport(
        kind="present",
        ownership=ownership,
        licence=licence,
        licence_perpetual=perpetual,
        licence_sublicensable=sublicensable,
        licence_modify=modify,
        background_ip_carveout=carveout,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def ip_to_dict(report: IpReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "ownership": report.ownership,
        "licence": report.licence,
        "licence_perpetual": report.licence_perpetual,
        "licence_sublicensable": report.licence_sublicensable,
        "licence_modify": report.licence_modify,
        "background_ip_carveout": report.background_ip_carveout,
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


def render_ip_json(report: IpReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(ip_to_dict(report), indent=2)


def render_ip_markdown(report: IpReport, source: str = "") -> str:
    """Render *report* as a Markdown IP report."""
    lines = ["# Intellectual Property", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "IP clause present",
        "silent": "No IP clause",
    }
    lines.append(
        f"Intellectual property: **{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No intellectual property clause found — the contract "
            "leaves IP to the background law."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "IP clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    ownership = {
        "client": "Client",
        "provider": "Provider",
        "joint": "Joint",
        "unstated": "Not stated",
    }.get(report.ownership, report.ownership)
    lines.append(f"- **Ownership of work product:** {ownership}")
    licence = {
        "exclusive": "Exclusive",
        "non-exclusive": "Non-exclusive",
        "granted": "Granted (exclusivity not stated)",
        "none": "None granted",
        "not_applicable": "Not applicable (client owns the work)",
    }.get(report.licence, report.licence)
    lines.append(f"- **Licence to client:** {licence}")
    if report.licence not in ("none", "not_applicable"):
        lines.append(
            "- **Licence perpetual:** " + ("Yes" if report.licence_perpetual else "No")
        )
        lines.append(
            "- **Licence sublicensable:** "
            + ("Yes" if report.licence_sublicensable else "No")
        )
        lines.append(
            "- **Licence allows modification:** "
            + ("Yes" if report.licence_modify else "No")
        )
    lines.append(
        "- **Background IP carved out:** "
        + ("Yes" if report.background_ip_carveout else "No")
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
        lines.append("No intellectual property issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

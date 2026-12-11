"""Notices check for a contract.

Every deadline in a contract — termination, renewal opt-out,
cure, breach — runs from a notice, so the notices clause is
the clock the rest of the contract reads. Nine things in that
clause routinely trap a reader:

* *Oral notices allowed* — a notice may be given orally, so
  the most important message in the contract leaves no record
  and its date is whatever each side later claims.
* *No writing requirement* — nothing says a notice must be
  in writing, so an oral notice is arguably effective.
* *No delivery methods* — the clause says notices must be
  given but never says how, so no method is clearly valid.
* *No notice addresses* — no address (or place the addresses
  are set out) is stated, so a notice has nowhere certain
  to go.
* *No deemed receipt* — nothing says when a notice counts
  as received, so every notice period's start date is open
  to argument.
* *Deemed received when sent* — a notice counts the moment
  it is sent, whether or not it ever arrives, so a period
  can expire before the recipient knows it started.
* *Email without confirmation* — email is a permitted method
  but nothing requires confirmation of receipt (or states an
  email receipt rule), so a spam-filtered termination notice
  still counts.
* *Email not valid* — the clause expressly rules email out,
  so the method everyone actually uses is the one that does
  not count.
* *No address-change mechanism* — the addresses are stated
  but nothing says how a party updates its address, so
  notices keep going to an office the party left years ago.
* *Fax only* — the only permitted method is fax, a channel
  neither party may still operate.

Guards keep the check honest:

* *A mention is not a notices clause.* A clause counts only
  when its heading names notices, or its body governs notices
  generally ("all notices under this agreement …", "a notice
  is deemed received …"). "Either party may terminate on 90
  days' written notice" is a termination clause, not this one,
  and neither is a lone direction inside another clause
  ("notices under this agreement shall be sent to the London
  office") — that states a destination, not the notices terms.
* *Negations are read as negations.* "Notice by email shall
  not be valid" does not list email as a method, and "oral
  notices are not effective" does not allow oral notices.
* *Nothing is invented.* Writing, methods, addresses, deemed
  receipt, email confirmation and the address-change mechanism
  are reported exactly as written. A contract with no notices
  clause says so instead of guessing — silence is reported,
  not flagged.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "NoticesIssue",
    "NoticesReport",
    "check_notices",
    "notices_to_dict",
    "render_notices_json",
    "render_notices_markdown",
]

#: Delivery methods a notices clause can permit.
_METHOD_PATTERNS = {
    "personal_delivery": (
        r"delivered personally",
        r"personal delivery",
        r"hand[- ]deliver\w*",
        r"delivered by hand",
    ),
    "courier": (
        r"\bcourier\b",
        r"overnight (?:delivery|carrier)",
        r"reputable carrier",
    ),
    "registered_mail": (
        r"registered (?:mail|post)",
        r"certified mail",
        r"recorded delivery",
        r"special delivery",
    ),
    "post": (
        r"prepaid (?:post|mail)",
        r"first[- ]class (?:post|mail)",
        r"\bby post\b",
        r"\bby mail\b",
    ),
    "email": (r"\be-?mail\b",),
    "fax": (r"\bfax\b", r"facsimile"),
    "portal": (
        r"(?:online|client|customer) portal",
        r"via the platform",
    ),
}


def _email_excluded(text: str) -> bool:
    """Whether the clause expressly rules email notices out."""
    lowered = text.lower()
    return bool(
        re.search(
            r"e-?mail[^.]*\b(?:shall not|will not|is not|are not"
            r"|not be|never)\b[^.]*\b(?:valid|effective|permitted)\b",
            lowered,
        )
        or re.search(
            r"\bnot\b[^.]*\bby e-?mail\b",
            lowered,
        )
    )


def _parse_methods(text: str) -> tuple[str, ...]:
    """The delivery methods permitted, as written.

    Email is dropped when the clause expressly excludes it —
    a negation is not a permission.
    """
    lowered = text.lower()
    found: list[str] = []
    for method, patterns in _METHOD_PATTERNS.items():
        if any(re.search(pattern, lowered) for pattern in patterns):
            found.append(method)
    if "email" in found and _email_excluded(text):
        found.remove("email")
    return tuple(found)


def _writing_required(text: str) -> bool:
    lowered = text.lower()
    return bool(
        re.search(
            r"notices?[^.]*\b(?:must|shall|will) be in writing\b",
            lowered,
        )
        or re.search(r"\bin writing\b[^.]*\bnotices?\b", lowered)
        or re.search(r"written notice[^.]*\b(?:only|required)\b", lowered)
    )


def _oral_allowed(text: str) -> bool:
    lowered = text.lower()
    if re.search(
        r"\b(?:oral|verbal)\b[^.]*\b(?:not|never)\b[^.]*"
        r"\b(?:valid|effective|permitted)\b",
        lowered,
    ):
        return False
    return bool(
        re.search(
            r"\b(?:may|can) be given (?:orally|verbally)\b",
            lowered,
        )
        or re.search(r"\boral notice", lowered)
    )


def _addresses_stated(text: str) -> bool:
    lowered = text.lower()
    return bool(
        re.search(
            r"notice address|address(?:es)? (?:set out|stated|specified"
            r"|given|below|above|in (?:the|this))",
            lowered,
        )
        or re.search(r"\battn[:.]|\battention of\b", lowered)
        or re.search(r"sent to the address", lowered)
    )


def _deemed_receipt(text: str) -> bool:
    lowered = text.lower()
    return bool(
        re.search(r"deemed (?:to have been |to be )?received", lowered)
        or re.search(r"deemed (?:served|given|delivered)", lowered)
        or re.search(
            r"notice[^.]*\b(?:takes effect|is effective) "
            r"(?:on|when|upon)\b",
            lowered,
        )
    )


def _deemed_on_sending(text: str) -> bool:
    lowered = text.lower()
    return bool(
        re.search(
            r"deemed (?:to have been |to be )?received "
            r"(?:when|on|upon) (?:it is )?(?:sent|dispatch\w*|posting)",
            lowered,
        )
        or re.search(
            r"whether or not[^.]*actually received",
            lowered,
        )
    )


def _email_confirmation(text: str) -> bool:
    """Whether email receipt is pinned down.

    A confirmation-of-receipt requirement, a read receipt, or
    a stated email deemed-receipt rule all count — what matters
    is that an email notice's arrival is not left to chance.
    """
    lowered = text.lower()
    return bool(
        re.search(
            r"e-?mail[^.]*confirmation of receipt",
            lowered,
        )
        or re.search(
            r"confirmation of receipt[^.]*e-?mail",
            lowered,
        )
        or re.search(r"\bread receipt\b", lowered)
        or re.search(
            r"deemed received[^.]*e-?mail",
            lowered,
        )
        or re.search(
            r"e-?mail[^.]*deemed received",
            lowered,
        )
    )


def _address_change(text: str) -> bool:
    lowered = text.lower()
    return bool(
        re.search(
            r"(?:change|update|notify)[^.]*"
            r"(?:notice address|address for notices|its address)",
            lowered,
        )
        or re.search(
            r"address[^.]*\bmay be changed\b",
            lowered,
        )
    )


@dataclass(frozen=True)
class NoticesIssue:
    """One thing about the notices terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class NoticesReport:
    """The notices check over one contract.

    ``kind`` is "present" or "silent" (no notices clause —
    reported, not flagged). ``methods`` lists the delivery
    methods permitted; the booleans record the writing
    requirement, stated addresses, deemed receipt, email
    confirmation and the address-change mechanism, as written.
    """

    kind: str = "silent"
    writing_required: bool = False
    oral_allowed: bool = False
    methods: tuple[str, ...] = ()
    addresses_stated: bool = False
    deemed_receipt: bool = False
    deemed_on_sending: bool = False
    email_confirmation: bool = False
    email_excluded: bool = False
    address_change: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[NoticesIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a notices clause was found at all."""
        return self.kind != "silent"


def _is_notices_topic(heading: str, body: str) -> bool:
    """Whether a clause is the notices clause.

    A heading that names notices always counts. Otherwise the
    body must govern notices generally — "all notices", a
    writing requirement, a deemed-receipt rule, a notice
    address. A termination clause that merely sets a notice
    period ("terminate on 90 days' written notice") does not
    count, and neither does a lone direction inside another
    clause ("notices under this agreement shall be sent to
    the London office").
    """
    if re.search(r"\bnotices?\b", heading.lower()):
        return True
    text = body.lower()
    return bool(
        re.search(r"\ball notices\b", text)
        or re.search(r"deemed (?:to have been |to be )?received", text)
        or re.search(r"\bnotice address\b", text)
        or re.search(
            r"\bnotices? (?:must|shall|will) be in writing\b",
            text,
        )
    )


def check_notices(text: str) -> NoticesReport:
    """Check the notices terms of *text*.

    Notices clauses are found by heading or body. Writing,
    methods, addresses, deemed receipt, email confirmation and
    the address-change mechanism are taken from those clauses,
    in document order. With no such clause the report is kind
    "silent" with no issues.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_notices_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return NoticesReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    writing = _writing_required(joined)
    oral = _oral_allowed(joined)
    methods = _parse_methods(joined)
    addresses = _addresses_stated(joined)
    deemed = _deemed_receipt(joined)
    on_sending = _deemed_on_sending(joined)
    email_conf = _email_confirmation(joined)
    email_excluded = _email_excluded(joined)
    address_change = _address_change(joined)
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[NoticesIssue] = []

    def issue(kind: str, message: str) -> None:
        issues.append(
            NoticesIssue(
                kind=kind,
                message=message,
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )

    if oral:
        issue(
            "oral_notices_allowed",
            "A notice may be given orally, so the most "
            "important message in the contract leaves no "
            "record and its date is whatever each side "
            "later claims.",
        )
    elif not writing:
        issue(
            "no_writing_requirement",
            "Nothing says a notice must be in writing, so "
            "an oral notice is arguably effective.",
        )
    if not methods:
        issue(
            "no_delivery_methods",
            "No delivery method is named, so no way of "
            "giving a notice is clearly valid.",
        )
    elif methods == ("fax",):
        issue(
            "fax_only",
            "Fax is the only permitted delivery method, a "
            "channel neither party may still operate.",
        )
    if not addresses:
        issue(
            "no_notice_addresses",
            "No notice address (or place the addresses are "
            "set out) is stated, so a notice has nowhere "
            "certain to go.",
        )
    if on_sending:
        issue(
            "deemed_on_sending",
            "A notice is deemed received when sent, whether "
            "or not it ever arrives, so a notice period can "
            "expire before the recipient knows it started.",
        )
    elif not deemed:
        issue(
            "no_deemed_receipt",
            "Nothing says when a notice counts as received, "
            "so every notice period's start date is open "
            "to argument.",
        )
    if email_excluded:
        issue(
            "email_not_valid",
            "The clause expressly rules email notices out, "
            "so the method everyone actually uses is the "
            "one that does not count.",
        )
    elif "email" in methods and not email_conf:
        issue(
            "email_without_confirmation",
            "Email is a permitted method but nothing "
            "requires confirmation of receipt or states an "
            "email receipt rule, so a spam-filtered notice "
            "still counts.",
        )
    if addresses and not address_change:
        issue(
            "no_address_change",
            "Notice addresses are stated but nothing says "
            "how a party updates its address, so notices "
            "keep going to an office the party may have left.",
        )
    return NoticesReport(
        kind="present",
        writing_required=writing,
        oral_allowed=oral,
        methods=methods,
        addresses_stated=addresses,
        deemed_receipt=deemed,
        deemed_on_sending=on_sending,
        email_confirmation=email_conf,
        email_excluded=email_excluded,
        address_change=address_change,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def notices_to_dict(report: NoticesReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "writing_required": report.writing_required,
        "oral_allowed": report.oral_allowed,
        "methods": list(report.methods),
        "addresses_stated": report.addresses_stated,
        "deemed_receipt": report.deemed_receipt,
        "deemed_on_sending": report.deemed_on_sending,
        "email_confirmation": report.email_confirmation,
        "email_excluded": report.email_excluded,
        "address_change": report.address_change,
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


def render_notices_json(report: NoticesReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(notices_to_dict(report), indent=2)


_METHOD_LABELS = {
    "personal_delivery": "Personal delivery",
    "courier": "Courier",
    "registered_mail": "Registered mail",
    "post": "Post",
    "email": "Email",
    "fax": "Fax",
    "portal": "Portal",
}


def render_notices_markdown(
    report: NoticesReport, source: str = ""
) -> str:
    """Render *report* as a Markdown notices report."""
    lines = ["# Notices", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Notices clause present",
        "silent": "No notices clause",
    }
    lines.append(f"Notices: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No notices clause found — the contract does "
            "not say how notices under it must be given."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Notices clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    lines.append(
        "- **Must be in writing:** "
        + ("Yes" if report.writing_required else "No")
    )
    lines.append(
        "- **Oral notices allowed:** "
        + ("Yes" if report.oral_allowed else "No")
    )
    methods = (
        ", ".join(_METHOD_LABELS.get(item, item) for item in report.methods)
        or "None named"
    )
    lines.append(f"- **Delivery methods:** {methods}")
    lines.append(
        "- **Notice addresses stated:** "
        + ("Yes" if report.addresses_stated else "No")
    )
    lines.append(
        "- **Deemed receipt rule:** "
        + ("Yes" if report.deemed_receipt else "No")
    )
    lines.append(
        "- **Deemed received when sent:** "
        + ("Yes" if report.deemed_on_sending else "No")
    )
    lines.append(
        "- **Email confirmation:** "
        + ("Yes" if report.email_confirmation else "No")
    )
    lines.append(
        "- **Email notices excluded:** "
        + ("Yes" if report.email_excluded else "No")
    )
    lines.append(
        "- **Address-change mechanism:** "
        + ("Yes" if report.address_change else "No")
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
        lines.append("No notices issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

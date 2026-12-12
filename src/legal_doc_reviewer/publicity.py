"""Publicity check for a contract.

A publicity (use of name and logo) clause decides whether
the provider may trade on the customer's name — and the
details routinely turn a signature into a permanent,
uncontrollable endorsement:

* *Use without consent* — the provider may use the
  customer's name or logo in marketing without asking.
* *Consent requirement unstated* — the clause grants or
  discusses publicity use but never says consent is
  needed, so the default is whatever the provider does.
* *No prior approval of materials* — consent is general,
  with no right to approve the actual words, quote or
  logo placement before they are published.
* *Deemed consent* — signing the agreement, or merely
  using the services, is treated as consent to publicity.
* *Deemed approval* — silence is treated as approval of
  proposed materials, so a missed email publishes them.
* *No revocation right* — consent, once given, can never
  be withdrawn, however the relationship turns out.
* *No removal duty* — nothing obliges the provider to
  stop the use or take the name and logo down when
  consent is withdrawn or the agreement ends.
* *Slow removal* — removal is promised, but over a
  period longer than thirty days, so the customer's name
  stays up long after it asked for it to come down.
* *Use survives termination* — the provider may keep
  using the customer's name or logo after the agreement
  ends, or in perpetuity.
* *Endorsement implied* — the provider may state or
  imply that the customer endorses it, or publish a
  testimonial or quote attributed to the customer.
* *One-sided publicity* — the customer is flatly barred
  from using the provider's name while the provider has
  a route to use the customer's.
* *Disclosure of the deal* — the provider may disclose
  the existence or terms of the agreement in its
  publicity, whatever the confidentiality clause says.

Guards keep the check honest:

* *A mention of a name is not a publicity clause.* A
  clause counts only when its heading names publicity,
  marketing, press or use of name/logo, or a sentence
  ties publicity, a press release, marketing materials,
  a customer list, a case study or promotional use to
  the parties. A name on an invoice, "publicly available
  information" in a confidentiality carve-out, and a logo
  licence solely to provide the services do not count.
* *Negations read as negations.* "Neither party shall
  state or imply endorsement" is a safeguard, not an
  endorsement grant; "shall not use without consent" is
  a consent requirement, not use without consent.
* *Nothing is invented.* The permission, the covered
  uses and the removal period are reported exactly as
  written. A contract with no publicity clause says so
  instead of guessing — silence is reported, not flagged.
  An outright prohibition of publicity use carries no
  safeguard issues: there is nothing to approve, revoke
  or remove.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "PublicityIssue",
    "PublicityReport",
    "check_publicity",
    "publicity_to_dict",
    "render_publicity_json",
    "render_publicity_markdown",
]

_NUMBER_WORDS = {
    "three": 3,
    "five": 5,
    "seven": 7,
    "ten": 10,
    "fourteen": 14,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    "forty-five": 45,
    "sixty": 60,
    "ninety": 90,
}

_NUMBER = (
    r"(?:\d+|three|five|seven|ten|fourteen|fifteen"
    r"|twenty|thirty|forty-five|sixty|ninety)(?:\s*\(\d+\))?"
)

_COVERED_USES = (
    ("marketing materials", r"marketing materials"),
    ("press releases", r"press releases?"),
    ("public announcements", r"public announcements?"),
    ("customer lists", r"customer lists?|client lists?"),
    ("case studies", r"case stud(?:y|ies)"),
    ("website", r"\bwebsite\b"),
    ("name", r"\bname\b"),
    ("logo", r"\blogos?\b"),
    ("trademarks", r"\btrademarks?\b|\btrade marks?\b"),
)


def _number_value(raw: str) -> int:
    digits = re.search(r"\((\d+)\)", raw)
    if digits:
        return int(digits.group(1))
    if raw.isdigit():
        return int(raw)
    return _NUMBER_WORDS[raw.lower()]


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.;])\s+", text) if part.strip()]


def _removal_period(sentences: list[str]) -> tuple[int | None, str | None]:
    """Days allowed to remove the name/logo, as written.

    Only a period in a sentence about removing, stopping
    or ceasing the use counts, so a notice or approval
    window is never read as the removal period.
    """
    for sentence in sentences:
        if not re.search(r"\b(?:remove|stop|cease|discontinue|take down)\b", sentence):
            continue
        match = re.search(
            rf"\bwithin (?:a period of )?({_NUMBER})\s+(days?)\b", sentence
        )
        if match:
            raw = match.group(1).strip()
            return _number_value(raw), f"{raw} {match.group(2)}"
    return None, None


@dataclass(frozen=True)
class PublicityIssue:
    """One thing about the publicity terms to fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class PublicityReport:
    """The publicity check over one contract.

    ``kind`` is "present" or "silent" (no publicity
    clause — reported, not flagged). ``permission`` is
    "consent_required", "without_consent", "prohibited"
    or "unstated", exactly as written; ``covered_uses``
    names the publicity channels and identifiers the
    clause mentions; the booleans state which safeguards
    and which traps the clause carries.
    """

    kind: str = "silent"
    permission: str = "unstated"
    covered_uses: tuple[str, ...] = ()
    approval_required: bool = False
    revocation_right: bool = False
    removal_duty: bool = False
    removal_period_days: int | None = None
    removal_period_as_written: str | None = None
    deemed_consent: bool = False
    deemed_approval: bool = False
    survives_termination: bool = False
    endorsement_allowed: bool = False
    one_sided: bool = False
    disclosure_allowed: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[PublicityIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a publicity clause was found at all."""
        return self.kind != "silent"


def _is_topic(heading: str, body: str) -> bool:
    """Whether a clause is the publicity clause.

    A heading that names publicity, marketing, press,
    announcements or use of name/logo always counts.
    Otherwise a sentence must mention publicity, a press
    release, a public announcement, marketing or
    promotional materials, a customer list, a case study,
    or tie use of a name, logo or trademark to a website
    or promotional context. A logo licence solely to
    provide the services does not count.
    """
    if re.search(
        r"publicity|marketing|press|announcement|use of (?:name|logo|marks)"
        r"|reference customer",
        heading.lower(),
    ):
        return True
    for sentence in _sentences(body):
        lowered = sentence.lower()
        if re.search(
            r"\bpublicity\b|\bpress releases?\b|\bpublic announcements?\b"
            r"|\bmarketing materials\b|\bpromotional materials\b"
            r"|\bcustomer lists?\b|\bclient lists?\b|\bcase stud(?:y|ies)\b",
            lowered,
        ):
            return True
        if re.search(r"\b(?:name|logos?|trademarks?)\b", lowered) and re.search(
            r"\b(?:website|marketing|promot\w*|publicly|advertis\w*)\b",
            lowered,
        ):
            return True
        if re.search(
            r"\bdisclos\w*\b[^.]*?\b(?:existence|terms) of this agreement\b"
            r"[^.]*?\b(?:publicity|announc\w*|marketing)\b",
            lowered,
        ):
            return True
    return False


def check_publicity(text: str) -> PublicityReport:
    """Check the publicity terms of *text*.

    Publicity clauses are found by heading or body. The
    permission, covered uses, safeguards and traps are
    taken from those clauses, in document order. With no
    such clause the report is kind "silent" with no
    issues.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return PublicityReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    lowered = joined.lower()
    sentences = [sentence.lower() for sentence in _sentences(joined)]

    def any_sentence(pattern: str, exclude: str | None = None) -> bool:
        return any(
            re.search(pattern, sentence)
            and not (exclude and re.search(exclude, sentence))
            for sentence in sentences
        )

    without_consent = any_sentence(
        r"\b(?:may|can|is entitled to|has the right to|shall be entitled to)\b"
        r"[^.]*?\buse\b[^.]*?\bwithout\b[^.]*?"
        r"\b(?:consent|approval|permission)\b"
        r"|\bno consent\b[^.]*?\b(?:required|needed|necessary)\b"
        r"|\bconsent\b[^.]*?\bnot (?:required|needed|necessary)\b"
        r"|\bwithout obtaining\b[^.]*?\b(?:consent|approval)\b",
        exclude=r"shall not|may not|must not|neither party",
    )
    consent_required = any_sentence(
        r"\bwithout\b[^.]*?\b(?:prior )?(?:written )?consent\b"
        r"|\bonly with\b[^.]*?\bconsent\b"
        r"|\bsubject to\b[^.]*?\bconsent\b"
        r"|\bshall obtain\b[^.]*?\bconsent\b"
        r"|\bconsent\b[^.]*?\b(?:is )?required\b",
        exclude=r"no consent|not required",
    )
    prohibited = any_sentence(
        r"\b(?:shall not|may not|must not|neither party shall)\b"
        r"[^.]*?\b(?:use|issue|make|publish)\b[^.]*?"
        r"\b(?:publicity|press|announcement|name|logo|trademark)\b",
        exclude=r"without",
    )
    if without_consent:
        permission = "without_consent"
    elif consent_required:
        permission = "consent_required"
    elif prohibited:
        permission = "prohibited"
    else:
        permission = "unstated"

    covered_uses = tuple(
        label for label, pattern in _COVERED_USES if re.search(pattern, lowered)
    )

    approval_required = any_sentence(
        r"\bprior written approval\b"
        r"|\bapproval\b[^.]*?\b(?:materials|content|use|publicity"
        r"|press|announcement)\b"
        r"|\b(?:each|every|proposed) use\b[^.]*?\bapproval\b"
        r"|\bapprove\b[^.]*?\b(?:materials|content|publicity)\b"
        r"|\bapproval is deemed\b",
        exclude=r"without[^.]*approval|no approval",
    )
    revocation_right = any_sentence(
        r"\b(?:may|right to) (?:withdraw|revoke)\b[^.]*?\bconsent\b"
        r"|\bconsent may be (?:withdrawn|revoked)\b"
        r"|\bmay require\b[^.]*?\b(?:stop|remove|cease)\b[^.]*?"
        r"\b(?:use|name|logo)\b",
    )
    removal_duty = any_sentence(
        r"\b(?:shall|must|will)\b[^.]*?"
        r"\b(?:remove|stop|cease|discontinue|take down)\b[^.]*?"
        r"\b(?:use|name|logo|materials|website)\b",
        exclude=r"shall not|may not|must not|not (?:be )?required to remove",
    )
    removal_days, removal_written = _removal_period(sentences)

    deemed_consent = any_sentence(
        r"\bdeemed to (?:have )?consent\b|\bdeemed consent\b"
        r"|\bby (?:signing|entering into|using)\b[^.]*?\bconsent\w*\b"
        r"|\bsigning\b[^.]*?\bdeemed\b[^.]*?\bconsent\b",
    )
    deemed_approval = any_sentence(
        r"\bapproval is deemed\b|\bdeemed approved\b"
        r"|\bdeemed to have approved\b"
        r"|\bfailure to (?:reply|respond|object)\b[^.]*?"
        r"\b(?:approval|approved|consent)\b",
    )
    survives_termination = any_sentence(
        r"\b(?:continue|keep|remain|retains? the right)\b[^.]*?"
        r"\buse\b[^.]*?\bafter\b[^.]*?"
        r"\b(?:termination|expiry|expiration)\b"
        r"|\buse\b[^.]*?\bsurviv\w*\b[^.]*?\btermination\b"
        r"|\bperpetual\b[^.]*?\b(?:use|name|logo)\b"
        r"|\bin perpetuity\b",
        exclude=r"shall not|may not|must not|neither party",
    )
    endorsement_allowed = any_sentence(
        r"\b(?:state|imply|suggest|represent)\b[^.]*?\bendors\w*\b"
        r"|\bendorsement\b"
        r"|\b(?:testimonial|quote)\b[^.]*?"
        r"\b(?:customer|client)\b",
        exclude=r"shall not|may not|must not|neither party|not imply|no endorsement",
    )
    one_sided = any_sentence(
        r"\b(?:customer|client) shall not\b[^.]*?"
        r"\buse\b[^.]*?\b(?:provider|supplier|vendor)(?:'s)?\b"
        r"[^.]*?\b(?:name|logo|trademark)\b"
        r"|\b(?:customer|client) may not\b[^.]*?"
        r"\buse\b[^.]*?\b(?:name|logo|trademark)\b",
        exclude=r"without",
    ) and permission in ("consent_required", "without_consent", "unstated")
    disclosure_allowed = any_sentence(
        r"\b(?:may|can|is entitled to)\b[^.]*?"
        r"\b(?:disclose|announce|reveal|publish)\b[^.]*?"
        r"\b(?:existence|terms) of this agreement\b",
        exclude=r"shall not|may not|must not|neither party",
    )

    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[PublicityIssue] = []

    def issue(kind: str, message: str) -> None:
        issues.append(
            PublicityIssue(
                kind=kind,
                message=message,
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )

    if permission == "without_consent":
        issue(
            "use_without_consent",
            "The provider may use the customer's name or "
            "logo in publicity without the customer's "
            "consent, so the customer is marketing material "
            "whether it agreed or not.",
        )
    elif permission == "unstated":
        issue(
            "consent_requirement_unstated",
            "The clause deals with publicity use but never "
            "says consent is required, so whether the "
            "customer gets asked is left to the provider.",
        )
    if permission != "prohibited":
        if not approval_required:
            issue(
                "no_prior_approval_of_materials",
                "There is no right to approve the actual "
                "publicity materials before publication, so "
                "the words and logo placement are the "
                "provider's choice alone.",
            )
        if not revocation_right:
            issue(
                "no_revocation_right",
                "Consent to publicity use can never be "
                "withdrawn, however the relationship turns "
                "out after it is given.",
            )
        if not removal_duty:
            issue(
                "no_removal_duty",
                "Nothing obliges the provider to stop the "
                "use or remove the customer's name and logo "
                "when consent is withdrawn or the agreement "
                "ends.",
            )
        elif removal_days is not None and removal_days > 30:
            issue(
                "slow_removal",
                f"Removal of the customer's name and logo "
                f"may take {removal_written}, so it stays "
                "in the provider's publicity long after the "
                "customer asked for it to come down.",
            )
    if deemed_consent:
        issue(
            "deemed_consent",
            "Signing the agreement, or merely using the "
            "services, is treated as consent to publicity "
            "use — consent the customer never actually "
            "gave.",
        )
    if deemed_approval:
        issue(
            "deemed_approval",
            "Silence is treated as approval of proposed "
            "publicity materials, so a missed email "
            "publishes them.",
        )
    if survives_termination:
        issue(
            "use_survives_termination",
            "The provider may keep using the customer's "
            "name or logo after the agreement ends, so "
            "the endorsement outlives the relationship.",
        )
    if endorsement_allowed:
        issue(
            "endorsement_implied",
            "The provider may state or imply that the "
            "customer endorses it, or publish a "
            "testimonial or quote attributed to the "
            "customer.",
        )
    if one_sided:
        issue(
            "one_sided_publicity",
            "The customer is flatly barred from using the "
            "provider's name or logo while the provider "
            "has a route to use the customer's.",
        )
    if disclosure_allowed:
        issue(
            "disclosure_of_terms",
            "The provider may disclose the existence or "
            "terms of the agreement in its publicity, "
            "whatever the confidentiality clause says.",
        )
    return PublicityReport(
        kind="present",
        permission=permission,
        covered_uses=covered_uses,
        approval_required=approval_required,
        revocation_right=revocation_right,
        removal_duty=removal_duty,
        removal_period_days=removal_days,
        removal_period_as_written=removal_written,
        deemed_consent=deemed_consent,
        deemed_approval=deemed_approval,
        survives_termination=survives_termination,
        endorsement_allowed=endorsement_allowed,
        one_sided=one_sided,
        disclosure_allowed=disclosure_allowed,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def publicity_to_dict(report: PublicityReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "permission": report.permission,
        "covered_uses": list(report.covered_uses),
        "approval_required": report.approval_required,
        "revocation_right": report.revocation_right,
        "removal_duty": report.removal_duty,
        "removal_period_days": report.removal_period_days,
        "removal_period_as_written": report.removal_period_as_written,
        "deemed_consent": report.deemed_consent,
        "deemed_approval": report.deemed_approval,
        "survives_termination": report.survives_termination,
        "endorsement_allowed": report.endorsement_allowed,
        "one_sided": report.one_sided,
        "disclosure_allowed": report.disclosure_allowed,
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


def render_publicity_json(report: PublicityReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(publicity_to_dict(report), indent=2)


_PERMISSION_LABELS = {
    "consent_required": "Prior consent required",
    "without_consent": "Use allowed without consent",
    "prohibited": "Publicity use prohibited",
    "unstated": "Not stated",
}


def render_publicity_markdown(report: PublicityReport, source: str = "") -> str:
    """Render *report* as a Markdown publicity report."""
    lines = ["# Publicity", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Publicity clause present",
        "silent": "No publicity clause",
    }
    lines.append(f"Publicity: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No publicity clause found — the contract "
            "never says whether either party may use the "
            "other's name or logo in marketing."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Publicity clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    lines.append(
        "- **Permission:** " + _PERMISSION_LABELS.get(report.permission, report.permission)
    )
    lines.append(
        "- **Covered uses:** "
        + (", ".join(report.covered_uses) if report.covered_uses else "Not stated")
    )
    lines.append(
        "- **Prior approval of materials:** "
        + ("Yes" if report.approval_required else "No")
    )
    lines.append(
        "- **Consent may be withdrawn:** "
        + ("Yes" if report.revocation_right else "No")
    )
    lines.append(
        "- **Removal duty:** " + ("Yes" if report.removal_duty else "No")
    )
    lines.append(
        "- **Removal period:** "
        + (report.removal_period_as_written or "Not stated")
    )
    lines.append(
        "- **Deemed consent:** " + ("Yes" if report.deemed_consent else "No")
    )
    lines.append(
        "- **Deemed approval:** " + ("Yes" if report.deemed_approval else "No")
    )
    lines.append(
        "- **Use survives termination:** "
        + ("Yes" if report.survives_termination else "No")
    )
    lines.append(
        "- **Endorsement may be implied:** "
        + ("Yes" if report.endorsement_allowed else "No")
    )
    lines.append(
        "- **One-sided:** " + ("Yes" if report.one_sided else "No")
    )
    lines.append(
        "- **May disclose the deal:** "
        + ("Yes" if report.disclosure_allowed else "No")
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
        lines.append("No publicity issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

"""General provisions (boilerplate) check for a contract.

The general provisions at the end of a contract look like
boilerplate, but they decide what the signed document
actually is — and the details routinely undo what the
operative clauses agreed:

* *No entire-agreement clause* — nothing says the signed
  document is the whole deal, so prior emails, proposals
  and oral promises can be argued back into it.
* *No severability* — nothing says the rest of the
  contract survives if one provision is struck down, so
  one bad clause can take the whole agreement with it.
* *Severability reformation* — a court may rewrite an
  invalid provision instead of severing it, so the
  parties end up bound by wording neither agreed.
* *No waiver protection* — nothing says a failure or
  delay in enforcing a right is not a waiver, so letting
  one breach slide can be argued as giving the right up.
* *No written-amendment requirement* — nothing says an
  amendment must be in a signed writing, so the deal can
  drift through calls and emails nobody approved.
* *Oral amendment allowed* — the contract expressly
  allows amendment by word of mouth.
* *Unilateral amendment* — one party may amend the
  agreement by posting new terms or giving notice, with
  continued use treated as acceptance.
* *Third-party beneficiaries granted* — people who never
  signed may enforce the contract.
* *Third-party beneficiaries unstated* — the general
  provisions never say whether outsiders may enforce it.
* *No counterparts* — nothing says the parties may sign
  separate copies, or that electronic signatures count,
  so execution logistics are left to argument.
* *Electronic signatures rejected* — only wet-ink
  originals count, however the parties actually sign.
* *Headings part of the agreement* — headings, often
  drafted last and loosely, are to be used in
  interpreting the operative text.
* *Construction against one party* — ambiguity is to be
  read against one named side, not neutrally.
* *Remedies exclusive* — the stated remedies are the
  only ones, cutting off remedies the law would give.
* *Provider terms prevail* — the provider's standard
  terms outrank the signed agreement itself.
* *No order of precedence* — nothing says which document
  wins when the agreement, an order form and standard
  terms conflict.

Guards keep the check honest:

* *Boilerplate words elsewhere are not general
  provisions.* Severance pay is not severability, a jury
  waiver is not a no-waiver clause, a waiver of
  subrogation belongs to insurance, and a sole remedy
  for one breach (a warranty repair, a service credit)
  is not a general exclusive-remedies rule. A clause
  counts only when its heading names general or
  miscellaneous provisions (or one of the boilerplate
  topics), or a sentence carries a boilerplate signal:
  entire agreement, severability, failure to enforce as
  waiver, amendment of this agreement, counterparts,
  third-party beneficiaries, headings and
  interpretation, construction against a party,
  cumulative remedies, or an order of precedence.
* *Negations read as negations.* "There are no
  third-party beneficiaries" excludes outsiders; it does
  not grant them rights. "Shall not be construed against
  either party" is neutral construction, not a trap.
* *Nothing is invented.* Each provision is reported as
  present or absent exactly as written. A contract with
  no general provisions says so instead of guessing —
  silence is reported, not flagged.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "GeneralProvisionsIssue",
    "GeneralProvisionsReport",
    "check_general_provisions",
    "general_provisions_to_dict",
    "render_general_provisions_json",
    "render_general_provisions_markdown",
]


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.;])\s+", text) if part.strip()]


@dataclass(frozen=True)
class GeneralProvisionsIssue:
    """One thing about the general provisions to fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class GeneralProvisionsReport:
    """The general-provisions check over one contract.

    ``kind`` is "present" or "silent" (no general
    provisions — reported, not flagged).
    ``provisions`` names the boilerplate provisions the
    contract carries; the booleans state which safeguards
    and which traps are present, exactly as written.
    ``third_party_beneficiaries`` is "none", "granted" or
    "unstated"; ``construction`` is "neutral",
    "against_one_party" or "unstated".
    """

    kind: str = "silent"
    provisions: tuple[str, ...] = ()
    entire_agreement: bool = False
    severability: bool = False
    severability_reformation: bool = False
    no_waiver: bool = False
    written_amendment_required: bool = False
    oral_amendment_allowed: bool = False
    unilateral_amendment: bool = False
    counterparts: bool = False
    electronic_signatures: bool = False
    electronic_signatures_rejected: bool = False
    third_party_beneficiaries: str = "unstated"
    headings_for_convenience: bool = False
    headings_part_of_agreement: bool = False
    construction: str = "unstated"
    cumulative_remedies: bool = False
    exclusive_remedies: bool = False
    order_of_precedence: bool = False
    provider_terms_prevail: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[GeneralProvisionsIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether general provisions were found at all."""
        return self.kind != "silent"


_TOPIC_SIGNALS = (
    r"\bentire agreement\b",
    r"\bsupersedes? all prior\b",
    r"\bseverab\w*\b",
    r"\binvalid or unenforceable\b[^.]*\bremaining provisions\b",
    r"\bfailure or delay\b[^.]*\bwaiv\w*\b",
    r"\bno waiver\b",
    r"\bwaiver\b[^.]*\bin writing signed\b",
    r"\bamendment of this agreement\b",
    r"\bamend\w* this agreement\b",
    r"\bamended orally\b",
    r"\bcounterparts?\b",
    r"\belectronic signatures?\b",
    r"\bthird[- ]party beneficiar\w*\b",
    r"\bheadings?\b[^.]*\b(?:convenience|interpretation)\b",
    r"\bconstrued against\b",
    r"\bremedies\b[^.]*\bcumulative\b",
    r"\bcumulative\b[^.]*\bremedies\b",
    r"\border of precedence\b",
    r"\bconflict between\b[^.]*\bthis agreement\b",
    r"\bthis agreement shall prevail\b",
    r"\bprevail over this agreement\b",
)


def _is_topic(heading: str, body: str) -> bool:
    """Whether a clause carries general provisions.

    A heading that names general or miscellaneous
    provisions, or one of the boilerplate topics, always
    counts. Otherwise a sentence must carry a boilerplate
    signal (see ``_TOPIC_SIGNALS``). Severance pay, a jury
    waiver, a waiver of subrogation and a sole remedy for
    one breach carry none of those signals.
    """
    if re.search(
        r"general|miscellaneous|entire agreement|severability"
        r"|counterparts|third[- ]party|boilerplate"
        r"|order of precedence|construction|amendments?\b"
        r"|waiver\b",
        heading.lower(),
    ):
        return True
    for sentence in _sentences(body):
        lowered = sentence.lower()
        if any(re.search(signal, lowered) for signal in _TOPIC_SIGNALS):
            return True
    return False


def check_general_provisions(text: str) -> GeneralProvisionsReport:
    """Check the general provisions of *text*.

    General-provision clauses are found by heading or
    body. Each safeguard and trap is taken from those
    clauses, in document order. With no such clause the
    report is kind "silent" with no issues.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return GeneralProvisionsReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    sentences = [sentence.lower() for sentence in _sentences(joined)]

    def any_sentence(pattern: str, exclude: str | None = None) -> bool:
        return any(
            re.search(pattern, sentence)
            and not (exclude and re.search(exclude, sentence))
            for sentence in sentences
        )

    entire_agreement = any_sentence(
        r"\bentire agreement\b|\bsupersedes? all prior\b"
    )
    severability = any_sentence(
        r"\bseverab\w*\b"
        r"|\bprovision\b[^.]*\binvalid or unenforceable\b"
        r"[^.]*\b(?:severed|remaining provisions)\b"
        r"|\bremaining provisions\b[^.]*\bcontinue in full force\b"
    )
    severability_reformation = any_sentence(
        r"\b(?:court|tribunal)\b[^.]*\b(?:modify|reform|rewrite|revise)\b"
        r"[^.]*\bprovision\b"
        r"|\bprovision\b[^.]*\bmodified\b[^.]*\bminimum extent\b"
        r"|\breformed\b[^.]*\benforceable\b"
    )
    no_waiver = any_sentence(
        r"\bfailure or delay\b[^.]*\b(?:not|never)\b[^.]*\bwaiv\w*\b"
        r"|\bno waiver\b[^.]*\b(?:writing|effective)\b"
        r"|\bnot operate as a waiver\b"
        r"|\bwaiver\b[^.]*\bin writing signed\b"
    )
    written_amendment_required = any_sentence(
        r"\bno amendment\b[^.]*\bunless\b[^.]*\bin writing\b"
        r"|\bamendment\b[^.]*\b(?:must|shall) be in writing\b"
        r"|\bamended only\b[^.]*\bin writing\b"
        r"|\bamendment\b[^.]*\bin writing signed by both\b",
        exclude=r"orally|oral agreement",
    )
    oral_amendment_allowed = any_sentence(
        r"\bamended orally\b"
        r"|\bamendment\b[^.]*\boral(?:ly)?\b[^.]*\b(?:effective|valid|binding)\b"
        r"|\boral amendment\b[^.]*\b(?:effective|valid|binding)\b"
    )
    unilateral_amendment = any_sentence(
        r"\b(?:provider|supplier|vendor|company) may\b[^.]*"
        r"\b(?:amend|modify|change|update)\b[^.]*"
        r"\b(?:this agreement|these terms|the terms)\b"
        r"|\bmay amend\b[^.]*\bby (?:posting|publishing|giving notice)\b"
        r"|\bcontinued use\b[^.]*\bacceptance of\b[^.]*"
        r"\b(?:amended|updated|revised)\b"
    )
    counterparts = any_sentence(r"\bcounterparts?\b")
    electronic_signatures_rejected = any_sentence(
        r"\belectronic signatures?\b[^.]*\b(?:not|never|no)\b"
        r"[^.]*\b(?:valid|effective|binding|accepted)\b"
        r"|\bonly (?:wet[- ]ink|original) signatures?\b"
    )
    electronic_signatures = any_sentence(
        r"\belectronic signatures?\b[^.]*"
        r"\b(?:deemed originals?|valid|binding|effective|accepted)\b",
        exclude=r"not|never|no electronic",
    )
    tpb_granted = any_sentence(
        r"\bthird[- ]party beneficiar\w*\b[^.]*"
        r"\b(?:entitled|may|right) to enforce\b"
        r"|\bintended third[- ]party beneficiar\w*\b"
        r"|\bbeneficiar\w*\b[^.]*\bmay enforce\b",
        exclude=r"\bno third|\bnot\b[^.]*beneficiar|no rights",
    )
    tpb_none = any_sentence(
        r"\bno third[- ]party beneficiar\w*\b"
        r"|\bnot intended to (?:confer|create)\b[^.]*\bright"
        r"|\bno rights\b[^.]*\bthird[- ]party\b"
    )
    if tpb_granted:
        third_party_beneficiaries = "granted"
    elif tpb_none:
        third_party_beneficiaries = "none"
    else:
        third_party_beneficiaries = "unstated"

    headings_part_of_agreement = any_sentence(
        r"\bheadings?\b[^.]*\b(?:form|are) part of\b"
        r"|\bheadings?\b[^.]*\bused in (?:interpreting|construing)\b"
        r"|\bheadings?\b[^.]*\baffect the interpretation\b",
        exclude=r"shall not|do not|not affect|convenience only",
    )
    headings_for_convenience = any_sentence(
        r"\bheadings?\b[^.]*\bconvenience only\b"
        r"|\bheadings?\b[^.]*\bshall not affect\b"
    )
    construction_against_one_party = any_sentence(
        r"\bconstrued against the (?:customer|client|provider"
        r"|supplier|vendor)\b"
        r"|\bambiguity\b[^.]*\bconstrued against\b",
        exclude=r"shall not|not be construed|neither party",
    )
    construction_neutral = any_sentence(
        r"\bnot be construed against\b"
        r"|\bno presumption\b[^.]*\bagainst\b[^.]*\bdrafter\b"
    )
    if construction_against_one_party:
        construction = "against_one_party"
    elif construction_neutral:
        construction = "neutral"
    else:
        construction = "unstated"

    cumulative_remedies = any_sentence(
        r"\bremedies\b[^.]*\bcumulative\b"
        r"|\bcumulative\b[^.]*\bremedies\b",
        exclude=r"not cumulative|no cumulative",
    )
    exclusive_remedies = any_sentence(
        r"\bremedies\b[^.]*\b(?:sole and exclusive|exclusive)\b"
        r"|\bsole and exclusive remed\w*\b",
        exclude=r"not exclusive|except where",
    )
    provider_terms_prevail = any_sentence(
        r"\b(?:provider|supplier|vendor)(?:'s)?\b[^.]*"
        r"\b(?:standard terms|terms and conditions|terms)\b"
        r"[^.]*\bprevail\b"
        r"|\bstandard terms\b[^.]*\bprevail over\b",
        exclude=r"shall not prevail|do not prevail",
    )
    order_of_precedence = any_sentence(
        r"\border of precedence\b"
        r"|\bconflict between\b[^.]*\bprevail\b"
        r"|\bthis agreement shall prevail\b"
        r"|\bprevail over\b"
    )

    provision_flags = (
        ("entire agreement", entire_agreement),
        ("severability", severability),
        ("no waiver", no_waiver),
        (
            "written amendment",
            written_amendment_required or oral_amendment_allowed,
        ),
        ("counterparts", counterparts),
        (
            "third-party beneficiaries",
            third_party_beneficiaries != "unstated",
        ),
        (
            "headings",
            headings_for_convenience or headings_part_of_agreement,
        ),
        ("construction", construction != "unstated"),
        (
            "remedies",
            cumulative_remedies or exclusive_remedies,
        ),
        ("order of precedence", order_of_precedence),
    )
    provisions = tuple(
        label for label, present in provision_flags if present
    )

    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[GeneralProvisionsIssue] = []

    def issue(kind: str, message: str) -> None:
        issues.append(
            GeneralProvisionsIssue(
                kind=kind,
                message=message,
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )

    if not entire_agreement:
        issue(
            "no_entire_agreement",
            "Nothing says the signed document is the "
            "entire agreement, so prior emails, proposals "
            "and oral promises can be argued back into "
            "the deal.",
        )
    if not severability:
        issue(
            "no_severability",
            "Nothing says the rest of the contract "
            "survives if one provision is held invalid, "
            "so one bad clause can take the whole "
            "agreement with it.",
        )
    if severability_reformation:
        issue(
            "severability_reformation",
            "A court may rewrite an invalid provision "
            "instead of severing it, so the parties end "
            "up bound by wording neither of them agreed.",
        )
    if not no_waiver:
        issue(
            "no_waiver_protection",
            "Nothing says a failure or delay in "
            "enforcing a right is not a waiver, so "
            "letting one breach slide can be argued as "
            "giving the right up.",
        )
    if oral_amendment_allowed:
        issue(
            "oral_amendment_allowed",
            "The agreement may be amended orally, so "
            "the signed terms can be changed by a call "
            "nobody recorded or approved.",
        )
    elif not written_amendment_required:
        issue(
            "no_written_amendment_requirement",
            "Nothing says an amendment must be in a "
            "signed writing, so the deal can drift "
            "through calls and emails nobody approved.",
        )
    if unilateral_amendment:
        issue(
            "unilateral_amendment",
            "One party may amend the agreement on its "
            "own — by posting new terms or giving "
            "notice — so the signed deal is whatever "
            "that party later says it is.",
        )
    if third_party_beneficiaries == "granted":
        issue(
            "third_party_beneficiaries_granted",
            "Third parties who never signed the "
            "agreement are given rights to enforce it.",
        )
    elif third_party_beneficiaries == "unstated":
        issue(
            "third_party_beneficiaries_unstated",
            "The general provisions never say whether "
            "third parties may enforce the agreement, "
            "so outsiders' rights are left to argument.",
        )
    if not counterparts:
        issue(
            "no_counterparts",
            "Nothing says the parties may sign in "
            "counterparts or that electronic signatures "
            "count, so how the agreement is executed is "
            "left to argument.",
        )
    if electronic_signatures_rejected:
        issue(
            "electronic_signatures_rejected",
            "Electronic signatures are rejected — only "
            "wet-ink originals count, however the "
            "parties actually sign.",
        )
    if headings_part_of_agreement:
        issue(
            "headings_part_of_agreement",
            "Headings form part of the agreement and "
            "are to be used in interpreting it, so "
            "loosely drafted headings can change what "
            "the operative text means.",
        )
    if construction == "against_one_party":
        issue(
            "construction_against_one_party",
            "Ambiguity is to be construed against one "
            "named party, so every unclear clause is "
            "read in the other side's favour.",
        )
    if exclusive_remedies and not cumulative_remedies:
        issue(
            "remedies_exclusive",
            "The stated remedies are exclusive, "
            "cutting off other remedies the law would "
            "otherwise give.",
        )
    if provider_terms_prevail:
        issue(
            "provider_terms_prevail",
            "The provider's standard terms prevail "
            "over the signed agreement, so the document "
            "the parties negotiated is not the one "
            "that wins a conflict.",
        )
    elif not order_of_precedence:
        issue(
            "no_order_of_precedence",
            "Nothing says which document wins when "
            "the agreement, an order form and standard "
            "terms conflict.",
        )
    return GeneralProvisionsReport(
        kind="present",
        provisions=provisions,
        entire_agreement=entire_agreement,
        severability=severability,
        severability_reformation=severability_reformation,
        no_waiver=no_waiver,
        written_amendment_required=written_amendment_required,
        oral_amendment_allowed=oral_amendment_allowed,
        unilateral_amendment=unilateral_amendment,
        counterparts=counterparts,
        electronic_signatures=electronic_signatures,
        electronic_signatures_rejected=electronic_signatures_rejected,
        third_party_beneficiaries=third_party_beneficiaries,
        headings_for_convenience=headings_for_convenience,
        headings_part_of_agreement=headings_part_of_agreement,
        construction=construction,
        cumulative_remedies=cumulative_remedies,
        exclusive_remedies=exclusive_remedies,
        order_of_precedence=order_of_precedence,
        provider_terms_prevail=provider_terms_prevail,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def general_provisions_to_dict(report: GeneralProvisionsReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "provisions": list(report.provisions),
        "entire_agreement": report.entire_agreement,
        "severability": report.severability,
        "severability_reformation": report.severability_reformation,
        "no_waiver": report.no_waiver,
        "written_amendment_required": report.written_amendment_required,
        "oral_amendment_allowed": report.oral_amendment_allowed,
        "unilateral_amendment": report.unilateral_amendment,
        "counterparts": report.counterparts,
        "electronic_signatures": report.electronic_signatures,
        "electronic_signatures_rejected": (
            report.electronic_signatures_rejected
        ),
        "third_party_beneficiaries": report.third_party_beneficiaries,
        "headings_for_convenience": report.headings_for_convenience,
        "headings_part_of_agreement": report.headings_part_of_agreement,
        "construction": report.construction,
        "cumulative_remedies": report.cumulative_remedies,
        "exclusive_remedies": report.exclusive_remedies,
        "order_of_precedence": report.order_of_precedence,
        "provider_terms_prevail": report.provider_terms_prevail,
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


def render_general_provisions_json(report: GeneralProvisionsReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(general_provisions_to_dict(report), indent=2)


def render_general_provisions_markdown(
    report: GeneralProvisionsReport, source: str = ""
) -> str:
    """Render *report* as a Markdown general-provisions report."""
    lines = ["# General Provisions", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "General provisions present",
        "silent": "No general provisions",
    }
    lines.append(
        "General provisions: "
        f"**{kind_labels.get(report.kind, report.kind)}**"
    )
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No general provisions found — the contract "
            "carries no entire-agreement, severability, "
            "waiver, amendment or counterparts wording."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "General provision clause(s): "
            + ", ".join(
                f"clause {index}" for index in report.clause_indices
            )
        )
        lines.append("")
    lines.append(
        "- **Provisions present:** "
        + (", ".join(report.provisions) if report.provisions else "None")
    )
    lines.append(
        "- **Entire agreement:** "
        + ("Yes" if report.entire_agreement else "No")
    )
    lines.append(
        "- **Severability:** " + ("Yes" if report.severability else "No")
    )
    lines.append(
        "- **Court may rewrite a provision:** "
        + ("Yes" if report.severability_reformation else "No")
    )
    lines.append(
        "- **No-waiver protection:** "
        + ("Yes" if report.no_waiver else "No")
    )
    lines.append(
        "- **Amendment must be in signed writing:** "
        + ("Yes" if report.written_amendment_required else "No")
    )
    lines.append(
        "- **Oral amendment allowed:** "
        + ("Yes" if report.oral_amendment_allowed else "No")
    )
    lines.append(
        "- **Unilateral amendment:** "
        + ("Yes" if report.unilateral_amendment else "No")
    )
    lines.append(
        "- **Counterparts:** " + ("Yes" if report.counterparts else "No")
    )
    lines.append(
        "- **Electronic signatures count:** "
        + ("Yes" if report.electronic_signatures else "No")
    )
    lines.append(
        "- **Electronic signatures rejected:** "
        + ("Yes" if report.electronic_signatures_rejected else "No")
    )
    tpb_labels = {
        "none": "None — outsiders may not enforce",
        "granted": "Granted — outsiders may enforce",
        "unstated": "Not stated",
    }
    lines.append(
        "- **Third-party beneficiaries:** "
        + tpb_labels.get(
            report.third_party_beneficiaries,
            report.third_party_beneficiaries,
        )
    )
    lines.append(
        "- **Headings for convenience only:** "
        + ("Yes" if report.headings_for_convenience else "No")
    )
    lines.append(
        "- **Headings part of the agreement:** "
        + ("Yes" if report.headings_part_of_agreement else "No")
    )
    construction_labels = {
        "neutral": "Neutral — not against the drafter",
        "against_one_party": "Against one named party",
        "unstated": "Not stated",
    }
    lines.append(
        "- **Construction:** "
        + construction_labels.get(report.construction, report.construction)
    )
    lines.append(
        "- **Remedies cumulative:** "
        + ("Yes" if report.cumulative_remedies else "No")
    )
    lines.append(
        "- **Remedies exclusive:** "
        + ("Yes" if report.exclusive_remedies else "No")
    )
    lines.append(
        "- **Order of precedence:** "
        + ("Yes" if report.order_of_precedence else "No")
    )
    lines.append(
        "- **Provider terms prevail:** "
        + ("Yes" if report.provider_terms_prevail else "No")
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
        lines.append(
            "No general-provisions issues — nothing here "
            "traps the reader."
        )
        lines.append("")
    return "\n".join(lines)

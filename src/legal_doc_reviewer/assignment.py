"""Assignment and change-of-control check for a contract.

Whoever buys a company buys its contracts — or tries to. An
assignment clause decides whether that works: either party may
assign freely, assignment needs the other side's consent, or
assignment is prohibited outright. Three things in that clause
routinely trap a reader:

* *One-sided assignment* — the vendor may assign freely while
  the customer may not (or needs consent). In a sale, one side
  can hand the contract to a stranger and the other cannot.
* *Consent with no reasonableness qualifier* — assignment needs
  consent, but nothing says consent must not be unreasonably
  withheld, so consent can be refused for any reason and the
  right to assign is illusory.
* *Prohibition with no carve-out* — assignment is banned outright,
  with no exception for an affiliate or a successor in a sale, so
  a legitimate reorganisation or acquisition is blocked.
* *Change of control as assignment* — a change of control counts
  as an assignment and needs consent, so acquiring either party
  trips the clause.

Three guards keep the check honest:

* *An IP assignment is not a contract assignment.* "Contractor
  hereby assigns all right, title and interest in the Work
  Product" is about owning the deliverable, not about handing
  the contract to someone else — it never counts as an
  assignment clause. The same goes for "Assignment of
  Inventions" headings.
* *A mention is not an assignment clause.* "The Provider may
  assign tasks to subcontractors" is delegation of work, not
  assignment of the agreement — a clause counts only when its
  heading names assignment, or its body talks about assigning
  the agreement, its rights, obligations or interests, or a
  change of control that triggers those rules.
* *Nothing is invented.* Who may assign, whether consent must be
  reasonable, and whether affiliates are carved out are reported
  exactly as written, with the clause they came from. A contract
  with no assignment clause says so instead of guessing — silence
  is reported, not flagged, because many contracts simply leave
  assignment to the background law.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "AssignmentIssue",
    "AssignmentReport",
    "assignment_to_dict",
    "check_assignment",
    "render_assignment_json",
    "render_assignment_markdown",
]

#: Headings about owning the deliverable, not about handing the
#: contract to someone else — never an assignment clause.
_IP_HEADINGS = (
    r"intellectual propert",
    r"invention",
    r"work product",
    r"deliverable",
)

#: Body phrases that assign ownership of IP or inventions, not the
#: contract itself.
_IP_BODY_PATTERNS = (
    r"hereby assigns? (?:all )?(?:right,? title and interest|title|ownership)",
    r"assigns? (?:all )?(?:right,? title and interest|title|ownership) in (?:the )?(?:work product|deliverables?|inventions?|intellectual propert)",
    r"assignment of (?:the )?(?:intellectual propert|inventions?|work product|deliverables?)",
)

#: Assignment-topic signals — the body talks about assigning the
#: agreement, its rights, obligations or interests (or a change of
#: control that triggers those rules). "Assign tasks to a
#: subcontractor" does not match any of these.
_TOPIC_PATTERNS = (
    r"assign(?:s|ed|ing|ment)? (?:of )?(?:this )?(?:agreement|contract)",
    r"assign(?:s|ed|ing|ment)? (?:its |their |any |the )?(?:rights?|obligations?|interests?|duties)",
    r"assign(?:s|ed|ing|ment)? (?:any )?(?:rights?|obligations?) (?:under|hereunder|pursuant to)",
    r"assignment of (?:this )?(?:agreement|contract|rights?|obligations?|interests?)",
    r"transfer(?:s|red|ring)? (?:this )?(?:agreement|contract|its rights|any rights)",
    r"change of control",
)


def _is_assignment_topic(heading: str, body: str) -> bool:
    """Whether a clause is about assigning the contract.

    A heading that names assignment always counts — unless it is
    about intellectual property, inventions or the work product,
    which is ownership of the deliverable, not assignment of the
    contract. Otherwise the body must carry a contract-assignment
    signal; a passing "assign tasks" in an unrelated clause does
    not count, and a body that only assigns IP does not either.
    """
    heading_lower = heading.lower()
    if re.search(r"assign", heading_lower):
        return not any(re.search(p, heading_lower) for p in _IP_HEADINGS)
    text = body.lower()
    if any(re.search(p, text) for p in _TOPIC_PATTERNS):
        if any(re.search(p, text) for p in _IP_BODY_PATTERNS):
            # The body assigns IP — it counts only if it also talks
            # about assigning the agreement or its rights.
            return bool(
                re.search(
                    r"assign(?:s|ed|ing|ment)? (?:of )?(?:this )?"
                    r"(?:agreement|contract)",
                    text,
                )
                or re.search(
                    r"assign(?:s|ed|ing|ment)? (?:its |their |any |the )?"
                    r"(?:rights?|obligations?|interests?|duties) (?:under|hereunder)",
                    text,
                )
            )
        return True
    return False


#: Consent signals — assignment needs the other side's say-so.
#: Checked first: "may not assign without prior written consent"
#: contains a prohibition phrase, but it is a consent clause.
_CONSENT_PATTERNS = (
    r"without (?:the )?prior written consent",
    r"without (?:the )?written consent",
    r"only with (?:the )?prior written consent",
    r"only with (?:the )?written consent",
    r"subject to (?:the )?prior written consent",
    r"prior written consent of (?:the )?other party",
    r"consent of (?:the )?other party",
    r"requires? (?:the )?prior written consent",
    r"may be assigned only (?:with|upon) (?:the )?prior written consent",
    r"assignment (?:of|under) (?:this )?(?:agreement|contract) requires? (?:the )?(?:prior written )?consent",
)

#: Prohibition signals — assignment is banned outright.
_PROHIBITED_PATTERNS = (
    r"shall not assign",
    r"may not assign",
    r"must not assign",
    r"neither party may assign",
    r"no party may assign",
    r"assignment is prohibited",
    r"may not transfer or assign",
    r"shall not transfer or assign",
    r"may not be assigned",
    r"shall not be assigned",
)

#: Free-assignment signals — assignment needs nobody's permission.
_FREE_PATTERNS = (
    r"may freely assign",
    r"may be freely assigned",
    r"may assign (?:this )?(?:agreement|contract|its rights) (?:freely|without consent)",
    r"may assign (?:this )?(?:agreement|contract|its rights)",
    r"either party may assign",
    r"each party may assign",
    r"any party may assign",
    r"assignment (?:is|shall be) permitted",
    r"free to assign",
)


def _classify(heading: str, body: str) -> str:
    """Classify one assignment-topic clause.

    Consent wins over prohibition, because "may not assign
    without consent" is a consent clause, not a ban. A clause
    that matches none of the three is unclear, not guessed.
    """
    text = f"{heading} {body}".lower()
    if any(re.search(p, text) for p in _CONSENT_PATTERNS):
        return "consent"
    if any(re.search(p, text) for p in _PROHIBITED_PATTERNS):
        return "prohibited"
    if any(re.search(p, text) for p in _FREE_PATTERNS):
        return "free"
    return "unclear"


#: Consent must not be refused for no reason.
_REASONABLENESS_PATTERNS = (
    r"consent (?:shall )?not be unreasonably withheld",
    r"not to be unreasonably withheld",
    r"shall not be unreasonably withheld,? ?conditioned or delayed",
    r"consent (?:shall )?not be unreasonably withheld,? ?conditioned or delayed",
)

#: Affiliate / successor carve-outs — assignment that stays inside
#: the group or follows a sale does not need consent.
_CARVEOUT_PATTERNS = (
    r"assign(?:s|ed|ing|ment)? (?:to )?(?:an? )affiliate",
    r"assignment to (?:an? )affiliate",
    r"assign(?:s|ed|ing|ment)? (?:to )?(?:a )?successor",
    r"in connection with (?:the )?sale of (?:all or substantially all|the business)",
    r"to (?:any )?(?:entity|person) (?:that|which) acquires (?:all or substantially all|the business)",
    r"assign(?:s|ed|ing|ment)? to (?:any )?(?:entity|person) acquiring",
)

#: Change of control that triggers the assignment rules.
_COC_PATTERNS = (
    r"change of control.{0,80}?deemed (?:an? )?assignment",
    r"change of control.{0,80}?constitutes? (?:an? )?assignment",
    r"change of control.{0,80}?require[sd]? (?:the )?(?:prior written )?consent",
    r"assignment includes? (?:a )?change of control",
)


@dataclass(frozen=True)
class AssignmentIssue:
    """One thing about the assignment terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class AssignmentReport:
    """The assignment check over one contract.

    ``kind`` is "free" (assignment needs nobody's permission),
    "consent" (assignment needs the other party's consent),
    "prohibited" (assignment is banned), "silent" (no assignment
    clause at all) or "unclear" (an assignment clause the check
    could not classify). ``freely_assignable_by`` is "either" when
    both sides may assign freely, "one" when only one side may,
    and None when the text does not say. ``consent_reasonableness``
    is True when consent must not be unreasonably withheld, False
    when a consent clause says nothing about that, and None when
    consent is not required. ``affiliate_carveout`` and
    ``change_of_control`` are reported exactly as written.
    """

    kind: str = "silent"
    freely_assignable_by: str | None = None
    consent_reasonableness: bool | None = None
    affiliate_carveout: bool = False
    change_of_control: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[AssignmentIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether an assignment clause was found at all."""
        return self.kind != "silent"


def _freely_assignable_by(text: str) -> str | None:
    """Which side may assign freely, from the assignment clauses.

    "Either party may assign" is symmetric. "Only the Provider
    may assign", or one named party free while another named party
    is barred, is one-sided. Anything else is unstated, not
    guessed.
    """
    if re.search(
        r"(?:either|each|any) party may assign", text, re.IGNORECASE
    ) or re.search(
        r"may be assigned by (?:either|each|any) party", text, re.IGNORECASE
    ):
        return "either"
    if re.search(r"only (?:the )?[\w ]+? may assign", text, re.IGNORECASE):
        return "one"
    if re.search(
        r"(?:the other party|the other party's) (?:may not|shall not) assign",
        text,
        re.IGNORECASE,
    ) and re.search(r"may assign", text, re.IGNORECASE):
        return "one"
    free_party = re.search(
        r"(?:the )?([A-Z][A-Za-z ]*?) may (?:freely )?assign",
        text,
    )
    barred_party = re.search(
        r"(?:the )?([A-Z][A-Za-z ]*?) may not assign",
        text,
    )
    if (
        free_party
        and barred_party
        and free_party.group(1).strip().lower() != barred_party.group(1).strip().lower()
    ):
        return "one"
    return None


def check_assignment(text: str) -> AssignmentReport:
    """Check the assignment terms of *text*.

    Assignment-topic clauses are found by heading or body. Each
    is classified; consent wins over prohibition when a contract
    somehow states both, because "may not assign without consent"
    is a consent clause. With no assignment clause the report is
    kind "silent" with no issues — many contracts simply leave
    assignment to the background law.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_assignment_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return AssignmentReport(kind="silent")
    kinds = [_classify(heading, body) for _, heading, body in topic]
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    freely = _freely_assignable_by(joined)
    has_free = bool(any(re.search(p, joined, re.IGNORECASE) for p in _FREE_PATTERNS))
    if freely == "one" and has_free:
        # One named party may assign freely while another is
        # barred: the honest kind is "free, one-sided", not
        # "prohibited" — the prohibition pattern is what the
        # other side faces, not the whole clause.
        kind = "free"
    elif "consent" in kinds:
        kind = "consent"
    elif "prohibited" in kinds:
        kind = "prohibited"
    elif "free" in kinds:
        kind = "free"
    else:
        kind = "unclear"
    if kind != "free":
        freely = None
    reasonableness = None
    if kind == "consent":
        reasonableness = bool(
            any(re.search(p, joined, re.IGNORECASE) for p in _REASONABLENESS_PATTERNS)
        )
    carveout = bool(
        any(re.search(p, joined, re.IGNORECASE) for p in _CARVEOUT_PATTERNS)
    )
    coc = bool(any(re.search(p, joined, re.IGNORECASE) for p in _COC_PATTERNS))
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[AssignmentIssue] = []
    if kind == "free" and freely == "one":
        issues.append(
            AssignmentIssue(
                kind="one_sided",
                message=(
                    "Only one party may assign this agreement freely — "
                    "the other party may not, or needs consent. In a "
                    "sale, that asymmetry can leave one side stuck "
                    "with a contract it cannot hand over."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if kind == "consent" and reasonableness is False:
        issues.append(
            AssignmentIssue(
                kind="consent_no_reasonableness",
                message=(
                    "Assignment needs the other party's consent, but "
                    "nothing says that consent must not be unreasonably "
                    "withheld — consent can be refused for any reason, "
                    "so the right to assign is illusory."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if kind == "prohibited" and not carveout:
        issues.append(
            AssignmentIssue(
                kind="prohibited_no_carveout",
                message=(
                    "Assignment is prohibited outright, with no "
                    "carve-out for an affiliate or a successor in a "
                    "sale — a legitimate reorganisation or acquisition "
                    "can be blocked by this clause."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if coc and kind in ("consent", "prohibited"):
        issues.append(
            AssignmentIssue(
                kind="change_of_control_consent",
                message=(
                    "A change of control counts as an assignment and "
                    "needs consent — acquiring either party can trip "
                    "this clause."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    return AssignmentReport(
        kind=kind,
        freely_assignable_by=freely,
        consent_reasonableness=reasonableness,
        affiliate_carveout=carveout,
        change_of_control=coc,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def assignment_to_dict(report: AssignmentReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "freely_assignable_by": report.freely_assignable_by,
        "consent_reasonableness": report.consent_reasonableness,
        "affiliate_carveout": report.affiliate_carveout,
        "change_of_control": report.change_of_control,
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


def render_assignment_json(report: AssignmentReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(assignment_to_dict(report), indent=2)


def render_assignment_markdown(report: AssignmentReport, source: str = "") -> str:
    """Render *report* as a Markdown assignment report."""
    lines = ["# Assignment", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "free": "Assignment freely permitted",
        "consent": "Assignment requires consent",
        "prohibited": "Assignment prohibited",
        "silent": "No assignment clause",
        "unclear": "Assignment clause unclear",
    }
    lines.append(f"Assignment: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No assignment clause found — the contract leaves "
            "assignment to the background law."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Assignment clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    freely = report.freely_assignable_by
    lines.append(
        "- **Freely assignable by:** "
        + (
            {"either": "Either party", "one": "One party only"}.get(
                freely, "Not stated"
            )
            if freely
            else "Not stated"
        )
    )
    if report.consent_reasonableness is None:
        lines.append("- **Consent must be reasonable:** Not applicable")
    else:
        lines.append(
            "- **Consent must be reasonable:** "
            + ("Yes" if report.consent_reasonableness else "No — not stated")
        )
    lines.append(
        "- **Affiliate / successor carve-out:** "
        + ("Yes" if report.affiliate_carveout else "No")
    )
    lines.append(
        "- **Change of control counts as assignment:** "
        + ("Yes" if report.change_of_control else "No")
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
        lines.append("No assignment issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

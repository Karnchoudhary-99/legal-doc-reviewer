"""Force majeure check for a contract.

A force majeure clause decides what happens when the world gets in
the way — a flood, a pandemic, a war, a government order — and one
party simply cannot perform. Four things in that clause routinely
trap a reader:

* *A narrow definition* — the clause covers only "acts of God", so
  a pandemic, a war or a government shutdown does not count as
  force majeure at all, and the affected party is in breach for
  something it could not control.
* *No notice requirement* — nothing says the affected party must
  tell the other side, so the first the other side hears of the
  problem is a missed delivery, with no chance to plan around it.
* *No way out* — the clause suspends performance but never lets
  either party terminate if the event drags on, so a contract can
  sit suspended for months with nobody able to walk away.
* *No duty to mitigate* — nothing asks the affected party to limit
  the damage or resume performing, so the suspension can be
  indefinite and one-sided.

Three guards keep the check honest:

* *A mention is not a force majeure clause.* A clause counts only
  when its heading names force majeure, or its body defines or
  invokes one ("neither party shall be liable for failure to
  perform due to force majeure") — a passing "subject to force
  majeure" in an unrelated clause does not count.
* *Events are reported as written.* The clause's event list is
  grouped into five categories (natural disaster, pandemic, war,
  government action, other) and reported with the clause it came
  from. A category is only counted when its wording actually
  appears — nothing is inferred from a generic "events beyond
  reasonable control" catch-all.
* *Nothing is invented.* Notice windows, termination thresholds
  and mitigation duties are reported exactly as written. A
  contract with no force majeure clause says so instead of
  guessing — silence is reported, not flagged, because many
  contracts simply leave force majeure to the background law.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "ForceMajeureIssue",
    "ForceMajeureReport",
    "check_force_majeure",
    "force_majeure_to_dict",
    "render_force_majeure_json",
    "render_force_majeure_markdown",
]

#: Event categories and the wording that counts for each. A
#: category is only counted when its wording actually appears.
_EVENT_PATTERNS: dict[str, tuple[str, ...]] = {
    "natural_disaster": (
        r"acts? of god",
        r"natural disasters?",
        r"earthquakes?",
        r"floods?",
        r"hurricanes?",
        r"storms?",
        r"fires?",
        r"lightning",
        r"volcanic eruptions?",
    ),
    "pandemic": (
        r"pandemics?",
        r"epidemics?",
        r"disease outbreaks?",
        r"outbreaks? of disease",
    ),
    "war": (
        r"\bwar\b",
        r"armed conflicts?",
        r"terrorism",
        r"hostilities",
        r"insurrections?",
        r"riots?",
        r"civil unrest",
    ),
    "government_action": (
        r"government (?:actions?|orders?|restrictions?)",
        r"governmental (?:actions?|orders?|restrictions?)",
        r"embargoes?",
        r"sanctions?",
        r"changes? in law",
        r"orders? of (?:any )?governmental authorit",
        r"actions? of (?:any )?governmental authorit",
    ),
    "other": (
        r"strikes?",
        r"labou?r disputes?",
        r"failures? of suppliers?",
        r"power failures?",
        r"cyberattacks?",
        r"shortages?",
    ),
}

#: Human-readable labels for the event categories, used in issue
#: messages.
_EVENT_LABELS = {
    "natural_disaster": "natural disasters",
    "pandemic": "pandemics",
    "war": "war",
    "government_action": "government action",
    "other": "other events (strikes, supplier failures, …)",
}

#: A definition covering fewer categories than this is too narrow
#: to be relied on — a pandemic or a war should count.
_MIN_EVENT_CATEGORIES = 2

#: Notice signals — the affected party must tell the other side.
_NOTICE_PATTERNS = (
    r"shall (?:promptly )?notify",
    r"must (?:promptly )?notify",
    r"shall give (?:prompt )?notice",
    r"must give (?:prompt )?notice",
    r"notify (?:the )?other party",
    r"give (?:prompt )?notice to (?:the )?other party",
    r"notice of (?:the )?(?:force majeure|such) event",
)

#: Termination signals — either party may walk away if the event
#: drags on.
_TERMINATION_PATTERNS = (
    r"may terminate (?:this )?(?:agreement|contract)",
    r"either party may terminate",
    r"right to terminate",
    r"terminate (?:this )?(?:agreement|contract) (?:if|when|where)",
)

#: Mitigation signals — the affected party must limit the damage
#: and resume performing when it can.
_MITIGATION_PATTERNS = (
    r"mitigat",
    r"reasonable (?:efforts|endeavou?rs) to (?:resume|perform|overcome)",
    r"resume performance",
    r"shall resume (?:performance|performing)",
)


def _covered_events(text: str) -> tuple[str, ...]:
    """The event categories the force majeure clause covers."""
    lowered = text.lower()
    return tuple(
        category
        for category, patterns in _EVENT_PATTERNS.items()
        if any(re.search(pattern, lowered) for pattern in patterns)
    )


def _parse_notice_days(text: str) -> int | None:
    """The notice window in days, if one is stated.

    "Notify the other party within 10 days", "give notice within
    5 business days of the event" — the number is the window.
    Returns None when no window is stated.
    """
    match = re.search(
        r"notify.{0,60}?within\s+(\d+)\s+(?:business\s+)?days?",
        text,
        re.IGNORECASE,
    )
    if match:
        return int(match.group(1))
    match = re.search(
        r"notice.{0,60}?within\s+(\d+)\s+(?:business\s+)?days?",
        text,
        re.IGNORECASE,
    )
    if match:
        return int(match.group(1))
    return None


def _parse_termination_threshold(text: str) -> int | None:
    """How long the event must last before termination is allowed.

    "If the event continues for more than 90 days", "exceeds 60
    days" — the number is the threshold. Returns None when no
    threshold is stated.
    """
    match = re.search(
        r"continues? (?:for )?(?:more than |longer than |in excess of )?"
        r"(\d+)\s+days?",
        text,
        re.IGNORECASE,
    )
    if match:
        return int(match.group(1))
    match = re.search(
        r"exceeds? (\d+)\s+days?",
        text,
        re.IGNORECASE,
    )
    if match:
        return int(match.group(1))
    match = re.search(
        r"period of (?:more than )?(\d+)\s+days?",
        text,
        re.IGNORECASE,
    )
    if match:
        return int(match.group(1))
    return None


@dataclass(frozen=True)
class ForceMajeureIssue:
    """One thing about the force majeure terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class ForceMajeureReport:
    """The force majeure check over one contract.

    ``kind`` is "present" (a force majeure clause was found) or
    "silent" (no such clause — reported, not flagged).
    ``events`` is the tuple of event categories the clause covers;
    ``notice_required`` and ``notice_days`` describe the duty to
    tell the other side; ``termination_right`` and
    ``termination_threshold_days`` describe the exit if the event
    drags on; ``mitigation_duty`` is whether the affected party
    must limit the damage and resume performing.
    """

    kind: str = "silent"
    events: tuple[str, ...] = ()
    notice_required: bool = False
    notice_days: int | None = None
    termination_right: bool = False
    termination_threshold_days: int | None = None
    mitigation_duty: bool = False
    clause_indices: tuple[int, ...] = ()
    issues: tuple[ForceMajeureIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a force majeure clause was found at all."""
        return self.kind != "silent"


def _is_force_majeure_topic(heading: str, body: str) -> bool:
    """Whether a clause is about force majeure.

    A heading that names force majeure always counts. Otherwise
    the body must define or invoke one — a passing "subject to
    force majeure" in an unrelated clause does not.
    """
    if re.search(r"force majeure", heading, re.IGNORECASE):
        return True
    text = body.lower()
    return bool(
        re.search(r"force majeure", text)
        and (
            re.search(r"events? (?:of )?force majeure", text)
            or re.search(r"failure to perform (?:is|due to)", text)
            or re.search(r"neither party (?:shall be )?liable", text)
            or re.search(r"excused (?:from )?(?:performance|performing)", text)
        )
    )


def check_force_majeure(text: str) -> ForceMajeureReport:
    """Check the force majeure terms of *text*.

    Force majeure clauses are found by heading or body. Events,
    notice, termination and mitigation are taken from those
    clauses, in document order. With no force majeure clause the
    report is kind "silent" with no issues — many contracts simply
    leave force majeure to the background law.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_force_majeure_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return ForceMajeureReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    events = _covered_events(joined)
    notice_required = bool(
        any(re.search(p, joined, re.IGNORECASE) for p in _NOTICE_PATTERNS)
    )
    notice_days = _parse_notice_days(joined) if notice_required else None
    termination_right = bool(
        any(re.search(p, joined, re.IGNORECASE) for p in _TERMINATION_PATTERNS)
    )
    threshold = _parse_termination_threshold(joined) if termination_right else None
    mitigation_duty = bool(
        any(re.search(p, joined, re.IGNORECASE) for p in _MITIGATION_PATTERNS)
    )
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[ForceMajeureIssue] = []
    if len(events) < _MIN_EVENT_CATEGORIES:
        if events:
            covered = ", ".join(_EVENT_LABELS[e] for e in events)
            detail = f" — it covers only {covered}"
        else:
            detail = " — it names no events at all"
        issues.append(
            ForceMajeureIssue(
                kind="narrow_definition",
                message=(
                    "This force majeure clause is narrowly drawn"
                    f"{detail}. A pandemic, a war or a government "
                    "order may not count as force majeure, leaving "
                    "the affected party in breach for something it "
                    "could not control."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if not notice_required:
        issues.append(
            ForceMajeureIssue(
                kind="no_notice",
                message=(
                    "The force majeure clause never says the affected "
                    "party must tell the other side — the first the "
                    "other side hears of the problem is a missed "
                    "delivery, with no chance to plan around it."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if not termination_right:
        issues.append(
            ForceMajeureIssue(
                kind="no_termination_right",
                message=(
                    "The force majeure clause suspends performance "
                    "but never lets either party terminate if the "
                    "event drags on — the contract can sit suspended "
                    "for months with nobody able to walk away."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if not mitigation_duty:
        issues.append(
            ForceMajeureIssue(
                kind="no_mitigation",
                message=(
                    "The force majeure clause asks nothing of the "
                    "affected party — no duty to limit the damage or "
                    "resume performing — so the suspension can be "
                    "indefinite and one-sided."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    return ForceMajeureReport(
        kind="present",
        events=events,
        notice_required=notice_required,
        notice_days=notice_days,
        termination_right=termination_right,
        termination_threshold_days=threshold,
        mitigation_duty=mitigation_duty,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def force_majeure_to_dict(report: ForceMajeureReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "events": list(report.events),
        "notice_required": report.notice_required,
        "notice_days": report.notice_days,
        "termination_right": report.termination_right,
        "termination_threshold_days": report.termination_threshold_days,
        "mitigation_duty": report.mitigation_duty,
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


def render_force_majeure_json(report: ForceMajeureReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(force_majeure_to_dict(report), indent=2)


def render_force_majeure_markdown(report: ForceMajeureReport, source: str = "") -> str:
    """Render *report* as a Markdown force majeure report."""
    lines = ["# Force Majeure", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Force majeure clause present",
        "silent": "No force majeure clause",
    }
    lines.append(f"Force majeure: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No force majeure clause found — the contract leaves "
            "force majeure to the background law."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Force majeure clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    events = ", ".join(report.events) if report.events else "None stated"
    lines.append(f"- **Events covered:** {events}")
    notice = (
        f"{report.notice_days} days"
        if report.notice_days is not None
        else ("Yes" if report.notice_required else "No")
    )
    lines.append(f"- **Notice required:** {notice}")
    threshold = (
        f"after {report.termination_threshold_days} days"
        if report.termination_threshold_days is not None
        else ("Yes" if report.termination_right else "No")
    )
    lines.append(f"- **Termination right:** {threshold}")
    lines.append(
        "- **Mitigation duty:** " + ("Yes" if report.mitigation_duty else "No")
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
        lines.append("No force majeure issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

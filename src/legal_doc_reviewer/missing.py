"""Missing-clause check for a contract.

A review that only looks at what a contract *says* misses half the
story: what it *does not say*. An NDA with no return-of-materials
clause, a services agreement with no liability cap, a lease with no
security deposit — the absence is the risk, and it never shows up as
a finding because there is no clause to flag.

This module checks for absence. For each contract type it knows
(:mod:`legal_doc_reviewer.contract_type` detects the type, or the
user states it with ``--contract-type``), it lists the clauses that
type normally carries — confidentiality and return of materials for
an NDA, scope, payment, liability cap, termination, governing law
and IP for a master services agreement — and reports which are
present (with the clause that covers them) and which are missing
(with one line on why each matters).

Two guards keep the check honest:

* *A type must be known.* When detection returns "unknown" and no
  override is given, the check does not run — it reports that it
  cannot check a contract it cannot classify, instead of guessing
  which clauses to expect.
* *A mention is not a clause.* An expectation is covered only when
  a whole clause's heading or body carries its signals ("return or
  destroy" for return of materials, "governing law" for governing
  law). A passing mention in an unrelated clause does not count —
  the signals are clause-topic phrases, and the report names the
  covering clause so a human can see whether it really covers it.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses
from .contract_type import ContractType, detect_contract_type

__all__ = [
    "EXPECTED",
    "Expectation",
    "MissingClause",
    "MissingClausesReport",
    "PresentClause",
    "check_missing_clauses",
    "missing_to_dict",
    "render_missing_json",
    "render_missing_markdown",
]


@dataclass(frozen=True)
class Expectation:
    """One clause a contract of a given type normally carries."""

    key: str
    label: str
    why: str
    signals: tuple[str, ...]  # regexes, matched against heading + body


#: Clauses each contract type is expected to carry, in report
#: order. The signals are clause-topic phrases — a heading or body
#: that names the topic — not single common words, so a "Term"
#: clause about duration does not satisfy the termination
#: expectation and a "fees become due on termination" sentence does
#: not satisfy the payment expectation on its own.
_EXPECTED: dict[str, tuple[Expectation, ...]] = {
    "nda": (
        Expectation(
            "confidentiality",
            "Confidentiality",
            "Without it the agreement does not say what must be kept secret.",
            (r"confidential",),
        ),
        Expectation(
            "term",
            "Term / duration",
            "Without it nobody knows how long the secrecy duty lasts.",
            (
                r"term of this agreement",
                r"duration",
                r"surviv(?:e|al)",
                r"remains in effect",
            ),
        ),
        Expectation(
            "return_of_materials",
            "Return of materials",
            "Without it the receiving party has no duty to give the "
            "confidential material back when the deal ends.",
            (r"return or destroy", r"return all", r"destroy all"),
        ),
        Expectation(
            "exclusions",
            "Exclusions",
            "Without it, information that was already public or "
            "independently developed is still treated as confidential.",
            (
                r"exclusions?",
                r"not confidential",
                r"publicly available",
                r"independently develop",
            ),
        ),
    ),
    "msa": (
        Expectation(
            "scope",
            "Scope of services",
            "Without it the agreement does not say what work is actually covered.",
            (
                r"statement of work",
                r"scope of services",
                r"services described",
                r"provide the .*services",
            ),
        ),
        Expectation(
            "payment",
            "Payment terms",
            "Without it there is no price, no due date and no late-payment rule.",
            (r"payment", r"\bfees\b", r"invoice"),
        ),
        Expectation(
            "liability_cap",
            "Liability cap",
            "Without it liability is uncapped — one bad claim can exceed "
            "everything the contract is worth.",
            (r"liabilit",),
        ),
        Expectation(
            "termination",
            "Termination",
            "Without it neither side can end the agreement early, however "
            "badly it goes.",
            (r"terminat",),
        ),
        Expectation(
            "governing_law",
            "Governing law",
            "Without it a dispute leaves the parties arguing about which "
            "state's law even applies.",
            (
                r"governing law",
                r"governed by the laws",
                r"laws of .* shall govern",
            ),
        ),
        Expectation(
            "ip",
            "Intellectual property",
            "Without it nobody owns the work product — or both sides think they do.",
            (
                r"intellectual property",
                r"work product",
                r"\bownership\b",
            ),
        ),
    ),
    "services": (
        Expectation(
            "scope",
            "Scope of services",
            "Without it the agreement does not say what work is actually covered.",
            (
                r"scope of services",
                r"provide the .*services",
                r"services described",
            ),
        ),
        Expectation(
            "payment",
            "Payment terms",
            "Without it there is no price, no due date and no late-payment rule.",
            (r"payment", r"\bfees\b", r"invoice"),
        ),
        Expectation(
            "term",
            "Term / duration",
            "Without it nobody knows how long the agreement runs.",
            (
                r"term of this agreement",
                r"initial term",
                r"duration",
            ),
        ),
        Expectation(
            "termination",
            "Termination",
            "Without it neither side can end the agreement early, however "
            "badly it goes.",
            (r"terminat",),
        ),
        Expectation(
            "liability",
            "Liability",
            "Without it there is no cap and no agreed limit on what a failure costs.",
            (r"liabilit",),
        ),
        Expectation(
            "confidentiality",
            "Confidentiality",
            "Without it either side may share the other's business information freely.",
            (r"confidential",),
        ),
        Expectation(
            "ip",
            "Intellectual property",
            "Without it nobody owns the work product — or both sides think they do.",
            (
                r"intellectual property",
                r"work product",
                r"\bownership\b",
            ),
        ),
    ),
    "employment": (
        Expectation(
            "role",
            "Role and duties",
            "Without it the job itself is undefined — title, duties, reporting.",
            (r"position of", r"\bduties\b", r"job title", r"\brole\b"),
        ),
        Expectation(
            "compensation",
            "Compensation",
            "Without it there is no agreed pay — salary, timing, or benefits.",
            (r"salary", r"compensation", r"base salary"),
        ),
        Expectation(
            "term",
            "Term / probation",
            "Without it nobody knows whether the employment is at-will, "
            "fixed-term, or probationary.",
            (
                r"term of (?:employment|this agreement)",
                r"probation",
                r"at[\s-]will",
            ),
        ),
        Expectation(
            "termination",
            "Termination",
            "Without it neither side knows how the employment can end.",
            (r"terminat",),
        ),
        Expectation(
            "confidentiality",
            "Confidentiality",
            "Without it the employee has no duty to keep the employer's "
            "information secret.",
            (r"confidential",),
        ),
        Expectation(
            "ip_assignment",
            "IP assignment",
            "Without it inventions and work the employee creates may not "
            "belong to the employer.",
            (
                r"intellectual property",
                r"inventions",
                r"work product",
                r"assign",
            ),
        ),
        Expectation(
            "non_compete",
            "Non-compete",
            "Without it the employee may join a competitor the day after leaving.",
            (r"non[\s-]?compete",),
        ),
    ),
    "lease": (
        Expectation(
            "rent",
            "Rent",
            "Without it there is no agreed rent — amount, due date, or late fee.",
            (r"monthly rent", r"\brent\b"),
        ),
        Expectation(
            "term",
            "Lease term",
            "Without it nobody knows how long the tenancy runs.",
            (r"term of (?:the )?lease", r"lease term", r"duration"),
        ),
        Expectation(
            "deposit",
            "Security deposit",
            "Without it there is no deposit to cover damage or unpaid rent.",
            (r"security deposit",),
        ),
        Expectation(
            "maintenance",
            "Maintenance and repairs",
            "Without it nobody is responsible for keeping the premises habitable.",
            (r"maintenan", r"repair"),
        ),
        Expectation(
            "termination",
            "Termination",
            "Without it neither side knows how the lease can end early.",
            (r"terminat",),
        ),
        Expectation(
            "premises",
            "Premises and use",
            "Without it the agreement does not say which property is "
            "leased or what it may be used for.",
            (r"premises",),
        ),
    ),
    "saas": (
        Expectation(
            "subscription_fees",
            "Subscription fees",
            "Without it there is no price, billing cycle, or renewal rule.",
            (r"subscription (?:fees?|term)", r"\bfees\b"),
        ),
        Expectation(
            "availability",
            "Service availability",
            "Without it the vendor promises no uptime and no service level.",
            (r"uptime", r"service availability", r"service level"),
        ),
        Expectation(
            "data_protection",
            "Data protection",
            "Without it there is no promise about how customer data is "
            "handled or protected.",
            (r"data (?:protection|processing)", r"privacy"),
        ),
        Expectation(
            "termination",
            "Termination",
            "Without it neither side can end the subscription early.",
            (r"terminat",),
        ),
        Expectation(
            "liability",
            "Liability",
            "Without it there is no cap and no agreed limit on what an outage costs.",
            (r"liabilit",),
        ),
        Expectation(
            "support",
            "Support",
            "Without it there is no promised help when the service breaks.",
            (r"support",),
        ),
    ),
}

#: Public alias — the expectations table, keyed by contract-type slug.
EXPECTED = _EXPECTED


@dataclass(frozen=True)
class PresentClause:
    """An expected clause, and the clause that covers it."""

    key: str
    label: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class MissingClause:
    """An expected clause no clause in the contract covers."""

    key: str
    label: str
    why: str


@dataclass(frozen=True)
class MissingClausesReport:
    """The missing-clause check over one contract.

    ``checked`` is False when the contract type is unknown — the
    check cannot know which clauses to expect, so it reports that
    instead of guessing. ``present`` names the covering clause for
    each expectation met, so a human can verify the match.
    """

    contract_type: ContractType
    present: tuple[PresentClause, ...] = ()
    missing: tuple[MissingClause, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether the type was known, so the check could run."""
        return self.contract_type.known

    @property
    def expected(self) -> int:
        """How many clauses this contract type is expected to carry."""
        return len(self.present) + len(self.missing)


def _covers(expectation: Expectation, heading: str, body: str) -> bool:
    """Whether one clause covers *expectation*.

    Heading and body are scanned together — a clause titled
    "Governing Law" covers the governing-law expectation whatever
    its body says, and a clause whose body states the topic covers
    it even under a bare number heading.
    """
    text = f"{heading} {body}".lower()
    return any(re.search(pattern, text) for pattern in expectation.signals)


def check_missing_clauses(
    text: str,
    contract_type: ContractType | None = None,
) -> MissingClausesReport:
    """Check which clauses *text* is missing for its contract type.

    The type is detected when not given (see
    :func:`legal_doc_reviewer.contract_type.detect_contract_type`).
    With an unknown type the report is unchecked — no expectations,
    no missing clauses — because the check cannot know what to
    expect. Otherwise every expectation is matched against the
    clauses in document order; the first clause that covers an
    expectation is the one reported.
    """
    detected = contract_type or detect_contract_type(text)
    if not detected.known:
        return MissingClausesReport(contract_type=detected)
    expectations = _EXPECTED.get(detected.type, ())
    clauses = split_clauses(text)
    present: list[PresentClause] = []
    missing: list[MissingClause] = []
    for expectation in expectations:
        cover = next(
            (
                (index, heading)
                for index, (heading, body) in enumerate(clauses, 1)
                if _covers(expectation, heading, body)
            ),
            None,
        )
        if cover is None:
            missing.append(
                MissingClause(
                    key=expectation.key,
                    label=expectation.label,
                    why=expectation.why,
                )
            )
        else:
            index, heading = cover
            present.append(
                PresentClause(
                    key=expectation.key,
                    label=expectation.label,
                    clause_index=index,
                    clause_heading=heading,
                )
            )
    return MissingClausesReport(
        contract_type=detected,
        present=tuple(present),
        missing=tuple(missing),
    )


def missing_to_dict(report: MissingClausesReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "contract_type": {
            "type": report.contract_type.type,
            "label": report.contract_type.label,
            "confidence": report.contract_type.confidence,
            "signals": list(report.contract_type.signals),
        },
        "checked": report.checked,
        "expected": report.expected,
        "present": [
            {
                "key": item.key,
                "label": item.label,
                "clause_index": item.clause_index,
                "clause_heading": item.clause_heading,
            }
            for item in report.present
        ],
        "missing": [
            {"key": item.key, "label": item.label, "why": item.why}
            for item in report.missing
        ],
    }


def render_missing_json(report: MissingClausesReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(missing_to_dict(report), indent=2)


def render_missing_markdown(report: MissingClausesReport, source: str = "") -> str:
    """Render *report* as a Markdown missing-clauses report."""
    lines = ["# Missing Clauses", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    lines.append(f"Contract type: **{report.contract_type.label}**")
    lines.append("")
    if not report.checked:
        lines.append(
            "The contract type is unknown, so this check cannot run — "
            "it does not know which clauses to expect. State the type "
            "with `--contract-type` if you know it."
        )
        lines.append("")
        return "\n".join(lines)
    lines.append(
        f"Expected clauses: **{report.expected}** "
        f"({len(report.present)} present, {len(report.missing)} missing)"
    )
    lines.append("")
    if report.present:
        lines.append("## Present")
        lines.append("")
        for item in report.present:
            heading = item.clause_heading or f"Clause {item.clause_index}"
            lines.append(f"- **{item.label}** — clause {item.clause_index}: {heading}")
        lines.append("")
    if report.missing:
        lines.append("## Missing")
        lines.append("")
        for item in report.missing:
            lines.append(f"- **{item.label}** — {item.why}")
        lines.append("")
    else:
        lines.append(
            "No clauses missing — the contract covers every "
            "clause expected of its type."
        )
        lines.append("")
    return "\n".join(lines)

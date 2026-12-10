"""Payment terms check for a contract.

Payment terms decide when the money moves — and three things in
that clause routinely trap a reader:

* *A long payment term* — 90 days to pay is three months of free
  credit for the customer and three months of waiting for the
  vendor. Sixty days is the line a reviewer should push back on;
  anything longer is a cash-flow trap.
* *No invoicing terms* — the clause says "pay the fees" but never
  says how the fees are invoiced, so there is no agreed trigger
  for the payment clock to start.
* *Acceptance-gated payment with no deadline* — payment is due
  "upon acceptance" but nothing says when acceptance happens, or
  that silence counts as acceptance — so the customer can delay
  acceptance forever and the payment never falls due.

Three guards keep the check honest:

* *A mention is not a payment clause.* A clause counts only when
  its heading names payment, fees or invoicing, or its body talks
  about paying, invoices, or a net-days term ("shall pay",
  "invoices", "net 30") — a passing "payment for additional work
  is agreed separately" in an unrelated clause does not count.
* *Late interest is reported, not assumed.* Whether late payment
  carries interest, and at what rate, is reported exactly as
  written. A contract that says nothing about late interest is
  not flagged for it — many contracts leave that to the
  background law — but the silence is visible in the report.
* *Nothing is invented.* The due period, the currency, and the
  acceptance deadline are taken from the clause's own words and
  reported with the clause they came from. A contract with no
  payment clause says so instead of guessing — silence is
  reported, not flagged.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "PaymentIssue",
    "PaymentReport",
    "check_payment",
    "payment_to_dict",
    "render_payment_json",
    "render_payment_markdown",
]

#: A payment term longer than this is a cash-flow trap.
MAX_DUE_DAYS = 60

#: Invoicing signals — the clause says how the fees are billed.
_INVOICING_PATTERNS = (
    r"invoices?",
    r"billing",
    r"payment schedule",
    r"invoice (?:shall|will|must) be",
)

#: Acceptance-gating signals — payment waits on acceptance.
_ACCEPTANCE_PATTERNS = (
    r"payable upon acceptance",
    r"payment upon acceptance",
    r"payable (?:only )?after acceptance",
    r"due upon acceptance",
)

#: Deemed-acceptance signals — silence counts as acceptance
#: after a deadline, so the payment clock cannot be stalled.
_DEEMED_ACCEPTANCE_PATTERNS = (
    r"deemed accepted",
    r"deemed to be accepted",
    r"acceptance (?:shall be )?deemed",
    r"accepted if no (?:objection|notice)",
)


def _parse_due_days(text: str) -> int | None:
    """The payment term in days, if one is stated.

    "Pay within 30 days of receipt", "net 60", "due within 14
    days" — the number is the term. Returns None when no term is
    stated.
    """
    match = re.search(r"within\s+(\d+)\s+days?", text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    match = re.search(r"\bnet\s+(\d+)\b", text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    match = re.search(r"due (?:in|within)\s+(\d+)\s+days?", text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    return None


def _parse_interest_rate(text: str) -> str | None:
    """The late-payment interest rate as written, if stated.

    "Interest at 1.5% per month", "late payment accrues interest
    at 1% per month" — the rate is returned as written ("1.5%").
    Returns None when no rate is stated.
    """
    match = re.search(
        r"interest (?:at|of)\s+(\d+(?:\.\d+)?)\s*%",
        text,
        re.IGNORECASE,
    )
    if match:
        return f"{match.group(1)}%"
    if re.search(r"accrues interest", text, re.IGNORECASE):
        return "stated (no rate)"
    return None


def _parse_currency(text: str) -> str | None:
    """The currency, if one is stated ("USD", "EUR", "GBP", "INR")."""
    match = re.search(r"\b(USD|EUR|GBP|INR|US dollars?)\b", text)
    if match:
        return match.group(1)
    if re.search(r"\$\s*\d", text):
        return "USD ($)"
    return None


@dataclass(frozen=True)
class PaymentIssue:
    """One thing about the payment terms a human should fix."""

    kind: str
    message: str
    clause_index: int
    clause_heading: str


@dataclass(frozen=True)
class PaymentReport:
    """The payment terms check over one contract.

    ``kind`` is "present" (a payment clause was found) or "silent"
    (no such clause — reported, not flagged). ``due_days`` is the
    payment term; ``late_interest_rate`` is the late-payment rate
    as written, or None when unstated; ``invoicing`` is whether
    the clause says how the fees are billed; ``acceptance_gated``
    is whether payment waits on acceptance, and
    ``acceptance_deadline_days`` is the deemed-acceptance window
    that stops the customer stalling it; ``currency`` is the
    currency as written, or None when unstated.
    """

    kind: str = "silent"
    due_days: int | None = None
    late_interest_rate: str | None = None
    invoicing: bool = False
    acceptance_gated: bool = False
    acceptance_deadline_days: int | None = None
    currency: str | None = None
    clause_indices: tuple[int, ...] = ()
    issues: tuple[PaymentIssue, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether a payment clause was found at all."""
        return self.kind != "silent"


def _is_payment_topic(heading: str, body: str) -> bool:
    """Whether a clause is about payment terms.

    A heading that names payment, fees or invoicing always counts.
    Otherwise the body must talk about paying, invoices, or a
    net-days term — a passing "payment for additional work is
    agreed separately" in an unrelated clause does not count.
    """
    heading_lower = heading.lower()
    if re.search(r"payment|fees?|invoic", heading_lower):
        return True
    text = body.lower()
    return bool(
        re.search(r"shall pay", text)
        or re.search(r"invoices?", text)
        or re.search(r"payable", text)
        or re.search(r"payment terms", text)
        or re.search(r"\bnet \d+", text)
    )


def _parse_acceptance_deadline(text: str) -> int | None:
    """The deemed-acceptance window in days, if one is stated.

    "Deemed accepted if no objection within 10 days", "acceptance
    within 14 days" — the number is the window. Returns None when
    no window is stated.
    """
    match = re.search(
        r"deemed accepted.{0,60}?within\s+(\d+)\s+days?",
        text,
        re.IGNORECASE,
    )
    if match:
        return int(match.group(1))
    match = re.search(
        r"acceptance within\s+(\d+)\s+days?",
        text,
        re.IGNORECASE,
    )
    if match:
        return int(match.group(1))
    match = re.search(
        r"no (?:objection|notice).{0,40}?within\s+(\d+)\s+days?",
        text,
        re.IGNORECASE,
    )
    if match:
        return int(match.group(1))
    return None


def check_payment(text: str) -> PaymentReport:
    """Check the payment terms of *text*.

    Payment clauses are found by heading or body. The due period,
    late interest, invoicing, acceptance gating and currency are
    taken from those clauses, in document order. With no payment
    clause the report is kind "silent" with no issues — most
    contracts simply do not state payment terms in the body under
    review.
    """
    clauses = split_clauses(text)
    topic: list[tuple[int, str, str]] = []
    for index, (heading, body) in enumerate(clauses, 1):
        if _is_payment_topic(heading, body):
            topic.append((index, heading, body))
    if not topic:
        return PaymentReport(kind="silent")
    joined = " ".join(f"{heading} {body}" for _, heading, body in topic)
    due_days = _parse_due_days(joined)
    late_interest_rate = _parse_interest_rate(joined)
    invoicing = bool(
        any(re.search(p, joined, re.IGNORECASE) for p in _INVOICING_PATTERNS)
    )
    acceptance_gated = bool(
        any(re.search(p, joined, re.IGNORECASE) for p in _ACCEPTANCE_PATTERNS)
    )
    deadline = _parse_acceptance_deadline(joined) if acceptance_gated else None
    currency = _parse_currency(joined)
    first_index, first_heading = topic[0][0], topic[0][1]
    issues: list[PaymentIssue] = []
    if due_days is not None and due_days > MAX_DUE_DAYS:
        issues.append(
            PaymentIssue(
                kind="long_payment_term",
                message=(
                    f"Payment is due within {due_days} days — longer "
                    f"than the {MAX_DUE_DAYS}-day line a reviewer "
                    "should push back on. That is months of free "
                    "credit for the customer and months of waiting "
                    "for the vendor."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if not invoicing:
        issues.append(
            PaymentIssue(
                kind="no_invoicing_terms",
                message=(
                    "The payment clause says the fees must be paid "
                    "but never says how they are invoiced — there is "
                    "no agreed trigger for the payment clock to start."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    if acceptance_gated and deadline is None:
        issues.append(
            PaymentIssue(
                kind="acceptance_gated_no_deadline",
                message=(
                    "Payment is due upon acceptance, but nothing "
                    "says when acceptance happens or that silence "
                    "counts as acceptance — the customer can delay "
                    "acceptance forever and the payment never falls "
                    "due."
                ),
                clause_index=first_index,
                clause_heading=first_heading,
            )
        )
    return PaymentReport(
        kind="present",
        due_days=due_days,
        late_interest_rate=late_interest_rate,
        invoicing=invoicing,
        acceptance_gated=acceptance_gated,
        acceptance_deadline_days=deadline,
        currency=currency,
        clause_indices=tuple(index for index, _, _ in topic),
        issues=tuple(issues),
    )


def payment_to_dict(report: PaymentReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "kind": report.kind,
        "due_days": report.due_days,
        "late_interest_rate": report.late_interest_rate,
        "invoicing": report.invoicing,
        "acceptance_gated": report.acceptance_gated,
        "acceptance_deadline_days": report.acceptance_deadline_days,
        "currency": report.currency,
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


def render_payment_json(report: PaymentReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(payment_to_dict(report), indent=2)


def render_payment_markdown(report: PaymentReport, source: str = "") -> str:
    """Render *report* as a Markdown payment terms report."""
    lines = ["# Payment Terms", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    kind_labels = {
        "present": "Payment clause present",
        "silent": "No payment clause",
    }
    lines.append(f"Payment terms: **{kind_labels.get(report.kind, report.kind)}**")
    lines.append("")
    if report.kind == "silent":
        lines.append(
            "No payment clause found — the contract states no "
            "payment terms in the body under review."
        )
        lines.append("")
        return "\n".join(lines)
    if report.clause_indices:
        lines.append(
            "Payment clause(s): "
            + ", ".join(f"clause {index}" for index in report.clause_indices)
        )
        lines.append("")
    due = f"{report.due_days} days" if report.due_days is not None else "Not stated"
    lines.append(f"- **Payment term:** {due}")
    lines.append(
        f"- **Late-payment interest:** {report.late_interest_rate or 'Not stated'}"
    )
    lines.append("- **Invoicing terms:** " + ("Yes" if report.invoicing else "No"))
    acceptance = (
        f"Yes — deemed acceptance within {report.acceptance_deadline_days} days"
        if report.acceptance_deadline_days is not None
        else ("Yes" if report.acceptance_gated else "No")
    )
    lines.append(f"- **Acceptance-gated:** {acceptance}")
    lines.append(f"- **Currency:** {report.currency or 'Not stated'}")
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
        lines.append("No payment issues — nothing here traps the reader.")
        lines.append("")
    return "\n".join(lines)

"""Golden set: labelled clause snippets the rule library is scored on.

Each case is one clause of contract wording plus the rule ids it *should*
trigger (``[]`` for a benign near-miss that must stay quiet). The set is
the ground truth for :mod:`legal_doc_reviewer.eval`: every rule has one
risky snippet that must fire and one benign snippet that must not, so an
over-greedy pattern — or a pattern that stopped matching — fails loudly.

Keep the risky and benign texts for a rule close in wording: the pair is
only a useful test when the benign version is the *ordinary* version of
the same clause, not an unrelated sentence.
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["GOLD_CASES", "GoldCase"]


@dataclass(frozen=True)
class GoldCase:
    """One labelled clause: the text and the rules it should trigger."""

    id: str
    text: str
    expected: tuple[str, ...] = ()


#: rule id -> (risky text, benign text)
_CASES: dict[str, tuple[str, str]] = {
    "unlimited-liability": (
        "The vendor's liability shall be unlimited and without any cap.",
        "Each party's total liability shall not exceed the fees paid in "
        "the twelve months before the claim.",
    ),
    "low-liability-cap": (
        "Aggregate liability shall not exceed one month's fees.",
        "Aggregate liability shall not exceed the fees paid in the twelve "
        "months before the claim.",
    ),
    "uncapped-indemnity": (
        "The supplier shall indemnify Acme against all losses, damages and "
        "claims without any limitation.",
        "The supplier shall indemnify Acme for losses caused by the "
        "supplier's negligence, up to the liability cap.",
    ),
    "one-sided-indemnity": (
        "Beta shall indemnify and hold harmless Acme at its sole cost.",
        "Each party shall indemnify the other for third-party claims "
        "arising from its own breach.",
    ),
    "termination-for-convenience": (
        "Either party may terminate this agreement for convenience.",
        "Either party may terminate this agreement for material breach "
        "that is not cured within 30 days.",
    ),
    "short-termination-notice": (
        "Either party may terminate on 7 days' written notice.",
        "Either party may terminate on 90 days' written notice.",
    ),
    "auto-renewal": (
        "This agreement shall automatically renew for successive one-year "
        "terms unless either party gives notice.",
        "This agreement ends on the expiry date unless both parties agree "
        "in writing to renew it.",
    ),
    "immediate-payment-on-termination": (
        "On termination, all unpaid fees become immediately due.",
        "On termination, fees for work already delivered remain payable "
        "on their normal due dates.",
    ),
    "steep-late-interest": (
        "Late payment accrues interest at 1.5% per month.",
        "Late payment accrues interest at 0.5% per month.",
    ),
    "long-payment-terms": (
        "Acme shall pay invoices within 90 days of receipt.",
        "Acme shall pay all undisputed invoices within 30 days of receipt.",
    ),
    "perpetual-confidentiality": (
        "Confidentiality obligations shall survive in perpetuity.",
        "Confidentiality obligations survive for three years after "
        "disclosure.",
    ),
    "broad-ip-assignment": (
        "All right, title and interest in all work product shall be the "
        "sole property of Acme.",
        "Acme owns the deliverables created for this engagement; the "
        "contractor keeps its pre-existing IP.",
    ),
    "unilateral-amendment": (
        "Acme reserves the right to amend these terms at any time without "
        "notice.",
        "No amendment is valid unless agreed in writing by both parties.",
    ),
    "non-compete": (
        "The contractor shall not directly compete with Acme for 12 months.",
        "Nothing in this agreement restricts either party's general "
        "business.",
    ),
}

GOLD_CASES: list[GoldCase] = [
    GoldCase(id=f"{rule_id}-risky", text=risky, expected=(rule_id,))
    for rule_id, (risky, _) in sorted(_CASES.items())
] + [
    GoldCase(id=f"{rule_id}-benign", text=benign, expected=())
    for rule_id, (_, benign) in sorted(_CASES.items())
]

#: Negated near-misses: wording that *contains* a risky phrase but
#: explicitly says it does not apply. Each must stay quiet — these are
#: the cases the rule ``exclusions`` exist for.
_NEGATION_CASES: list[GoldCase] = [
    GoldCase(
        id="auto-renewal-negated",
        text="This agreement shall not automatically renew; it ends on the "
        "expiry date unless both parties agree in writing.",
    ),
    GoldCase(
        id="auto-renewal-no-renewal",
        text="There is no automatic renewal under this agreement.",
    ),
    GoldCase(
        id="unlimited-liability-negated",
        text="Nothing in this agreement creates unlimited liability for "
        "either party.",
    ),
    GoldCase(
        id="termination-for-convenience-negated",
        text="Neither party may terminate this agreement for convenience; "
        "termination requires a material breach.",
    ),
    GoldCase(
        id="uncapped-indemnity-capped",
        text="Beta shall indemnify Acme for all losses up to the liability cap.",
    ),
]

GOLD_CASES += _NEGATION_CASES

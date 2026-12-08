"""Risk rule library: pattern-based checks for risky contract clauses.

Each :class:`Rule` is one named risk (a liability trap, a one-sided
indemnity, an auto-renewal, ...). A rule fires when any of its regexes
matches the clause text, or when its optional ``check`` callable returns a
matched excerpt (for risks that need a number, like a late-payment rate).

Rules are deliberately specific: a rule should fire on the risky wording,
not on the ordinary version of the same clause. Nothing here is legal
advice — the output is a review aid, and every finding carries a
plain-language explanation plus a suggested rewrite.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

__all__ = ["Rule", "RULES", "get_rule", "match_rule"]

#: Severity order, worst first — used to sort findings.
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass(frozen=True)
class Rule:
    """One named risk a contract clause can carry."""

    id: str
    title: str
    category: str
    severity: str  # "high" | "medium" | "low"
    patterns: tuple[str, ...] = ()
    check: Callable[[str], str | None] | None = None
    explanation: str = ""
    suggestion: str = ""

    def __post_init__(self) -> None:
        if self.severity not in SEVERITY_ORDER:
            raise ValueError(f"unknown severity: {self.severity!r}")
        if not self.patterns and self.check is None:
            raise ValueError(f"rule {self.id!r} has neither patterns nor a check")


def match_rule(rule: Rule, text: str) -> str | None:
    """Return the matched excerpt if *rule* fires on *text*, else ``None``."""
    for pattern in rule.patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            excerpt = match.group(0).strip()
            return excerpt if len(excerpt) <= 160 else excerpt[:157] + "..."
    if rule.check is not None:
        return rule.check(text)
    return None


def get_rule(rule_id: str) -> Rule:
    """Look a rule up by id; raises ``KeyError`` for unknown ids."""
    for rule in RULES:
        if rule.id == rule_id:
            return rule
    raise KeyError(f"unknown rule: {rule_id!r}")


def _late_interest_check(text: str) -> str | None:
    """Fire when late-payment interest is 1.0% per month or more (12%+/yr)."""
    match = re.search(
        r"interest (?:at|of) (\d+(?:\.\d+)?)\s*% per month", text, re.IGNORECASE
    )
    if match and float(match.group(1)) >= 1.0:
        return match.group(0)
    return None


RULES: list[Rule] = [
    # ---- Liability -----------------------------------------------------
    Rule(
        id="unlimited-liability",
        title="Unlimited liability",
        category="liability",
        severity="high",
        patterns=(
            r"unlimited liability",
            r"liability (?:is|shall be|will be) unlimited",
            r"liability (?:is|shall be|will be) not (?:limited|capped)",
            r"no (?:limit|cap) on (?:either party'?s|the|a party'?s) liability",
            r"liability.{0,60}without (?:any )?(?:limit|limitation|cap)",
        ),
        explanation=(
            "One party's liability has no ceiling, so a single claim could "
            "exceed everything the contract is worth."
        ),
        suggestion=(
            "Cap total liability at the fees paid in the 12 months before "
            "the claim (or another agreed multiple of fees)."
        ),
    ),
    Rule(
        id="low-liability-cap",
        title="Very low liability cap",
        category="liability",
        severity="medium",
        patterns=(
            r"liability.{0,80}not exceed (?:one|1|a single) month(?:'s)? fees",
            r"aggregate liability.{0,60}not exceed (?:\$|USD\s*)?1,?000\b",
        ),
        explanation=(
            "The liability cap is so low (one month's fees, or a small fixed "
            "sum) that it is effectively no protection at all."
        ),
        suggestion=(
            "Raise the cap to at least the fees paid in the 12 months before "
            "the claim."
        ),
    ),
    # ---- Indemnity -----------------------------------------------------
    Rule(
        id="uncapped-indemnity",
        title="Uncapped indemnity",
        category="indemnity",
        severity="high",
        patterns=(
            r"indemnif\w+.{0,120}without (?:any )?(?:limit|limitation|cap)",
            r"indemnif\w+.{0,120}all (?:losses|damages|claims|liabilities|costs)",
            r"indemnif\w+.{0,120}unlimited",
        ),
        explanation=(
            "The indemnity has no ceiling: one third-party claim could be "
            "passed through in full, whatever it costs."
        ),
        suggestion=(
            "Cap the indemnity at the same level as the liability cap, and "
            "carve out claims caused by the other party."
        ),
    ),
    Rule(
        id="one-sided-indemnity",
        title="One-sided indemnity at the indemnifier's sole cost",
        category="indemnity",
        severity="medium",
        patterns=(
            r"indemnif\w+.{0,100}at (?:its|their) sole (?:cost|expense)",
            r"indemnif\w+.{0,100}in (?:its|their) sole discretion",
            r"shall indemnify, defend and hold harmless.{0,80}at (?:its|their) own expense",
        ),
        explanation=(
            "Only one side indemnifies, and it must do so entirely at its "
            "own cost — including defence costs it cannot control."
        ),
        suggestion=(
            "Make the indemnity mutual, and give the indemnifier the right "
            "to control (or at least approve) the defence and any settlement."
        ),
    ),
]

# ---- Termination / renewal -------------------------------------------
RULES.extend(
    [
        Rule(
            id="termination-for-convenience",
            title="Termination for convenience",
            category="termination",
            severity="medium",
            patterns=(
                r"terminat\w+.{0,60}for convenience",
                r"terminat\w+.{0,60}at any time.{0,40}without cause",
                r"terminat\w+.{0,60}without cause",
            ),
            explanation=(
                "Either side can walk away without a breach — the work, "
                "investment or pipeline built around the contract can be "
                "ended at will."
            ),
            suggestion=(
                "Limit termination for convenience to after an initial term, "
                "require longer notice, or add a wind-down / payment for "
                "work already done."
            ),
        ),
        Rule(
            id="short-termination-notice",
            title="Very short termination notice (14 days or less)",
            category="termination",
            severity="medium",
            patterns=(
                r"terminat\w+.{0,80}(?:on )?(?:[1-9]|1[0-4])\s+days?['\u2019]?\s+(?:written\s+)?notice",
            ),
            explanation=(
                "Two weeks or less to wind down, hand over, or replace a "
                "supplier is rarely enough in practice."
            ),
            suggestion=(
                "Ask for at least 30 days' notice (90 for a service you "
                "depend on), with a handover obligation."
            ),
        ),
        Rule(
            id="auto-renewal",
            title="Auto-renewal",
            category="termination",
            severity="medium",
            patterns=(
                r"automatically renew\w*",
                r"auto-?renew\w*",
                r"shall renew for successive .*terms unless",
                r"renew\w*.{0,40}unless (?:either party )?gives (?:written )?notice",
            ),
            explanation=(
                "The contract rolls over by itself unless someone remembers "
                "to cancel in time — easy to miss, and the renewal term may "
                "be long."
            ),
            suggestion=(
                "Add a renewal reminder (for example 60 days before), cap "
                "the renewal term, or require an explicit opt-in to renew."
            ),
        ),
        Rule(
            id="immediate-payment-on-termination",
            title="All fees become immediately due on termination",
            category="termination",
            severity="low",
            patterns=(
                r"all (?:unpaid )?fees.{0,40}immediately due",
                r"upon termination.{0,60}all (?:amounts|fees).{0,40}(?:immediately )?due",
            ),
            explanation=(
                "Ending the contract accelerates every unpaid fee at once, "
                "even for work not yet delivered."
            ),
            suggestion=(
                "Limit acceleration to fees for work already delivered and "
                "accepted."
            ),
        ),
    ]
)

# Late-interest rule needs a numeric check, so it lives with the helper.
RULES.append(
    Rule(
        id="steep-late-interest",
        title="Steep late-payment interest (1%+/month)",
        category="payment",
        severity="medium",
        check=_late_interest_check,
        explanation=(
            "Late-payment interest of 1% per month is 12% a year or more — "
            "expensive for a short delay, and it compounds the cost of any "
            "genuine invoice dispute."
        ),
        suggestion=(
            "Negotiate the rate down (for example 0.5% per month) and make "
            "clear it only applies to undisputed amounts."
        ),
    )
)

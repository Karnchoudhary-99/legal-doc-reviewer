"""Risk rule library: pattern-based checks for risky contract clauses.

Each :class:`Rule` is one named risk (a liability trap, a one-sided
indemnity, an auto-renewal, ...). A rule fires when any of its regexes
matches the clause text, or when its optional ``check`` callable returns a
matched excerpt (for risks that need a number, like a late-payment rate).

Rules are deliberately specific: a rule should fire on the risky wording,
not on the ordinary version of the same clause. Nothing here is legal
advice — the output is a review aid, and every finding carries a
plain-language explanation plus a suggested rewrite.

Negation guard: a rule may also carry ``exclusions`` — regexes for the
*negated* wording of the same risk ("shall not automatically renew",
"nothing creates unlimited liability"). When an exclusion matches, the
rule does not fire even if a pattern matched: the clause is explicitly
saying the risky thing does *not* apply, and flagging it would be a
false positive. The golden set has a benign near-miss for every
exclusion, so a missing or over-broad exclusion fails loudly.

Automatic fix: a rule may also carry ``fix_pattern`` + ``fix_replacement``
— a regex for the risky wording and the safer wording to substitute for
it. When both are set, the ``fix`` command can rewrite the clause
automatically (a draft, to be reviewed — never a silent edit). Rules
whose safe rewrite needs a judgment call (which IP is pre-existing,
which competitors a non-compete names) carry no fix and are reported
as manual-only. Every fix is verified by the test suite: applying it
to the rule's golden risky case must stop the rule firing.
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
    exclusions: tuple[str, ...] = ()  # negated wording: never fires
    fix_pattern: str = ""  # risky wording to rewrite ("" = manual-only)
    fix_replacement: str = ""  # safer wording substituted for the match

    @property
    def auto_fixable(self) -> bool:
        """True when this rule carries an automatic fix."""
        return bool(self.fix_pattern and self.fix_replacement)

    def __post_init__(self) -> None:
        if self.severity not in SEVERITY_ORDER:
            raise ValueError(f"unknown severity: {self.severity!r}")
        if not self.patterns and self.check is None:
            raise ValueError(f"rule {self.id!r} has neither patterns nor a check")
        if bool(self.fix_pattern) != bool(self.fix_replacement):
            raise ValueError(
                f"rule {self.id!r} needs both fix_pattern and "
                "fix_replacement, or neither"
            )
        for pattern in (*self.patterns, *self.exclusions):
            try:
                re.compile(pattern)
            except re.error as exc:
                raise ValueError(
                    f"rule {self.id!r} has an invalid regex {pattern!r}: {exc}"
                ) from exc
        if self.fix_pattern:
            try:
                re.compile(self.fix_pattern)
            except re.error as exc:
                raise ValueError(
                    f"rule {self.id!r} has an invalid fix regex "
                    f"{self.fix_pattern!r}: {exc}"
                ) from exc


def _excluded(rule: Rule, text: str) -> bool:
    """True when *text* states the negated form of *rule*'s risk."""
    return any(
        re.search(pattern, text, re.IGNORECASE) for pattern in rule.exclusions
    )


def match_rule(rule: Rule, text: str) -> str | None:
    """Return the matched excerpt if *rule* fires on *text*, else ``None``.

    An exclusion match suppresses the rule even when a pattern matched.
    """
    if _excluded(rule, text):
        return None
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
        exclusions=(
            r"no (?:unlimited|uncapped) liability",
            r"nothing.{0,40}unlimited liability",
            r"(?:shall|will) not (?:create|impose).{0,40}unlimited liability",
        ),
        explanation=(
            "One party's liability has no ceiling, so a single claim could "
            "exceed everything the contract is worth."
        ),
        suggestion=(
            "Cap total liability at the fees paid in the 12 months before "
            "the claim (or another agreed multiple of fees)."
        ),
        # "no limit on X liability" is left manual: no single replacement
        # reads well for that phrasing.
        fix_pattern=(
            r"liability (?:is|shall be|will be) unlimited"
            r"|unlimited liability"
            r"|liability.{0,60}without (?:any )?(?:limit|limitation|cap)"
        ),
        fix_replacement=(
            "liability is capped at the fees paid in the 12 months "
            "before the claim"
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
        fix_pattern=(
            r"liability.{0,80}not exceed (?:one|1|a single) month(?:'s)? fees"
            r"|aggregate liability.{0,60}not exceed (?:\$|USD\s*)?1,?000\b"
        ),
        fix_replacement=(
            "liability shall not exceed the fees paid in the twelve "
            "months before the claim"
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
        exclusions=(
            r"indemnif\w+.{0,120}up to (?:the )?(?:liability )?cap",
        ),
        explanation=(
            "The indemnity has no ceiling: one third-party claim could be "
            "passed through in full, whatever it costs."
        ),
        suggestion=(
            "Cap the indemnity at the same level as the liability cap, and "
            "carve out claims caused by the other party."
        ),
        fix_pattern=(
            r"indemnif\w+.{0,120}without (?:any )?(?:limit|limitation|cap)"
            r"|indemnif\w+.{0,120}all (?:losses|damages|claims|liabilities|costs)"
            r"|indemnif\w+.{0,120}unlimited"
        ),
        fix_replacement=(
            "indemnify the other party for losses caused by its own "
            "negligence, up to the liability cap"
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
        fix_pattern=(
            r"indemnif\w+.{0,100}at (?:its|their) sole (?:cost|expense)"
            r"|indemnif\w+.{0,100}in (?:its|their) sole discretion"
            r"|shall indemnify, defend and hold harmless.{0,80}"
            r"at (?:its|their) own expense"
        ),
        fix_replacement=(
            "indemnify the other party at each party's own cost for "
            "claims arising from its own breach"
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
            exclusions=(
                r"(?:neither party|no party) may terminat\w+.{0,40}for convenience",
                r"may not terminat\w+.{0,40}for convenience",
                r"terminat\w+.{0,40}for convenience.{0,40}is not (?:permitted|allowed)",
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
            fix_pattern=r"terminat\w+.{0,60}for convenience",
            fix_replacement=(
                "terminate this agreement for material breach that is "
                "not cured within 30 days"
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
            fix_pattern=(
                r"(?:on )?(?:[1-9]|1[0-4])\s+days?['\u2019]?\s+"
                r"(?:written\s+)?notice"
            ),
            fix_replacement="on 90 days' written notice",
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
            exclusions=(
                r"(?:shall|will|does) not (?:automatically )?renew",
                r"no automatic(?:al)? renewal",
                r"does not (?:automatically )?renew",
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
            fix_pattern=(
                r"automatically renew\w*"
                r"(?: for successive [^.]*?terms)?"
                r"(?: unless either party gives (?:written )?notice)?"
            ),
            fix_replacement=(
                "end on the expiry date unless both parties agree in "
                "writing to renew it"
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
            fix_pattern=(
                r"all (?:unpaid )?fees.{0,40}immediately due"
                r"|upon termination.{0,60}all (?:amounts|fees).{0,40}"
                r"(?:immediately )?due"
            ),
            fix_replacement=(
                "fees for work already delivered and accepted remain "
                "payable on their normal due dates"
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
        fix_pattern=r"interest (?:at|of) (\d+(?:\.\d+)?)\s*% per month",
        fix_replacement="interest at 0.5% per month",
    )
)

# ---- Payment terms / confidentiality / IP / misc -----------------------
RULES.extend(
    [
        Rule(
            id="long-payment-terms",
            title="Very long payment terms (90+ days)",
            category="payment",
            severity="low",
            patterns=(
                r"within (?:9[0-9]|1[0-9]{2}) days of (?:receipt|invoice)",
                r"net (?:90|120)\b",
                r"payable (?:within )?(?:9[0-9]|1[0-9]{2}) days",
            ),
            explanation=(
                "Getting paid 90 days or more after invoicing ties up cash "
                "for a whole quarter — a real cost for a small supplier."
            ),
            suggestion=(
                "Ask for net 30 terms, or milestone payments as work is "
                "delivered."
            ),
            fix_pattern=(
                r"within (?:9[0-9]|1[0-9]{2}) days of (?:receipt|invoice)"
                r"|net (?:90|120)\b"
                r"|payable (?:within )?(?:9[0-9]|1[0-9]{2}) days"
            ),
            fix_replacement="within 30 days",
        ),
        Rule(
            id="perpetual-confidentiality",
            title="Perpetual confidentiality obligation",
            category="confidentiality",
            severity="low",
            patterns=(
                r"confidentiality.{0,80}(?:in perpetuity|indefinitely|for an indefinite period)",
                r"obligations? of confidentiality.{0,60}survive.{0,40}in perpetuity",
            ),
            explanation=(
                "Confidentiality that never expires is hard to comply with "
                "forever — staff change, and information ages."
            ),
            suggestion=(
                "Time-box confidentiality (for example 3–5 years after "
                "disclosure), keeping trade secrets perpetual instead."
            ),
            fix_pattern=(
                r"confidentiality.{0,80}"
                r"(?:in perpetuity|indefinitely|for an indefinite period)"
                r"|obligations? of confidentiality.{0,60}survive.{0,40}"
                r"in perpetuity"
            ),
            fix_replacement=(
                "Confidentiality obligations survive for three years "
                "after disclosure"
            ),
        ),
        Rule(
            id="broad-ip-assignment",
            title="Broad IP assignment (all work product)",
            category="ip",
            severity="high",
            patterns=(
                r"all (?:right, title and interest|intellectual property).{0,80}(?:shall be|is) the sole (?:and exclusive )?property",
                r"assigns? all right, title and interest in (?:and to )?all work product",
                r"work made for hire.{0,60}all (?:inventions|intellectual property|work product)",
            ),
            explanation=(
                "Everything created — even background IP or work done "
                "outside the project — is assigned away, with nothing "
                "retained."
            ),
            suggestion=(
                "Limit the assignment to deliverables created for this "
                "engagement, and keep a licence back for your pre-existing "
                "IP and general know-how."
            ),
            # No automatic fix: a safe rewrite needs to know which IP is
            # pre-existing and which is a deliverable — a judgment call.
        ),
        Rule(
            id="unilateral-amendment",
            title="Unilateral amendment without notice",
            category="general",
            severity="high",
            patterns=(
                r"may (?:amend|modify|change).{0,80}(?:at any time|in (?:its|their) sole discretion).{0,40}without (?:prior )?notice",
                r"reserves? the right to (?:amend|modify|change).{0,60}(?:at any time|without notice)",
            ),
            explanation=(
                "One side can rewrite the deal after signing, without even "
                "telling the other side."
            ),
            suggestion=(
                "Require written notice and the other party's consent for "
                "any amendment."
            ),
            fix_pattern=(
                r"may (?:amend|modify|change).{0,80}"
                r"(?:at any time|in (?:its|their) sole discretion).{0,40}"
                r"without (?:prior )?notice"
                r"|reserves? the right to (?:amend|modify|change).{0,60}"
                r"(?:at any time|without notice)"
            ),
            fix_replacement=(
                "may amend these terms only with the written agreement "
                "of both parties"
            ),
        ),
        Rule(
            id="non-compete",
            title="Non-compete restriction",
            category="general",
            severity="medium",
            patterns=(
                r"shall not (?:(?:directly|indirectly|directly or indirectly) )?compete",
                r"non-?compete.{0,60}for (?:a period of )?\d+ (?:months|years)",
            ),
            explanation=(
                "A non-compete limits what you can do after the contract "
                "ends — its scope and length matter more than its presence."
            ),
            suggestion=(
                "Narrow it to named competitors and a short period, and "
                "check it is enforceable in the governing-law jurisdiction."
            ),
            # No automatic fix: naming the competitors and the period is
            # a negotiation decision, not a wording swap.
        ),
    ]
)

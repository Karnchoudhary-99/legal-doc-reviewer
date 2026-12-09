"""Contract-type detection: what kind of contract is this?

A review reads differently by type — an NDA lives or dies on its
confidentiality clause, a lease on rent and termination, an employment
agreement on non-compete and IP assignment. Before any of that, the
reviewer needs to know what they are looking at, so the full review
and the executive summary name the type up front.

Detection is heuristic, never invented: the title line is checked
first (a document titled "Non-Disclosure Agreement" is an NDA), then
the body is scored against per-type signal phrases. A type wins only
when its score clears the threshold; otherwise the type is
``"unknown"`` and the report says so instead of guessing. The
confidence is "high" for a title match, "medium" for strong body
evidence, "low" for a single weak signal.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

__all__ = ["ContractType", "detect_contract_type", "from_slug"]

#: Human-readable labels, in the order types are tried on a tie.
_LABELS = {
    "nda": "Non-Disclosure Agreement",
    "msa": "Master Services Agreement",
    "services": "Services Agreement",
    "employment": "Employment Agreement",
    "lease": "Lease Agreement",
    "saas": "SaaS Subscription Agreement",
}

#: Title phrases, checked against the first non-empty line. A title
#: match is decisive on its own (confidence "high").
_TITLE_PATTERNS = {
    "nda": (
        r"non[\s-]?disclosure|non[\s-]?disclosure agreement|\bnda\b|"
        r"confidentiality agreement"
    ),
    "msa": r"master services agreement|\bmsa\b",
    "services": r"services agreement|statement of work|\bsow\b",
    "employment": r"employment agreement|offer of employment|"
    r"employment contract",
    "lease": r"lease agreement|residential lease|commercial lease|"
    r"rental agreement",
    "saas": r"software as a service|saas subscription|"
    r"subscription agreement|terms of service",
}

#: Body signals: (regex, weight, description). Title aside, a type
#: needs a score of at least 4 to win — one strong phrase (3) plus a
#: supporting one (1), or two strong ones.
_SIGNALS = {
    "nda": [
        (r"confidential information", 3, "confidential-information clause"),
        (r"receiving party", 2, "'receiving party' language"),
        (r"disclosing party", 2, "'disclosing party' language"),
        (r"shall not disclose", 2, "non-disclosure obligation"),
        (r"return or destroy", 1, "return-or-destroy clause"),
    ],
    "msa": [
        (r"statement of work", 3, "statement-of-work reference"),
        (r"master services agreement", 3, "MSA self-reference"),
        (r"each statement of work", 2, "per-SOW ordering"),
        (r"services described in", 1, "services-by-SOW wording"),
    ],
    "services": [
        (r"provide the services", 2, "services provision"),
        (r"scope of services", 2, "scope-of-services clause"),
        (r"service levels?", 1, "service-level wording"),
        (r"deliverables", 1, "deliverables wording"),
    ],
    "employment": [
        (r"employee shall", 2, "employee obligations"),
        (r"position of", 2, "job-position clause"),
        (r"salary|base salary", 2, "salary clause"),
        (r"non[\s-]?compete", 1, "non-compete clause"),
        (r"probation", 1, "probation clause"),
    ],
    "lease": [
        (r"monthly rent", 3, "monthly-rent clause"),
        (r"landlord", 2, "'landlord' language"),
        (r"tenant shall", 2, "tenant obligations"),
        (r"security deposit", 2, "security-deposit clause"),
        (r"premises", 1, "premises wording"),
    ],
    "saas": [
        (r"subscription (term|fees?)", 3, "subscription wording"),
        (r"service availability|uptime", 2, "availability/SLA wording"),
        (r"user accounts?", 1, "user-account wording"),
        (r"data processing", 1, "data-processing clause"),
    ],
}

_THRESHOLD = 4


@dataclass(frozen=True)
class ContractType:
    """The detected type of a contract (or ``"unknown"``)."""

    type: str  # slug in _LABELS, or "unknown"
    label: str  # human-readable name, or "Unknown"
    confidence: str  # "high" | "medium" | "low" | "none"
    signals: tuple[str, ...] = ()  # descriptions of what fired

    @property
    def known(self) -> bool:
        return self.type != "unknown"


def from_slug(slug: str) -> ContractType:
    """A :class:`ContractType` for a known slug (user override).

    The user knows the type better than the heuristic, so an override
    is reported with "high" confidence and the signal "user override".
    Raises ``ValueError`` for an unknown slug.
    """
    if slug not in _LABELS:
        raise ValueError(f"unknown contract type: {slug!r}")
    return ContractType(
        type=slug,
        label=_LABELS[slug],
        confidence="high",
        signals=("user override",),
    )


def _title(text: str) -> str:
    """The first non-empty line, where contract titles live."""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped:
            return stripped
    return ""


def detect_contract_type(text: str) -> ContractType:
    """Detect the type of the contract in *text*.

    Title first, then body signals. Returns ``"unknown"`` with
    confidence ``"none"`` when nothing clears the threshold, rather
    than guessing.
    """
    title = _title(text)
    for slug, pattern in _TITLE_PATTERNS.items():
        if re.search(pattern, title, re.IGNORECASE):
            return ContractType(
                type=slug,
                label=_LABELS[slug],
                confidence="high",
                signals=(f"title: {title!r}",),
            )
    lowered = text.lower()
    best_slug: str | None = None
    best_score = 0
    best_signals: list[str] = []
    for slug, signals in _SIGNALS.items():
        score = 0
        fired: list[str] = []
        for pattern, weight, description in signals:
            if re.search(pattern, lowered):
                score += weight
                fired.append(description)
        if score > best_score:
            best_slug, best_score, best_signals = slug, score, fired
    if best_slug is None or best_score < _THRESHOLD:
        return ContractType(
            type="unknown", label="Unknown", confidence="none"
        )
    confidence = "medium" if best_score >= 6 else "low"
    return ContractType(
        type=best_slug,
        label=_LABELS[best_slug],
        confidence=confidence,
        signals=tuple(best_signals),
    )

"""Internal conflict detection for a contract.

A contract can contradict itself: one clause says termination needs
30 days' notice and another says 90; the liability cap is $10,000 in
one clause and $50,000 in another; the governing law is Delaware in
one place and California in another. These are usually template
leftovers or a renumbering that missed a spot — and they are exactly
the kind of thing that turns into a dispute, because each side can
point at "its" clause.

This module extracts the comparable values a contract states for
five concepts — termination notice, renewal notice, liability cap,
governing law, payment terms — and flags a concept whenever two
clauses state *different* values for it. The same value restated in
two places is consistent, not a conflict, and is not flagged.

Three guards keep the check honest:

* *Different concepts stay apart.* A 30-day termination notice and
  a 90-day renewal notice are not a conflict — they are different
  obligations — so notice periods are extracted per concept
  (termination vs renewal).
* *Qualified caps stay apart.* A cap "per claim" and a cap "in the
  aggregate" are different caps, so liability-cap values are only
  compared within the same qualifier (unqualified, per-claim,
  aggregate). A sentence that says both ("$10,000 per claim, $50,000
  in the aggregate") contributes one value per qualifier.
* *Nothing is invented.* A value is reported exactly as written,
  with the clause that states it and the sentence it came from, and
  a concept with no extractable value is simply not checked — the
  report says which concepts were checked and how many values each
  had, so silence never looks like a check that did not run.

Number words are understood ("thirty (30) days", "thirty days",
"ninety days"), money understands commas, decimals and
million/billion ("$1.5 million" is 1,500,000), and governing law is
normalised ("the laws of the State of Delaware" and "Delaware law"
are the same jurisdiction).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "Conflict",
    "ConflictsReport",
    "ExtractedValue",
    "check_conflicts",
    "conflicts_to_dict",
    "render_conflicts_json",
    "render_conflicts_markdown",
]

#: Concepts this module checks, in report order.
CONCEPTS = (
    "termination_notice",
    "renewal_notice",
    "liability_cap",
    "governing_law",
    "payment_terms",
)

#: Human-readable label per concept.
CONCEPT_LABELS = {
    "termination_notice": "Termination notice period",
    "renewal_notice": "Renewal notice period",
    "liability_cap": "Liability cap",
    "governing_law": "Governing law",
    "payment_terms": "Payment terms",
}

#: Number words, for day counts written out ("thirty days").
_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}


#: A day count: digits, or a number word, optionally followed by the
#: digits in parentheses ("thirty (30) days" — the digits win).
#: Built by :func:`_count` with a group-name suffix, because the same
#: named group cannot appear twice in one pattern.
def _count(suffix: str) -> str:
    words = (
        "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
        "|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen"
        "|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
    )
    return (
        rf"(?P<num{suffix}>\d+|{words})"
        rf"(?:\s*\(\s*(?P<digits{suffix}>\d+)\s*\))?"
    )


#: "30 days' notice" / "thirty days written notice" / "notice of 90 days".
_NOTICE = re.compile(
    rf"""\b{_count("_a")}\s+days?['\u2019]?\s+(?:written\s+)?notice\b
        |\bnotice\s+of\s+{_count("_b")}\s+days?\b""",
    re.IGNORECASE | re.VERBOSE,
)

#: "$10,000" / "USD 50,000" / "$1.5 million" / "2 million dollars".
#: No leading ``\b`` — ``$`` is a non-word character, so a word
#: boundary never sits before it and ``\b\$10,000`` can never match.
_MONEY = re.compile(
    r"""(?<!\w)(?:(?P<cur>\$|USD|US\$)\s*)?
        (?P<amount>\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)
        \s*(?P<scale>million|billion)?\s*(?:dollars?\b)?""",
    re.IGNORECASE | re.VERBOSE,
)

#: Qualifiers that make a liability cap a different cap.
_CAP_QUALIFIERS = (
    ("per claim", re.compile(r"\bper\s+claim\b", re.IGNORECASE)),
    ("per incident", re.compile(r"\bper\s+(?:incident|occurrence)\b", re.IGNORECASE)),
    ("aggregate", re.compile(r"\b(?:in\s+the\s+)?aggregate\b", re.IGNORECASE)),
)

#: "laws of the State of Delaware" / "governed by the laws of
#: California" / "Delaware law shall govern".
_GOVERNING_LAW = re.compile(
    r"""\b(?:laws?\s+of\s+(?:the\s+state\s+of\s+)?|governed\s+by\s+
        (?:the\s+)?laws?\s+of\s+(?:the\s+state\s+of\s+)?)
        (?P<place>[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)*)
        |(?P<place2>[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)*)\s+
        laws?\s+shall\s+govern\b""",
    re.IGNORECASE | re.VERBOSE,
)

#: "net 30" / "within 30 days of receipt" / "payable within 14 days".
_PAYMENT = re.compile(
    rf"""\bnet\s+{_count("_a")}\b
        |\bwithin\s+{_count("_b")}\s+days?\s+of\s+(?:receipt|invoice)\b
        |\bpayable\s+within\s+{_count("_c")}\s+days?\b""",
    re.IGNORECASE | re.VERBOSE,
)

#: Sentence boundary: a period/exclamation/question mark followed by
#: whitespace and a capital — "1.5%" and "U.S." do not split.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])")

# Words that can follow a governing-law place name without being part
# of it ("laws of Delaware and the parties agree …" — "and" ends it).
_PLACE_STOPWORDS = frozenset(
    {"and", "or", "the", "shall", "will", "for", "in", "of", "to"}
)


def _count_value(match: re.Match) -> int:
    """The day count a ``_count`` match states, as an int.

    Digits in parentheses win ("thirty (30)" is 30); otherwise the
    digits themselves, or the number word. The match may carry the
    count under any ``_count`` suffix — the first populated group
    wins.
    """
    for name, value in match.groupdict().items():
        if name.startswith("digits") and value is not None:
            return int(value)
    for name, value in match.groupdict().items():
        if name.startswith("num") and value is not None:
            if value.isdigit():
                return int(value)
            return _NUMBER_WORDS[value.lower()]
    raise ValueError(f"no day count in match: {match.group(0)!r}")


def _money_value(match: re.Match) -> int | None:
    """The dollar amount a ``_MONEY`` match states, or None.

    A bare number with no currency marker and no scale is not money
    ("30 days" is not $30) — it needs ``$``/``USD``/``dollars`` or a
    million/billion scale to count.
    """
    has_currency = match.group("cur") is not None
    has_scale = match.group("scale") is not None
    tail = match.group(0).lower()
    has_dollars_word = "dollar" in tail
    if not (has_currency or has_scale or has_dollars_word):
        return None
    amount = float(match.group("amount").replace(",", ""))
    scale = (match.group("scale") or "").lower()
    if scale == "million":
        amount *= 1_000_000
    elif scale == "billion":
        amount *= 1_000_000_000
    return int(amount)


def _sentences(body: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_END.split(body) if s.strip()]


def _cap_qualifier_near(sentence: str, start: int, end: int) -> str:
    """The liability-cap qualifier nearest one amount, or "".

    Qualifiers usually sit next to the amount they qualify — "$10,000
    per claim", "liability in the aggregate shall not exceed $50,000"
    — so the search is a window around the amount, after it first,
    then before it. A sentence stating two caps with different
    qualifiers ("$10,000 per claim, $50,000 in the aggregate") gives
    each amount its own qualifier, so the two are never compared.
    """
    for window in (sentence[end : end + 40], sentence[max(0, start - 40) : start]):
        for label, pattern in _CAP_QUALIFIERS:
            if pattern.search(window):
                return label
    return ""


def _normalize_place(raw: str) -> tuple[str, str]:
    """Normalise a governing-law place name for comparison.

    Returns ``(display, normalized)``: the display keeps the place as
    written ("New York"), the normalised key is lowercased, so "the
    State of Delaware" and "Delaware" compare equal. Words after a
    stopword ("Delaware and the parties agree …") are not part of the
    place — the capture is greedy, the stopword list trims it.
    """
    words = raw.split()
    kept = [words[0]] if words else []
    for word in words[1:]:
        if word.lower() in _PLACE_STOPWORDS:
            break
        kept.append(word)
    display = " ".join(kept)
    return display, display.lower()


@dataclass(frozen=True)
class ExtractedValue:
    """One comparable value, exactly as written, with its source.

    ``normalized`` is the comparison key ("90", "10000", "delaware");
    ``display`` is the value as written ("90 days", "$10,000",
    "Delaware"). ``qualifier`` separates caps that are different caps
    ("per claim" vs "aggregate"); values are only compared within the
    same qualifier.
    """

    concept: str
    display: str
    normalized: str
    clause_index: int
    clause_heading: str
    excerpt: str
    qualifier: str = ""

    @property
    def label(self) -> str:
        """Human-readable concept label."""
        return CONCEPT_LABELS.get(self.concept, self.concept)


@dataclass(frozen=True)
class Conflict:
    """Two or more clauses stating different values for one concept."""

    concept: str
    values: tuple[ExtractedValue, ...]

    @property
    def label(self) -> str:
        """Human-readable concept label."""
        return CONCEPT_LABELS.get(self.concept, self.concept)


@dataclass(frozen=True)
class ConflictsReport:
    """The conflict check over one contract.

    ``values`` holds every value extracted (a concept restated with
    the same value is consistent and appears here, not in
    ``conflicts``). ``concepts_checked`` lists the concepts that had
    at least one value — a concept with no value is not checked, and
    the report says so by omission here and in the renderers.
    """

    conflicts: tuple[Conflict, ...] = ()
    values: tuple[ExtractedValue, ...] = ()

    @property
    def concepts_checked(self) -> tuple[str, ...]:
        """Concepts with at least one extracted value, in order."""
        seen = {value.concept for value in self.values}
        return tuple(c for c in CONCEPTS if c in seen)

    def values_for(self, concept: str) -> tuple[ExtractedValue, ...]:
        """All extracted values for *concept*, in clause order."""
        return tuple(v for v in self.values if v.concept == concept)


def _notice_values(sentence: str, index: int, heading: str) -> list[ExtractedValue]:
    """Notice periods stated in *sentence*, per concept.

    A sentence about termination ("terminate … on 30 days' notice")
    is a termination notice; a sentence about renewal ("renew …
    unless 90 days' notice") is a renewal notice; a sentence about
    neither is not a notice period at all. One sentence can state
    both, when it mentions both ("either party may terminate or
    renew on 30 days' notice" is one value under each concept only
    when the sentence names both — in practice it names one).
    """
    found: list[ExtractedValue] = []
    low = sentence.lower()
    concepts: list[str] = []
    if "terminat" in low:
        concepts.append("termination_notice")
    if "renew" in low:
        concepts.append("renewal_notice")
    if not concepts:
        return found
    for match in _NOTICE.finditer(sentence):
        days = _count_value(match)
        for concept in concepts:
            found.append(
                ExtractedValue(
                    concept=concept,
                    display=f"{days} days",
                    normalized=str(days),
                    clause_index=index,
                    clause_heading=heading,
                    excerpt=sentence,
                )
            )
    return found


def _cap_values(sentence: str, index: int, heading: str) -> list[ExtractedValue]:
    """Liability caps stated in *sentence*.

    Only sentences about liability or caps ("liability shall not
    exceed $10,000", "the cap is $50,000") — a price elsewhere in the
    contract is not a cap. The qualifier ("per claim", "aggregate")
    travels with the value so different caps are never compared.
    """
    low = sentence.lower()
    if "liab" not in low and "cap" not in low:
        return []
    found: list[ExtractedValue] = []
    for match in _MONEY.finditer(sentence):
        amount = _money_value(match)
        if amount is None:
            continue
        found.append(
            ExtractedValue(
                concept="liability_cap",
                display=f"${amount:,}",
                normalized=str(amount),
                clause_index=index,
                clause_heading=heading,
                excerpt=sentence,
                qualifier=_cap_qualifier_near(sentence, match.start(), match.end()),
            )
        )
    return found


def _law_values(sentence: str, index: int, heading: str) -> list[ExtractedValue]:
    """Governing-law jurisdictions stated in *sentence*."""
    found: list[ExtractedValue] = []
    for match in _GOVERNING_LAW.finditer(sentence):
        raw = match.group("place") or match.group("place2")
        if raw is None or not raw[0].isupper():
            # "the laws of physics" is not a jurisdiction — a real
            # governing-law place is capitalised.
            continue
        display, normalized = _normalize_place(raw)
        if not normalized:
            continue
        found.append(
            ExtractedValue(
                concept="governing_law",
                display=display,
                normalized=normalized,
                clause_index=index,
                clause_heading=heading,
                excerpt=sentence,
            )
        )
    return found


def _payment_values(sentence: str, index: int, heading: str) -> list[ExtractedValue]:
    """Payment terms stated in *sentence*.

    Only sentences about payment ("pay", "invoice", "fees") — a
    "within 30 days" deadline in a termination clause is a notice
    period, not a payment term.
    """
    low = sentence.lower()
    if "pay" not in low and "invoice" not in low and "fee" not in low:
        return []
    found: list[ExtractedValue] = []
    for match in _PAYMENT.finditer(sentence):
        days = _count_value(match)
        found.append(
            ExtractedValue(
                concept="payment_terms",
                display=f"net {days}"
                if "net" in match.group(0).lower()
                else f"{days} days",
                normalized=str(days),
                clause_index=index,
                clause_heading=heading,
                excerpt=sentence,
            )
        )
    return found


def _extract_values(text: str) -> list[ExtractedValue]:
    """Every comparable value in *text*, in clause order."""
    found: list[ExtractedValue] = []
    for index, (heading, body) in enumerate(split_clauses(text), 1):
        for sentence in _sentences(body):
            found.extend(_notice_values(sentence, index, heading))
            found.extend(_cap_values(sentence, index, heading))
            found.extend(_law_values(sentence, index, heading))
            found.extend(_payment_values(sentence, index, heading))
    return found


def check_conflicts(text: str) -> ConflictsReport:
    """Find internal contradictions in *text*.

    Values are grouped by concept (and, for liability caps, by
    qualifier); a group with two or more distinct values is one
    conflict listing every distinct value. A value restated
    identically is consistent and never flagged.
    """
    values = _extract_values(text)
    conflicts: list[Conflict] = []
    for concept in CONCEPTS:
        groups: dict[str, list[ExtractedValue]] = {}
        for value in values:
            if value.concept != concept:
                continue
            groups.setdefault(value.qualifier, []).append(value)
        for group in groups.values():
            distinct: dict[str, ExtractedValue] = {}
            for value in group:
                distinct.setdefault(value.normalized, value)
            if len(distinct) > 1:
                conflicts.append(
                    Conflict(concept=concept, values=tuple(distinct.values()))
                )
    return ConflictsReport(conflicts=tuple(conflicts), values=tuple(values))


def _value_dict(value: ExtractedValue) -> dict:
    data: dict = {
        "concept": value.concept,
        "display": value.display,
        "normalized": value.normalized,
        "clause_index": value.clause_index,
        "clause_heading": value.clause_heading,
        "excerpt": value.excerpt,
    }
    if value.qualifier:
        data["qualifier"] = value.qualifier
    return data


def conflicts_to_dict(report: ConflictsReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "conflicts": [
            {
                "concept": conflict.concept,
                "label": conflict.label,
                "values": [_value_dict(v) for v in conflict.values],
            }
            for conflict in report.conflicts
        ],
        "values": [_value_dict(v) for v in report.values],
        "concepts_checked": list(report.concepts_checked),
    }


def render_conflicts_json(report: ConflictsReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(conflicts_to_dict(report), indent=2)


def _where(value: ExtractedValue) -> str:
    heading = value.clause_heading or f"Clause {value.clause_index}"
    return f"clause {value.clause_index}: {heading}"


def render_conflicts_markdown(report: ConflictsReport, source: str = "") -> str:
    """Render *report* as a Markdown conflict report."""
    lines = ["# Internal Conflicts", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    if report.concepts_checked:
        checked = ", ".join(
            f"{CONCEPT_LABELS[c]} ({len(report.values_for(c))} value(s))"
            for c in report.concepts_checked
        )
        lines.append(f"Checked: {checked}.")
    else:
        lines.append("No comparable values found — nothing to check.")
    lines.append("")
    if not report.conflicts:
        lines.append("No internal conflicts found.")
        lines.append("")
        return "\n".join(lines)
    lines.append(f"Conflicts: **{len(report.conflicts)}**")
    lines.append("")
    for conflict in report.conflicts:
        lines.append(f"## {conflict.label}")
        lines.append("")
        for value in conflict.values:
            qualifier = f" ({value.qualifier})" if value.qualifier else ""
            lines.append(f"- **{value.display}**{qualifier} — {_where(value)}")
            lines.append(f"  > {value.excerpt}")
        lines.append("")
    return "\n".join(lines)

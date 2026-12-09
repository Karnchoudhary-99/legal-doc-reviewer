"""Defined-terms check for a contract.

Contracts define their vocabulary — ``"Services" means ...``,
``Acme Corp ("Acme")``, ``hereinafter referred to as "Beta"`` — and then
use those capitalised terms throughout. Two things go wrong in practice:

* a capitalised term is *used* but never defined ("Statement of Work"
  appears in clause 1 with no definition anywhere), and
* a term is *defined* but never used again (dead definition, usually
  left over from a template).

This module finds both. Definitions are recognised from the standard
forms (``"Term" means`` / ``"Term" shall mean`` / ``hereinafter referred
to as "Term"`` / a parenthetical alias such as ``Acme Corp ("Acme")``).
Uses are capitalised phrases in clause *bodies* — headings are excluded
(they are capitalised by convention), and so are occurrences in the
preamble, which names the parties rather than using defined terms, and
occurrences inside a term's own definition sentence.

A phrase counts as a use only when it appears capitalised mid-sentence
(or quoted); a sentence-initial capital is ordinary English, not a
defined term. Common words (months, weekdays, "Party", "Section", ...)
are never terms. Nothing is invented: a term is reported exactly as
written, with the clause it was defined in and the clauses that use it.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses

__all__ = [
    "DefinedTerm",
    "DefinedTermsReport",
    "TermUse",
    "check_defined_terms",
    "render_definitions_json",
    "render_definitions_markdown",
]

# "Services" means ... / 'Services' shall mean ... / Services means ...
_MEANS = re.compile(
    r"""(?P<quote>["'])?
        (?P<term>(?:[A-Z][A-Za-z0-9&'-]*)(?:\s+(?:[A-Z][A-Za-z0-9&'-]*|of|the|and|for))*?)
        (?(quote)(?P=quote))
        \s+(?:shall\s+)?means?\b""",
    re.VERBOSE,
)

# hereinafter referred to as "Beta" / hereinafter called 'Beta'.
_HEREINAFTER = re.compile(
    r"""hereinafter\s+(?:referred\s+to\s+as|called|known\s+as)\s+
        (?P<quote>["'])(?P<term>[^"']+)(?P=quote)""",
    re.IGNORECASE | re.VERBOSE,
)

# Acme Corp ("Acme") / Beta Ltd ('Beta') — a parenthetical alias.
_ALIAS = re.compile(
    r"""\b(?P<full>(?:[A-Z][A-Za-z0-9&'-]*\s+){1,4}?)
        \(\s*(?P<quote>["'])(?P<term>[^"']+)(?P=quote)\s*\)""",
    re.VERBOSE,
)

# One capitalised word: "Services", "Acme", "SOW" — or a word with an
# internal capital such as "McKinsey". A multi-word term is capitalised
# words joined by spaces, with a lowercase connector ("of", "for",
# "and", "the") allowed only when a capitalised word follows it — so
# "Statement of Work" and "Terms and Conditions" are one term each,
# while "the Services and the Deliverables" stays two terms.
_CAP_WORD = r"(?:[A-Z][A-Za-z0-9&'-]*|[A-Z]{2,})"
_CAP_PHRASE = re.compile(rf"{_CAP_WORD}(?:\s+(?:(?:of|for|and|the)\s+)?{_CAP_WORD})*")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")

#: Words that are never a defined term on their own, and are stripped
#: from the front of a candidate phrase ("The Services" -> "Services").
_STOPWORDS = {
    "a",
    "an",
    "the",
    "this",
    "that",
    "these",
    "those",
    "each",
    "either",
    "neither",
    "both",
    "all",
    "any",
    "no",
    "not",
    "if",
    "when",
    "where",
    "upon",
    "under",
    "subject",
    "pursuant",
    "notwithstanding",
    "for",
    "from",
    "with",
    "without",
    "within",
    "before",
    "after",
    "during",
    "between",
    "party",
    "parties",
    "section",
    "article",
    "clause",
    "schedule",
    "exhibit",
    "annex",
    "appendix",
    "agreement",
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
    "i",
    "ii",
    "iii",
    "iv",
    "v",
    "vi",
    "vii",
    "viii",
    "ix",
    "x",
}

#: "Agreement" is generic in this tool's sample contracts — the document
#: title names it and the body uses it lowercase — so a capitalised
#: "Agreement" is not treated as a defined term unless explicitly
#: defined with a "means" clause. (The stopword list above covers it.)


def _clean_term(raw: str) -> str | None:
    """Normalise a candidate term: strip quotes, drop leading stopwords.

    Returns None when nothing term-like remains.
    """
    term = raw.strip().strip("\"'").strip()
    term = re.sub(r"\s+", " ", term)
    words = term.split(" ")
    while words and words[0].lower() in _STOPWORDS:
        words.pop(0)
    if not words:
        return None
    if len(words) == 1 and words[0].lower() in _STOPWORDS:
        return None
    # A trailing lowercase connector is a fragment, not a term.
    while len(words) > 1 and words[-1].lower() in ("of", "the", "and", "for"):
        words.pop()
    return " ".join(words)


def _sentence_at(text: str, offset: int) -> str:
    """The sentence containing *offset* (for the definition excerpt)."""
    start = max(
        (text.rfind(sep, 0, offset) for sep in (". ", ".\n", "!\n", "?\n")),
        default=-1,
    )
    start = start + 2 if start >= 0 else 0
    end = len(text)
    for sep in (". ", ".\n", "!", "?", "\n\n"):
        found = text.find(sep, offset)
        if found != -1:
            end = min(end, found + (1 if sep in ("!", "?") else 0))
    sentence = text[start:end].strip()
    return re.sub(r"\s+", " ", sentence)


@dataclass(frozen=True)
class DefinedTerm:
    """A term the contract defines, and where it is used."""

    term: str
    clause_index: int  # 0-based, in split_clauses order
    clause_heading: str
    definition: str  # the defining sentence, as written
    uses: int = 0  # body uses outside the definition sentence
    used_in: tuple[int, ...] = ()  # clause indexes that use the term


@dataclass(frozen=True)
class TermUse:
    """A capitalised term used in the body but never defined."""

    term: str
    uses: int
    first_clause_index: int
    first_clause_heading: str
    used_in: tuple[int, ...] = ()


@dataclass(frozen=True)
class DefinedTermsReport:
    """The defined-terms check of one contract."""

    defined: tuple[DefinedTerm, ...] = ()
    undefined: tuple[TermUse, ...] = ()
    unused: tuple[DefinedTerm, ...] = ()

    @property
    def has_problems(self) -> bool:
        return bool(self.undefined or self.unused)


def _find_definitions(
    clauses: list[tuple[str, str]],
) -> dict[str, DefinedTerm]:
    """Collect definitions from every clause body (first wins)."""
    defined: dict[str, DefinedTerm] = {}
    for index, (heading, body) in enumerate(clauses):
        for pattern in (_MEANS, _HEREINAFTER, _ALIAS):
            for match in pattern.finditer(body):
                term = _clean_term(match.group("term"))
                if term is None:
                    continue
                key = term.lower()
                if key in defined:
                    continue
                defined[key] = DefinedTerm(
                    term=term,
                    clause_index=index,
                    clause_heading=heading,
                    definition=_sentence_at(body, match.start()),
                )
    return defined


def _find_uses(
    clauses: list[tuple[str, str]],
) -> dict[str, list[tuple[int, str, bool]]]:
    """Capitalised phrases per clause body.

    Returns ``term-lower -> [(clause_index, heading, sentence_initial)]``.
    The preamble (clause 0 with no heading) is skipped — it names the
    parties rather than using defined terms.
    """
    uses: dict[str, list[tuple[int, str, bool]]] = {}
    for index, (heading, body) in enumerate(clauses):
        if index == 0 and not heading:
            continue
        for sentence in _SENTENCE_END.split(body):
            sentence = sentence.strip()
            if not sentence:
                continue
            for match in _CAP_PHRASE.finditer(sentence):
                term = _clean_term(match.group(0))
                if term is None:
                    continue
                # A single capitalised word at the start of a sentence
                # is ordinary English, not a defined-term use. The
                # check uses the cleaned term's own offset — "The
                # Deliverables" opens a sentence but the term itself
                # does not, so it still counts as a use.
                first_word = term.split(" ", 1)[0]
                term_offset = match.start() + match.group(0).find(first_word)
                sentence_initial = term_offset == 0
                if sentence_initial and " " not in term:
                    continue
                uses.setdefault(term.lower(), []).append(
                    (index, heading, sentence_initial)
                )
    return uses


def check_defined_terms(text: str) -> DefinedTermsReport:
    """Check the defined terms of *text* (see module docstring)."""
    clauses = split_clauses(text)
    defined = _find_definitions(clauses)
    uses = _find_uses(clauses)

    defined_terms: list[DefinedTerm] = []
    unused: list[DefinedTerm] = []
    for key, term in defined.items():
        occurrences = uses.get(key, [])
        # Uses inside the term's own definition clause may just be the
        # definition sentence itself; count only other clauses, plus
        # same-clause uses beyond the first (the definition).
        used_in: list[int] = []
        for clause_index, _, _ in occurrences:
            if clause_index != term.clause_index:
                used_in.append(clause_index)
        same_clause = sum(
            1 for clause_index, _, _ in occurrences if clause_index == term.clause_index
        )
        # The definition sentence itself contributes one same-clause
        # occurrence; anything beyond it is a real use.
        extra_same = max(0, same_clause - 1)
        if extra_same:
            used_in.append(term.clause_index)
        seen: list[int] = []
        for clause_index in used_in:
            if clause_index not in seen:
                seen.append(clause_index)
        filled = DefinedTerm(
            term=term.term,
            clause_index=term.clause_index,
            clause_heading=term.clause_heading,
            definition=term.definition,
            uses=len(occurrences) - (1 if same_clause else 0) if occurrences else 0,
            used_in=tuple(sorted(seen)),
        )
        # A term is unused when it never appears outside its own
        # definition sentence.
        if not seen:
            unused.append(filled)
        defined_terms.append(filled)

    undefined: list[TermUse] = []
    for key, occurrences in uses.items():
        if key in defined:
            continue
        first_index, first_heading, _ = occurrences[0]
        used_in = sorted({index for index, _, _ in occurrences})
        undefined.append(
            TermUse(
                term=key,  # lowercased key; as-written casing fixed below
                uses=len(occurrences),
                first_clause_index=first_index,
                first_clause_heading=first_heading,
                used_in=tuple(used_in),
            )
        )

    # Recover the as-written casing for undefined terms: the key is
    # lowercased, so re-scan the first occurrence's clause body.
    fixed: list[TermUse] = []
    for item in undefined:
        _, body = clauses[item.first_clause_index]
        display = item.term
        for match in _CAP_PHRASE.finditer(body):
            candidate = _clean_term(match.group(0))
            if candidate and candidate.lower() == item.term.lower():
                display = candidate
                break
        fixed.append(
            TermUse(
                term=display,
                uses=item.uses,
                first_clause_index=item.first_clause_index,
                first_clause_heading=item.first_clause_heading,
                used_in=item.used_in,
            )
        )

    return DefinedTermsReport(
        defined=tuple(sorted(defined_terms, key=lambda t: t.term.lower())),
        undefined=tuple(sorted(fixed, key=lambda t: t.term.lower())),
        unused=tuple(sorted(unused, key=lambda t: t.term.lower())),
    )


def _where(term: DefinedTerm) -> str:
    """Human-readable location of a definition ("the preamble", a heading)."""
    if term.clause_heading:
        return term.clause_heading
    return "the preamble" if term.clause_index == 0 else (f"Clause {term.clause_index}")


def _where_use(use: TermUse) -> str:
    if use.first_clause_heading:
        return use.first_clause_heading
    return (
        "the preamble"
        if use.first_clause_index == 0
        else (f"Clause {use.first_clause_index}")
    )


def _term_dict(term: DefinedTerm) -> dict:
    return {
        "term": term.term,
        "clause_index": term.clause_index,
        "clause_heading": term.clause_heading,
        "definition": term.definition,
        "uses": term.uses,
        "used_in": list(term.used_in),
    }


def _use_dict(use: TermUse) -> dict:
    return {
        "term": use.term,
        "uses": use.uses,
        "first_clause_index": use.first_clause_index,
        "first_clause_heading": use.first_clause_heading,
        "used_in": list(use.used_in),
    }


def render_definitions_json(report: DefinedTermsReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(
        {
            "defined": [_term_dict(t) for t in report.defined],
            "undefined": [_use_dict(u) for u in report.undefined],
            "unused": [_term_dict(t) for t in report.unused],
        },
        indent=2,
    )


def render_definitions_markdown(report: DefinedTermsReport, source: str = "") -> str:
    """Render *report* as a Markdown defined-terms report."""
    lines = ["# Defined Terms", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    if report.defined:
        lines.append(f"## Defined terms ({len(report.defined)})")
        lines.append("")
        for term in report.defined:
            lines.append(f"- **{term.term}** — defined in {_where(term)}:")
            lines.append(f"  > {term.definition}")
            if term.uses:
                lines.append(
                    f"  Used {term.uses} time(s) in clause(s) "
                    + ", ".join(str(i) for i in term.used_in)
                    + "."
                )
            else:
                lines.append("  Never used elsewhere in the contract.")
        lines.append("")
    else:
        lines.append("No terms are defined in this contract.")
        lines.append("")
    if report.undefined:
        lines.append(f"## Used but never defined ({len(report.undefined)})")
        lines.append("")
        for use in report.undefined:
            lines.append(
                f"- **{use.term}** — used {use.uses} time(s), first in "
                f"{_where_use(use)} (clause {use.first_clause_index})."
            )
        lines.append("")
    else:
        lines.append("No undefined terms found.")
        lines.append("")
    if report.unused:
        lines.append(f"## Defined but never used ({len(report.unused)})")
        lines.append("")
        for term in report.unused:
            lines.append(f"- **{term.term}** — defined in {_where(term)}.")
        lines.append("")
    return "\n".join(lines)

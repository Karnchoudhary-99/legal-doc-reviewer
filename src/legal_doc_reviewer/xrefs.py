"""Cross-reference check for a contract.

Contracts point at themselves — "as required by Section 2", "the cap
in Clause 4.1", "the exclusions in Article II", "the fees in Exhibit
A". Two things go wrong in practice:

* a clause, section or article is *referenced* but does not exist
  ("Section 9" in a contract that ends at Section 4 — usually a
  leftover from a template or a renumbering that missed a spot), and
* an exhibit, schedule, annex or appendix is *attached* (it has a
  heading in the document) but never referenced anywhere, so nobody
  reading the contract knows it is part of the deal.

This module finds both. Section, clause and paragraph references
share one numeric namespace — the numbered clause headings
("3. Limitation of Liability", "1.2. Scope", "Section 3") — so
"Section 3" resolves when a heading numbered 3 exists, and
"Clause 4.1" is dangling when no heading numbered 4.1 exists.
Article references use their own namespace and understand Roman
numerals, so "Article IV" and "Article 4" are the same target.

Exhibits, schedules, annexes and appendices are different: they are
usually separate documents attached to the contract, so a reference
to "Exhibit A" is reported as *external* — it needs a human to verify
the attachment exists — never as dangling. Only an exhibit that has
a heading inside the document but is never referenced is flagged,
as unreferenced.

Nothing is invented: a reference is reported exactly as written,
with the clause that cites it and the sentence it appears in.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .clauses import split_clauses, split_clauses_with_spans

__all__ = [
    "CrossReference",
    "CrossRefsReport",
    "ExternalReference",
    "UnreferencedAttachment",
    "check_cross_references",
    "render_xrefs_json",
    "render_xrefs_markdown",
]

#: "Section 2", "Sections 3 and 4", "Clause 4.1", "Paragraph 1.2".
_NUMERIC_REF = re.compile(
    r"""\b(?P<kind>Sections?|Clauses?|Paragraphs?)
        \s+(?P<number>[0-9]+(?:\.[0-9]+)*)""",
    re.IGNORECASE | re.VERBOSE,
)

#: Continuations of a plural reference: "Sections 2, 4 and 5".
#: (No leading ^ — match() anchors at the given position already.)
_NUMERIC_CONTINUATION = re.compile(
    r"""(?:,\s*|\s+and\s+)(?P<number>[0-9]+(?:\.[0-9]+)*)""",
    re.IGNORECASE | re.VERBOSE,
)

#: "Article II", "Article 4".
_ARTICLE_REF = re.compile(
    r"""\bArticle\s+(?P<number>[IVXLCDM]+|[0-9]+)""",
    re.IGNORECASE,
)

#: "Exhibit A", "Schedule 1", "Annex B", "Appendix C".
_EXTERNAL_REF = re.compile(
    r"""\b(?P<kind>Exhibit|Schedule|Annex|Appendix)
        \s+(?P<target>[A-Za-z0-9]+)""",
    re.IGNORECASE | re.VERBOSE,
)

#: A line that is an attachment heading, not body text:
#: "Exhibit A", "Schedule 1 — Fee Schedule", "Appendix C: Definitions".
_ATTACHMENT_HEADING = re.compile(
    r"""^\s*(?P<kind>Exhibit|Schedule|Annex|Appendix)
        \s+(?P<target>[A-Za-z0-9]+)
        \s*(?:[-–—:].*)?$""",
    re.IGNORECASE | re.VERBOSE,
)

#: A numbered clause heading: "3. Limitation of Liability",
#: "1.2. Scope", "Section 3. Payment".
_NUMBERED_HEADING = re.compile(
    r"""^\s*(?:(?:Section|Clause|Paragraph)\s+)?
        (?P<number>[0-9]+(?:\.[0-9]+)*)\.?\s+""",
    re.IGNORECASE | re.VERBOSE,
)

#: An article heading: "ARTICLE IV", "Article II — Exclusions".
_ARTICLE_HEADING = re.compile(
    r"""^\s*Article\s+(?P<number>[IVXLCDM]+|[0-9]+)\b""",
    re.IGNORECASE | re.VERBOSE,
)

_ROMAN = re.compile(
    r"^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$",
    re.IGNORECASE,
)
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def _roman_to_int(raw: str) -> int | None:
    """Roman numeral to int, or None when *raw* is not a Roman numeral."""
    if not _ROMAN.match(raw):
        return None
    total = 0
    previous = 0
    for char in reversed(raw.upper()):
        value = _ROMAN_VALUES[char]
        total = total - value if value < previous else total + value
        previous = max(previous, value)
    return total


def _article_number(raw: str) -> int | None:
    """Normalise an article number — "IV" and "4" are both 4."""
    if raw.isdigit():
        return int(raw)
    return _roman_to_int(raw)


def _sentence_at(text: str, offset: int) -> str:
    """The sentence containing *offset* (for the reference excerpt)."""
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
class CrossReference:
    """A reference to a numbered section, clause, paragraph or article."""

    kind: str  # "section" | "clause" | "paragraph" | "article"
    target: str  # as written: "2", "4.1", "II"
    clause_index: int  # 0-based, in split_clauses order
    clause_heading: str
    excerpt: str  # the sentence the reference appears in
    resolved: bool


@dataclass(frozen=True)
class ExternalReference:
    """A reference to an exhibit, schedule, annex or appendix.

    These live outside the contract body, so they are reported for a
    human to verify — never flagged as dangling.
    """

    kind: str  # "exhibit" | "schedule" | "annex" | "appendix"
    target: str  # as written: "A", "1"
    clause_index: int
    clause_heading: str
    excerpt: str


@dataclass(frozen=True)
class UnreferencedAttachment:
    """An exhibit/schedule/annex/appendix with a heading but no reference."""

    kind: str
    target: str
    heading: str  # the full heading line, as written


@dataclass(frozen=True)
class CrossRefsReport:
    """The cross-reference check of one contract."""

    references: tuple[CrossReference, ...] = ()
    dangling: tuple[CrossReference, ...] = ()
    external: tuple[ExternalReference, ...] = ()
    unreferenced: tuple[UnreferencedAttachment, ...] = ()

    @property
    def has_problems(self) -> bool:
        return bool(self.dangling or self.unreferenced)


def _collect_targets(
    clauses: list[tuple[str, str]], text: str
) -> tuple[set[str], set[int], dict[tuple[str, str], str]]:
    """Numbered targets, article targets, and attachment headings.

    Returns ``(numbers, articles, attachments)`` where *numbers* is
    the set of clause numbers ("3", "1.2"), *articles* the set of
    article numbers as ints, and *attachments* maps
    ``(kind-lower, target-upper)`` to its heading line.
    """
    numbers: set[str] = set()
    articles: set[int] = set()
    for heading, _ in clauses:
        if not heading:
            continue
        article = _ARTICLE_HEADING.match(heading)
        if article:
            number = _article_number(article.group("number"))
            if number is not None:
                articles.add(number)
            continue
        numbered = _NUMBERED_HEADING.match(heading)
        if numbered:
            numbers.add(numbered.group("number"))
    attachments: dict[tuple[str, str], str] = {}
    for line in text.splitlines():
        match = _ATTACHMENT_HEADING.match(line)
        if match:
            key = (match.group("kind").lower(), match.group("target").upper())
            attachments.setdefault(key, line.strip())
    return numbers, articles, attachments


def _line_at(text: str, offset: int) -> str:
    """The full line containing *offset*."""
    start = text.rfind("\n", 0, offset) + 1
    end = text.find("\n", offset)
    return text[start:] if end == -1 else text[start:end]


def check_cross_references(text: str) -> CrossRefsReport:
    """Check the cross-references of *text* (see module docstring)."""
    clauses = split_clauses(text)
    spans = split_clauses_with_spans(text)
    numbers, articles, attachments = _collect_targets(clauses, text)

    references: list[CrossReference] = []
    external: list[ExternalReference] = []
    referenced_attachments: set[tuple[str, str]] = set()

    for index, span in enumerate(spans):
        body = span.body
        heading = span.heading
        for match in _NUMERIC_REF.finditer(body):
            kind = match.group("kind").lower().rstrip("s")
            number = match.group("number")
            references.append(
                CrossReference(
                    kind=kind,
                    target=number,
                    clause_index=index,
                    clause_heading=heading,
                    excerpt=_sentence_at(body, match.start()),
                    resolved=number in numbers,
                )
            )
            # "Sections 2, 4 and 5" — the continuation numbers share
            # the same kind and clause.
            if match.group("kind").lower().endswith("s"):
                cursor = match.end()
                while True:
                    cont = _NUMERIC_CONTINUATION.match(body, cursor)
                    if not cont:
                        break
                    number = cont.group("number")
                    references.append(
                        CrossReference(
                            kind=kind,
                            target=number,
                            clause_index=index,
                            clause_heading=heading,
                            excerpt=_sentence_at(body, cont.start()),
                            resolved=number in numbers,
                        )
                    )
                    cursor = cont.end()
        for match in _ARTICLE_REF.finditer(body):
            raw = match.group("number")
            number = _article_number(raw)
            references.append(
                CrossReference(
                    kind="article",
                    target=raw,
                    clause_index=index,
                    clause_heading=heading,
                    excerpt=_sentence_at(body, match.start()),
                    resolved=number is not None and number in articles,
                )
            )
        for match in _EXTERNAL_REF.finditer(body):
            # A match on an attachment heading line is the heading
            # itself, not a reference to it.
            if _ATTACHMENT_HEADING.match(_line_at(body, match.start())):
                continue
            kind = match.group("kind").lower()
            target = match.group("target")
            external.append(
                ExternalReference(
                    kind=kind,
                    target=target,
                    clause_index=index,
                    clause_heading=heading,
                    excerpt=_sentence_at(body, match.start()),
                )
            )
            referenced_attachments.add((kind, target.upper()))

    dangling = tuple(r for r in references if not r.resolved)
    unreferenced = tuple(
        sorted(
            (
                UnreferencedAttachment(kind=kind, target=target, heading=line)
                for (kind, target), line in attachments.items()
                if (kind, target) not in referenced_attachments
            ),
            key=lambda a: (a.kind, a.target),
        )
    )
    return CrossRefsReport(
        references=tuple(references),
        dangling=dangling,
        external=tuple(external),
        unreferenced=unreferenced,
    )


def _where(index: int, heading: str) -> str:
    if heading:
        return heading
    return "the preamble" if index == 0 else f"Clause {index}"


def _ref_dict(ref: CrossReference) -> dict:
    return {
        "kind": ref.kind,
        "target": ref.target,
        "clause_index": ref.clause_index,
        "clause_heading": ref.clause_heading,
        "excerpt": ref.excerpt,
        "resolved": ref.resolved,
    }


def _external_dict(ref: ExternalReference) -> dict:
    return {
        "kind": ref.kind,
        "target": ref.target,
        "clause_index": ref.clause_index,
        "clause_heading": ref.clause_heading,
        "excerpt": ref.excerpt,
    }


def _unreferenced_dict(item: UnreferencedAttachment) -> dict:
    return {"kind": item.kind, "target": item.target, "heading": item.heading}


def render_xrefs_json(report: CrossRefsReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(
        {
            "references": [_ref_dict(r) for r in report.references],
            "dangling": [_ref_dict(r) for r in report.dangling],
            "external": [_external_dict(r) for r in report.external],
            "unreferenced": [_unreferenced_dict(a) for a in report.unreferenced],
        },
        indent=2,
    )


def render_xrefs_markdown(report: CrossRefsReport, source: str = "") -> str:
    """Render *report* as a Markdown cross-references report."""
    lines = ["# Cross-References", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    if report.dangling:
        lines.append(f"## Dangling references ({len(report.dangling)})")
        lines.append("")
        lines.append(
            "These point at a section, clause or article that does not "
            "exist in the contract — usually a leftover from a template "
            "or a renumbering that missed a spot."
        )
        lines.append("")
        for ref in report.dangling:
            lines.append(
                f"- **{ref.kind.title()} {ref.target}** — cited in "
                f"{_where(ref.clause_index, ref.clause_heading)} "
                f"(clause {ref.clause_index}):"
            )
            lines.append(f"  > {ref.excerpt}")
        lines.append("")
    else:
        lines.append("No dangling references found.")
        lines.append("")
    resolved = [r for r in report.references if r.resolved]
    if resolved:
        lines.append(f"## Resolved references ({len(resolved)})")
        lines.append("")
        for ref in resolved:
            lines.append(
                f"- {ref.kind.title()} {ref.target} — cited in "
                f"{_where(ref.clause_index, ref.clause_heading)} "
                f"(clause {ref.clause_index})."
            )
        lines.append("")
    if report.external:
        lines.append(f"## External references ({len(report.external)})")
        lines.append("")
        lines.append(
            "Exhibits, schedules, annexes and appendices live outside "
            "the contract body, so these are listed for a human to "
            "verify — they are never flagged as dangling."
        )
        lines.append("")
        for ref in report.external:
            lines.append(
                f"- **{ref.kind.title()} {ref.target}** — cited in "
                f"{_where(ref.clause_index, ref.clause_heading)} "
                f"(clause {ref.clause_index}):"
            )
            lines.append(f"  > {ref.excerpt}")
        lines.append("")
    if report.unreferenced:
        lines.append(
            f"## Attached but never referenced ({len(report.unreferenced)})"
        )
        lines.append("")
        for item in report.unreferenced:
            lines.append(f"- **{item.kind.title()} {item.target}** — {item.heading}")
        lines.append("")
    return "\n".join(lines)

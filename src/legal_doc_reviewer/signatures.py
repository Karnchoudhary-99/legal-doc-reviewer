"""Execution / signature check for a contract.

A review that only reads the clauses misses the last page: is the
contract actually executed? A deal where one party signed and the
other did not is a deal that is not done, and a signature block left
blank is the same problem in a different shape. This module checks
the execution block — the part after "IN WITNESS WHEREOF", or the
signature blocks at the end of the document when there is no witness
line — and reports, for each party the contract names, whether a
signed signature block exists.

Three guards keep the check honest:

* *An unsigned draft is not a defect.* A contract with no signature
  block at all is simply not signed yet — the normal state of a
  draft under review. The check reports that it found no blocks
  (``checked`` is False) instead of flagging every party as missing
  a signature.
* *Signing is all or nothing.* Once at least one block exists, the
  document is in execution, and every party needs a signed block: a
  party with no block, or with a block whose signature line is blank,
  is reported as missing. A block that names a signer but leaves the
  signature line blank ("By: ______") counts as unsigned — a name
  in the Name: line is not a signature.
* *A signer is a person, not a party name.* A block matches a party
  through its party header ("ACME CORP", "For and on behalf of Beta
  Ltd") or through the signer when the signer is the party itself;
  a human signing for a company ("Alice Chen" for Acme Corp) matches
  through the header. A block that matches no party is reported as
  unmatched — information, not an accusation — because the check
  cannot know whether that signer was authorised.

The execution block is also where :mod:`legal_doc_reviewer.definitions`
stops reading: signer names and titles ("Alice Chen", "Chief Executive
Officer") are people and job titles, not defined terms, so
:func:`strip_signature_block` cuts the text at the start of the
execution section before the defined-terms check scans it.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

__all__ = [
    "MissingSignature",
    "SignatureBlock",
    "SignaturesReport",
    "check_signatures",
    "execution_start",
    "render_signatures_json",
    "render_signatures_markdown",
    "signatures_to_dict",
    "strip_signature_block",
]

#: "IN WITNESS WHEREOF, the parties have executed this agreement ..."
_WITNESS = re.compile(r"in witness whereof", re.IGNORECASE)

#: Field lines inside a signature block. A block is anchored on one
#: of the first four; Name:/Title:/Date: lines attach to the block
#: the anchor started.
_BY = re.compile(r"^\s*by\s*:\s*(.*?)\s*$", re.IGNORECASE)
_SIGNATURE = re.compile(r"^\s*signature\s*:\s*(.*?)\s*$", re.IGNORECASE)
_SIGNED_BY = re.compile(r"^\s*signed\s+by\s*:\s*(.*?)\s*$", re.IGNORECASE)
_ELEC = re.compile(r"^\s*/s/\s*(.+?)\s*$", re.IGNORECASE)
_NAME = re.compile(r"^\s*name\s*:\s*(.*?)\s*$", re.IGNORECASE)
_TITLE = re.compile(r"^\s*title\s*:\s*(.*?)\s*$", re.IGNORECASE)
_DATE = re.compile(r"^\s*date\s*:\s*(.*?)\s*$", re.IGNORECASE)

#: "For and on behalf of Acme Corp" — the party header of a block.
_FOR_BEHALF = re.compile(r"^\s*for\s+and\s+on\s+behalf\s+of\s+(.+?)\s*$", re.IGNORECASE)

#: A signature line is blank when it holds nothing but a rule, a
#: placeholder, or whitespace — "______", "---", "[signature]".
_BLANK_VALUE = re.compile(r"^[\s_\-—–]*(\[signature\]|\(signature\))?[\s_\-—–]*$")


#: Company-name suffixes dropped when comparing a block to a party,
#: so "ACME CORP" matches the party "Acme Corp".
_SUFFIXES = frozenset(
    {
        "corp",
        "corporation",
        "ltd",
        "limited",
        "inc",
        "llc",
        "co",
        "company",
        "llp",
        "lp",
        "plc",
        "the",
    }
)


def _is_blank(value: str | None) -> bool:
    """Whether a signature-field value holds no signature."""
    if value is None:
        return True
    if not value.strip():
        return True
    return bool(_BLANK_VALUE.match(value.strip().lower()))


def _norm(name: str) -> str:
    """Normalise a name for comparison: case, punctuation, suffixes."""
    cleaned = re.sub(r"[^a-z0-9 ]", " ", name.lower())
    words = [word for word in cleaned.split() if word not in _SUFFIXES]
    return " ".join(words)


def _matches(left: str, right: str) -> bool:
    """Whether two names refer to the same party.

    Exact after normalisation, or one contained in the other — so
    "Acme" matches "Acme Corp" and "Beta Ltd" matches "BETA LTD".
    A containment needs at least three characters on the shorter
    side, so "Co" never matches "Acme Corp".
    """
    norm_left, norm_right = _norm(left), _norm(right)
    if not norm_left or not norm_right:
        return False
    if norm_left == norm_right:
        return True
    short, long = sorted((norm_left, norm_right), key=len)
    return len(short) >= 3 and short in long


def _is_field_line(line: str) -> bool:
    """Whether *line* is a signature-block field (By:/Name:/...)."""
    return bool(
        _BY.match(line)
        or _SIGNATURE.match(line)
        or _SIGNED_BY.match(line)
        or _ELEC.match(line)
        or _NAME.match(line)
        or _TITLE.match(line)
        or _DATE.match(line)
    )


def _anchor_kind(line: str) -> str | None:
    """The kind of signature anchor *line* is, or None.

    By:/Signature:/Signed by://s/ lines start a block; a Name: line
    is also an anchor, for blocks whose signature line is a drawn
    signature with no text on it.
    """
    if _BY.match(line) or _SIGNED_BY.match(line):
        return "by"
    if _SIGNATURE.match(line):
        return "signature"
    if _ELEC.match(line):
        return "elec"
    if _NAME.match(line):
        return "name"
    return None


def _party_header(line: str, parties: tuple[str, ...]) -> str | None:
    """The party a header line names, or None.

    A line names a party when it says so ("For and on behalf of ..."),
    when it matches a known party, or when it is a short all-caps
    line ("ACME CORP"). The witness line itself is never a party
    header, and neither is a sentence — a header has no period and
    at most six words.
    """
    text = line.strip()
    if not text or _WITNESS.search(text):
        return None
    behalf = _FOR_BEHALF.match(text)
    if behalf:
        return behalf.group(1).strip()
    if "." in text or len(text.split()) > 6:
        return None
    for party in parties:
        if _matches(text, party):
            return text
    cased = [char for char in text if char.isalpha()]
    if len(cased) >= 2 and all(char.isupper() for char in cased):
        return text
    return None


def execution_start(text: str, parties: tuple[str, ...] = ()) -> int | None:
    """The 0-based line where the execution section starts, or None.

    The witness line when the contract has one; otherwise the first
    signature anchor in the last 40 lines — or the party-header line
    just above it, so the header ("ACME CORP") is cut with the block
    instead of being left behind as contract text. None means the
    document has no execution section at all — an unsigned draft.
    """
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if _WITNESS.search(line):
            return index
    start = max(0, len(lines) - 40)
    for index in range(start, len(lines)):
        if _anchor_kind(lines[index]) is not None:
            for up in range(index - 1, max(-1, index - 4), -1):
                line = lines[up]
                if not line.strip() or _is_field_line(line):
                    continue
                if _party_header(line, parties) is not None:
                    return up
                return index
            return index
    return None


def strip_signature_block(text: str, parties: tuple[str, ...] = ()) -> str:
    """Return *text* with the execution section cut off.

    The signature block is not contract language — it holds names,
    titles and dates, not terms — so checks that scan the body for
    defined terms cut it off first. Returns *text* unchanged when
    there is no execution section.
    """
    start = execution_start(text, parties)
    if start is None:
        return text
    return "\n".join(text.splitlines()[:start])


@dataclass(frozen=True)
class SignatureBlock:
    """One party's signature block in the execution section."""

    party: str | None  # party header line, when the block names one
    signer: str | None  # name on the By:/Name://s/ line, when given
    signed: bool  # a signature value is present, not blank
    date: str | None  # the Date: line, as written
    line: int  # 1-based line number of the block in the document


@dataclass(frozen=True)
class MissingSignature:
    """A party with no signed signature block."""

    party: str
    reason: str


@dataclass(frozen=True)
class SignaturesReport:
    """The signature check of one contract.

    ``checked`` is False when no signature block exists at all — the
    contract is an unsigned draft, so there is nothing to match and
    no party is reported missing. ``unmatched`` blocks name a party
    or signer the contract's party list does not contain; they are
    reported, not counted as missing, because the check cannot know
    whether that signer was authorised.
    """

    parties: tuple[str, ...] = ()
    blocks: tuple[SignatureBlock, ...] = ()
    missing: tuple[MissingSignature, ...] = ()
    unmatched: tuple[SignatureBlock, ...] = ()

    @property
    def checked(self) -> bool:
        """Whether any signature block was found at all."""
        return bool(self.blocks)

    @property
    def signed_parties(self) -> tuple[str, ...]:
        """Parties with a signed signature block, in document order."""
        signed: list[str] = []
        for party in self.parties:
            if any(
                block.signed and _matches_block(block, party) for block in self.blocks
            ):
                signed.append(party)
        return tuple(signed)


def _matches_block(block: SignatureBlock, party: str) -> bool:
    """Whether *block* belongs to *party* (header or signer)."""
    if block.party is not None and _matches(block.party, party):
        return True
    return block.signer is not None and _matches(block.signer, party)


def _party_above(
    tail: list[str], anchor_index: int, parties: tuple[str, ...]
) -> tuple[str | None, int | None]:
    """The party-header line above an anchor, if one is close.

    Walks up to three lines above the anchor, skipping blank lines
    and field lines; the first other line is either a party header
    or it is not — the search stops there either way.
    """
    for index in range(anchor_index - 1, max(-1, anchor_index - 4), -1):
        line = tail[index]
        if not line.strip() or _is_field_line(line):
            continue
        header = _party_header(line, parties)
        if header is not None:
            return header, index
        return None, None
    return None, None


def check_signatures(
    text: str, parties: tuple[str, ...] | list[str] = ()
) -> SignaturesReport:
    """Check the execution section of *text* against *parties*.

    *parties* is the contract's party list (as extracted by
    :func:`legal_doc_reviewer.summary.summarize_document`); with no
    parties the blocks are still reported, but none can be matched
    and none is reported missing. With no signature block at all the
    report is unchecked — an unsigned draft, not a defect.
    """
    parties = tuple(parties)
    lines = text.splitlines()
    start = execution_start(text, parties)
    if start is None:
        return SignaturesReport(parties=parties)
    tail = lines[start:]

    # Group the anchors in the tail into blocks. A new block starts
    # at a signature line (By:/Signature://s/) when the current
    # block already has one, or when a party header appears between
    # two anchors; Name:/Title:/Date: lines attach to the block the
    # anchor started.
    raw: list[dict] = []
    current: dict | None = None
    previous_anchor: int | None = None
    for anchor_index, line in enumerate(tail):
        kind = _anchor_kind(line)
        if kind is None:
            continue
        header: str | None = None
        header_index: int | None = None
        if previous_anchor is not None:
            for index in range(previous_anchor + 1, anchor_index):
                if not tail[index].strip() or _is_field_line(tail[index]):
                    continue
                found = _party_header(tail[index], parties)
                if found is not None:
                    header, header_index = found, index
                break
        starts_new = (
            current is None
            or (kind in ("by", "signature", "elec") and current["sig"])
            or header is not None
        )
        if starts_new:
            party = header
            block_start = header_index if header_index is not None else anchor_index
            if party is None:
                party, above = _party_above(tail, anchor_index, parties)
                if above is not None:
                    block_start = above
            current = {"party": party, "start": block_start, "sig": False}
            raw.append(current)
        if kind in ("by", "signature", "elec"):
            current["sig"] = True
        previous_anchor = anchor_index

    blocks: list[SignatureBlock] = []
    for pos, item in enumerate(raw):
        end = raw[pos + 1]["start"] if pos + 1 < len(raw) else len(tail)
        by_value: str | None = None
        signature_value: str | None = None
        elec_value: str | None = None
        name_value: str | None = None
        date_value: str | None = None
        for line in tail[item["start"] : end]:
            by_match = _BY.match(line) or _SIGNED_BY.match(line)
            if by_match and by_value is None:
                by_value = by_match.group(1)
            sig_match = _SIGNATURE.match(line)
            if sig_match and signature_value is None:
                signature_value = sig_match.group(1)
            elec_match = _ELEC.match(line)
            if elec_match and elec_value is None:
                elec_value = elec_match.group(1)
            name_match = _NAME.match(line)
            if name_match and name_value is None:
                name_value = name_match.group(1)
            date_match = _DATE.match(line)
            if date_match and date_value is None and date_match.group(1).strip():
                date_value = date_match.group(1).strip()
        signed = not (
            _is_blank(by_value) and _is_blank(signature_value) and _is_blank(elec_value)
        )
        signer: str | None = None
        for value in (by_value, elec_value, signature_value, name_value):
            if value is not None and not _is_blank(value):
                signer = value
                if signer.startswith("/s/"):
                    signer = signer[3:].strip()
                break
        blocks.append(
            SignatureBlock(
                party=item["party"],
                signer=signer,
                signed=signed,
                date=date_value,
                line=start + item["start"] + 1,
            )
        )

    missing: list[MissingSignature] = []
    unmatched: list[SignatureBlock] = []
    for block in blocks:
        if not any(_matches_block(block, party) for party in parties):
            unmatched.append(block)
    for party in parties:
        matched = [b for b in blocks if _matches_block(b, party)]
        if not matched:
            missing.append(MissingSignature(party, "no signature block"))
        elif not any(block.signed for block in matched):
            missing.append(
                MissingSignature(party, "signature block is blank — not signed")
            )
    return SignaturesReport(
        parties=parties,
        blocks=tuple(blocks),
        missing=tuple(missing),
        unmatched=tuple(unmatched),
    )


def signatures_to_dict(report: SignaturesReport) -> dict:
    """Serialise *report* (the ``--report-json`` / ``--json`` shape)."""
    return {
        "parties": list(report.parties),
        "checked": report.checked,
        "blocks": [
            {
                "party": block.party,
                "signer": block.signer,
                "signed": block.signed,
                "date": block.date,
                "line": block.line,
            }
            for block in report.blocks
        ],
        "missing": [
            {"party": item.party, "reason": item.reason} for item in report.missing
        ],
        "unmatched": [
            {
                "party": block.party,
                "signer": block.signer,
                "signed": block.signed,
                "date": block.date,
                "line": block.line,
            }
            for block in report.unmatched
        ],
    }


def render_signatures_json(report: SignaturesReport) -> str:
    """Serialise *report* as indented JSON."""
    return json.dumps(signatures_to_dict(report), indent=2)


def render_signatures_markdown(report: SignaturesReport, source: str = "") -> str:
    """Render *report* as a Markdown signature report."""
    lines = ["# Signatures", ""]
    if source:
        lines.append(f"Source: `{source}`")
        lines.append("")
    if not report.checked:
        lines.append(
            "No signature blocks found — the contract appears "
            "unsigned. That is the normal state of a draft under "
            "review, so no party is reported as missing a signature."
        )
        lines.append("")
        return "\n".join(lines)
    lines.append(
        f"Signature blocks: **{len(report.blocks)}** "
        f"({sum(1 for b in report.blocks if b.signed)} signed, "
        f"{len(report.missing)} part"
        f"{'y' if len(report.missing) == 1 else 'ies'} without a "
        f"signed block)"
    )
    lines.append("")
    if report.blocks:
        lines.append("## Blocks")
        lines.append("")
        for block in report.blocks:
            who = block.party or block.signer or "Unnamed block"
            state = "signed" if block.signed else "blank — not signed"
            detail = f" — signer {block.signer}" if block.signer else ""
            date = f" on {block.date}" if block.date else ""
            lines.append(f"- **{who}** — {state}{detail}{date}")
        lines.append("")
    if report.missing:
        lines.append("## Missing signatures")
        lines.append("")
        for item in report.missing:
            lines.append(f"- **{item.party}** — {item.reason}.")
        lines.append("")
    else:
        lines.append("Every party has a signed signature block.")
        lines.append("")
    if report.unmatched:
        lines.append("## Unmatched blocks")
        lines.append("")
        lines.append(
            "These blocks name a party or signer the contract's party "
            "list does not contain — they may be authorised signers, "
            "so they are reported, not flagged as missing."
        )
        lines.append("")
        for block in report.unmatched:
            who = block.party or block.signer or "Unnamed block"
            lines.append(f"- **{who}** (line {block.line})")
        lines.append("")
    return "\n".join(lines)

"""Tests for the signatures section of the full review."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)
from legal_doc_reviewer.signatures import check_signatures

FIXTURES = Path(__file__).parent / "fixtures" / "signatures"


def _signed():
    text = (FIXTURES / "signed-contract.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="signed-contract.txt")


def _partial():
    text = (FIXTURES / "partial-contract.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="partial-contract.txt")


def test_signed_contract_is_ready_to_sign():
    full = _signed()
    assert full.signatures.checked
    assert full.signatures.missing == ()
    assert full.verdict == "Ready to sign"
    assert full.open_issues == 0


def test_partial_contract_missing_signature_is_open_issue():
    full = _partial()
    assert [m.party for m in full.signatures.missing] == ["Beta Ltd"]
    assert full.open_issues == 1
    assert full.verdict == "Review before signing"


def test_unsigned_draft_has_no_signature_issue():
    # An unsigned draft is not a defect: the sample contract has no
    # signature blocks, so the check adds no open issues.
    from pathlib import Path as _Path

    text = (_Path(__file__).parent / "fixtures" / "sample_contract.txt").read_text(
        encoding="utf-8"
    )
    full = run_full_review(text)
    assert not full.signatures.checked
    assert full.signatures.missing == ()
    assert full.open_issues == 5


def test_signature_in_checklist():
    md = render_full_review_markdown(_partial())
    assert "- [ ] [signature] Beta Ltd — signature block is blank — not signed" in md


def test_markdown_signatures_section():
    md = render_full_review_markdown(_signed())
    section = md[md.index("## Signatures") : md.index("## Personal data")]
    assert "Signature blocks: **2** (2 signed)" in section
    assert "- **ACME CORP** — signed — signer Alice Chen" in section
    assert "Every party has a signed signature block." in section
    assert (
        md.index("## Missing clauses")
        < md.index("## Signatures")
        < md.index("## Personal data")
    )


def test_markdown_unsigned_draft_section():
    from pathlib import Path as _Path

    text = (_Path(__file__).parent / "fixtures" / "sample_contract.txt").read_text(
        encoding="utf-8"
    )
    md = render_full_review_markdown(run_full_review(text))
    section = md[md.index("## Signatures") : md.index("## Personal data")]
    assert "No signature blocks found" in section


def test_html_signatures_section():
    html = render_full_review_html(_partial())
    assert "<h2>Signatures</h2>" in html
    assert "<strong>BETA LTD</strong> — blank — not signed" in html
    assert "<strong>Beta Ltd</strong> — signature block is blank" in html


def test_json_signatures_section():
    data = json.loads(render_full_review_json(_signed()))
    assert data["signatures"]["checked"] is True
    assert data["signatures"]["missing"] == []
    assert [b["signer"] for b in data["signatures"]["blocks"]] == [
        "Alice Chen",
        "Bob Patel",
    ]


def test_full_review_matches_signatures_subcommand():
    """The aggregate must agree with the check run on its own."""
    text = (FIXTURES / "signed-contract.txt").read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.signatures == check_signatures(
        text, parties=tuple(full.summary.parties)
    )

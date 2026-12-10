"""Tests for the execution / signature check (signatures.py)."""

from __future__ import annotations

from pathlib import Path

from legal_doc_reviewer.signatures import (
    check_signatures,
    execution_start,
    render_signatures_json,
    render_signatures_markdown,
    signatures_to_dict,
    strip_signature_block,
)

FIXTURES = Path(__file__).parent / "fixtures" / "signatures"
PARTIES = ("Acme Corp", "Beta Ltd")


def _signed():
    text = (FIXTURES / "signed-contract.txt").read_text(encoding="utf-8")
    return check_signatures(text, parties=PARTIES)


def _partial():
    text = (FIXTURES / "partial-contract.txt").read_text(encoding="utf-8")
    return check_signatures(text, parties=PARTIES)


def test_signed_contract_both_parties_signed():
    report = _signed()
    assert report.checked
    assert len(report.blocks) == 2
    assert [b.party for b in report.blocks] == ["ACME CORP", "BETA LTD"]
    assert [b.signer for b in report.blocks] == ["Alice Chen", "Bob Patel"]
    assert [b.signed for b in report.blocks] == [True, True]
    assert [b.date for b in report.blocks] == [
        "1 January 2027",
        "1 January 2027",
    ]
    assert report.missing == ()
    assert report.unmatched == ()
    assert report.signed_parties == PARTIES


def test_partial_contract_beta_blank():
    report = _partial()
    assert report.checked
    assert len(report.blocks) == 2
    assert report.blocks[0].signed is True
    # Beta's block names Bob Patel but the signature line is blank —
    # a name in the Name: line is not a signature.
    assert report.blocks[1].signed is False
    assert report.blocks[1].signer == "Bob Patel"
    assert [m.party for m in report.missing] == ["Beta Ltd"]
    assert "not signed" in report.missing[0].reason
    assert report.signed_parties == ("Acme Corp",)


def test_unsigned_draft_is_unchecked_not_missing():
    text = (Path(__file__).parent / "fixtures" / "sample_contract.txt").read_text(
        encoding="utf-8"
    )
    report = check_signatures(text, parties=PARTIES)
    assert not report.checked
    assert report.blocks == ()
    # An unsigned draft is not a defect: nobody is missing.
    assert report.missing == ()


def test_for_and_on_behalf_of_header():
    text = (
        "MASTER SERVICES AGREEMENT\n"
        "\n"
        "This agreement is entered into between Acme Corp and Beta Ltd.\n"
        "\n"
        "IN WITNESS WHEREOF, the parties have executed this agreement.\n"
        "\n"
        "For and on behalf of Acme Corp\n"
        "\n"
        "Signature: Alice Chen\n"
        "Name: Alice Chen\n"
        "\n"
        "For and on behalf of Beta Ltd\n"
        "\n"
        "Signature: Bob Patel\n"
        "Name: Bob Patel\n"
    )
    report = check_signatures(text, parties=PARTIES)
    assert report.checked
    assert [b.party for b in report.blocks] == [
        "Acme Corp",
        "Beta Ltd",
    ]
    assert report.missing == ()


def test_electronic_signature_counts_as_signed():
    text = (
        "IN WITNESS WHEREOF, the parties have executed this agreement.\n"
        "\n"
        "ACME CORP\n"
        "/s/ Alice Chen\n"
        "Name: Alice Chen\n"
        "\n"
        "BETA LTD\n"
        "/s/ Bob Patel\n"
        "Name: Bob Patel\n"
    )
    report = check_signatures(text, parties=PARTIES)
    assert [b.signed for b in report.blocks] == [True, True]
    assert [b.signer for b in report.blocks] == ["Alice Chen", "Bob Patel"]
    assert report.missing == ()


def test_name_only_block_is_unsigned():
    # A block with a Name: line and no signature line at all — a
    # drawn signature with no text — is a block, but not a signed one.
    text = (
        "IN WITNESS WHEREOF, the parties have executed this agreement.\n"
        "\n"
        "ACME CORP\n"
        "Name: Alice Chen\n"
        "Title: Chief Executive Officer\n"
    )
    report = check_signatures(text, parties=PARTIES)
    assert report.checked
    assert len(report.blocks) == 1
    assert report.blocks[0].signed is False
    assert report.blocks[0].signer == "Alice Chen"
    assert [m.party for m in report.missing] == ["Acme Corp", "Beta Ltd"]
    assert "not signed" in report.missing[0].reason
    assert report.missing[1].reason == "no signature block"


def test_unmatched_block_is_reported_not_missing():
    text = (
        "IN WITNESS WHEREOF, the parties have executed this agreement.\n"
        "\n"
        "ACME CORP\n"
        "By: /s/ Alice Chen\n"
        "\n"
        "BETA LTD\n"
        "By: /s/ Bob Patel\n"
        "\n"
        "WITNESS\n"
        "By: /s/ Carol Diaz\n"
    )
    report = check_signatures(text, parties=PARTIES)
    assert report.missing == ()
    assert len(report.unmatched) == 1
    assert report.unmatched[0].signer == "Carol Diaz"


def test_no_parties_means_blocks_but_no_matching():
    text = (FIXTURES / "signed-contract.txt").read_text(encoding="utf-8")
    report = check_signatures(text)
    assert report.checked
    assert len(report.blocks) == 2
    assert report.missing == ()
    assert len(report.unmatched) == 2


def test_witness_line_is_not_a_party_header():
    text = "IN WITNESS WHEREOF\nBy: /s/ Alice Chen\nName: Alice Chen\n"
    report = check_signatures(text, parties=PARTIES)
    assert len(report.blocks) == 1
    assert report.blocks[0].party is None
    assert report.blocks[0].signer == "Alice Chen"


def test_execution_start_without_witness_marker():
    text = (
        "1. Services\n"
        "Beta shall provide the services.\n"
        "\n"
        "ACME CORP\n"
        "\n"
        "By: /s/ Alice Chen\n"
    )
    assert execution_start(text) is not None
    assert (
        strip_signature_block(text).strip().endswith("Beta shall provide the services.")
    )


def test_strip_signature_block_noop_without_blocks():
    text = "1. Services\nBeta shall provide the services.\n"
    assert strip_signature_block(text) == text


def test_markdown_signed_contract():
    md = render_signatures_markdown(_signed(), "signed-contract.txt")
    assert "Signature blocks: **2** (2 signed" in md
    assert "- **ACME CORP** — signed — signer Alice Chen" in md
    assert "Every party has a signed signature block." in md


def test_markdown_partial_contract():
    md = render_signatures_markdown(_partial(), "partial-contract.txt")
    assert "Signature blocks: **2** (1 signed" in md
    assert "- **BETA LTD** — blank — not signed" in md
    assert "- **Beta Ltd** — signature block is blank" in md


def test_markdown_unsigned_draft():
    text = (Path(__file__).parent / "fixtures" / "sample_contract.txt").read_text(
        encoding="utf-8"
    )
    md = render_signatures_markdown(
        check_signatures(text, parties=PARTIES), "sample_contract.txt"
    )
    assert "No signature blocks found" in md
    assert "unsigned" in md


def test_json_shape():
    import json

    data = signatures_to_dict(_partial())
    assert set(data) == {
        "parties",
        "checked",
        "blocks",
        "missing",
        "unmatched",
    }
    assert data["checked"] is True
    assert data["blocks"][1]["signed"] is False
    assert data["blocks"][1]["signer"] == "Bob Patel"
    assert data["missing"][0]["party"] == "Beta Ltd"
    assert json.loads(render_signatures_json(_partial())) == data

"""Tests for the defined-terms check (definitions.py)."""

from pathlib import Path

from legal_doc_reviewer.definitions import (
    check_defined_terms,
    render_definitions_json,
    render_definitions_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures"
DEFINITIONS = FIXTURES / "definitions"


def _read(name: str) -> str:
    return (DEFINITIONS / name).read_text()


def _read_fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def test_means_definitions_found():
    report = check_defined_terms(_read("defined_terms_contract.txt"))
    found = {t.term for t in report.defined}
    assert found == {
        "Acme",
        "Beta",
        "Confidential Information",
        "Deliverables",
        "Services",
    }


def test_alias_definitions_carry_preamble_clause():
    report = check_defined_terms(_read("defined_terms_contract.txt"))
    acme = next(t for t in report.defined if t.term == "Acme")
    assert acme.clause_index == 0
    assert "Acme Corp" in acme.definition


def test_used_terms_are_not_unused():
    report = check_defined_terms(_read("defined_terms_contract.txt"))
    services = next(t for t in report.defined if t.term == "Services")
    assert services.uses == 2
    assert services.used_in == (2,)
    deliverables = next(t for t in report.defined if t.term == "Deliverables")
    assert deliverables.uses == 1


def test_unused_definition_flagged():
    report = check_defined_terms(_read("defined_terms_contract.txt"))
    assert [t.term for t in report.unused] == ["Confidential Information"]


def test_undefined_terms_flagged():
    report = check_defined_terms(_read("defined_terms_contract.txt"))
    found = {u.term: u for u in report.undefined}
    assert set(found) == {
        "Acceptance Criteria",
        "Project Plan",
        "Statement of Work",
    }
    assert found["Statement of Work"].uses == 1
    assert found["Statement of Work"].first_clause_index == 1
    assert found["Acceptance Criteria"].first_clause_index == 2


def test_hereinafter_definition():
    text = (
        "This agreement is between Acme Corp, hereinafter referred to as "
        '"Acme", and Beta Ltd.\n\n1. Work\nBeta shall ask Acme to deliver.'
    )
    report = check_defined_terms(text)
    assert {t.term for t in report.defined} == {"Acme"}
    assert report.undefined == ()
    assert report.unused == ()


def test_headings_and_preamble_are_not_uses():
    # "Services" appears only as a heading and in the preamble here, so
    # it must not be reported as an undefined use, and party names named
    # only in the preamble are not undefined terms either.
    report = check_defined_terms(_read_fixture("sample_contract.txt"))
    assert report.defined == ()
    assert report.unused == ()
    assert [u.term for u in report.undefined] == ["Statement of Work"]
    assert report.undefined[0].uses == 1


def test_sentence_initial_single_word_is_not_a_use():
    # "Beta" opens a sentence here and is never defined; a lone
    # sentence-initial capital is ordinary English, not a defined term.
    text = "1. Payment\nBeta shall pay within 30 days."
    report = check_defined_terms(text)
    assert report.undefined == ()


def test_lowercase_mention_is_not_a_use():
    text = (
        '1. Services\n"Services" means the consulting services.\n\n'
        "2. Delivery\nBeta shall provide the services promptly."
    )
    report = check_defined_terms(text)
    services = next(t for t in report.defined if t.term == "Services")
    assert services.uses == 0
    assert report.unused == (services,)


def test_no_definitions_clean_contract():
    report = check_defined_terms("1. Payment\nBeta shall pay the fees.")
    assert report.defined == ()
    assert report.undefined == ()
    assert report.unused == ()
    assert not report.has_problems


def test_json_round_trip():
    import json

    report = check_defined_terms(_read("defined_terms_contract.txt"))
    data = json.loads(render_definitions_json(report))
    assert [t["term"] for t in data["undefined"]] == [
        "Acceptance Criteria",
        "Project Plan",
        "Statement of Work",
    ]
    assert [t["term"] for t in data["unused"]] == ["Confidential Information"]
    assert data["defined"][0]["term"] == "Acme"


def test_markdown_report_sections():
    report = check_defined_terms(_read("defined_terms_contract.txt"))
    md = render_definitions_markdown(report, "contract.txt")
    assert "## Defined terms (5)" in md
    assert "## Used but never defined (3)" in md
    assert "## Defined but never used (1)" in md
    assert "Statement of Work" in md
    assert "Confidential Information" in md


def test_signer_names_are_not_undefined_terms():
    # The signed fixture's execution block names people and titles —
    # "Alice Chen", "Chief Executive Officer", "ACME CORP" — which
    # are not defined terms. Without the signature-block cut they
    # would all be reported as used but never defined.
    text = (FIXTURES / "signatures" / "signed-contract.txt").read_text(encoding="utf-8")
    report = check_defined_terms(text)
    assert report.undefined == ()
    assert report.defined == ()


def test_signature_block_without_witness_marker_excluded():
    text = (
        "1. Services\n"
        "Beta shall provide the services.\n"
        "\n"
        "ACME CORP\n"
        "\n"
        "By: /s/ Alice Chen\n"
        "Name: Alice Chen\n"
        "Title: Chief Executive Officer\n"
    )
    report = check_defined_terms(text)
    assert report.undefined == ()

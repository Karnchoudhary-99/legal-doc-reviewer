"""Tests for the missing-clause check (missing.py)."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.contract_type import from_slug
from legal_doc_reviewer.missing import (
    check_missing_clauses,
    missing_to_dict,
    render_missing_json,
    render_missing_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "missing"


def _nda_complete():
    return (FIXTURES / "nda-complete.txt").read_text(encoding="utf-8")


def _nda_missing_return():
    return (FIXTURES / "nda-missing-return.txt").read_text(encoding="utf-8")


def test_complete_nda_has_nothing_missing():
    report = check_missing_clauses(_nda_complete())
    assert report.contract_type.type == "nda"
    assert report.checked
    assert report.expected == 4
    assert report.missing == ()
    assert [p.key for p in report.present] == [
        "confidentiality",
        "term",
        "return_of_materials",
        "exclusions",
    ]
    # Clause 1 is the preamble (title + parties line); the numbered
    # clauses start at 2.
    assert [p.clause_index for p in report.present] == [2, 3, 4, 5]


def test_nda_missing_return_of_materials():
    report = check_missing_clauses(_nda_missing_return())
    assert report.checked
    assert [m.key for m in report.missing] == ["return_of_materials"]
    assert report.missing[0].label == "Return of materials"
    assert "give the confidential material back" in report.missing[0].why
    assert [p.key for p in report.present] == [
        "confidentiality",
        "term",
        "exclusions",
    ]


def test_sample_contract_misses_governing_law_and_ip():
    text = (Path(__file__).parent / "fixtures" / "sample_contract.txt").read_text(
        encoding="utf-8"
    )
    report = check_missing_clauses(text)
    assert report.contract_type.type == "msa"
    assert [m.key for m in report.missing] == ["governing_law", "ip"]
    assert [p.key for p in report.present] == [
        "scope",
        "payment",
        "liability_cap",
        "termination",
    ]
    # The covering clause is the first one that states the topic.
    # Clause 1 is the preamble; the numbered clauses start at 2.
    by_key = {p.key: p for p in report.present}
    assert by_key["scope"].clause_index == 2
    assert by_key["payment"].clause_index == 3
    assert by_key["liability_cap"].clause_index == 4
    assert by_key["termination"].clause_index == 5


def test_unknown_type_is_unchecked_not_guessed():
    text = (
        "1. Services\n"
        "Beta shall provide the services.\n"
        "\n"
        "2. Payment\n"
        "Acme shall pay within 30 days.\n"
    )
    report = check_missing_clauses(text)
    assert report.contract_type.type == "unknown"
    assert not report.checked
    assert report.expected == 0
    assert report.present == ()
    assert report.missing == ()


def test_contract_type_override_runs_the_check():
    text = (
        "1. Services\n"
        "Beta shall provide the services.\n"
        "\n"
        "2. Payment\n"
        "Acme shall pay within 30 days.\n"
    )
    report = check_missing_clauses(text, contract_type=from_slug("services"))
    assert report.checked
    assert report.contract_type.type == "services"
    assert [p.key for p in report.present] == ["scope", "payment"]
    assert "term" in [m.key for m in report.missing]


def test_term_clause_does_not_satisfy_termination():
    # "Term" (how long the agreement runs) and "Termination" (how it
    # ends early) are different clauses — a duration clause must not
    # count as a termination clause.
    text = (
        "MASTER SERVICES AGREEMENT\n"
        "\n"
        "1. Services\n"
        "Beta shall provide the consulting services described in each "
        "Statement of Work.\n"
        "\n"
        "2. Payment\n"
        "Acme shall pay all invoices within 30 days of receipt.\n"
        "\n"
        "3. Term\n"
        "The initial term of this agreement is 2 years.\n"
    )
    report = check_missing_clauses(text)
    assert report.contract_type.type == "msa"
    assert "termination" in [m.key for m in report.missing]
    # The MSA has no "term" expectation — duration is not one of the
    # six clauses an MSA is checked for — so termination, governing
    # law and IP are missing (liability too: this text has no
    # liability clause at all).
    assert [m.key for m in report.missing] == [
        "liability_cap",
        "termination",
        "governing_law",
        "ip",
    ]


def test_employment_expectations():
    text = (
        "EMPLOYMENT AGREEMENT\n"
        "\n"
        "This Employment Agreement is between Acme Corp and Jane Smith.\n"
        "\n"
        "1. Position\n"
        "Jane shall serve in the position of Security Analyst. Her duties "
        "are set out in Schedule A.\n"
        "\n"
        "2. Compensation\n"
        "Jane shall receive a base salary of $80,000 per year.\n"
        "\n"
        "3. Confidentiality\n"
        "Jane shall keep all confidential information of Acme secret.\n"
    )
    report = check_missing_clauses(text)
    assert report.contract_type.type == "employment"
    assert [p.key for p in report.present] == [
        "role",
        "compensation",
        "confidentiality",
    ]
    assert [m.key for m in report.missing] == [
        "term",
        "termination",
        "ip_assignment",
        "non_compete",
    ]


def test_lease_expectations():
    text = (
        "LEASE AGREEMENT\n"
        "\n"
        "1. Premises\n"
        "The Landlord leases the premises at 12 Main Street to the Tenant.\n"
        "\n"
        "2. Rent\n"
        "The monthly rent is $1,500, payable on the first of each month.\n"
        "\n"
        "3. Security Deposit\n"
        "The Tenant shall pay a security deposit of $1,500.\n"
        "\n"
        "4. Maintenance\n"
        "The Landlord shall maintain the premises in habitable condition.\n"
    )
    report = check_missing_clauses(text)
    assert report.contract_type.type == "lease"
    # Present follows expectation order (rent, deposit, maintenance,
    # premises), not document order.
    assert [p.key for p in report.present] == [
        "rent",
        "deposit",
        "maintenance",
        "premises",
    ]
    assert [m.key for m in report.missing] == ["term", "termination"]


def test_json_shape():
    data = json.loads(render_missing_json(check_missing_clauses(_nda_missing_return())))
    assert data["contract_type"]["type"] == "nda"
    assert data["checked"] is True
    assert data["expected"] == 4
    assert len(data["present"]) == 3
    assert data["missing"] == [
        {
            "key": "return_of_materials",
            "label": "Return of materials",
            "why": (
                "Without it the receiving party has no duty to give the "
                "confidential material back when the deal ends."
            ),
        }
    ]


def test_markdown_complete_contract():
    md = render_missing_markdown(
        check_missing_clauses(_nda_complete()), "nda-complete.txt"
    )
    assert "# Missing Clauses" in md
    assert "Source: `nda-complete.txt`" in md
    assert "Contract type: **Non-Disclosure Agreement**" in md
    assert "Expected clauses: **4** (4 present, 0 missing)" in md
    assert "No clauses missing" in md


def test_markdown_missing_contract():
    md = render_missing_markdown(
        check_missing_clauses(_nda_missing_return()), "nda-missing-return.txt"
    )
    assert "Expected clauses: **4** (3 present, 1 missing)" in md
    assert "## Missing" in md
    assert "- **Return of materials** — Without it the receiving party" in md
    assert "## Present" in md
    assert "- **Confidentiality** — clause 2: 1. Confidentiality" in md


def test_markdown_unknown_type_says_so():
    md = render_missing_markdown(
        check_missing_clauses("1. Services\nBeta shall provide the services.\n")
    )
    assert "Contract type: **Unknown**" in md
    assert "contract type is unknown, so this check cannot run" in md
    assert "--contract-type" in md


def test_to_dict_round_trip():
    report = check_missing_clauses(_nda_complete())
    data = missing_to_dict(report)
    assert data["present"][0]["clause_heading"] == "1. Confidentiality"
    assert data["missing"] == []

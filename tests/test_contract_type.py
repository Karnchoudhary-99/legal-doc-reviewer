"""Tests for contract-type detection (contract_type.py)."""

from __future__ import annotations

import pytest

from legal_doc_reviewer.contract_type import (
    detect_contract_type,
    from_slug,
)

NDA = (
    "NON-DISCLOSURE AGREEMENT\n"
    "\n"
    "The Receiving Party shall not disclose any Confidential Information.\n"
    "The Disclosing Party may require the Receiving Party to return or "
    "destroy all Confidential Information.\n"
)

LEASE = (
    "1. Rent\n"
    "The monthly rent is due on the 1st of each month. The tenant shall "
    "pay a security deposit equal to one month's rent. The landlord "
    "shall maintain the premises in good repair.\n"
)

EMPLOYMENT = (
    "1. Position\n"
    "The employee shall serve in the position of Senior Engineer. The "
    "base salary is $120,000 per year. The employee shall not compete "
    "with the company for 12 months after leaving.\n"
)

SAAS = (
    "1. Subscription\n"
    "The subscription term is 12 months. Subscription fees are payable "
    "annually. The service availability target is 99.9% uptime. User "
    "accounts are provisioned on request.\n"
)

SERVICES_BODY = (
    "1. Scope of Services\n"
    "Beta shall provide the services described in the scope of services. "
    "All deliverables are subject to the service levels in Exhibit A.\n"
)


def test_title_match_is_high_confidence():
    result = detect_contract_type(NDA)
    assert result.type == "nda"
    assert result.label == "Non-Disclosure Agreement"
    assert result.confidence == "high"
    assert result.known


def test_sample_contract_title_is_msa():
    from pathlib import Path

    text = (Path(__file__).parent / "fixtures" / "sample_contract.txt").read_text(
        encoding="utf-8"
    )
    assert detect_contract_type(text).type == "msa"


def test_body_signals_detect_lease():
    result = detect_contract_type(LEASE)
    assert result.type == "lease"
    assert result.confidence == "medium"
    assert "monthly-rent clause" in result.signals


def test_body_signals_detect_employment():
    assert detect_contract_type(EMPLOYMENT).type == "employment"


def test_body_signals_detect_saas():
    assert detect_contract_type(SAAS).type == "saas"


def test_body_signals_detect_services():
    assert detect_contract_type(SERVICES_BODY).type == "services"


def test_sparse_text_is_unknown_not_a_guess():
    result = detect_contract_type(
        "Hello world, this is a short letter about nothing in particular."
    )
    assert result.type == "unknown"
    assert result.label == "Unknown"
    assert result.confidence == "none"
    assert not result.known
    assert result.signals == ()


def test_one_weak_signal_is_not_enough():
    # A single "premises" mention (weight 1) must not classify a text.
    result = detect_contract_type(
        "The meeting was held on the premises of the company."
    )
    assert result.type == "unknown"


def test_title_beats_body_signals():
    # Body says lease, title says NDA: the title wins.
    text = "NON-DISCLOSURE AGREEMENT\n\n" + LEASE
    assert detect_contract_type(text).type == "nda"


def test_from_slug_round_trips_labels():
    for slug, label in {
        "nda": "Non-Disclosure Agreement",
        "msa": "Master Services Agreement",
        "services": "Services Agreement",
        "employment": "Employment Agreement",
        "lease": "Lease Agreement",
        "saas": "SaaS Subscription Agreement",
    }.items():
        result = from_slug(slug)
        assert result.type == slug
        assert result.label == label
        assert result.confidence == "high"
        assert result.signals == ("user override",)


def test_from_slug_rejects_unknown():
    with pytest.raises(ValueError, match="unknown contract type"):
        from_slug("partnership")

"""Tests for contract-type wiring into summary and full review."""

from __future__ import annotations

import json

from legal_doc_reviewer.contract_type import from_slug
from legal_doc_reviewer.full_review import (
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)
from legal_doc_reviewer.summary import (
    render_summary_json,
    render_summary_markdown,
    summarize_document,
)
from test_contract_type import LEASE, NDA

UNKNOWN_TEXT = "Hello world, this is a short letter about nothing."


def test_summary_detects_type_and_renders_it():
    summary = summarize_document(NDA)
    assert summary.contract_type.type == "nda"
    assert summary.contract_type.label == "Non-Disclosure Agreement"
    md = render_summary_markdown(summary)
    assert "- **Contract type:** Non-Disclosure Agreement (high confidence)" in md
    data = json.loads(render_summary_json(summary))
    assert data["contract_type"]["type"] == "nda"
    assert data["contract_type"]["confidence"] == "high"


def test_summary_unknown_type_is_honest():
    summary = summarize_document(UNKNOWN_TEXT)
    assert summary.contract_type.type == "unknown"
    assert "- **Contract type:** Unknown" in render_summary_markdown(summary)


def test_summary_override_beats_detection():
    summary = summarize_document(NDA, contract_type=from_slug("lease"))
    assert summary.contract_type.type == "lease"
    assert summary.contract_type.signals == ("user override",)


def test_full_review_carries_detected_type_everywhere():
    full = run_full_review(LEASE)
    assert full.contract_type.type == "lease"
    assert full.summary.contract_type.type == "lease"
    md = render_full_review_markdown(full)
    assert "- **Contract type:** Lease Agreement (medium confidence)" in md
    data = json.loads(render_full_review_json(full))
    assert data["contract_type"]["type"] == "lease"
    assert data["summary"]["contract_type"]["type"] == "lease"


def test_full_review_override_applies_to_both_reports():
    full = run_full_review(NDA, contract_type=from_slug("saas"))
    assert full.contract_type.type == "saas"
    assert full.summary.contract_type.type == "saas"

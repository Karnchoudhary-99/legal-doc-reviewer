"""Tests for the full-review renderers (full_review.py)."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.full_review import (
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)
from legal_doc_reviewer.full_review import (
    render_full_review_markdown as _md,
)
from test_full_review import CLEAN, FIXTURES, RISKY


def test_json_has_every_section():
    text = (FIXTURES / "sample_contract.txt").read_text(encoding="utf-8")
    data = json.loads(render_full_review_json(run_full_review(text)))
    assert data["verdict"] == "Review before signing"
    assert data["open_issues"] == 5
    assert data["risk"]["risk_score"] == 9
    assert data["summary"]["parties"] == ["Acme Corp", "Beta Ltd"]
    assert data["obligations"]["obligations"] == 2
    assert len(data["obligations"]["items"]) == 2
    assert data["defined_terms"]["undefined"][0]["term"] == "Statement of Work"
    assert data["pii"]["findings"] == 0
    assert data["pii"]["items"] == []
    assert "not legal advice" in data["disclaimer"]


def test_markdown_sample_contract_sections_in_order():
    text = (FIXTURES / "sample_contract.txt").read_text(encoding="utf-8")
    md = render_full_review_markdown(run_full_review(text, source="x.txt"))
    sections = [
        "# Full Review: x.txt",
        "**Verdict: Review before signing**",
        "## At a glance",
        "## Before signing",
        "## Risk findings",
        "## Obligations",
        "## Defined terms",
        "## Cross-references",
        "## Missing clauses",
        "## Personal data",
    ]
    positions = [md.index(section) for section in sections]
    assert positions == sorted(positions)
    assert "- [ ] [medium] Steep late-payment interest" in md
    assert '- [ ] [undefined] "Statement of Work"' in md
    assert "No cross-references found." in md
    assert "No personal data found in the contract text." in md


def test_markdown_clean_contract_says_so_explicitly():
    md = _md(run_full_review(CLEAN))
    assert "**Verdict: Ready to sign**" in md
    assert "No open issues — nothing blocks signing." in md
    assert "No risky clauses found." in md
    assert "No personal data found in the contract text." in md


def test_markdown_pii_is_masked_never_printed():
    md = _md(run_full_review(RISKY))
    assert "jane@example.com" not in md
    assert "**email**" in md
    assert "masked as `[REDACTED EMAIL]`" in md
    assert "## Personal data" in md
    assert "**Verdict: Do not sign yet**" in md


def test_markdown_dangling_reference_shown_with_excerpt():
    md = _md(run_full_review(RISKY))
    assert "Dangling references" in md
    assert "Section 9" in md
    assert "described in Section 9" in md

"""Tests for the missing-clauses section of the full review."""

from __future__ import annotations

import json

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)
from test_full_review import CLEAN, FIXTURES, RISKY


def _sample():
    text = (FIXTURES / "sample_contract.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="sample_contract.txt")


def test_missing_clauses_run_inside_full_review():
    full = _sample()
    assert full.missing.contract_type.type == "msa"
    assert full.missing.checked
    assert [m.key for m in full.missing.missing] == [
        "governing_law",
        "ip",
    ]
    assert [p.key for p in full.missing.present] == [
        "scope",
        "payment",
        "liability_cap",
        "termination",
    ]


def test_missing_clauses_are_open_issues():
    full = _sample()
    # 3 medium findings + 1 undefined term + 2 missing clauses.
    assert full.open_issues == 5
    assert full.verdict == "Review before signing"


def test_missing_clauses_block_ready_verdict():
    # An otherwise clean MSA that lacks its governing-law clause is
    # not ready to sign.
    text = (
        "MASTER SERVICES AGREEMENT\n"
        "\n"
        "1. Services\n"
        "Beta shall provide the consulting services.\n"
        "\n"
        "2. Payment\n"
        "Acme shall pay all undisputed invoices within 30 days of receipt.\n"
        "\n"
        "3. Limitation of Liability\n"
        "Each party's total liability shall not exceed the fees paid in "
        "the twelve months before the claim.\n"
        "\n"
        "4. Termination\n"
        "Either party may terminate for material breach on 30 days' "
        "written notice.\n"
        "\n"
        "5. Intellectual Property\n"
        "All right, title and interest in the work product shall vest\n"
        "in the client on payment of the fees. Each party retains\n"
        "ownership of its pre-existing intellectual property.\n"
    )
    full = run_full_review(text)
    assert [m.key for m in full.missing.missing] == ["governing_law"]
    assert full.verdict == "Review before signing"
    assert full.open_issues == 1


def test_missing_in_checklist():
    md = render_full_review_markdown(_sample())
    assert (
        "- [ ] [missing] Governing law clause is missing — Without it "
        "a dispute leaves the parties arguing about which state's law "
        "even applies." in md
    )
    assert "- [ ] [missing] Intellectual property clause is missing" in md


def test_markdown_missing_section():
    md = render_full_review_markdown(_sample())
    section = md[md.index("## Missing clauses") : md.index(
        "## Personal data"
    )]
    assert "Expected clauses: **6** (4 present, 2 missing)" in section
    assert "- **Scope of services** — clause 2: 1. Services" in section
    assert "- **Governing law** — Without it a dispute" in section
    assert md.index("## Internal conflicts") < md.index(
        "## Missing clauses"
    ) < md.index("## Personal data")


def test_markdown_clean_contract_has_no_missing_section():
    md = render_full_review_markdown(run_full_review(CLEAN))
    section = md[md.index("## Missing clauses") : md.index(
        "## Personal data"
    )]
    assert "Expected clauses: **6** (6 present, 0 missing)" in section
    assert "No clauses missing" in section


def test_markdown_unknown_type_says_check_did_not_run():
    md = render_full_review_markdown(run_full_review(RISKY))
    section = md[md.index("## Missing clauses") : md.index(
        "## Personal data"
    )]
    assert "contract type is unknown, so this check could not run" in section


def test_html_missing_section():
    html = render_full_review_html(_sample())
    assert "<h2>Missing clauses</h2>" in html
    assert "<strong>Governing law</strong>" in html
    assert "<strong>Scope of services</strong> — clause 2: 1. Services" in html


def test_json_missing_section():
    data = json.loads(render_full_review_json(_sample()))
    assert data["missing_clauses"]["checked"] is True
    assert data["missing_clauses"]["expected"] == 6
    assert [m["key"] for m in data["missing_clauses"]["missing"]] == [
        "governing_law",
        "ip",
    ]


def test_full_review_matches_missing_subcommand():
    """The aggregate must agree with the check run on its own."""
    from legal_doc_reviewer.missing import check_missing_clauses

    text = (FIXTURES / "sample_contract.txt").read_text(encoding="utf-8")
    full = run_full_review(text)
    assert full.missing == check_missing_clauses(text)

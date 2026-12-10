"""Tests for the conflicts section of the full review."""

from __future__ import annotations

import json

from legal_doc_reviewer.full_review import (
    render_full_review_html,
    render_full_review_json,
    render_full_review_markdown,
    run_full_review,
)
from test_full_review import CLEAN, FIXTURES

CONFLICTING = (
    "1. Termination\n"
    "Either party may terminate on 30 days' written notice.\n"
    "\n"
    "2. Termination for Cause\n"
    "Either party may terminate for cause on 90 days' written notice.\n"
    "\n"
    "3. Governing Law\n"
    "This agreement is governed by the laws of Delaware.\n"
    "\n"
    "4. Disputes\n"
    "The laws of California shall govern any dispute.\n"
)


def _sample():
    text = (FIXTURES / "sample_contract.txt").read_text(encoding="utf-8")
    return run_full_review(text, source="sample_contract.txt")


def test_conflicts_run_inside_full_review():
    full = run_full_review(CONFLICTING)
    assert [c.concept for c in full.conflicts.conflicts] == [
        "termination_notice",
        "governing_law",
    ]
    assert full.conflicts.values_for("termination_notice")[0].display == (
        "30 days"
    )


def test_conflict_blocks_ready_verdict():
    full = run_full_review(CONFLICTING)
    assert full.verdict == "Review before signing"
    # Exactly the 2 conflicts — "Delaware" and "California" are
    # jurisdiction names, not undefined terms, so they add nothing.
    assert full.open_issues == 2
    assert len(full.conflicts.conflicts) == 2


def test_conflict_in_checklist():
    md = render_full_review_markdown(run_full_review(CONFLICTING))
    assert (
        "- [ ] [conflict] Termination notice period: 30 days (clause 1), "
        "90 days (clause 2)" in md
    )
    assert (
        "- [ ] [conflict] Governing law: Delaware (clause 3), "
        "California (clause 4)" in md
    )


def test_markdown_conflicts_section():
    md = render_full_review_markdown(run_full_review(CONFLICTING))
    section = md[md.index("## Internal conflicts") : md.index(
        "## Personal data"
    )]
    assert "Conflicts: **2**" in section
    assert "### Termination notice period" in section
    assert "- **30 days** — clause 1: 1. Termination" in section
    assert "### Governing law" in section
    assert "- **California** — clause 4: 4. Disputes" in section
    assert md.index("## Cross-references") < md.index(
        "## Internal conflicts"
    ) < md.index("## Personal data")


def test_markdown_clean_contract_has_no_conflicts_section():
    md = render_full_review_markdown(run_full_review(CLEAN))
    section = md[md.index("## Internal conflicts") : md.index(
        "## Personal data"
    )]
    assert "No internal conflicts found." in section


def test_sample_contract_full_review_counts():
    # The sample contract has no conflicts, so its conflict section
    # is empty — but the missing-clause check adds two open issues
    # (governing law, IP), so the counts are what they are after
    # this section exists.
    full = _sample()
    assert full.conflicts.conflicts == ()
    assert [m.key for m in full.missing.missing] == [
        "governing_law",
        "ip",
    ]
    assert full.verdict == "Review before signing"
    assert full.open_issues == 5
    md = render_full_review_markdown(full)
    assert "No internal conflicts found." in md


def test_html_conflicts_section():
    html = render_full_review_html(run_full_review(CONFLICTING))
    assert "<h2>Internal conflicts</h2>" in html
    assert "<h3>Termination notice period</h3>" in html
    assert "<strong>30 days</strong> — clause 1: 1. Termination" in html
    assert "<strong>California</strong> — clause 4: 4. Disputes" in html


def test_json_conflicts_section():
    data = json.loads(
        render_full_review_json(run_full_review(CONFLICTING))
    )
    assert [c["concept"] for c in data["conflicts"]["conflicts"]] == [
        "termination_notice",
        "governing_law",
    ]
    assert data["conflicts"]["concepts_checked"] == [
        "termination_notice",
        "governing_law",
    ]


def test_conflicts_cli_full_review_fixture(capsys):
    # The standalone conflicts report and the full review agree on
    # the same file.
    from legal_doc_reviewer.cli import main

    path = str(FIXTURES / "conflicts" / "sample-conflict-contract.txt")
    assert main(["conflicts", path, "--json"]) == 0
    standalone = json.loads(capsys.readouterr().out)
    text = (FIXTURES / "conflicts" / "sample-conflict-contract.txt").read_text(
        encoding="utf-8"
    )
    full = run_full_review(text, source=path)
    assert len(full.conflicts.conflicts) == len(standalone["conflicts"])
    assert [c.concept for c in full.conflicts.conflicts] == [
        c["concept"] for c in standalone["conflicts"]
    ]

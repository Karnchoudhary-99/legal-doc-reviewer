"""Tests for contract-version diffing (diff.py)."""

from legal_doc_reviewer.diff import diff_clauses, diff_documents

OLD = """MASTER SERVICES AGREEMENT

1. Services
Beta shall provide the consulting services.

2. Payment
Acme shall pay invoices within 30 days of receipt. Late payment
accrues interest at 1.5% per month.

3. Termination
Either party may terminate this agreement for convenience on 90 days'
written notice. On termination, all unpaid fees become immediately due.
"""

FIXED_INTEREST = OLD.replace("1.5% per month", "0.5% per month")

ADDED_RENEWAL = OLD + """
4. Renewal
This agreement automatically renews for successive one-year terms
unless either party gives written notice.
"""

REMOVED_TERMINATION = """MASTER SERVICES AGREEMENT

1. Services
Beta shall provide the consulting services.

2. Payment
Acme shall pay invoices within 30 days of receipt. Late payment
accrues interest at 1.5% per month.
"""


def test_identical_versions_are_all_unchanged():
    entries = diff_clauses(OLD, OLD)
    assert all(e.kind == "unchanged" for e in entries)
    assert len(entries) == 4  # preamble + 3 clauses


def test_reworded_clause_is_changed_not_added():
    entries = diff_clauses(OLD, FIXED_INTEREST)
    kinds = [e.kind for e in entries]
    assert kinds.count("changed") == 1
    assert kinds.count("unchanged") == 3
    changed = next(e for e in entries if e.kind == "changed")
    assert "Payment" in changed.heading
    assert changed.old_index == changed.new_index == 3


def test_added_clause_detected():
    entries = diff_clauses(OLD, ADDED_RENEWAL)
    added = [e for e in entries if e.kind == "added"]
    assert len(added) == 1
    assert "Renewal" in added[0].heading
    assert added[0].old_index is None and added[0].new_index == 5


def test_removed_clause_detected():
    entries = diff_clauses(OLD, REMOVED_TERMINATION)
    removed = [e for e in entries if e.kind == "removed"]
    assert len(removed) == 1
    assert "Termination" in removed[0].heading
    assert removed[0].old_index == 4 and removed[0].new_index is None


def test_renumbered_clause_still_matches_by_heading():
    renumbered = OLD.replace("2. Payment", "3. Payment").replace(
        "3. Termination", "4. Termination"
    )
    entries = diff_clauses(OLD, renumbered)
    assert all(e.kind == "unchanged" for e in entries)


def test_renamed_heading_reworded_clause_matches_by_body():
    old = (
        "1. Confidentiality\nBoth parties shall keep all shared information "
        "confidential and shall not disclose it."
    )
    new = (
        "1. Keeping Secrets\nBoth parties shall keep all shared information "
        "confidential and must not disclose it."
    )
    entries = diff_clauses(old, new)
    assert len(entries) == 1
    assert entries[0].kind == "changed"


def test_fixing_interest_removes_finding_and_lowers_risk():
    diff = diff_documents(OLD, FIXED_INTEREST)
    assert [f.rule_id for f in diff.findings_removed] == ["steep-late-interest"]
    assert diff.findings_added == []
    assert diff.risk_change == -4  # one medium finding gone
    assert diff.new_review.risk_score == 5


def test_added_renewal_clause_adds_finding_and_raises_risk():
    diff = diff_documents(OLD, ADDED_RENEWAL)
    assert [f.rule_id for f in diff.findings_added] == ["auto-renewal"]
    assert diff.findings_removed == []
    assert diff.risk_change == 4  # one medium finding added


def test_removed_clause_removes_its_findings():
    diff = diff_documents(OLD, REMOVED_TERMINATION)
    removed_ids = {f.rule_id for f in diff.findings_removed}
    assert removed_ids == {
        "termination-for-convenience",
        "immediate-payment-on-termination",
    }
    assert diff.risk_change == -5  # one medium (4) + one low (1)


def test_fix_in_one_clause_and_new_risk_in_another_do_not_cancel():
    both = FIXED_INTEREST + """
4. Renewal
This agreement automatically renews for successive one-year terms
unless either party gives written notice.
"""
    diff = diff_documents(OLD, both)
    assert [f.rule_id for f in diff.findings_added] == ["auto-renewal"]
    assert [f.rule_id for f in diff.findings_removed] == ["steep-late-interest"]
    assert diff.risk_change == 0  # -4 + 4, but both are reported separately
    assert diff.counts == {"unchanged": 3, "changed": 1, "added": 1}


def test_empty_new_version_removes_everything():
    diff = diff_documents(OLD, "")
    assert all(e.kind == "removed" for e in diff.entries)
    assert diff.new_review.risk_score == 0

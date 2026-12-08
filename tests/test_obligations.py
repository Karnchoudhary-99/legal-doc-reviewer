"""Tests for obligation/deadline extraction (obligations.py)."""

from legal_doc_reviewer.obligations import extract_obligations

TEXT = """1. Delivery
Vendor shall deliver the final report by 15 March 2027. Vendor shall
provide a monthly status update. Client shall pay within 14 days of
delivery. The Provider agrees to fix defects within 5 days.

2. Termination
Either party may terminate this agreement on 90 days' written notice.
Neither party shall be liable for indirect damages. Each party's total
liability shall not exceed the fees paid in the last year.
"""


def test_absolute_date_parsed_to_iso():
    found = extract_obligations(TEXT)
    dated = [o for o in found if o.deadline_kind == "date"]
    assert len(dated) == 1
    assert dated[0].actor == "Vendor"
    assert dated[0].date == "2027-03-15"
    assert dated[0].deadline_text == "by 15 March 2027"


def test_relative_day_counts_extracted():
    found = extract_obligations(TEXT)
    relative = {o.days: o for o in found if o.deadline_kind == "relative-days"}
    assert set(relative) == {14, 5}
    assert relative[14].actor == "Client"
    assert relative[5].actor == "Provider"


def test_recurring_obligation_detected():
    found = extract_obligations(TEXT)
    recurring = [o for o in found if o.deadline_kind == "recurring"]
    assert len(recurring) == 1
    assert recurring[0].actor == "Vendor"
    assert recurring[0].recurring == "monthly"


def test_permissions_and_prohibitions_are_not_obligations():
    found = extract_obligations(TEXT)
    actions = [o.action for o in found]
    assert not any("may terminate" in a for a in actions)
    assert not any("shall be liable" in a for a in actions)
    assert not any("shall not exceed" in a for a in actions)
    assert len(found) == 4  # dated + 2 relative + recurring


def test_results_sorted_by_deadline():
    found = extract_obligations(TEXT)
    kinds = [o.deadline_kind for o in found]
    assert kinds == ["date", "relative-days", "relative-days", "recurring"]
    assert found[1].days == 5  # fewest days first
    assert found[2].days == 14


def test_undated_obligation_listed_last_with_unspecified_actor():
    text = "1. Services\nBeta shall provide the services. The team shall meet every quarter."
    found = extract_obligations(text)
    assert len(found) == 2
    assert found[0].deadline_kind == "recurring"
    assert found[0].actor == "unspecified"  # "The team" is not a party phrase
    assert found[1].deadline_kind == "none"
    assert found[1].actor == "Beta"


def test_iso_and_us_date_formats():
    text = (
        "1. Dates\nAcme shall deliver by 2027-02-01. "
        "Beta shall respond no later than January 5, 2027."
    )
    found = extract_obligations(text)
    assert [o.date for o in found] == ["2027-01-05", "2027-02-01"]


def test_notice_period_is_not_a_deadline():
    text = (
        "1. Renewal\nThis agreement renews unless either party gives "
        "written notice at least 30 days before expiry. Vendor shall "
        "notify Acme at least 30 days before expiry."
    )
    found = extract_obligations(text)
    assert len(found) == 1
    assert found[0].deadline_kind == "relative-days"
    assert found[0].days == 30


def test_sample_contract_yields_two_obligations():
    from pathlib import Path

    text = (Path(__file__).parent / "fixtures" / "sample_contract.txt").read_text()
    found = extract_obligations(text)
    assert len(found) == 2
    assert found[0].actor == "Acme" and found[0].days == 30
    assert found[1].actor == "Beta" and found[1].deadline_kind == "none"

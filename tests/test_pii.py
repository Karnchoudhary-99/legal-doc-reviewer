"""Tests for PII detection and redaction (src/legal_doc_reviewer/pii.py)."""

from legal_doc_reviewer.pii import detect_pii, redact_text

# A contract fragment carrying one of each PII kind.
PII_CONTRACT = """\
CONTACT DETAILS

1. Notices
All notices shall be sent to legal@example.com or by phone on
+1 (555) 123-4567. The account holder's SSN is 123-45-6789 and the
corporate card on file is 4111 1111 1111 1111. Wire transfers go to
GB29NWBK60161331926819.
"""

# Same wording, but every value is a lookalike that must NOT fire.
LOOKALIKE_CONTRACT = """\
1. Notices
Notices go to the team inbox (legal at example dot com). Call the
switchboard on 2026-12-08 for the rota. The invoice number is
4111 1111 1111 1112 and the file reference is GB29NWBK60161331926810.
The contract number is 123-45-6789 in the old system.
"""


def test_detects_all_five_kinds():
    findings = detect_pii(PII_CONTRACT)
    kinds = {f.kind for f in findings}
    assert kinds == {"email", "phone", "ssn", "credit_card", "iban"}
    values = {f.value for f in findings}
    assert "legal@example.com" in values
    assert "123-45-6789" in values
    assert "4111 1111 1111 1111" in values
    assert "GB29NWBK60161331926819" in values
    assert any("555" in v and "123-4567" in v for v in values)


def test_findings_carry_clause_location():
    findings = detect_pii(PII_CONTRACT)
    # "CONTACT DETAILS" is the preamble (clause 1); "1. Notices" is 2.
    assert all(f.clause_index == 2 for f in findings)
    assert all(f.clause_heading == "1. Notices" for f in findings)
    email = next(f for f in findings if f.kind == "email")
    assert email.start >= 0 and email.end > email.start
    assert email.placeholder == "[REDACTED EMAIL]"


def test_lookalikes_do_not_fire():
    # The old-system "SSN" 123-45-6789 in LOOKALIKE_CONTRACT is a real
    # SSN-shaped value, so it *does* fire: the detector cannot know it
    # is a contract number. Everything else must stay silent.
    findings = detect_pii(LOOKALIKE_CONTRACT)
    kinds = {(f.kind, f.value) for f in findings}
    assert not any(k == "email" for k, _ in kinds)
    assert not any(k == "phone" for k, _ in kinds)
    assert not any(k == "credit_card" for k, _ in kinds)
    assert not any(k == "iban" for k, _ in kinds)


def test_invalid_ssn_groups_rejected():
    text = "1. Id\nSSN 000-12-3456 and SSN 666-12-3456 and SSN 900-12-3456."
    assert detect_pii(text) == []
    text = "1. Id\nSSN 123-00-4567 and SSN 123-45-0000."
    assert detect_pii(text) == []


def test_card_needs_luhn():
    # 4111...1112 fails Luhn; 4111...1111 passes.
    assert detect_pii("1. Pay\nCard 4111 1111 1111 1112.") == []
    found = detect_pii("1. Pay\nCard 4111-1111-1111-1111.")
    assert len(found) == 1 and found[0].kind == "credit_card"


def test_iban_needs_mod97():
    assert detect_pii("1. Pay\nIBAN GB29NWBK60161331926810.") == []
    found = detect_pii("1. Pay\nIBAN GB29NWBK60161331926819.")
    assert len(found) == 1 and found[0].kind == "iban"


def test_card_not_also_reported_as_phone():
    found = detect_pii("1. Pay\nCard 4111111111111111.")
    assert [(f.kind, f.value) for f in found] == [
        ("credit_card", "4111111111111111")
    ]


def test_dates_are_not_phone_numbers():
    assert detect_pii("1. Term\nThis agreement starts on 2026-12-08.") == []
    assert detect_pii("1. Term\nSigned 1 January 2027.") == []


def test_clean_contract_has_no_pii():
    assert detect_pii(
        "1. Services\nBeta shall provide the consulting services."
    ) == []


def test_redact_replaces_values_keeps_rest():
    redacted, findings = redact_text(PII_CONTRACT)
    assert len(findings) == 5
    for finding in findings:
        assert finding.value not in redacted
        assert finding.placeholder in redacted
    assert "All notices shall be sent to" in redacted
    assert "Wire transfers go to" in redacted


def test_redact_clean_text_is_unchanged():
    text = "1. Services\nBeta shall provide the consulting services."
    redacted, findings = redact_text(text)
    assert redacted == text
    assert findings == []

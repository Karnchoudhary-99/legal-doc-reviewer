"""Tests: jurisdiction names are not undefined terms."""

from __future__ import annotations

from legal_doc_reviewer.definitions import check_defined_terms

GOVERNING_LAW = (
    "1. Governing Law\n"
    "This agreement is governed by the laws of the State of Delaware.\n"
    "\n"
    "2. Disputes\n"
    "The laws of California shall govern any dispute.\n"
    "\n"
    "3. Venue\n"
    "New York law shall govern this agreement.\n"
)


def test_us_states_not_undefined():
    report = check_defined_terms(GOVERNING_LAW)
    assert [u.term for u in report.undefined] == []


def test_state_of_prefix_stripped():
    # "the State of Delaware" extracts as "State of Delaware" — the
    # place still matches once the prefix is stripped.
    report = check_defined_terms(
        "1. Governing Law\n"
        "This agreement is governed by the laws of the State of "
        "Delaware.\n"
    )
    assert report.undefined == ()


def test_countries_not_undefined():
    report = check_defined_terms(
        "1. Governing Law\n"
        "This agreement is governed by the laws of England and Wales.\n"
        "\n"
        "2. Notices\n"
        "Notices under the laws of Singapore are valid.\n"
    )
    assert report.undefined == ()


def test_single_word_terms_still_flagged():
    # The exemption is for place names only — a real single-word term
    # used but never defined is still reported.
    report = check_defined_terms(
        GOVERNING_LAW
        + "\n"
        + "4. Services\n"
        "Beta shall provide the Services described in each Statement "
        "of Work.\n"
    )
    assert [u.term for u in report.undefined] == [
        "Services",
        "Statement of Work",
    ]


def test_defined_jurisdiction_term_still_counts_as_defined():
    # Absurd but possible: a contract that defines a place name keeps
    # its definition — the exemption only skips *uses*.
    report = check_defined_terms(
        "1. Definitions\n"
        '"Delaware" means the State of Delaware.\n'
        "\n"
        "2. Governing Law\n"
        "This agreement is governed by the laws of Delaware.\n"
    )
    assert [t.term for t in report.defined] == ["Delaware"]
    assert report.undefined == ()

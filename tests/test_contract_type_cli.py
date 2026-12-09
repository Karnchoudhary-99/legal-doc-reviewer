"""CLI tests for the --contract-type override."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE = FIXTURES / "sample_contract.txt"


def test_full_review_contract_type_override(capsys):
    assert (
        main(
            ["full-review", str(SAMPLE), "--contract-type", "nda", "--json"]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["contract_type"]["type"] == "nda"
    assert data["contract_type"]["signals"] == ["user override"]
    assert data["summary"]["contract_type"]["type"] == "nda"


def test_summarize_contract_type_override(capsys):
    assert (
        main(["summarize", str(SAMPLE), "--contract-type", "lease"]) == 0
    )
    out = capsys.readouterr().out
    assert "- **Contract type:** Lease Agreement (high confidence)" in out


def test_summarize_without_override_detects(capsys):
    assert main(["summarize", str(SAMPLE)]) == 0
    out = capsys.readouterr().out
    assert (
        "- **Contract type:** Master Services Agreement (high confidence)"
        in out
    )


def test_contract_type_bad_choice_is_usage_error(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["full-review", str(SAMPLE), "--contract-type", "partnership"])
    assert excinfo.value.code == 2
    assert "invalid choice" in capsys.readouterr().err

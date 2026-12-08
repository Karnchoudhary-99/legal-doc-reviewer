"""Tests for loading user-defined rules from a JSON file."""

from __future__ import annotations

import json

import pytest

from legal_doc_reviewer.custom_rules import CustomRuleError, load_custom_rules
from legal_doc_reviewer.scoring import review_document

_GOOD = {
    "rules": [
        {
            "id": "no-arbitration-ca",
            "title": "Arbitration in California",
            "category": "general",
            "severity": "medium",
            "patterns": [r"arbitrat\w+.{0,60}california"],
            "explanation": "Arbitration there is expensive.",
            "suggestion": "Ask for a different venue.",
        },
        {
            "id": "net-30-required",
            "title": "Payment terms must be net 30",
            "category": "payment",
            "severity": "low",
            "patterns": [r"net (?:60|90)\b"],
            "exclusions": [r"net 30\b"],
        },
    ]
}


def _write(tmp_path, data):
    path = tmp_path / "custom.json"
    path.write_text(
        json.dumps(data) if not isinstance(data, str) else data,
        encoding="utf-8",
    )
    return path


def test_loads_valid_file(tmp_path):
    rules = load_custom_rules(_write(tmp_path, _GOOD))
    assert [r.id for r in rules] == ["no-arbitration-ca", "net-30-required"]
    assert rules[0].severity == "medium"
    assert rules[1].exclusions == (r"net 30\b",)


def test_missing_file_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_custom_rules(tmp_path / "nope.json")


def test_bad_json_raises(tmp_path):
    with pytest.raises(CustomRuleError, match="cannot read"):
        load_custom_rules(_write(tmp_path, "{not json"))


def test_missing_rules_key_raises(tmp_path):
    with pytest.raises(CustomRuleError, match="'rules' list"):
        load_custom_rules(_write(tmp_path, {"other": []}))


@pytest.mark.parametrize(
    "mutate, match",
    [
        (lambda d: d["rules"][0].pop("id"), "non-empty string 'id'"),
        (lambda d: d["rules"][0].update(id="auto-renewal"), "collides"),
        (lambda d: d["rules"].append(dict(d["rules"][0])), "duplicate"),
        (lambda d: d["rules"][0].update(severity="critical"), "unknown severity"),
        (lambda d: d["rules"][0].update(patterns=[]), "non-empty list"),
        (lambda d: d["rules"][0].update(patterns=["[bad"]), "invalid regex"),
        (lambda d: d["rules"][0].update(explanation=42), "must be a string"),
        (lambda d: d["rules"].append("not an object"), "must be a JSON object"),
    ],
)
def test_invalid_rule_raises(tmp_path, mutate, match):
    import copy

    data = copy.deepcopy(_GOOD)
    mutate(data)
    with pytest.raises(CustomRuleError, match=match):
        load_custom_rules(_write(tmp_path, data))


def test_custom_rule_fires_in_review(tmp_path):
    rules = load_custom_rules(_write(tmp_path, _GOOD))
    from legal_doc_reviewer.rules import RULES

    review = review_document(
        "Disputes shall be resolved by arbitration in California.",
        rules=[*RULES, *rules],
    )
    assert any(f.rule_id == "no-arbitration-ca" for f in review.findings)


def test_custom_rule_exclusion_suppresses(tmp_path):
    rules = load_custom_rules(_write(tmp_path, _GOOD))
    from legal_doc_reviewer.rules import RULES

    review = review_document(
        "Invoices are net 30; arbitration is optional.",
        rules=[*RULES, *rules],
    )
    assert not any(f.rule_id == "net-30-required" for f in review.findings)

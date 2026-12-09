"""User-defined rules from a JSON file.

A team can add its own house rules without touching the built-in
library — for example "no arbitration in California" or "invoices must
be net 30". The file format is::

    {
      "rules": [
        {
          "id": "no-arbitration-ca",
          "title": "Arbitration in California",
          "category": "general",
          "severity": "medium",
          "patterns": ["arbitrat\\w+.{0,60}california"],
          "exclusions": ["arbitration is optional"],
          "explanation": "Why this matters.",
          "suggestion": "What to ask for instead.",
          "fix_pattern": "arbitrat\\w+.{0,60}california",
          "fix_replacement": "arbitration in Delaware"
        }
      ]
    }

Only ``patterns`` are supported for custom rules (no ``check``
callables — a JSON file cannot carry code). ``fix_pattern`` and
``fix_replacement`` are optional and must appear together: they give
the rule an automatic fix for the ``fix`` command, following the same
rules as the built-in fixes (see :mod:`legal_doc_reviewer.rules`).
Every entry is validated up front: unknown severity, a bad regex, a duplicate id, or an id that
collides with a built-in rule is a hard error, reported with the rule
id, so a broken config fails loudly instead of silently reviewing
with half a rule set.
"""

from __future__ import annotations

import json
from pathlib import Path

from .rules import RULES, SEVERITY_ORDER, Rule

__all__ = ["CustomRuleError", "load_custom_rules"]

_BUILTIN_IDS = {rule.id for rule in RULES}


class CustomRuleError(ValueError):
    """A custom-rules file is malformed or invalid."""


def _require_str(entry: dict, field: str, rule_id: str) -> str:
    value = entry.get(field)
    if not isinstance(value, str) or not value:
        raise CustomRuleError(
            f"custom rule {rule_id!r}: {field!r} must be a non-empty string"
        )
    return value


def _require_str_list(entry: dict, field: str, rule_id: str) -> tuple[str, ...]:
    value = entry.get(field)
    if value is None:
        return ()
    if (
        not isinstance(value, list)
        or not value
        or any(not isinstance(item, str) or not item for item in value)
    ):
        raise CustomRuleError(
            f"custom rule {rule_id!r}: {field!r} must be a non-empty "
            "list of strings"
        )
    return tuple(value)


def _load_one(entry: object, seen: set[str]) -> Rule:
    if not isinstance(entry, dict):
        raise CustomRuleError("each custom rule must be a JSON object")
    rule_id = entry.get("id")
    if not isinstance(rule_id, str) or not rule_id:
        raise CustomRuleError("each custom rule needs a non-empty string 'id'")
    if rule_id in _BUILTIN_IDS:
        raise CustomRuleError(
            f"custom rule {rule_id!r} collides with a built-in rule id"
        )
    if rule_id in seen:
        raise CustomRuleError(f"duplicate custom rule id: {rule_id!r}")
    seen.add(rule_id)
    severity = _require_str(entry, "severity", rule_id)
    if severity not in SEVERITY_ORDER:
        raise CustomRuleError(
            f"custom rule {rule_id!r}: unknown severity {severity!r}"
        )
    patterns = _require_str_list(entry, "patterns", rule_id)
    if not patterns:
        raise CustomRuleError(
            f"custom rule {rule_id!r}: needs at least one pattern"
        )
    for field in ("explanation", "suggestion"):
        if field in entry and not isinstance(entry[field], str):
            raise CustomRuleError(
                f"custom rule {rule_id!r}: {field!r} must be a string"
            )
    fix_pattern = entry.get("fix_pattern", "")
    fix_replacement = entry.get("fix_replacement", "")
    for field, value in (
        ("fix_pattern", fix_pattern),
        ("fix_replacement", fix_replacement),
    ):
        if not isinstance(value, str):
            raise CustomRuleError(
                f"custom rule {rule_id!r}: {field!r} must be a string"
            )
    if bool(fix_pattern) != bool(fix_replacement):
        raise CustomRuleError(
            f"custom rule {rule_id!r}: fix_pattern and fix_replacement "
            "must appear together"
        )
    try:
        return Rule(
            id=rule_id,
            title=_require_str(entry, "title", rule_id),
            category=_require_str(entry, "category", rule_id),
            severity=severity,
            patterns=patterns,
            exclusions=_require_str_list(entry, "exclusions", rule_id),
            explanation=entry.get("explanation", "") or "",
            suggestion=entry.get("suggestion", "") or "",
            fix_pattern=fix_pattern,
            fix_replacement=fix_replacement,
        )
    except ValueError as exc:
        raise CustomRuleError(f"custom rule {rule_id!r}: {exc}") from exc


def load_custom_rules(path: str | Path) -> list[Rule]:
    """Load and validate the custom rules in *path* (a JSON file).

    Raises :class:`CustomRuleError` for a missing file, bad JSON, or
    any invalid rule. Raises ``FileNotFoundError`` for a missing path.
    """
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise
    except (OSError, json.JSONDecodeError) as exc:
        raise CustomRuleError(f"cannot read custom rules from {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("rules"), list):
        raise CustomRuleError(
            f"{path}: expected a JSON object with a 'rules' list"
        )
    seen: set[str] = set()
    return [_load_one(entry, seen) for entry in data["rules"]]

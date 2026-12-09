"""Project config file: defaults for the flags you always pass.

A team reviews contracts the same way every time — same custom
rules, same ``--fail-on`` bar, same contract type for a folder of
one kind of agreement. Repeating those flags on every command is
noise, so they live in a config file instead:

- ``.legal-doc-reviewer.toml`` in the working directory, or
- the ``[tool.legal-doc-reviewer]`` table of ``pyproject.toml``,
  for projects that already have one.

An explicit ``--config PATH`` beats discovery; a flag on the command
line beats the config file. Unknown keys and invalid values fail
loudly (a typo in the config must never silently change what a
review checks), and a config file is never required — without one,
every default is the same as before.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

__all__ = ["Config", "ConfigError", "discover_config", "load_config"]

_CONFIG_FILENAME = ".legal-doc-reviewer.toml"
_VALID_KEYS = {"rules", "fail_on", "min_severity", "contract_type"}
_SEVERITIES = {"high", "medium", "low"}
_CONTRACT_TYPES = {"nda", "msa", "services", "employment", "lease", "saas"}


class ConfigError(ValueError):
    """The config file exists but is invalid."""


@dataclass(frozen=True)
class Config:
    """Defaults from a config file (all optional)."""

    rules: Path | None = None
    fail_on: str | None = None
    min_severity: str | None = None
    contract_type: str | None = None


def _validate(table: dict, source: str) -> Config:
    """Build a :class:`Config` from a TOML table, rejecting bad values."""
    unknown = sorted(set(table) - _VALID_KEYS)
    if unknown:
        raise ConfigError(
            f"{source}: unknown key(s): {', '.join(unknown)} "
            f"(valid keys: {', '.join(sorted(_VALID_KEYS))})"
        )
    rules = table.get("rules")
    if rules is not None and not isinstance(rules, str):
        raise ConfigError(f"{source}: 'rules' must be a file path string")
    fail_on = table.get("fail_on")
    if fail_on is not None and fail_on not in _SEVERITIES:
        raise ConfigError(
            f"{source}: 'fail_on' must be one of "
            f"{', '.join(sorted(_SEVERITIES))}"
        )
    min_severity = table.get("min_severity")
    if min_severity is not None and min_severity not in _SEVERITIES:
        raise ConfigError(
            f"{source}: 'min_severity' must be one of "
            f"{', '.join(sorted(_SEVERITIES))}"
        )
    contract_type = table.get("contract_type")
    if contract_type is not None and contract_type not in _CONTRACT_TYPES:
        raise ConfigError(
            f"{source}: 'contract_type' must be one of "
            f"{', '.join(sorted(_CONTRACT_TYPES))}"
        )
    return Config(
        rules=Path(rules) if rules is not None else None,
        fail_on=fail_on,
        min_severity=min_severity,
        contract_type=contract_type,
    )


def discover_config(directory: Path | None = None) -> Path | None:
    """Find the config file for *directory* (default: working dir).

    ``.legal-doc-reviewer.toml`` wins over ``pyproject.toml``; a
    ``pyproject.toml`` without a ``[tool.legal-doc-reviewer]`` table
    does not count as a config file.
    """
    base = directory or Path.cwd()
    candidate = base / _CONFIG_FILENAME
    if candidate.is_file():
        return candidate
    pyproject = base / "pyproject.toml"
    if pyproject.is_file():
        try:
            with pyproject.open("rb") as handle:
                data = tomllib.load(handle)
        except tomllib.TOMLDecodeError:
            return None
        tool = data.get("tool", {})
        if isinstance(tool, dict) and "legal-doc-reviewer" in tool:
            return pyproject
    return None


def load_config(path: Path | None = None) -> Config:
    """Load the config from *path*, or discover it, or return defaults.

    *path* may be a ``.legal-doc-reviewer.toml`` file or a
    ``pyproject.toml`` (its ``[tool.legal-doc-reviewer]`` table is
    used). A missing file, or no config file found by discovery,
    returns an empty :class:`Config` — config is always optional.
    """
    target = path or discover_config()
    if target is None:
        return Config()
    if not target.is_file():
        raise ConfigError(f"config file not found: {target}")
    try:
        with target.open("rb") as handle:
            data = tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{target}: invalid TOML: {exc}") from exc
    if target.name == "pyproject.toml":
        tool = data.get("tool", {})
        table = tool.get("legal-doc-reviewer", {}) if isinstance(tool, dict) else {}
    else:
        table = data
    if not isinstance(table, dict):
        raise ConfigError(f"{target}: config table must be a TOML table")
    return _validate(table, str(target))

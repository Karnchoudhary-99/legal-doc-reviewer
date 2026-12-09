"""Tests for the config file loader (config.py)."""

from __future__ import annotations

from pathlib import Path

import pytest

from legal_doc_reviewer.config import (
    Config,
    ConfigError,
    discover_config,
    load_config,
)


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_empty_config_when_nothing_found(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert load_config() == Config()
    assert discover_config(tmp_path) is None


def test_toml_file_loads_all_keys(tmp_path):
    path = _write(
        tmp_path / ".legal-doc-reviewer.toml",
        'rules = "examples/custom-rules.json"\n'
        'fail_on = "high"\n'
        'min_severity = "medium"\n'
        'contract_type = "nda"\n',
    )
    config = load_config(path)
    assert config.rules == Path("examples/custom-rules.json")
    assert config.fail_on == "high"
    assert config.min_severity == "medium"
    assert config.contract_type == "nda"


def test_discovery_prefers_dotfile_over_pyproject(tmp_path, monkeypatch):
    _write(tmp_path / ".legal-doc-reviewer.toml", 'fail_on = "high"\n')
    _write(
        tmp_path / "pyproject.toml",
        '[tool.legal-doc-reviewer]\nfail_on = "low"\n',
    )
    assert discover_config(tmp_path).name == ".legal-doc-reviewer.toml"
    monkeypatch.chdir(tmp_path)
    assert load_config().fail_on == "high"


def test_pyproject_table_loads(tmp_path):
    path = _write(
        tmp_path / "pyproject.toml",
        '[tool.legal-doc-reviewer]\nmin_severity = "medium"\n',
    )
    assert load_config(path).min_severity == "medium"


def test_pyproject_without_table_is_not_a_config(tmp_path):
    _write(tmp_path / "pyproject.toml", '[project]\nname = "x"\n')
    assert discover_config(tmp_path) is None


def test_invalid_toml_is_an_error(tmp_path):
    path = _write(tmp_path / ".legal-doc-reviewer.toml", "fail_on = \n")
    with pytest.raises(ConfigError, match="invalid TOML"):
        load_config(path)


def test_unknown_key_is_an_error(tmp_path):
    path = _write(
        tmp_path / ".legal-doc-reviewer.toml", 'fail_onn = "high"\n'
    )
    with pytest.raises(ConfigError, match="unknown key"):
        load_config(path)


def test_invalid_severity_is_an_error(tmp_path):
    path = _write(tmp_path / ".legal-doc-reviewer.toml", 'fail_on = "urgent"\n')
    with pytest.raises(ConfigError, match="'fail_on' must be one of"):
        load_config(path)


def test_invalid_contract_type_is_an_error(tmp_path):
    path = _write(
        tmp_path / ".legal-doc-reviewer.toml", 'contract_type = "partnership"\n'
    )
    with pytest.raises(ConfigError, match="'contract_type' must be one of"):
        load_config(path)


def test_missing_explicit_file_is_an_error(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "no-such-config.toml")

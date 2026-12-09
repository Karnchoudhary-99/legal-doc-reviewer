"""CLI tests for --config and config discovery."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE = FIXTURES / "sample_contract.txt"


def _config(tmp_path, text):
    path = tmp_path / ".legal-doc-reviewer.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_config_fail_on_applies(tmp_path):
    config = _config(tmp_path, 'fail_on = "medium"\n')
    assert main(["full-review", str(SAMPLE), "--config", str(config)]) == 1


def test_flag_beats_config(tmp_path):
    config = _config(tmp_path, 'fail_on = "medium"\n')
    assert (
        main(
            [
                "full-review",
                str(SAMPLE),
                "--config",
                str(config),
                "--fail-on",
                "high",
            ]
        )
        == 0
    )


def test_config_contract_type_applies(tmp_path, capsys):
    config = _config(tmp_path, 'contract_type = "lease"\n')
    assert (
        main(["full-review", str(SAMPLE), "--config", str(config), "--json"])
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["contract_type"]["type"] == "lease"


def test_config_discovered_from_working_dir(tmp_path, monkeypatch):
    _config(tmp_path, 'fail_on = "medium"\n')
    monkeypatch.chdir(tmp_path)
    assert main(["full-review", str(SAMPLE)]) == 1


def test_invalid_config_is_exit_2(tmp_path, capsys):
    config = _config(tmp_path, 'fail_on = "urgent"\n')
    assert main(["full-review", str(SAMPLE), "--config", str(config)]) == 2
    assert "fail_on" in capsys.readouterr().err


def test_config_rules_file_applies(tmp_path, monkeypatch):
    config = _config(
        tmp_path,
        'rules = "examples/custom-rules.json"\n',
    )
    # The custom rules file ships in the repo; config paths resolve
    # from the working directory, so run from the repo root.
    monkeypatch.chdir(Path(__file__).parent.parent)
    assert main(["review", str(SAMPLE), "--config", str(config)]) == 0

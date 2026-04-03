import json
import os
from pathlib import Path

import pytest

from shell_agent_q.config import Config


def test_config_defaults():
    cfg = Config(api_key="test-key")
    assert cfg.model == "claude-opus-4-6"
    assert cfg.max_tokens == 4096
    assert cfg.history_lines == 50
    assert cfg.auto_run is False


def test_config_validate_raises_without_key():
    cfg = Config(api_key="")
    with pytest.raises(EnvironmentError, match="ANTHROPIC_API_KEY"):
        cfg.validate()


def test_config_validate_passes_with_key():
    cfg = Config(api_key="sk-ant-abc123")
    cfg.validate()  # should not raise


def test_config_save_load_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr("shell_agent_q.config.TAI_DIR", tmp_path)
    monkeypatch.setattr("shell_agent_q.config.CONFIG_PATH", tmp_path / "config.json")

    cfg = Config(api_key="sk-ant-roundtrip", model="claude-haiku-4-5-20251001", auto_run=True)
    cfg.save()

    loaded = Config.load()
    assert loaded.api_key == "sk-ant-roundtrip"
    assert loaded.model == "claude-haiku-4-5-20251001"
    assert loaded.auto_run is True


def test_config_load_falls_back_to_defaults(tmp_path, monkeypatch):
    monkeypatch.setattr("shell_agent_q.config.TAI_DIR", tmp_path)
    monkeypatch.setattr("shell_agent_q.config.CONFIG_PATH", tmp_path / "config.json")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-env-key")

    cfg = Config.load()
    assert cfg.api_key == "sk-ant-env-key"
    assert cfg.model == "claude-opus-4-6"

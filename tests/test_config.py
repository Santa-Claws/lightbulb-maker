"""Tests for config loading."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from lightbulb.config import AppConfig, load_config


def test_defaults() -> None:
    cfg = AppConfig()
    assert cfg.ollama.host == "http://localhost:11434"
    assert cfg.ollama.model == "crow"
    assert cfg.generation.num_ideas == 3
    assert cfg.web.port == 7860
    assert cfg.storage.history_enabled is True


def test_load_from_file(tmp_path: Path) -> None:
    config_file = tmp_path / "config.toml"
    config_file.write_text(
        '[ollama]\nhost = "http://10.0.0.1:11434"\nmodel = "llama3"\n'
        "[generation]\nnum_ideas = 5\n"
    )
    cfg = load_config(config_file)
    assert cfg.ollama.host == "http://10.0.0.1:11434"
    assert cfg.ollama.model == "llama3"
    assert cfg.generation.num_ideas == 5
    # Unspecified fields keep defaults
    assert cfg.web.port == 7860


def test_load_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "nonexistent.toml")


def test_env_var_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config_file = tmp_path / "env_config.toml"
    config_file.write_text('[ollama]\nmodel = "env-model"\n')
    monkeypatch.setenv("LIGHTBULB_CONFIG", str(config_file))
    cfg = load_config()
    assert cfg.ollama.model == "env-model"


def test_example_toml_is_valid() -> None:
    example = Path(__file__).parent.parent / "config.example.toml"
    assert example.exists(), "config.example.toml must exist"
    with open(example, "rb") as f:
        data = tomllib.load(f)
    assert "ollama" in data
    assert "generation" in data

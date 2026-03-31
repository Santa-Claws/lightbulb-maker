"""Configuration loading and validation for Light Bulb Maker."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class OllamaConfig(BaseModel):
    host: str = "http://localhost:11434"
    model: str = "crow"
    timeout: int = 120


class GenerationConfig(BaseModel):
    default_difficulty: Literal["beginner", "intermediate", "advanced", "expert"] = "intermediate"
    default_domain: str = "open"
    default_time_budget: str = "1-week"
    default_team_size: str = "solo"
    default_novelty: Literal["practical", "creative", "learning"] = "practical"
    num_ideas: int = Field(default=3, ge=1, le=10)


class WebConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 7860


class StorageConfig(BaseModel):
    history_enabled: bool = True
    history_max_size: int = Field(default=500, ge=1)


class ScoutConfig(BaseModel):
    enabled: bool = True
    # Path or name of the lightpanda binary (uses PATH lookup if just a name).
    # Download from https://github.com/lightpanda-io/browser/releases
    lightpanda_binary: str = "lightpanda"
    # Sources used when --sources is not specified on the CLI.
    # JSON sources: reddit-sideproject, reddit-webdev, reddit-projectideas,
    #               reddit-learnprogramming, hackernews, llm-brainstorm
    # Browser sources (require lightpanda): github-trending, product-hunt, indie-hackers
    default_sources: list[str] = Field(
        default=["reddit-sideproject", "hackernews", "github-trending"]
    )
    per_source_limit: int = Field(default=10, ge=1, le=50)
    # HTTP timeout for JSON-API sources (seconds)
    request_timeout: int = Field(default=10, ge=1, le=60)
    # Default approach when feeding scraped results to the LLM.
    # inspired = loose context  |  fresh = create something new  |  remix = alter a trending idea
    default_approach: Literal["inspired", "fresh", "remix"] = "inspired"


class AppConfig(BaseModel):
    ollama: OllamaConfig = Field(default_factory=OllamaConfig)
    generation: GenerationConfig = Field(default_factory=GenerationConfig)
    web: WebConfig = Field(default_factory=WebConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    scout: ScoutConfig = Field(default_factory=ScoutConfig)


_DEFAULT_CONFIG_PATH = Path.home() / ".config" / "lightbulb" / "config.toml"


def load_config(config_path: Path | None = None) -> AppConfig:
    """Load config from file, falling back to built-in defaults.

    Resolution order:
        1. Explicit config_path argument
        2. LIGHTBULB_CONFIG environment variable
        3. ~/.config/lightbulb/config.toml
        4. Built-in defaults
    """
    resolved_path: Path | None = None

    if config_path is not None:
        resolved_path = Path(config_path)
    elif env_path := os.environ.get("LIGHTBULB_CONFIG"):
        resolved_path = Path(env_path)
    elif _DEFAULT_CONFIG_PATH.exists():
        resolved_path = _DEFAULT_CONFIG_PATH

    if resolved_path is None:
        return AppConfig()

    if not resolved_path.exists():
        raise FileNotFoundError(f"Config file not found: {resolved_path}")

    with open(resolved_path, "rb") as f:
        data = tomllib.load(f)

    return AppConfig.model_validate(data)


def write_example_config(dest: Path) -> None:
    """Write the bundled example config to dest."""
    import importlib.resources

    example_src = Path(__file__).parent.parent.parent / "config.example.toml"
    if example_src.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(example_src.read_text())
    else:
        # Fallback: write a minimal config inline
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(_MINIMAL_EXAMPLE_CONFIG)


_MINIMAL_EXAMPLE_CONFIG = """\
[ollama]
host    = "http://192.168.254.84:11434"
model   = "crow"
timeout = 120

[generation]
default_difficulty  = "intermediate"
default_domain      = "open"
default_time_budget = "1-week"
default_team_size   = "solo"
default_novelty     = "practical"
num_ideas           = 3

[web]
host = "127.0.0.1"
port = 7860

[storage]
history_enabled  = true
history_max_size = 500

[scout]
enabled          = true
lightpanda_binary = "lightpanda"
default_sources  = ["reddit-sideproject", "hackernews", "github-trending"]
per_source_limit = 10
request_timeout  = 10
default_approach = "inspired"
"""

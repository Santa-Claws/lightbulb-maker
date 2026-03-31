"""Tests for prompt building and output parsing."""

from __future__ import annotations

from lightbulb.models import Difficulty, Domain, IdeaRequest, TimeBudget
from lightbulb.prompt import SYSTEM_PROMPT, build_user_prompt, parse_ideas


def _make_req(**kwargs) -> IdeaRequest:
    defaults = {"prompt": "a weather app"}
    defaults.update(kwargs)
    return IdeaRequest(**defaults)


def test_build_user_prompt_includes_fields() -> None:
    req = _make_req(
        prompt="a maps app",
        difficulty=Difficulty.beginner,
        domain=Domain.web,
        time_budget=TimeBudget.weekend,
        tech_stack="JavaScript",
        num_ideas=2,
    )
    prompt = build_user_prompt(req)
    assert "a maps app" in prompt
    assert "beginner" in prompt
    assert "web" in prompt
    assert "weekend" in prompt
    assert "JavaScript" in prompt
    assert "2" in prompt


def test_build_user_prompt_any_tech_stack() -> None:
    req = _make_req(tech_stack="")
    prompt = build_user_prompt(req)
    assert "any" in prompt


def test_system_prompt_contains_structure() -> None:
    assert "## Idea" in SYSTEM_PROMPT
    assert "Tagline" in SYSTEM_PROMPT
    assert "Key Features" in SYSTEM_PROMPT


def test_parse_ideas_basic() -> None:
    raw = """\
## Idea [1]: Trail Tracker
**Tagline:** Track and share hiking trails with friends.
**Description:**
A mobile-first web app that lets hikers log GPS tracks.
It supports offline mode and photo uploads.
**Key Features:**
- GPS track logging
- Photo upload
- Offline mode
**Suggested Stack:** React, Node.js, PostgreSQL
**Stretch Goals:**
- Social sharing
- Weather integration
**Estimated Effort:** ~30 hours over 1 week
"""
    ideas = parse_ideas(raw)
    assert len(ideas) == 1
    assert ideas[0].title == "Trail Tracker"
    assert ideas[0].tagline == "Track and share hiking trails with friends."
    assert "GPS track logging" in ideas[0].key_features
    assert "React" in ideas[0].suggested_stack
    assert "~30 hours over 1 week" in ideas[0].estimated_effort


def test_parse_ideas_multiple() -> None:
    raw = """\
## Idea [1]: Idea One
**Tagline:** First idea.
**Description:** Desc one.
**Key Features:**
- Feature A
**Suggested Stack:** Python
**Stretch Goals:**
- Goal A
**Estimated Effort:** 5 hours

## Idea [2]: Idea Two
**Tagline:** Second idea.
**Description:** Desc two.
**Key Features:**
- Feature B
**Suggested Stack:** Go
**Stretch Goals:**
- Goal B
**Estimated Effort:** 10 hours
"""
    ideas = parse_ideas(raw)
    assert len(ideas) == 2
    assert ideas[0].title == "Idea One"
    assert ideas[1].title == "Idea Two"


def test_parse_ideas_empty_returns_empty() -> None:
    assert parse_ideas("") == []
    assert parse_ideas("No headers here at all.") == []

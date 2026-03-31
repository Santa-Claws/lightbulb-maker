"""Tests for Pydantic data models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from lightbulb.models import (
    Difficulty, Domain, IdeaRequest, IdeaSession, GeneratedIdea, Novelty, TeamSize, TimeBudget,
)


def test_idea_request_defaults() -> None:
    req = IdeaRequest(prompt="build something cool")
    assert req.difficulty == Difficulty.intermediate
    assert req.domain == Domain.open
    assert req.team_size == TeamSize.solo
    assert req.num_ideas == 3
    assert req.tech_stack == ""


def test_idea_request_num_ideas_bounds() -> None:
    with pytest.raises(ValidationError):
        IdeaRequest(prompt="test", num_ideas=0)
    with pytest.raises(ValidationError):
        IdeaRequest(prompt="test", num_ideas=11)


def test_idea_request_serialization() -> None:
    req = IdeaRequest(prompt="maps app", difficulty=Difficulty.beginner)
    data = req.model_dump()
    assert data["prompt"] == "maps app"
    assert data["difficulty"] == "beginner"


def test_idea_session_has_uuid() -> None:
    req = IdeaRequest(prompt="test")
    idea = GeneratedIdea(
        title="Test",
        tagline="A test idea",
        description="Desc",
        key_features=["feat1"],
        suggested_stack=["Python"],
        stretch_goals=[],
        estimated_effort="1 hour",
    )
    session = IdeaSession(request=req, ideas=[idea])
    assert len(session.id) == 36  # UUID4 format
    assert session.ideas[0].title == "Test"


def test_session_json_roundtrip() -> None:
    req = IdeaRequest(prompt="roundtrip test", domain=Domain.web)
    idea = GeneratedIdea(
        title="Roundtrip",
        tagline="tag",
        description="desc",
        key_features=[],
        suggested_stack=[],
        stretch_goals=[],
        estimated_effort="",
    )
    session = IdeaSession(request=req, ideas=[idea])
    json_str = session.model_dump_json()
    restored = IdeaSession.model_validate_json(json_str)
    assert restored.id == session.id
    assert restored.request.domain == Domain.web

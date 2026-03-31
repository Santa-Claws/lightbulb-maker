"""Pydantic data models for Light Bulb Maker."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class Difficulty(str, Enum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"
    expert = "expert"


class Domain(str, Enum):
    web = "web"
    mobile = "mobile"
    cli = "cli"
    data = "data"
    game = "game"
    hardware = "hardware"
    ai_ml = "ai-ml"
    open = "open"


class TimeBudget(str, Enum):
    weekend = "weekend"
    one_week = "1-week"
    one_month = "1-month"
    three_months = "3-months"
    ongoing = "ongoing"


class TeamSize(str, Enum):
    solo = "solo"
    pair = "pair"
    small_team = "small-team"
    large_team = "large-team"


class Novelty(str, Enum):
    practical = "practical"
    creative = "creative"
    learning = "learning"


class IdeaRequest(BaseModel):
    prompt: str = Field(..., description="Free-text description of the theme or concept")
    difficulty: Difficulty = Difficulty.intermediate
    domain: Domain = Domain.open
    time_budget: TimeBudget = TimeBudget.one_week
    team_size: TeamSize = TeamSize.solo
    tech_stack: str = Field(default="", description="Preferred languages/frameworks; blank = any")
    novelty: Novelty = Novelty.practical
    num_ideas: int = Field(default=3, ge=1, le=10)
    inspiration_context: str = Field(
        default="",
        description="Trending items from scout injected as LLM context; not shown as a constraint",
    )


class GeneratedIdea(BaseModel):
    title: str
    tagline: str
    description: str
    key_features: list[str]
    suggested_stack: list[str]
    stretch_goals: list[str]
    estimated_effort: str


class IdeaSession(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    request: IdeaRequest
    ideas: list[GeneratedIdea]
    raw_response: str = Field(default="", description="Full LLM output for debugging")


class SessionSummary(BaseModel):
    id: str
    created_at: datetime
    prompt: str
    num_ideas: int
    difficulty: Difficulty
    domain: Domain

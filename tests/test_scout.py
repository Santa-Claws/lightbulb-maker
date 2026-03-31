"""Tests for the scout module."""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from lightbulb.config import ScoutConfig
from lightbulb.scout import (
    ScoutSource,
    ScoutResult,
    _parse_github_trending,
    _parse_product_hunt,
    format_inspiration_context,
    scout,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def make_config(**kwargs) -> ScoutConfig:
    defaults = dict(per_source_limit=5, request_timeout=5)
    defaults.update(kwargs)
    return ScoutConfig(**defaults)


# ---------------------------------------------------------------------------
# format_inspiration_context
# ---------------------------------------------------------------------------

def test_format_empty_returns_empty() -> None:
    assert format_inspiration_context([]) == ""


def test_format_inspired_framing() -> None:
    results = [
        ScoutResult(source=ScoutSource.hackernews, title="Cool CLI tool", url="https://hn.example.com/1"),
    ]
    ctx = format_inspiration_context(results, approach="inspired")
    assert "[hackernews]" in ctx
    assert "Cool CLI tool" in ctx
    assert "loose inspiration" in ctx


def test_format_fresh_framing() -> None:
    results = [ScoutResult(source=ScoutSource.reddit_sideproject, title="X", url="")]
    ctx = format_inspiration_context(results, approach="fresh")
    assert "EXISTING" in ctx or "genuinely" in ctx.lower()


def test_format_remix_framing() -> None:
    results = [ScoutResult(source=ScoutSource.github_trending, title="Y", url="https://github.com/y")]
    ctx = format_inspiration_context(results, approach="remix")
    assert "remix" in ctx.lower() or "alterations" in ctx.lower()


def test_format_includes_snippet_when_present() -> None:
    results = [
        ScoutResult(
            source=ScoutSource.hackernews,
            title="Neat project",
            url="https://example.com",
            snippet="A short description",
        )
    ]
    ctx = format_inspiration_context(results)
    assert "A short description" in ctx


def test_format_omits_url_when_empty() -> None:
    results = [
        ScoutResult(source=ScoutSource.llm_brainstorm, title="AI idea", url="", snippet="desc")
    ]
    ctx = format_inspiration_context(results)
    assert "()" not in ctx  # empty parens should not appear


# ---------------------------------------------------------------------------
# Reddit scraper
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
@respx.mock
async def test_scrape_reddit_sideproject() -> None:
    payload = {
        "data": {
            "children": [
                {"data": {"title": "My Side Project", "score": 42, "selftext": "It does X",
                           "permalink": "/r/SideProject/comments/abc/my_side_project/",
                           "url": "https://reddit.com/r/SideProject/comments/abc/"}},
                {"data": {"title": "Removed post", "score": 10, "selftext": "[removed]",
                           "permalink": "/r/SideProject/comments/def/removed/",
                           "url": "https://example.com"}},
            ]
        }
    }
    respx.get("https://www.reddit.com/r/SideProject/hot.json").mock(
        return_value=httpx.Response(200, json=payload)
    )
    cfg = make_config()
    results = await scout([ScoutSource.reddit_sideproject], cfg)
    assert len(results) == 1
    assert results[0].title == "My Side Project"
    assert results[0].source == ScoutSource.reddit_sideproject


@pytest.mark.asyncio
@respx.mock
async def test_reddit_429_returns_empty() -> None:
    respx.get("https://www.reddit.com/r/SideProject/hot.json").mock(
        return_value=httpx.Response(429)
    )
    results = await scout([ScoutSource.reddit_sideproject], make_config())
    assert results == []


# ---------------------------------------------------------------------------
# HN scraper
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
@respx.mock
async def test_scrape_hackernews() -> None:
    payload = {
        "hits": [
            {"title": "Show HN: My tool", "url": "https://mytool.io",
             "objectID": "12345", "story_text": None},
            {"title": "Show HN: Another", "url": None,
             "objectID": "67890", "story_text": "<p>Some text</p>"},
        ]
    }
    respx.get("https://hn.algolia.com/api/v1/search").mock(
        return_value=httpx.Response(200, json=payload)
    )
    results = await scout([ScoutSource.hackernews], make_config())
    assert len(results) == 2
    assert results[0].title == "Show HN: My tool"
    assert results[0].url == "https://mytool.io"
    # Second result should fall back to HN URL
    assert "news.ycombinator.com" in results[1].url


# ---------------------------------------------------------------------------
# GitHub Trending parser
# ---------------------------------------------------------------------------

def test_parse_github_trending_basic() -> None:
    html = """
    <html><body>
      <article class="Box-row">
        <h2 class="h3"><a href="/owner/cool-repo"> owner / cool-repo </a></h2>
        <p>A really cool repository for doing things</p>
      </article>
      <article class="Box-row">
        <h2 class="h3"><a href="/another/project">another / project</a></h2>
      </article>
    </body></html>
    """
    results = _parse_github_trending(html, limit=10)
    assert len(results) == 2
    assert "cool-repo" in results[0].title or "owner" in results[0].title
    assert results[0].url == "https://github.com/owner/cool-repo"
    assert "really cool" in results[0].snippet


def test_parse_github_trending_empty_html() -> None:
    results = _parse_github_trending("<html><body></body></html>", limit=10)
    assert results == []


# ---------------------------------------------------------------------------
# Browser source skipped when lightpanda missing
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
@respx.mock
async def test_browser_source_skipped_without_lightpanda() -> None:
    cfg = make_config(lightpanda_binary="/nonexistent/lightpanda")
    # Should not raise — just return empty
    results = await scout([ScoutSource.github_trending], cfg)
    assert results == []


# ---------------------------------------------------------------------------
# inspiration_context injected into prompt
# ---------------------------------------------------------------------------

def test_inspiration_context_in_prompt() -> None:
    from lightbulb.models import IdeaRequest
    from lightbulb.prompt import build_user_prompt

    req = IdeaRequest(
        prompt="a weather app",
        inspiration_context="[hackernews] \"Cool tool\" (https://example.com)",
    )
    prompt = build_user_prompt(req)
    assert "Trending Inspiration" in prompt
    assert "Cool tool" in prompt


def test_no_inspiration_context_excluded() -> None:
    from lightbulb.models import IdeaRequest
    from lightbulb.prompt import build_user_prompt

    req = IdeaRequest(prompt="a todo app")
    prompt = build_user_prompt(req)
    assert "Trending Inspiration" not in prompt

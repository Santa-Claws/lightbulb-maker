"""Scout module — scrape the internet for trending project ideas.

Sources
-------
JSON-API (no browser required):
  reddit-sideproject     r/SideProject hot posts
  reddit-webdev          r/webdev hot posts
  reddit-projectideas    r/projectideas hot posts
  reddit-learnprogramming  r/learnprogramming posts about projects
  hackernews             Hacker News "Show HN" posts (via Algolia API)
  llm-brainstorm         Ask the local Ollama model to suggest trending ideas

Browser-rendered (requires lightpanda binary):
  github-trending        github.com/trending weekly
  product-hunt           Today's top products on Product Hunt
  indie-hackers          Recent products on Indie Hackers

Lightpanda setup
----------------
Download the binary for your platform from:
  https://github.com/lightpanda-io/browser/releases

Linux x86_64:
  curl -L -o lightpanda \\
    https://github.com/lightpanda-io/browser/releases/download/nightly/lightpanda-x86_64-linux
  chmod +x lightpanda
  sudo mv lightpanda /usr/local/bin/   # or set lightpanda_binary in config.toml

macOS arm64:
  curl -L -o lightpanda \\
    https://github.com/lightpanda-io/browser/releases/download/nightly/lightpanda-aarch64-macos
  chmod +x lightpanda

Then set lightpanda_binary = "/path/to/lightpanda" in your config.toml [scout] section,
or leave it as "lightpanda" if it's on your PATH.

Usage example
-------------
    import asyncio
    from lightbulb.config import load_config, ScoutConfig
    from lightbulb.scout import scout, ScoutSource, format_inspiration_context

    cfg = load_config()
    results = asyncio.run(scout(
        sources=[ScoutSource.reddit_sideproject, ScoutSource.hackernews],
        config=cfg.scout,
        ollama_config=cfg.ollama,   # needed only for llm-brainstorm source
    ))
    print(format_inspiration_context(results, approach="inspired"))
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from enum import Enum
from typing import TYPE_CHECKING

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel

if TYPE_CHECKING:
    from lightbulb.config import OllamaConfig, ScoutConfig

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Public models
# ---------------------------------------------------------------------------

class ScoutSource(str, Enum):
    reddit_sideproject = "reddit-sideproject"
    reddit_webdev = "reddit-webdev"
    reddit_projectideas = "reddit-projectideas"
    reddit_learnprogramming = "reddit-learnprogramming"
    hackernews = "hackernews"
    github_trending = "github-trending"
    product_hunt = "product-hunt"
    indie_hackers = "indie-hackers"
    llm_brainstorm = "llm-brainstorm"


class ScoutResult(BaseModel):
    source: ScoutSource
    title: str
    url: str
    snippet: str = ""


# Source capability groups
JSON_SOURCES = {
    ScoutSource.reddit_sideproject,
    ScoutSource.reddit_webdev,
    ScoutSource.reddit_projectideas,
    ScoutSource.reddit_learnprogramming,
    ScoutSource.hackernews,
    ScoutSource.llm_brainstorm,
}
BROWSER_SOURCES = {
    ScoutSource.github_trending,
    ScoutSource.product_hunt,
    ScoutSource.indie_hackers,
}

_REDDIT_UA = "lightbulb-maker/0.1 (open-source project idea generator)"

# ---------------------------------------------------------------------------
# Lightpanda helpers
# ---------------------------------------------------------------------------

def _lightpanda_available(binary: str) -> bool:
    """Return True if the lightpanda binary can be found."""
    if binary == "lightpanda":
        return shutil.which("lightpanda") is not None
    return shutil.which(binary) is not None or __import__("pathlib").Path(binary).exists()


def _fetch_with_lightpanda(url: str, binary: str, timeout: int) -> str:
    """Run ``lightpanda fetch --dump <url>`` and return the HTML string.

    Lightpanda is a headless browser written in Zig (11x faster than Chrome,
    9x less memory). It renders JavaScript before returning the final DOM,
    which makes it ideal for scraping SPA-heavy sites like GitHub Trending and
    Product Hunt that don't serve useful content in plain HTML.

    The ``--dump`` flag tells lightpanda to print the final rendered HTML to
    stdout and exit immediately — no persistent server process required.

    Raises
    ------
    RuntimeError
        If lightpanda exits with a non-zero code or times out.
    """
    try:
        result = subprocess.run(
            [binary, "fetch", "--dump", url],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"lightpanda exited with code {result.returncode}: {result.stderr[:200]}"
            )
        return result.stdout
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"lightpanda timed out after {timeout}s fetching {url}")
    except FileNotFoundError:
        raise RuntimeError(
            f"lightpanda binary not found at '{binary}'. "
            "See DOCS.md or config.example.toml for installation instructions."
        )


# ---------------------------------------------------------------------------
# Reddit scraper (JSON API — no browser needed)
# ---------------------------------------------------------------------------

async def _scrape_reddit(
    subreddit: str,
    source: ScoutSource,
    config: ScoutConfig,
    client: httpx.AsyncClient,
    search_query: str | None = None,
) -> list[ScoutResult]:
    """Fetch hot posts from a subreddit via Reddit's public JSON API.

    Reddit exposes a public JSON feed at ``/r/{subreddit}/hot.json`` that
    requires no authentication. We pass a descriptive User-Agent to avoid
    Reddit's 429 responses to bots using default user agents.

    For r/learnprogramming we use the search endpoint instead of hot, filtered
    to posts containing "project" to surface relevant content.
    """
    if search_query:
        url = (
            f"https://www.reddit.com/r/{subreddit}/search.json"
            f"?q={search_query}&sort=hot&restrict_sr=1&limit={config.per_source_limit}"
        )
    else:
        url = (
            f"https://www.reddit.com/r/{subreddit}/hot.json"
            f"?limit={config.per_source_limit}"
        )

    try:
        r = await client.get(url, headers={"User-Agent": _REDDIT_UA})
        if r.status_code == 429:
            logger.warning("Reddit rate-limited request to r/%s — skipping", subreddit)
            return []
        r.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("Reddit r/%s fetch failed: %s", subreddit, exc)
        return []

    results: list[ScoutResult] = []
    try:
        posts = r.json()["data"]["children"]
    except (KeyError, ValueError):
        return []

    for post in posts:
        data = post.get("data", {})
        title = data.get("title", "").strip()
        score = data.get("score", 0)
        selftext = (data.get("selftext") or "").strip()

        if not title or selftext == "[removed]" or score < 2:
            continue

        permalink = data.get("permalink", "")
        post_url = f"https://reddit.com{permalink}" if permalink else data.get("url", "")
        snippet = selftext[:200] + ("…" if len(selftext) > 200 else "")

        results.append(ScoutResult(source=source, title=title, url=post_url, snippet=snippet))

    return results


# ---------------------------------------------------------------------------
# Hacker News scraper (Algolia API — no browser needed)
# ---------------------------------------------------------------------------

async def _scrape_hackernews(
    config: ScoutConfig,
    client: httpx.AsyncClient,
) -> list[ScoutResult]:
    """Fetch recent "Show HN" posts via the HN Algolia search API.

    The Algolia HN API at ``hn.algolia.com/api/v1/search`` is a free public
    endpoint that supports tag-based filtering. ``tags=show_hn`` returns posts
    where developers share what they've built, which is exactly the kind of
    project inspiration we want.
    """
    url = (
        f"https://hn.algolia.com/api/v1/search"
        f"?tags=show_hn&hitsPerPage={config.per_source_limit}"
    )
    try:
        r = await client.get(url)
        r.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("HN fetch failed: %s", exc)
        return []

    results: list[ScoutResult] = []
    try:
        hits = r.json()["hits"]
    except (KeyError, ValueError):
        return []

    for hit in hits:
        title = (hit.get("title") or "").strip()
        if not title:
            continue
        post_url = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}"
        snippet_raw = hit.get("story_text") or ""
        # strip HTML tags from snippet
        snippet = BeautifulSoup(snippet_raw, "html.parser").get_text()[:200]
        results.append(
            ScoutResult(source=ScoutSource.hackernews, title=title, url=post_url, snippet=snippet)
        )

    return results


# ---------------------------------------------------------------------------
# GitHub Trending parser (lightpanda + BS4)
# ---------------------------------------------------------------------------

def _parse_github_trending(html: str, limit: int) -> list[ScoutResult]:
    """Parse GitHub Trending page HTML into ScoutResults.

    GitHub Trending is a JavaScript-rendered page — plain HTTP requests return
    the shell without repository data. Lightpanda renders the full DOM first,
    then we parse the resulting HTML with BeautifulSoup.

    Selector notes:
      Each trending repo is an <article class="Box-row"> element.
      The repo link is an <h2 class="h3"> > <a> with href="/owner/repo".
      The description is a <p class="col-9 ..."> sibling.

    # MAINTENANCE: verify selectors match current GitHub HTML if results are empty.
    """
    soup = BeautifulSoup(html, "html.parser")
    results: list[ScoutResult] = []

    for article in soup.select("article.Box-row")[:limit]:
        try:
            link_tag = article.select_one("h2 a, h1 a")
            if not link_tag:
                continue
            href = link_tag.get("href", "").strip()
            title = " / ".join(p.strip() for p in link_tag.get_text("/").split("/") if p.strip())
            if not title:
                title = href.strip("/")
            url = f"https://github.com{href}" if href.startswith("/") else href
            desc_tag = article.select_one("p")
            snippet = desc_tag.get_text(strip=True)[:200] if desc_tag else ""
            results.append(
                ScoutResult(source=ScoutSource.github_trending, title=title, url=url, snippet=snippet)
            )
        except Exception:
            continue

    return results


# ---------------------------------------------------------------------------
# Product Hunt parser (lightpanda + BS4)
# ---------------------------------------------------------------------------

def _parse_product_hunt(html: str, limit: int) -> list[ScoutResult]:
    """Parse Product Hunt homepage HTML into ScoutResults.

    Product Hunt is a heavily JavaScript-rendered React SPA. Lightpanda
    executes the JS and returns the final DOM. We look for product cards
    containing a post link and tagline.

    # MAINTENANCE: verify selectors match current Product Hunt HTML if results are empty.
    """
    soup = BeautifulSoup(html, "html.parser")
    results: list[ScoutResult] = []

    # Product Hunt renders product names in heading tags inside post links
    seen: set[str] = set()
    for a_tag in soup.find_all("a", href=True)[:200]:
        href: str = a_tag.get("href", "")
        if "/posts/" not in href:
            continue
        title_tag = a_tag.find(["h2", "h3", "h1", "strong"])
        if not title_tag:
            continue
        title = title_tag.get_text(strip=True)
        if not title or title in seen or len(title) < 3:
            continue
        seen.add(title)
        # Look for sibling/parent tagline
        parent = a_tag.parent
        snippet = ""
        if parent:
            p_tag = parent.find("p")
            if p_tag:
                snippet = p_tag.get_text(strip=True)[:200]
        url = href if href.startswith("http") else f"https://www.producthunt.com{href}"
        results.append(
            ScoutResult(source=ScoutSource.product_hunt, title=title, url=url, snippet=snippet)
        )
        if len(results) >= limit:
            break

    return results


# ---------------------------------------------------------------------------
# Indie Hackers parser (lightpanda + BS4)
# ---------------------------------------------------------------------------

def _parse_indie_hackers(html: str, limit: int) -> list[ScoutResult]:
    """Parse Indie Hackers products page HTML into ScoutResults.

    Indie Hackers lists indie maker products with revenue information.
    The page is server-side rendered so lightpanda provides the full HTML.

    # MAINTENANCE: verify selectors match current Indie Hackers HTML if results are empty.
    """
    soup = BeautifulSoup(html, "html.parser")
    results: list[ScoutResult] = []

    for card in soup.select(".product-card, [class*='product-card']")[:limit]:
        try:
            name_tag = card.select_one(
                ".product-card__name, [class*='product-card__name'], h2, h3"
            )
            if not name_tag:
                continue
            title = name_tag.get_text(strip=True)
            if not title:
                continue
            link_tag = card.select_one("a[href]")
            href = link_tag["href"] if link_tag else ""
            url = href if href.startswith("http") else f"https://www.indiehackers.com{href}"
            tagline_tag = card.select_one(
                ".product-card__tagline, [class*='product-card__tagline'], p"
            )
            snippet = tagline_tag.get_text(strip=True)[:200] if tagline_tag else ""
            results.append(
                ScoutResult(source=ScoutSource.indie_hackers, title=title, url=url, snippet=snippet)
            )
        except Exception:
            continue

    return results


# ---------------------------------------------------------------------------
# LLM brainstorm source
# ---------------------------------------------------------------------------

async def _llm_brainstorm(
    config: ScoutConfig,
    ollama_config: OllamaConfig,
) -> list[ScoutResult]:
    """Ask the local Ollama model to brainstorm trending project ideas.

    This source requires no web scraping — it calls the configured Ollama model
    directly with a trend-spotting system prompt. The model suggests ideas based
    on its training data, which is useful for surfacing patterns and themes that
    might not appear in real-time scraped results.

    Output is parsed as a bullet list: ``- Title: one-line description``
    """
    system = (
        "You are a tech trend analyst with deep knowledge of the software development "
        "ecosystem. Your task is to identify emerging and popular project ideas that "
        "developers are excited about right now."
    )
    user = (
        f"List exactly {config.per_source_limit} interesting software project ideas that are "
        "trending or gaining traction in the developer community. Focus on ideas that are "
        "novel, practical, or address emerging needs. "
        "Format each idea on its own line as:\n"
        "- Title: One-sentence description\n\n"
        "Be specific and concrete. Do not number the items."
    )

    payload = {
        "model": ollama_config.model,
        "stream": False,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=ollama_config.timeout) as client:
            r = await client.post(
                f"{ollama_config.host.rstrip('/')}/api/chat",
                json=payload,
            )
            r.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("LLM brainstorm request failed: %s", exc)
        return []

    try:
        content: str = r.json()["message"]["content"]
    except (KeyError, ValueError):
        return []

    results: list[ScoutResult] = []
    for line in content.splitlines():
        line = line.strip()
        if not line.startswith("- "):
            continue
        body = line[2:].strip()
        if ":" in body:
            title, _, snippet = body.partition(":")
        else:
            title, snippet = body, ""
        title = title.strip()
        snippet = snippet.strip()
        if title:
            results.append(
                ScoutResult(
                    source=ScoutSource.llm_brainstorm,
                    title=title,
                    url="",
                    snippet=snippet,
                )
            )

    return results[: config.per_source_limit]


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

async def scout(
    sources: list[ScoutSource],
    config: ScoutConfig,
    ollama_config: OllamaConfig | None = None,
) -> list[ScoutResult]:
    """Scrape all requested sources and return combined results.

    Browser-rendered sources (github-trending, product-hunt, indie-hackers)
    are skipped with a warning if the lightpanda binary is not found.

    The llm-brainstorm source is skipped if ollama_config is not provided.

    Parameters
    ----------
    sources:
        List of ScoutSource values to scrape.
    config:
        Scout configuration (binary path, limits, timeouts).
    ollama_config:
        Ollama connection config — required only for the llm-brainstorm source.
    """
    if not config.enabled:
        return []

    browser_ok = _lightpanda_available(config.lightpanda_binary)
    browser_sources_requested = [s for s in sources if s in BROWSER_SOURCES]

    if browser_sources_requested and not browser_ok:
        logger.warning(
            "lightpanda binary not found at '%s' — skipping browser-rendered sources: %s. "
            "See config.example.toml or DOCS.md for installation instructions.",
            config.lightpanda_binary,
            ", ".join(s.value for s in browser_sources_requested),
        )

    results: list[ScoutResult] = []

    async with httpx.AsyncClient(
        timeout=config.request_timeout,
        follow_redirects=True,
    ) as client:
        for source in sources:
            try:
                if source == ScoutSource.reddit_sideproject:
                    results += await _scrape_reddit("SideProject", source, config, client)

                elif source == ScoutSource.reddit_webdev:
                    results += await _scrape_reddit("webdev", source, config, client)

                elif source == ScoutSource.reddit_projectideas:
                    results += await _scrape_reddit("projectideas", source, config, client)

                elif source == ScoutSource.reddit_learnprogramming:
                    results += await _scrape_reddit(
                        "learnprogramming", source, config, client, search_query="project"
                    )

                elif source == ScoutSource.hackernews:
                    results += await _scrape_hackernews(config, client)

                elif source == ScoutSource.llm_brainstorm:
                    if ollama_config is None:
                        logger.warning("llm-brainstorm source requires ollama_config — skipping")
                    else:
                        results += await _llm_brainstorm(config, ollama_config)

                elif source in BROWSER_SOURCES:
                    if not browser_ok:
                        continue
                    html = _fetch_with_lightpanda(
                        _BROWSER_URLS[source],
                        config.lightpanda_binary,
                        config.request_timeout,
                    )
                    if source == ScoutSource.github_trending:
                        results += _parse_github_trending(html, config.per_source_limit)
                    elif source == ScoutSource.product_hunt:
                        results += _parse_product_hunt(html, config.per_source_limit)
                    elif source == ScoutSource.indie_hackers:
                        results += _parse_indie_hackers(html, config.per_source_limit)

            except Exception as exc:
                logger.warning("Scout source %s failed: %s", source.value, exc)
                continue

    return results


_BROWSER_URLS: dict[ScoutSource, str] = {
    ScoutSource.github_trending: "https://github.com/trending?since=weekly",
    ScoutSource.product_hunt: "https://www.producthunt.com/",
    ScoutSource.indie_hackers: "https://www.indiehackers.com/products",
}


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------

_APPROACH_FRAMING: dict[str, str] = {
    "inspired": (
        "The following are real trending projects and ideas from across the internet. "
        "Use them as loose inspiration — adapt freely, combine, or take them in a "
        "completely new direction. You are not required to copy or directly reference them."
    ),
    "fresh": (
        "The following are EXISTING trending projects. Your task is to create something "
        "GENUINELY NEW that stands apart from these — identify gaps, underserved needs, "
        "or unexplored angles that these projects do not address."
    ),
    "remix": (
        "The following are trending projects and ideas. Choose one or two of them and "
        "propose meaningful alterations, improvements, or creative remixes — better UX, "
        "a new target audience, a different tech stack, or an unexplored feature angle."
    ),
}


def format_inspiration_context(
    results: list[ScoutResult],
    approach: str = "inspired",
) -> str:
    """Format scout results into the inspiration block injected into the LLM prompt.

    Each result is rendered as a one-liner:
        [source-name] "Title" (url) — snippet

    The approach parameter changes the framing instructions:
      inspired  — loose context, use freely
      fresh     — create something new, don't copy
      remix     — take an existing idea and propose meaningful alterations
    """
    if not results:
        return ""

    framing = _APPROACH_FRAMING.get(approach, _APPROACH_FRAMING["inspired"])
    lines = [framing, ""]

    for r in results:
        line = f'[{r.source.value}] "{r.title}"'
        if r.url:
            line += f" ({r.url})"
        if r.snippet:
            line += f" — {r.snippet}"
        lines.append(line)

    return "\n".join(lines)

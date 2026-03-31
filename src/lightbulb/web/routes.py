"""FastAPI routes for Light Bulb Maker web UI."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from lightbulb.config import AppConfig
from lightbulb.models import IdeaRequest, IdeaSession
from lightbulb.ollama import AsyncOllamaClient, OllamaClient
from lightbulb.prompt import parse_ideas
from lightbulb.scout import ScoutSource, format_inspiration_context, scout as run_scout
from lightbulb.storage import (
    delete_session, list_sessions, load_session, save_session,
)

router = APIRouter(prefix="/api")


def _get_config(request: Request) -> AppConfig:
    return request.app.state.config


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    cfg = _get_config(request)
    client = AsyncOllamaClient(cfg.ollama)
    reachable = await client.health_check()
    return {
        "status": "ok",
        "model": cfg.ollama.model,
        "ollama_host": cfg.ollama.host,
        "ollama_reachable": reachable,
    }


# ---------------------------------------------------------------------------
# Config (safe subset — no secrets)
# ---------------------------------------------------------------------------

@router.get("/config")
async def get_config(request: Request) -> dict[str, Any]:
    cfg = _get_config(request)
    return {
        "model": cfg.ollama.model,
        "ollama_host": cfg.ollama.host,
        "defaults": cfg.generation.model_dump(),
    }


# ---------------------------------------------------------------------------
# Generate (SSE stream)
# ---------------------------------------------------------------------------

@router.post("/generate")
async def generate(idea_request: IdeaRequest, request: Request) -> StreamingResponse:
    """Stream idea generation tokens via Server-Sent Events."""
    cfg = _get_config(request)
    client = AsyncOllamaClient(cfg.ollama)

    async def event_stream():
        full_text: list[str] = []
        try:
            async for token in client.generate_stream(idea_request):
                full_text.append(token)
                payload = json.dumps({"token": token})
                yield f"data: {payload}\n\n"
        except (ConnectionError, TimeoutError) as e:
            error_payload = json.dumps({"error": str(e)})
            yield f"data: {error_payload}\n\n"
            return

        # Parse and save session
        raw = "".join(full_text)
        ideas = parse_ideas(raw)
        session = IdeaSession(request=idea_request, ideas=ideas, raw_response=raw)
        save_session(session, cfg.storage)

        done_payload = json.dumps({"done": True, "session_id": session.id})
        yield f"data: {done_payload}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------

@router.get("/history")
async def get_history(limit: int = 50) -> list[dict[str, Any]]:
    sessions = list_sessions(limit=limit)
    return [s.model_dump(mode="json") for s in sessions]


@router.get("/history/{session_id}")
async def get_session(session_id: str) -> dict[str, Any]:
    try:
        session = load_session(session_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Session not found")
    return session.model_dump(mode="json")


@router.delete("/history/{session_id}")
async def remove_session(session_id: str) -> dict[str, str]:
    try:
        delete_session(session_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"status": "deleted"}


# ---------------------------------------------------------------------------
# Scout
# ---------------------------------------------------------------------------

@router.get("/scout")
async def scout_endpoint(
    request: Request,
    sources: str | None = None,
    approach: str = "inspired",
) -> dict[str, Any]:
    """Scrape trending project ideas from the configured sources.

    Query parameters
    ----------------
    sources : str, optional
        Comma-separated source names (e.g. ``reddit-sideproject,hackernews``).
        Defaults to the [scout] default_sources from config.
    approach : str
        How to frame results in the LLM context: inspired | fresh | remix.
        Defaults to "inspired". Returned in the response for the frontend to use.
    """
    cfg = _get_config(request)
    scout_cfg = cfg.scout

    if not scout_cfg.enabled:
        raise HTTPException(status_code=403, detail="Scout feature is disabled in config")

    if sources:
        try:
            source_list = [ScoutSource(s.strip()) for s in sources.split(",")]
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"Unknown source: {e}")
    else:
        try:
            source_list = [ScoutSource(s) for s in scout_cfg.default_sources]
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"Invalid source in config: {e}")

    results = await run_scout(source_list, scout_cfg, ollama_config=cfg.ollama)
    context = format_inspiration_context(results, approach=approach)

    return {
        "items": [r.model_dump(mode="json") for r in results],
        "inspiration_context": context,
        "approach": approach,
        "count": len(results),
    }


@router.get("/scout/sources")
async def list_scout_sources() -> dict[str, Any]:
    """Return all available scout sources grouped by type."""
    return {
        "json_sources": [s.value for s in ScoutSource if s.value not in
                         ("github-trending", "product-hunt", "indie-hackers")],
        "browser_sources": ["github-trending", "product-hunt", "indie-hackers"],
        "all": [s.value for s in ScoutSource],
    }

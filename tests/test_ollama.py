"""Tests for Ollama clients using httpx mocks (respx)."""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from lightbulb.config import OllamaConfig
from lightbulb.models import IdeaRequest
from lightbulb.ollama import AsyncOllamaClient, OllamaClient

OLLAMA_HOST = "http://fake-ollama:11434"
CONFIG = OllamaConfig(host=OLLAMA_HOST, model="test-model", timeout=10)
REQUEST = IdeaRequest(prompt="test idea")


def _ndjson_stream(*tokens: str, done_at_end: bool = True) -> bytes:
    lines = [json.dumps({"done": False, "message": {"content": t}}) for t in tokens]
    if done_at_end:
        lines.append(json.dumps({"done": True}))
    return ("\n".join(lines) + "\n").encode()


# ---------------------------------------------------------------------------
# Sync client
# ---------------------------------------------------------------------------

@respx.mock
def test_sync_generate_stream() -> None:
    respx.post(f"{OLLAMA_HOST}/api/chat").mock(
        return_value=httpx.Response(200, content=_ndjson_stream("Hello", " world"))
    )
    client = OllamaClient(CONFIG)
    tokens = list(client.generate_stream(REQUEST))
    assert tokens == ["Hello", " world"]


@respx.mock
def test_sync_generate_non_stream() -> None:
    respx.post(f"{OLLAMA_HOST}/api/chat").mock(
        return_value=httpx.Response(
            200,
            json={"done": True, "message": {"content": "Full response"}},
        )
    )
    client = OllamaClient(CONFIG)
    result = client.generate(REQUEST)
    assert result == "Full response"


@respx.mock
def test_sync_connection_error_raises() -> None:
    respx.post(f"{OLLAMA_HOST}/api/chat").mock(side_effect=httpx.ConnectError("refused"))
    client = OllamaClient(CONFIG)
    with pytest.raises(ConnectionError, match="Cannot reach Ollama"):
        list(client.generate_stream(REQUEST))


@respx.mock
def test_health_check_ok() -> None:
    respx.get(f"{OLLAMA_HOST}/api/tags").mock(return_value=httpx.Response(200, json={}))
    client = OllamaClient(CONFIG)
    assert client.health_check() is True


@respx.mock
def test_health_check_fail() -> None:
    respx.get(f"{OLLAMA_HOST}/api/tags").mock(side_effect=httpx.ConnectError("refused"))
    client = OllamaClient(CONFIG)
    assert client.health_check() is False


# ---------------------------------------------------------------------------
# Async client
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
@respx.mock
async def test_async_generate_stream() -> None:
    respx.post(f"{OLLAMA_HOST}/api/chat").mock(
        return_value=httpx.Response(200, content=_ndjson_stream("Async", " token"))
    )
    client = AsyncOllamaClient(CONFIG)
    tokens = [t async for t in client.generate_stream(REQUEST)]
    assert tokens == ["Async", " token"]


@pytest.mark.asyncio
@respx.mock
async def test_async_health_check_ok() -> None:
    respx.get(f"{OLLAMA_HOST}/api/tags").mock(return_value=httpx.Response(200, json={}))
    client = AsyncOllamaClient(CONFIG)
    assert await client.health_check() is True

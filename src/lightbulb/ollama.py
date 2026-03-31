"""Ollama HTTP clients — synchronous (CLI) and asynchronous (web)."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx

from lightbulb.config import OllamaConfig
from lightbulb.prompt import SYSTEM_PROMPT, build_user_prompt
from lightbulb.models import IdeaRequest


def _build_payload(req: IdeaRequest, stream: bool = True) -> dict[str, Any]:
    return {
        "model": "",  # filled in by client
        "stream": stream,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(req)},
        ],
    }


class OllamaClient:
    """Synchronous Ollama client — used by the CLI."""

    def __init__(self, config: OllamaConfig) -> None:
        self._config = config
        self._base_url = config.host.rstrip("/")

    def _payload(self, req: IdeaRequest, stream: bool) -> dict[str, Any]:
        p = _build_payload(req, stream)
        p["model"] = self._config.model
        return p

    def generate(self, req: IdeaRequest) -> str:
        """Non-streaming: wait for the full response and return it."""
        url = f"{self._base_url}/api/chat"
        try:
            response = httpx.post(
                url,
                json=self._payload(req, stream=False),
                timeout=self._config.timeout,
            )
            response.raise_for_status()
            data = response.json()
            return data.get("message", {}).get("content", "")
        except httpx.ConnectError:
            raise ConnectionError(
                f"Cannot reach Ollama at {self._base_url}. "
                "Check that Ollama is running and the host is correct in your config."
            )
        except httpx.TimeoutException:
            raise TimeoutError(
                f"Request timed out after {self._config.timeout}s. "
                "Try increasing 'timeout' in your config.toml."
            )

    def generate_stream(self, req: IdeaRequest) -> Iterator[str]:
        """Streaming: yield text tokens as they arrive."""
        url = f"{self._base_url}/api/chat"
        try:
            with httpx.stream(
                "POST",
                url,
                json=self._payload(req, stream=True),
                timeout=self._config.timeout,
            ) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if chunk.get("done"):
                        break
                    content = chunk.get("message", {}).get("content", "")
                    if content:
                        yield content
        except httpx.ConnectError:
            raise ConnectionError(
                f"Cannot reach Ollama at {self._base_url}. "
                "Check that Ollama is running and the host is correct in your config."
            )
        except httpx.TimeoutException:
            raise TimeoutError(
                f"Request timed out after {self._config.timeout}s. "
                "Try increasing 'timeout' in your config.toml."
            )

    def health_check(self) -> bool:
        """Return True if Ollama is reachable."""
        try:
            httpx.get(f"{self._base_url}/api/tags", timeout=5).raise_for_status()
            return True
        except Exception:
            return False


class AsyncOllamaClient:
    """Asynchronous Ollama client — used by the FastAPI web server."""

    def __init__(self, config: OllamaConfig) -> None:
        self._config = config
        self._base_url = config.host.rstrip("/")

    def _payload(self, req: IdeaRequest, stream: bool) -> dict[str, Any]:
        p = _build_payload(req, stream)
        p["model"] = self._config.model
        return p

    async def generate_stream(self, req: IdeaRequest) -> AsyncIterator[str]:
        """Async streaming: yield text tokens as they arrive."""
        url = f"{self._base_url}/api/chat"
        async with httpx.AsyncClient(timeout=self._config.timeout) as client:
            try:
                async with client.stream(
                    "POST",
                    url,
                    json=self._payload(req, stream=True),
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            chunk = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if chunk.get("done"):
                            break
                        content = chunk.get("message", {}).get("content", "")
                        if content:
                            yield content
            except httpx.ConnectError:
                raise ConnectionError(
                    f"Cannot reach Ollama at {self._base_url}."
                )
            except httpx.TimeoutException:
                raise TimeoutError(
                    f"Request timed out after {self._config.timeout}s."
                )

    async def health_check(self) -> bool:
        """Return True if Ollama is reachable."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.get(f"{self._base_url}/api/tags")
                r.raise_for_status()
            return True
        except Exception:
            return False

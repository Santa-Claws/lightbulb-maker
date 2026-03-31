"""FastAPI application factory for Light Bulb Maker web UI."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from lightbulb.config import AppConfig
from lightbulb.web.routes import router

STATIC_DIR = Path(__file__).parent / "static"


def create_app(config: AppConfig) -> FastAPI:
    app = FastAPI(
        title="Light Bulb Maker",
        description="Generate project ideas with a local Ollama AI model.",
        version="0.1.0",
    )
    app.state.config = config
    app.include_router(router)
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
    return app

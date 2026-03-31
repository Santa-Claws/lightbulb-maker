"""Session storage — file-per-session JSON in ~/.local/share/lightbulb/history/."""

from __future__ import annotations

import json
from pathlib import Path

from lightbulb.config import StorageConfig
from lightbulb.models import IdeaSession, SessionSummary

HISTORY_DIR = Path.home() / ".local" / "share" / "lightbulb" / "history"


def _session_path(session_id: str) -> Path:
    return HISTORY_DIR / f"{session_id}.json"


def save_session(session: IdeaSession, config: StorageConfig) -> None:
    """Write session as {id}.json. Prunes oldest sessions if over max_size."""
    if not config.history_enabled:
        return

    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    path = _session_path(session.id)
    path.write_text(session.model_dump_json(indent=2))

    # Prune oldest sessions if over the limit
    _prune(config.history_max_size)


def load_session(session_id: str) -> IdeaSession:
    """Load a session by ID. Raises FileNotFoundError if not found."""
    path = _session_path(session_id)
    if not path.exists():
        raise FileNotFoundError(f"Session not found: {session_id}")
    return IdeaSession.model_validate_json(path.read_text())


def list_sessions(limit: int = 50) -> list[SessionSummary]:
    """Return lightweight session summaries, newest first."""
    if not HISTORY_DIR.exists():
        return []

    paths = sorted(HISTORY_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    summaries: list[SessionSummary] = []

    for path in paths[:limit]:
        try:
            session = IdeaSession.model_validate_json(path.read_text())
            summaries.append(
                SessionSummary(
                    id=session.id,
                    created_at=session.created_at,
                    prompt=session.request.prompt,
                    num_ideas=len(session.ideas),
                    difficulty=session.request.difficulty,
                    domain=session.request.domain,
                )
            )
        except Exception:
            continue  # skip corrupted files

    return summaries


def search_sessions(query: str, limit: int = 50) -> list[SessionSummary]:
    """Simple case-insensitive substring search over prompt text."""
    query_lower = query.lower()
    all_sessions = list_sessions(limit=500)
    return [s for s in all_sessions if query_lower in s.prompt.lower()][:limit]


def delete_session(session_id: str) -> None:
    """Delete a session by ID. Raises FileNotFoundError if not found."""
    path = _session_path(session_id)
    if not path.exists():
        raise FileNotFoundError(f"Session not found: {session_id}")
    path.unlink()


def clear_all() -> int:
    """Delete all saved sessions. Returns the count of deleted files."""
    if not HISTORY_DIR.exists():
        return 0
    count = 0
    for path in HISTORY_DIR.glob("*.json"):
        path.unlink()
        count += 1
    return count


def _prune(max_size: int) -> None:
    """Remove oldest sessions beyond max_size."""
    paths = sorted(HISTORY_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for path in paths[max_size:]:
        path.unlink()

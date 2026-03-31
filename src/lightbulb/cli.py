"""Light Bulb Maker — CLI entry point."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from lightbulb import __version__
from lightbulb.config import AppConfig, load_config, write_example_config
from lightbulb.models import (
    Difficulty, Domain, IdeaRequest, IdeaSession, Novelty, TeamSize, TimeBudget,
)
from lightbulb.ollama import OllamaClient
from lightbulb.prompt import parse_ideas
from lightbulb.storage import (
    clear_all, delete_session, list_sessions, load_session, save_session, search_sessions,
)

console = Console()
err_console = Console(stderr=True, style="bold red")

_DEFAULT_CONFIG_PATH = Path.home() / ".config" / "lightbulb" / "config.toml"


# ---------------------------------------------------------------------------
# Config option shared across commands
# ---------------------------------------------------------------------------

config_option = click.option(
    "--config",
    "config_path",
    type=click.Path(exists=False, path_type=Path),
    default=None,
    help="Path to config.toml (overrides LIGHTBULB_CONFIG env var and default location).",
)


def _load(config_path: Optional[Path]) -> AppConfig:
    try:
        return load_config(config_path)
    except FileNotFoundError as e:
        err_console.print(str(e))
        sys.exit(1)


# ---------------------------------------------------------------------------
# Root group
# ---------------------------------------------------------------------------

@click.group()
@click.version_option(__version__, "--version", "-V")
def main() -> None:
    """💡 Light Bulb Maker — generate project ideas with a local Ollama AI model."""


# ---------------------------------------------------------------------------
# generate
# ---------------------------------------------------------------------------

@main.command()
@click.option("--prompt", "-p", required=True, help="Theme or concept for your project ideas.")
@click.option(
    "--difficulty", "-d",
    type=click.Choice([d.value for d in Difficulty]),
    default=None,
    help="Target difficulty level.",
)
@click.option(
    "--domain",
    type=click.Choice([d.value for d in Domain]),
    default=None,
    help="Project domain.",
)
@click.option(
    "--time-budget",
    type=click.Choice([t.value for t in TimeBudget]),
    default=None,
    help="Available time budget.",
)
@click.option(
    "--team-size",
    type=click.Choice([t.value for t in TeamSize]),
    default=None,
    help="Team size.",
)
@click.option(
    "--tech-stack",
    default=None,
    help='Preferred languages/frameworks, e.g. "Python, React". Leave blank for any.',
)
@click.option(
    "--novelty",
    type=click.Choice([n.value for n in Novelty]),
    default=None,
    help="Project focus: practical, creative, or learning.",
)
@click.option(
    "--num-ideas", "-n",
    type=click.IntRange(1, 10),
    default=None,
    help="Number of ideas to generate (1–10).",
)
@click.option("--no-stream", is_flag=True, help="Disable streaming; wait for the full response.")
@click.option(
    "--output", "-o",
    type=click.Path(path_type=Path),
    default=None,
    help="Save session to a file (.json or .md).",
)
@click.option(
    "--format", "fmt",
    type=click.Choice(["rich", "plain", "json"]),
    default="rich",
    help="Output format: rich (default), plain, or json.",
)
@config_option
def generate(
    prompt: str,
    difficulty: Optional[str],
    domain: Optional[str],
    time_budget: Optional[str],
    team_size: Optional[str],
    tech_stack: Optional[str],
    novelty: Optional[str],
    num_ideas: Optional[int],
    no_stream: bool,
    output: Optional[Path],
    fmt: str,
    config_path: Optional[Path],
) -> None:
    """Generate project ideas from a prompt."""
    cfg = _load(config_path)
    gen = cfg.generation

    req = IdeaRequest(
        prompt=prompt,
        difficulty=Difficulty(difficulty or gen.default_difficulty),
        domain=Domain(domain or gen.default_domain),
        time_budget=TimeBudget(time_budget or gen.default_time_budget),
        team_size=TeamSize(team_size or gen.default_team_size),
        tech_stack=tech_stack if tech_stack is not None else "",
        novelty=Novelty(novelty or gen.default_novelty),
        num_ideas=num_ideas if num_ideas is not None else gen.num_ideas,
    )

    client = OllamaClient(cfg.ollama)

    if fmt == "json" and no_stream:
        # Non-streaming JSON mode
        try:
            raw = client.generate(req)
        except (ConnectionError, TimeoutError) as e:
            err_console.print(str(e))
            sys.exit(1)
    elif fmt == "json":
        # Collect stream silently for JSON output
        try:
            chunks: list[str] = []
            for token in client.generate_stream(req):
                chunks.append(token)
            raw = "".join(chunks)
        except (ConnectionError, TimeoutError) as e:
            err_console.print(str(e))
            sys.exit(1)
    elif no_stream:
        try:
            with console.status("[bold green]Generating ideas…"):
                raw = client.generate(req)
        except (ConnectionError, TimeoutError) as e:
            err_console.print(str(e))
            sys.exit(1)
    else:
        # Streaming with live output
        raw_parts: list[str] = []
        try:
            if fmt == "plain":
                for token in client.generate_stream(req):
                    print(token, end="", flush=True)
                    raw_parts.append(token)
                print()
            else:
                console.print("[bold cyan]Generating ideas…[/bold cyan]\n")
                for token in client.generate_stream(req):
                    console.print(token, end="")
                    raw_parts.append(token)
                console.print()
        except (ConnectionError, TimeoutError) as e:
            err_console.print(str(e))
            sys.exit(1)
        raw = "".join(raw_parts)

    ideas = parse_ideas(raw)
    session = IdeaSession(request=req, ideas=ideas, raw_response=raw)

    # Save to history
    save_session(session, cfg.storage)

    # Render final output (only for non-streaming or JSON modes)
    if no_stream or fmt == "json":
        _render_session(session, fmt)

    # Export to file if requested
    if output:
        _export_session(session, output)
        if fmt != "plain":
            console.print(f"\n[dim]Session saved to {output}[/dim]")


def _render_session(session: IdeaSession, fmt: str) -> None:
    if fmt == "json":
        click.echo(session.model_dump_json(indent=2))
        return

    for i, idea in enumerate(session.ideas, 1):
        md_text = f"## {idea.title}\n\n"
        md_text += f"**Tagline:** {idea.tagline}\n\n"
        md_text += f"{idea.description}\n\n"
        md_text += "**Key Features:**\n"
        for f in idea.key_features:
            md_text += f"- {f}\n"
        md_text += f"\n**Suggested Stack:** {', '.join(idea.suggested_stack)}\n\n"
        md_text += "**Stretch Goals:**\n"
        for g in idea.stretch_goals:
            md_text += f"- {g}\n"
        md_text += f"\n**Estimated Effort:** {idea.estimated_effort}"

        if fmt == "plain":
            click.echo(md_text)
            click.echo()
        else:
            console.print(Panel(Markdown(md_text), title=f"💡 Idea {i}", border_style="cyan"))


def _export_session(session: IdeaSession, path: Path) -> None:
    suffix = path.suffix.lower()
    if suffix == ".json":
        path.write_text(session.model_dump_json(indent=2))
    else:
        # Default to Markdown
        lines = [f"# Light Bulb Maker — Session {session.id}\n"]
        lines.append(f"*Generated: {session.created_at.strftime('%Y-%m-%d %H:%M')} UTC*\n")
        lines.append(f"**Prompt:** {session.request.prompt}  ")
        lines.append(f"**Difficulty:** {session.request.difficulty.value}  ")
        lines.append(f"**Domain:** {session.request.domain.value}\n\n---\n")
        for i, idea in enumerate(session.ideas, 1):
            lines.append(f"## Idea {i}: {idea.title}\n")
            lines.append(f"**Tagline:** {idea.tagline}\n")
            lines.append(f"\n{idea.description}\n")
            lines.append("\n**Key Features:**\n")
            for feat in idea.key_features:
                lines.append(f"- {feat}\n")
            lines.append(f"\n**Suggested Stack:** {', '.join(idea.suggested_stack)}\n")
            lines.append("\n**Stretch Goals:**\n")
            for goal in idea.stretch_goals:
                lines.append(f"- {goal}\n")
            lines.append(f"\n**Estimated Effort:** {idea.estimated_effort}\n\n---\n")
        path.write_text("".join(lines))


# ---------------------------------------------------------------------------
# serve
# ---------------------------------------------------------------------------

@main.command()
@click.option("--host", default=None, help="Bind host (default from config).")
@click.option("--port", default=None, type=int, help="Bind port (default from config).")
@click.option("--reload", is_flag=True, help="Enable auto-reload for development.")
@config_option
def serve(
    host: Optional[str],
    port: Optional[int],
    reload: bool,
    config_path: Optional[Path],
) -> None:
    """Start the web UI server."""
    import uvicorn
    from lightbulb.web.app import create_app

    cfg = _load(config_path)
    bind_host = host or cfg.web.host
    bind_port = port or cfg.web.port

    app = create_app(cfg)
    console.print(f"[bold green]Starting Light Bulb Maker[/bold green] at http://{bind_host}:{bind_port}")
    uvicorn.run(app, host=bind_host, port=bind_port, reload=reload)


# ---------------------------------------------------------------------------
# history
# ---------------------------------------------------------------------------

@main.group()
def history() -> None:
    """Browse and manage saved idea sessions."""


@history.command("list")
@click.option("--limit", default=20, show_default=True, help="Number of sessions to show.")
def history_list(limit: int) -> None:
    """List recent saved sessions."""
    sessions = list_sessions(limit=limit)
    if not sessions:
        console.print("[dim]No sessions saved yet.[/dim]")
        return

    table = Table(title="Saved Sessions", show_lines=True)
    table.add_column("ID", style="dim", no_wrap=True)
    table.add_column("Date", style="cyan")
    table.add_column("Prompt", max_width=40)
    table.add_column("Ideas", justify="center")
    table.add_column("Difficulty")
    table.add_column("Domain")

    for s in sessions:
        table.add_row(
            s.id[:8] + "…",
            s.created_at.strftime("%Y-%m-%d %H:%M"),
            s.prompt[:40] + ("…" if len(s.prompt) > 40 else ""),
            str(s.num_ideas),
            s.difficulty.value,
            s.domain.value,
        )

    console.print(table)


@history.command("show")
@click.argument("session_id")
@click.option("--format", "fmt", type=click.Choice(["rich", "plain", "json"]), default="rich")
def history_show(session_id: str, fmt: str) -> None:
    """Display a saved session by ID (or ID prefix)."""
    # Support partial ID matching
    session = _resolve_session(session_id)
    _render_session(session, fmt)


@history.command("search")
@click.argument("query")
@click.option("--limit", default=20, show_default=True)
def history_search(query: str, limit: int) -> None:
    """Search saved sessions by prompt keyword."""
    results = search_sessions(query, limit=limit)
    if not results:
        console.print(f"[dim]No sessions found matching '{query}'.[/dim]")
        return

    table = Table(title=f"Search: {query}", show_lines=True)
    table.add_column("ID", style="dim")
    table.add_column("Date", style="cyan")
    table.add_column("Prompt", max_width=50)
    table.add_column("Ideas", justify="center")

    for s in results:
        table.add_row(
            s.id[:8] + "…",
            s.created_at.strftime("%Y-%m-%d %H:%M"),
            s.prompt[:50] + ("…" if len(s.prompt) > 50 else ""),
            str(s.num_ideas),
        )

    console.print(table)


@history.command("export")
@click.argument("session_id")
@click.argument("output", type=click.Path(path_type=Path))
def history_export(session_id: str, output: Path) -> None:
    """Export a session to a file (.json or .md)."""
    session = _resolve_session(session_id)
    _export_session(session, output)
    console.print(f"[green]Exported to {output}[/green]")


@history.command("delete")
@click.argument("session_id")
def history_delete(session_id: str) -> None:
    """Delete a saved session by ID."""
    session = _resolve_session(session_id)
    delete_session(session.id)
    console.print(f"[green]Deleted session {session.id[:8]}…[/green]")


@history.command("clear")
@click.confirmation_option(prompt="Delete ALL saved sessions?")
def history_clear() -> None:
    """Delete all saved sessions."""
    count = clear_all()
    console.print(f"[green]Deleted {count} session(s).[/green]")


def _resolve_session(session_id: str) -> IdeaSession:
    """Load a session by full or partial ID."""
    # Try exact match first
    try:
        return load_session(session_id)
    except FileNotFoundError:
        pass

    # Try prefix match
    from lightbulb.storage import HISTORY_DIR
    if HISTORY_DIR.exists():
        matches = [p for p in HISTORY_DIR.glob("*.json") if p.stem.startswith(session_id)]
        if len(matches) == 1:
            try:
                from lightbulb.models import IdeaSession
                return IdeaSession.model_validate_json(matches[0].read_text())
            except Exception:
                pass
        elif len(matches) > 1:
            err_console.print(f"Ambiguous ID prefix '{session_id}' matches {len(matches)} sessions. Use more characters.")
            sys.exit(1)

    err_console.print(f"Session not found: {session_id}")
    sys.exit(1)


# ---------------------------------------------------------------------------
# config
# ---------------------------------------------------------------------------

@main.group("config")
def config_group() -> None:
    """Manage configuration."""


@config_group.command("show")
@config_option
def config_show(config_path: Optional[Path]) -> None:
    """Print the resolved configuration."""
    cfg = _load(config_path)
    console.print(Panel(
        cfg.model_dump_json(indent=2),
        title="Resolved Configuration",
        border_style="dim",
    ))


@config_group.command("init")
@click.option(
    "--dest",
    type=click.Path(path_type=Path),
    default=None,
    help="Where to write config.toml (default: ~/.config/lightbulb/config.toml).",
)
@click.option("--force", is_flag=True, help="Overwrite existing config.")
def config_init(dest: Optional[Path], force: bool) -> None:
    """Write a starter config.toml to the default location."""
    from lightbulb.config import _DEFAULT_CONFIG_PATH

    target = dest or _DEFAULT_CONFIG_PATH

    if target.exists() and not force:
        err_console.print(
            f"Config already exists at {target}. Use --force to overwrite."
        )
        sys.exit(1)

    write_example_config(target)
    console.print(f"[green]Config written to {target}[/green]")
    console.print("[dim]Edit it to set your Ollama host and model.[/dim]")


# ---------------------------------------------------------------------------
# scout
# ---------------------------------------------------------------------------

@main.command()
@click.option(
    "--sources", default=None,
    help=(
        "Comma-separated list of sources to scrape. "
        "Choices: reddit-sideproject, reddit-webdev, reddit-projectideas, "
        "reddit-learnprogramming, hackernews, github-trending, product-hunt, "
        "indie-hackers, llm-brainstorm. "
        "Defaults to config [scout] default_sources."
    ),
)
@click.option(
    "--mode", type=click.Choice(["list", "generate"]), default="list", show_default=True,
    help="list = show scraped items only; generate = feed them to the LLM and produce ideas.",
)
@click.option(
    "--approach", type=click.Choice(["inspired", "fresh", "remix"]), default=None,
    help=(
        "How scraped results frame the LLM prompt (generate mode only). "
        "inspired = loose context (default); fresh = create something new; "
        "remix = alter/improve a trending idea."
    ),
)
@click.option("--prompt", "-p", default=None, help="Theme prompt (required for --mode=generate).")
@click.option("--difficulty", "-d", type=click.Choice([d.value for d in Difficulty]), default=None)
@click.option("--domain", type=click.Choice([d.value for d in Domain]), default=None)
@click.option("--time-budget", type=click.Choice([t.value for t in TimeBudget]), default=None)
@click.option("--team-size", type=click.Choice([t.value for t in TeamSize]), default=None)
@click.option("--tech-stack", default=None)
@click.option("--novelty", type=click.Choice([n.value for n in Novelty]), default=None)
@click.option("--num-ideas", "-n", type=click.IntRange(1, 10), default=None)
@click.option("--no-stream", is_flag=True)
@click.option("--output", "-o", type=click.Path(path_type=Path), default=None)
@click.option("--format", "fmt", type=click.Choice(["rich", "plain", "json"]), default="rich")
@config_option
def scout(
    sources: Optional[str],
    mode: str,
    approach: Optional[str],
    prompt: Optional[str],
    difficulty: Optional[str],
    domain: Optional[str],
    time_budget: Optional[str],
    team_size: Optional[str],
    tech_stack: Optional[str],
    novelty: Optional[str],
    num_ideas: Optional[int],
    no_stream: bool,
    output: Optional[Path],
    fmt: str,
    config_path: Optional[Path],
) -> None:
    """Scout the internet for trending project ideas, then optionally generate from them."""
    import asyncio
    from lightbulb.scout import (
        ScoutSource, format_inspiration_context, scout as run_scout,
    )

    cfg = _load(config_path)
    scout_cfg = cfg.scout

    if not scout_cfg.enabled:
        err_console.print("Scout is disabled in config ([scout] enabled = false).")
        sys.exit(1)

    # Resolve sources
    if sources:
        try:
            source_list = [ScoutSource(s.strip()) for s in sources.split(",")]
        except ValueError as e:
            err_console.print(f"Unknown source: {e}")
            sys.exit(1)
    else:
        try:
            source_list = [ScoutSource(s) for s in scout_cfg.default_sources]
        except ValueError as e:
            err_console.print(f"Invalid source in config default_sources: {e}")
            sys.exit(1)

    if fmt != "json":
        console.print(f"[bold cyan]Scouting {len(source_list)} source(s)…[/bold cyan]")

    results = asyncio.run(run_scout(source_list, scout_cfg, ollama_config=cfg.ollama))

    if not results:
        console.print("[dim]No results found. Check your config and network connection.[/dim]")
        if mode == "list":
            return

    if mode == "list":
        _render_scout_results(results, fmt)
        return

    # ---- generate mode ----
    if not prompt:
        err_console.print("--prompt / -p is required for --mode=generate.")
        sys.exit(1)

    resolved_approach = approach or scout_cfg.default_approach
    context = format_inspiration_context(results, approach=resolved_approach)

    gen = cfg.generation
    req = IdeaRequest(
        prompt=prompt,
        difficulty=Difficulty(difficulty or gen.default_difficulty),
        domain=Domain(domain or gen.default_domain),
        time_budget=TimeBudget(time_budget or gen.default_time_budget),
        team_size=TeamSize(team_size or gen.default_team_size),
        tech_stack=tech_stack if tech_stack is not None else "",
        novelty=Novelty(novelty or gen.default_novelty),
        num_ideas=num_ideas if num_ideas is not None else gen.num_ideas,
        inspiration_context=context,
    )

    from lightbulb.ollama import OllamaClient
    from lightbulb.prompt import parse_ideas

    client = OllamaClient(cfg.ollama)
    raw_parts: list[str] = []

    try:
        if no_stream or fmt == "json":
            with console.status("[bold green]Generating ideas from scouted inspiration…"):
                raw = client.generate(req)
        else:
            if fmt == "plain":
                for token in client.generate_stream(req):
                    print(token, end="", flush=True)
                    raw_parts.append(token)
                print()
            else:
                console.print("[bold cyan]Generating ideas from scouted inspiration…[/bold cyan]\n")
                for token in client.generate_stream(req):
                    console.print(token, end="")
                    raw_parts.append(token)
                console.print()
            raw = "".join(raw_parts)
    except (ConnectionError, TimeoutError) as e:
        err_console.print(str(e))
        sys.exit(1)

    ideas = parse_ideas(raw)
    session = IdeaSession(request=req, ideas=ideas, raw_response=raw)
    save_session(session, cfg.storage)

    if no_stream or fmt == "json":
        _render_session(session, fmt)

    if output:
        _export_session(session, output)
        if fmt != "plain":
            console.print(f"\n[dim]Session saved to {output}[/dim]")


def _render_scout_results(results: list, fmt: str) -> None:
    from lightbulb.scout import ScoutResult
    if fmt == "json":
        click.echo(json.dumps([r.model_dump() for r in results], indent=2))
        return
    if fmt == "plain":
        for r in results:
            click.echo(f"[{r.source.value}] {r.title}")
            if r.url:
                click.echo(f"  {r.url}")
            if r.snippet:
                click.echo(f"  {r.snippet[:100]}")
        return

    table = Table(title=f"Scout Results ({len(results)} items)", show_lines=True)
    table.add_column("Source", style="cyan", no_wrap=True)
    table.add_column("Title", max_width=50)
    table.add_column("Snippet", max_width=40, style="dim")

    for r in results:
        table.add_row(r.source.value, r.title, r.snippet[:80] if r.snippet else "")

    console.print(table)

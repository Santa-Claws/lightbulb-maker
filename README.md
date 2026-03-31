# 💡 Light Bulb Maker

> Generate actionable, well-scoped software project ideas using a local [Ollama](https://ollama.ai) AI model — from your terminal or a minimal web UI.

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## Features

- **CLI-first** — generate ideas straight from your terminal with `lightbulb generate`
- **Web UI** — clean browser interface with streaming output at `http://localhost:7860`
- **Fully local** — uses your own Ollama instance; no API keys, no cloud calls
- **Configurable inputs** — prompt, difficulty, domain, time budget, team size, tech stack, and novelty focus
- **Scout for inspiration** — scrape Reddit, HN, GitHub Trending, Product Hunt, and more to ground ideas in real trends
- **LLM brainstorm** — ask Ollama itself to surface emerging project ideas with no web scraping needed
- **Three generation approaches** — `inspired` (use trends loosely), `fresh` (create something new), `remix` (alter a trending idea)
- **Session history** — every run is saved locally; browse, search, and export past ideas
- **Streaming** — watch ideas appear in real time as the model generates them

---

## Quick Start

### 1. Install

```bash
# From source (recommended for now)
git clone https://github.com/yourusername/light-bulb-maker
cd light-bulb-maker
pip install -e .

# Or with pipx for a clean isolated install
pipx install .
```

### 2. Configure

```bash
lightbulb config init
# Then edit ~/.config/lightbulb/config.toml
```

The default config points to `http://192.168.254.84:11434` with model `crow`. Change `host` and `model` to match your Ollama setup.

### 3. Generate ideas

```bash
lightbulb generate --prompt "an app that helps hikers track trails and share photos"
```

### 4. Open the web UI

```bash
lightbulb serve
# Open http://127.0.0.1:7860 in your browser
```

---

## CLI Reference

### `lightbulb generate`

```
Options:
  -p, --prompt TEXT          Theme or concept for your project ideas [required]
  -d, --difficulty CHOICE    beginner|intermediate|advanced|expert
      --domain CHOICE        web|mobile|cli|data|game|hardware|ai-ml|open
      --time-budget CHOICE   weekend|1-week|1-month|3-months|ongoing
      --team-size CHOICE     solo|pair|small-team|large-team
      --tech-stack TEXT      Preferred languages/frameworks (blank = any)
      --novelty CHOICE       practical|creative|learning
  -n, --num-ideas INT        Number of ideas to generate (1–10)
      --no-stream            Disable streaming; wait for the full response
  -o, --output PATH          Save session to a file (.json or .md)
      --format CHOICE        rich (default) | plain | json
      --config PATH          Override config file location
```

**Examples:**

```bash
# Basic usage
lightbulb generate -p "a budgeting tool for freelancers"

# Advanced, web domain, Python stack, export to markdown
lightbulb generate \
  -p "a recipe manager with meal planning" \
  -d advanced \
  --domain web \
  --tech-stack "Python, FastAPI, HTMX" \
  --num-ideas 5 \
  --output ideas.md

# JSON output for piping to other tools
lightbulb generate -p "IoT home automation" --format json | jq '.ideas[0].title'
```

---

### `lightbulb serve`

```
Options:
  --host TEXT    Bind host [default: from config]
  --port INT     Bind port [default: 7860]
  --reload       Enable auto-reload (development)
  --config PATH  Override config file
```

---

### `lightbulb history`

```bash
lightbulb history list              # Show recent sessions
lightbulb history list --limit 50   # Show up to 50
lightbulb history show <ID>         # Display a session (partial ID supported)
lightbulb history search "maps"     # Search by prompt keyword
lightbulb history export <ID> out.md  # Export to markdown or JSON
lightbulb history delete <ID>       # Delete a session
lightbulb history clear             # Delete all sessions (prompts for confirmation)
```

---

### `lightbulb config`

```bash
lightbulb config init               # Write starter config to ~/.config/lightbulb/
lightbulb config init --dest ./my.toml  # Write to a custom path
lightbulb config show               # Print the resolved config
```

---

## Configuration

Config is loaded from (in order of priority):

1. `--config PATH` CLI flag
2. `LIGHTBULB_CONFIG` environment variable
3. `~/.config/lightbulb/config.toml`
4. Built-in defaults

See [`config.example.toml`](config.example.toml) for the full schema with comments.

| Section | Key | Default | Description |
|---|---|---|---|
| `[ollama]` | `host` | `http://localhost:11434` | Ollama base URL |
| `[ollama]` | `model` | `crow` | Model name to use |
| `[ollama]` | `timeout` | `120` | Request timeout (seconds) |
| `[generation]` | `default_difficulty` | `intermediate` | Default difficulty level |
| `[generation]` | `default_domain` | `open` | Default project domain |
| `[generation]` | `default_time_budget` | `1-week` | Default time budget |
| `[generation]` | `default_team_size` | `solo` | Default team size |
| `[generation]` | `default_novelty` | `practical` | Default novelty focus |
| `[generation]` | `num_ideas` | `3` | Default number of ideas |
| `[web]` | `host` | `127.0.0.1` | Web UI bind host |
| `[web]` | `port` | `7860` | Web UI bind port |
| `[storage]` | `history_enabled` | `true` | Save sessions to disk |
| `[storage]` | `history_max_size` | `500` | Max sessions to keep |

---

## Idea Generation Fields

Each request can specify:

| Field | Options | Description |
|---|---|---|
| **prompt** | free text | The theme or concept you want to build around |
| **difficulty** | beginner / intermediate / advanced / expert | Target skill level |
| **domain** | web / mobile / cli / data / game / hardware / ai-ml / open | Project category |
| **time_budget** | weekend / 1-week / 1-month / 3-months / ongoing | Available time |
| **team_size** | solo / pair / small-team / large-team | Who's building it |
| **tech_stack** | free text | Preferred languages/frameworks (blank = any) |
| **novelty** | practical / creative / learning | Project focus |

---

## Scout for Inspiration

Find trending ideas from the web, then generate based on them:

```bash
# List trending items from default sources
lightbulb scout

# Generate ideas inspired by what's trending right now
lightbulb scout --mode generate -p "something with real-time data"

# Create something genuinely new (not a copy of existing trends)
lightbulb scout --mode generate --approach fresh -p "developer tooling"

# Take a trending idea and propose alterations/improvements
lightbulb scout --mode generate --approach remix

# Use specific sources
lightbulb scout --sources reddit-sideproject,hackernews,llm-brainstorm
```

**Sources available:**

| Source | Type | Requires |
|---|---|---|
| `reddit-sideproject` / `reddit-webdev` / `reddit-projectideas` | Reddit JSON API | nothing |
| `hackernews` | HN Algolia API | nothing |
| `llm-brainstorm` | Ask Ollama directly | nothing |
| `github-trending` / `product-hunt` / `indie-hackers` | Browser-rendered | [lightpanda](https://github.com/lightpanda-io/browser/releases) |

The web UI has a collapsible **🔭 Scout for Inspiration** section with source checkboxes and an approach selector.

See [DOCS.md — Section 12 & 13](DOCS.md) for full details on lightpanda setup and configuration.

---

## Requirements

- Python 3.11+
- [Ollama](https://ollama.ai) running locally or on your network
- A model pulled in Ollama (e.g. `ollama pull llama3`)

### Python dependencies

```
click, fastapi, uvicorn, httpx, rich, pydantic, toml
```

---

## Development

```bash
git clone https://github.com/yourusername/light-bulb-maker
cd light-bulb-maker
pip install -e ".[dev]"   # or: pip install -e . && pip install pytest pytest-asyncio respx ruff

# Run tests
pytest

# Lint
ruff check src/ tests/

# Type check
mypy src/
```

---

## Session Storage

Sessions are stored as JSON files in `~/.local/share/lightbulb/history/`. Each file is named `{uuid}.json` and contains the full request, all generated ideas, and the raw LLM response. You can inspect them directly or export via the CLI.

---

## License

MIT — see [LICENSE](LICENSE).

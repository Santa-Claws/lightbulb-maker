# Light Bulb Maker — Full Documentation

## Table of Contents

1. [Installation](#1-installation)
2. [Configuration Reference](#2-configuration-reference)
3. [CLI Reference](#3-cli-reference)
4. [Web UI Guide](#4-web-ui-guide)
5. [Idea Generation Fields Explained](#5-idea-generation-fields-explained)
6. [How the AI Prompt Works](#6-how-the-ai-prompt-works)
7. [Ollama Setup](#7-ollama-setup)
8. [Session Storage Format](#8-session-storage-format)
9. [Development Guide](#9-development-guide)
10. [Architecture Overview](#10-architecture-overview)
11. [Contributing](#11-contributing)
12. [Scout / Inspire Feature](#12-scout--inspire-feature)
13. [Lightpanda Browser — Setup & Reference](#13-lightpanda-browser--setup--reference)

---

## 1. Installation

### From source (recommended)

```bash
git clone https://github.com/yourusername/light-bulb-maker
cd light-bulb-maker
pip install -e .
```

### With pipx (isolated environment)

```bash
pipx install git+https://github.com/yourusername/light-bulb-maker
```

### Verify installation

```bash
lightbulb --version
```

---

## 2. Configuration Reference

Light Bulb Maker uses a TOML config file. To generate a starter config:

```bash
lightbulb config init
```

This writes to `~/.config/lightbulb/config.toml` (or use `--dest PATH` for a custom location).

### Config resolution order

1. `--config PATH` CLI flag
2. `LIGHTBULB_CONFIG` environment variable
3. `~/.config/lightbulb/config.toml`
4. Built-in defaults (no file needed)

### `[ollama]`

| Key | Type | Default | Description |
|---|---|---|---|
| `host` | string | `"http://localhost:11434"` | Full base URL of your Ollama server |
| `model` | string | `"crow"` | Model name as known to Ollama (e.g. `"llama3"`, `"mistral"`) |
| `timeout` | integer | `120` | HTTP timeout in seconds. Increase for slow models or many ideas. |

### `[generation]`

These are the default values applied when the corresponding CLI flag is not provided.

| Key | Type | Default | Description |
|---|---|---|---|
| `default_difficulty` | string | `"intermediate"` | `beginner` / `intermediate` / `advanced` / `expert` |
| `default_domain` | string | `"open"` | `web` / `mobile` / `cli` / `data` / `game` / `hardware` / `ai-ml` / `open` |
| `default_time_budget` | string | `"1-week"` | `weekend` / `1-week` / `1-month` / `3-months` / `ongoing` |
| `default_team_size` | string | `"solo"` | `solo` / `pair` / `small-team` / `large-team` |
| `default_novelty` | string | `"practical"` | `practical` / `creative` / `learning` |
| `num_ideas` | integer | `3` | How many ideas to generate per request (1–10) |

### `[web]`

| Key | Type | Default | Description |
|---|---|---|---|
| `host` | string | `"127.0.0.1"` | Bind address for the web server. Use `"0.0.0.0"` to expose on the network. |
| `port` | integer | `7860` | Port for the web UI. |

### `[storage]`

| Key | Type | Default | Description |
|---|---|---|---|
| `history_enabled` | boolean | `true` | Whether to save sessions to disk. |
| `history_max_size` | integer | `500` | Maximum number of sessions to keep. Oldest are pruned automatically. |

---

## 3. CLI Reference

### `lightbulb generate`

The main command. Generates project ideas from a prompt.

```
lightbulb generate [OPTIONS]

Options:
  -p, --prompt TEXT          [required] Theme or concept for your ideas
  -d, --difficulty CHOICE    beginner|intermediate|advanced|expert
      --domain CHOICE        web|mobile|cli|data|game|hardware|ai-ml|open
      --time-budget CHOICE   weekend|1-week|1-month|3-months|ongoing
      --team-size CHOICE     solo|pair|small-team|large-team
      --tech-stack TEXT      Preferred languages/frameworks (blank = any)
      --novelty CHOICE       practical|creative|learning
  -n, --num-ideas INT        1–10 [default from config]
      --no-stream            Disable streaming output
  -o, --output PATH          Save session as .json or .md
      --format CHOICE        rich|plain|json [default: rich]
      --config PATH          Override config file path
  -V, --version              Show version and exit
  -h, --help                 Show help
```

#### Output formats

- **`rich`** (default): Renders markdown with panels, colours, and formatting via the `rich` library.
- **`plain`**: Plain text, suitable for piping or terminals without colour support.
- **`json`**: Outputs the full `IdeaSession` JSON object. Useful for scripting.

```bash
# Pipe JSON to jq
lightbulb generate -p "real-time chat app" --format json | jq '.ideas[].title'
```

#### Exporting sessions

The `--output` flag saves the session to a file. The format is determined by the file extension:

- `.json` → full session JSON
- anything else (`.md`, `.txt`, etc.) → Markdown

```bash
lightbulb generate -p "blockchain voting" -o session.md
lightbulb generate -p "blockchain voting" -o session.json
```

---

### `lightbulb serve`

Starts the web UI server.

```
lightbulb serve [OPTIONS]

Options:
  --host TEXT    Bind host [default from config]
  --port INT     Bind port [default from config]
  --reload       Enable uvicorn auto-reload (for development)
  --config PATH  Override config file
```

---

### `lightbulb history`

Manage saved sessions.

```bash
# List recent sessions (20 by default)
lightbulb history list
lightbulb history list --limit 50

# Display a session (partial ID supported, e.g. first 8 chars)
lightbulb history show abc12345
lightbulb history show abc12345 --format json

# Search sessions by prompt keyword
lightbulb history search "weather"

# Export a session to file
lightbulb history export abc12345 ./my-ideas.md

# Delete a session
lightbulb history delete abc12345

# Delete ALL sessions (prompts for confirmation)
lightbulb history clear
```

---

### `lightbulb config`

```bash
# Write a starter config.toml
lightbulb config init
lightbulb config init --dest ./local.toml   # custom path
lightbulb config init --force               # overwrite existing

# Print the fully resolved config
lightbulb config show
lightbulb config show --config ./local.toml
```

---

## 4. Web UI Guide

Start the server with `lightbulb serve`, then open `http://127.0.0.1:7860`.

### Layout

```
┌──────────────────────────────────────────┐
│  💡 Light Bulb Maker    ● crow·connected  │
├─────────────────┬────────────────────────┤
│  Prompt         │                        │
│  [____________] │  ## Idea 1: …          │
│  Difficulty [▼] │  Tagline: …            │
│  Domain     [▼] │  Description …         │
│  Time Budget[▼] │                        │
│  Team Size  [▼] │  Suggested Stack:      │
│  Tech Stack     │  [Python] [FastAPI]    │
│  [____________] │                        │
│  Novelty    [▼] │  ## Idea 2: …          │
│  # Ideas    [▼] │  …                     │
│                 │                        │
│  [✨ Generate]  │                        │
└─────────────────┴────────────────────────┘
```

### Status indicator

The top-right status indicator polls `/api/health` on page load. It shows:
- 🟢 green — Ollama is reachable and model is loaded
- 🔴 red — Ollama is unreachable

### Streaming output

While generating, raw token output streams into the output panel in real time. Once generation is complete, the raw text is replaced by structured idea cards rendered from the parsed session.

### Error handling

If Ollama is unreachable or the request fails, a red error banner appears at the top of the output panel with the error message.

---

## 5. Idea Generation Fields Explained

### Prompt
The core input. Be as specific or as vague as you like. The more context you give, the more targeted the ideas. Examples:
- `"an app for tracking my houseplants"`
- `"something that helps remote teams stay connected"`
- `"a CLI tool for developers"`

### Difficulty
Sets the expected technical complexity of the project:
- **beginner** — minimal dependencies, standard patterns, achievable in a first project
- **intermediate** — some complexity, real-world patterns, assumes basic proficiency
- **advanced** — sophisticated architecture, non-trivial algorithms, real product-quality thinking
- **expert** — cutting-edge techniques, requires deep expertise, production-scale concerns

### Domain
Constrains the type of project:
- **open** — no constraint, let the model decide
- **web** — browser-based applications
- **mobile** — iOS/Android/cross-platform apps
- **cli** — terminal/command-line tools
- **data** — data pipelines, analytics, dashboards
- **game** — games of any kind
- **hardware** — embedded systems, IoT, robotics
- **ai-ml** — machine learning, AI applications

### Time Budget
Scopes the project to a realistic time frame:
- **weekend** — ~10–20 hours of focused work
- **1-week** — ~40 hours
- **1-month** — a sprint-sized project
- **3-months** — a full quarter, suitable for a side project launch
- **ongoing** — no fixed end, suitable for open-source or continuous products

### Team Size
Affects architecture and feature scope suggestions:
- **solo** — one developer, simple tooling, no coordination overhead
- **pair** — two developers, light process
- **small-team** — 3–5 people, feature branches, some project management
- **large-team** — 6+, microservices-friendly, explicit API contracts

### Tech Stack
Optional free-text field. Leave blank for "any stack." Examples:
- `"Python, FastAPI, PostgreSQL"`
- `"TypeScript, React, Supabase"`
- `"Go, gRPC"`
- `"Rust"` — will constrain suggestions to Rust-friendly patterns

### Novelty
Sets the project's purpose and tone:
- **practical** — solves a real, recurring problem; emphasises utility and adoption
- **creative** — experimental, fun, or artistically interesting; pushes boundaries
- **learning** — pedagogically structured; great for skill-building projects or tutorials

---

## 6. How the AI Prompt Works

Light Bulb Maker sends two messages to the Ollama `/api/chat` endpoint:

### System message
Establishes the model's persona as a "creative software project mentor" and specifies the exact output format each idea must follow:

```
## Idea [N]: {title}
**Tagline:** ...
**Description:** ...
**Key Features:** ...
**Suggested Stack:** ...
**Stretch Goals:** ...
**Estimated Effort:** ...
```

### User message
Assembled from all `IdeaRequest` fields:
```
Generate 3 project idea(s) with these constraints:

Theme / Prompt:  an app for tracking houseplants
Difficulty:      intermediate
Domain:          web
Time Budget:     1-week
Team Size:       solo
Tech Stack:      Python, FastAPI
Focus:           practical (solves a real-world problem)
```

### Output parsing
The raw LLM output is stored verbatim in `IdeaSession.raw_response`. A regex-based parser (`lightbulb/prompt.py: parse_ideas()`) splits on `## Idea [N]:` headers and extracts each section into a `GeneratedIdea` object. The parser is tolerant of minor formatting variations.

---

## 7. Ollama Setup

### Install Ollama

```bash
# macOS / Linux
curl -fsSL https://ollama.ai/install.sh | sh

# Or download from https://ollama.ai/download
```

### Pull a model

```bash
ollama pull llama3          # Meta Llama 3 8B
ollama pull mistral         # Mistral 7B
ollama pull gemma2          # Google Gemma 2 9B
ollama pull qwen2.5:7b      # Alibaba Qwen 2.5
```

Update `model` in your config to match the pulled model name.

### Run Ollama on a separate machine

If Ollama runs on another host (e.g. `192.168.254.84`):

```bash
# On the Ollama host — expose on all interfaces
OLLAMA_HOST=0.0.0.0 ollama serve
```

Then set `host = "http://192.168.254.84:11434"` in your config.

---

## 8. Session Storage Format

Sessions are saved to `~/.local/share/lightbulb/history/{uuid}.json`.

### Schema

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "created_at": "2026-03-30T21:00:00",
  "request": {
    "prompt": "a maps app for hikers",
    "difficulty": "intermediate",
    "domain": "web",
    "time_budget": "1-week",
    "team_size": "solo",
    "tech_stack": "",
    "novelty": "practical",
    "num_ideas": 3
  },
  "ideas": [
    {
      "title": "Trail Tracker",
      "tagline": "Log and share your hiking adventures.",
      "description": "...",
      "key_features": ["GPS logging", "Photo upload"],
      "suggested_stack": ["React", "Node.js", "PostgreSQL"],
      "stretch_goals": ["Social sharing"],
      "estimated_effort": "~30 hours over 1 week"
    }
  ],
  "raw_response": "## Idea [1]: Trail Tracker\n..."
}
```

You can inspect any session with:
```bash
cat ~/.local/share/lightbulb/history/<uuid>.json | jq .
```

---

## 9. Development Guide

### Setup

```bash
git clone https://github.com/yourusername/light-bulb-maker
cd light-bulb-maker
python -m venv .venv
source .venv/bin/activate
pip install -e .
pip install pytest pytest-asyncio respx ruff mypy
```

### Running tests

```bash
pytest                     # all tests
pytest tests/test_prompt.py  # single file
pytest -v                  # verbose
```

Tests use `respx` to mock `httpx` HTTP calls — no live Ollama required.

### Linting

```bash
ruff check src/ tests/
ruff format src/ tests/
```

### Type checking

```bash
mypy src/
```

### Project layout

```
src/lightbulb/
├── __init__.py       # version
├── __main__.py       # python -m lightbulb
├── cli.py            # click CLI (generate, serve, history, config)
├── config.py         # TOML loading → Pydantic AppConfig
├── models.py         # IdeaRequest, GeneratedIdea, IdeaSession, etc.
├── ollama.py         # sync + async Ollama HTTP clients
├── prompt.py         # prompt builder + output parser
├── storage.py        # file-per-session JSON history
└── web/
    ├── app.py        # FastAPI factory
    ├── routes.py     # /api/generate, /api/history, /health
    └── static/
        └── index.html  # single-file SPA
```

---

## 10. Architecture Overview

```
CLI (click)
  └── OllamaClient (sync httpx)
        └── /api/chat (NDJSON stream)
        └── Session → storage.py → ~/.local/share/lightbulb/history/

Web UI (browser)
  └── fetch POST /api/generate → ReadableStream (SSE)
        └── FastAPI routes.py
              └── AsyncOllamaClient (async httpx)
                    └── /api/chat (NDJSON stream)
              └── Session → storage.py

Config (TOML)
  └── ~/.config/lightbulb/config.toml → AppConfig (Pydantic)
```

Key design choices:
- **`/api/chat` over `/api/generate`**: system prompts are first-class, giving better structured output
- **NDJSON streaming + SSE**: stateless, HTTP/1.1-compatible, no WebSocket complexity
- **File-per-session JSON**: no database dependency, human-readable, trivially portable
- **Single `index.html`**: zero build tooling, copy-pasteable, easy to inspect

---

## 11. Contributing

1. Fork the repo and create a feature branch
2. Install dev dependencies: `pip install -e . && pip install pytest pytest-asyncio respx ruff`
3. Write tests for new behaviour
4. Ensure `pytest`, `ruff check`, and `mypy src/` all pass
5. Open a pull request with a clear description

Please open an issue before starting large changes to discuss the approach.

---

---

## 12. Scout / Inspire Feature

The scout feature scrapes the internet for trending project ideas and optionally feeds them as context to the LLM, so your generated ideas are grounded in what the developer community is actually building right now.

### How it works

1. **Scout** — fetch trending items from one or more sources (Reddit, HN, GitHub, etc.)
2. **Format** — combine results into an inspiration block with approach-specific framing
3. **Generate** — append the block to the LLM's user prompt so ideas reflect current trends

The `inspiration_context` field is stored in the saved `IdeaSession`, so you can always see what trends influenced a generation.

### Sources

#### JSON-API sources (no lightpanda required)

| Source | Description | API endpoint |
|---|---|---|
| `reddit-sideproject` | Hot posts from r/SideProject — developers sharing what they built | `reddit.com/r/SideProject/hot.json` |
| `reddit-webdev` | Hot posts from r/webdev — web development trends | `reddit.com/r/webdev/hot.json` |
| `reddit-projectideas` | r/projectideas posts | `reddit.com/r/projectideas/hot.json` |
| `reddit-learnprogramming` | r/learnprogramming — project-related posts | Search API with `q=project` |
| `hackernews` | "Show HN" posts — developers demoing their builds | HN Algolia API `tags=show_hn` |
| `llm-brainstorm` | Ask the local Ollama model to brainstorm trending ideas | Local Ollama (no web request) |

#### Browser-rendered sources (require lightpanda)

| Source | Description | URL |
|---|---|---|
| `github-trending` | Top trending repositories this week | `github.com/trending?since=weekly` |
| `product-hunt` | Today's top launched products | `producthunt.com` |
| `indie-hackers` | Recent indie maker products | `indiehackers.com/products` |

### Approach options

The `--approach` flag (CLI) or approach selector (web UI) controls how scraped results are framed in the prompt:

| Approach | Behaviour |
|---|---|
| `inspired` *(default)* | Scraped items are loose context — adapt, combine, or go in a different direction |
| `fresh` | The LLM is told to create something GENUINELY NEW that stands apart from existing trends |
| `remix` | The LLM takes one or two trending ideas and proposes meaningful alterations or improvements |

### CLI usage

```bash
# List trending items from default sources
lightbulb scout

# List from specific sources
lightbulb scout --sources reddit-sideproject,hackernews,llm-brainstorm

# Generate ideas inspired by what's trending
lightbulb scout --mode generate -p "something with real-time data"

# Generate something genuinely new (not copying trends)
lightbulb scout --mode generate --approach fresh -p "developer tooling"

# Take a trending idea and remix it
lightbulb scout --mode generate --approach remix -p "open source SaaS"

# Output as JSON
lightbulb scout --format json | jq '.[] | .title'
```

### Web UI usage

1. Click **🔭 Scout for Inspiration** in the form panel to expand the scout section
2. Check the sources you want to scrape
3. Select an approach (Inspired / Fresh / Remix)
4. Click **🔍 Get Inspiration** — results appear as a scrollable list
5. A green badge confirms the inspiration was loaded
6. Click **✨ Generate Ideas** as normal — the inspiration context is automatically included

The scout results are stored in JS state and sent with the generate request via the `inspiration_context` field on `IdeaRequest`.

### Configuration (`[scout]` section)

```toml
[scout]
enabled           = true
lightpanda_binary = "lightpanda"          # path or name on PATH
default_sources   = ["reddit-sideproject", "hackernews", "github-trending"]
per_source_limit  = 10                    # max results per source
request_timeout   = 10                    # HTTP timeout (seconds)
default_approach  = "inspired"
```

---

## 13. Lightpanda Browser — Setup & Reference

[Lightpanda](https://lightpanda.io) is an open-source headless browser written in Zig. It is **11× faster** than Chrome headless and uses **9× less memory**, making it ideal for scraping JavaScript-rendered pages at scale. Light Bulb Maker uses it to fetch GitHub Trending, Product Hunt, and Indie Hackers — all SPA-heavy sites that don't serve useful content in plain HTML.

### Why lightpanda instead of a plain HTTP request?

Sites like GitHub Trending load their repository list via JavaScript after the initial page load. A standard `httpx.get()` call returns the page shell with no repo data. Lightpanda executes the full JavaScript runtime, waits for the DOM to settle, then returns the rendered HTML — the same content you'd see in a real browser.

### Installation

**Linux x86_64:**
```bash
curl -L -o lightpanda \
  https://github.com/lightpanda-io/browser/releases/download/nightly/lightpanda-x86_64-linux
chmod +x lightpanda
sudo mv lightpanda /usr/local/bin/
```

**macOS Apple Silicon (arm64):**
```bash
curl -L -o lightpanda \
  https://github.com/lightpanda-io/browser/releases/download/nightly/lightpanda-aarch64-macos
chmod +x lightpanda
sudo mv lightpanda /usr/local/bin/
```

**Docker:**
```bash
docker run -d --name lightpanda -p 9222:9222 lightpanda/browser:nightly
```

**Verify installation:**
```bash
lightpanda --version
```

### How Light Bulb Maker uses lightpanda

Light Bulb Maker uses lightpanda in **fetch mode** (one subprocess call per URL):

```
lightpanda fetch --dump <url>
```

The `--dump` flag prints the fully-rendered HTML to stdout and exits. This is the simplest integration — no persistent server process, no teardown, and easily mockable in tests.

Internally (`scout.py: _fetch_with_lightpanda`):

```python
result = subprocess.run(
    [binary, "fetch", "--dump", url],
    capture_output=True,
    text=True,
    timeout=config.request_timeout,
)
```

The returned HTML is then parsed with BeautifulSoup4.

### Configuration

Set the binary path in `config.toml`:

```toml
[scout]
lightpanda_binary = "lightpanda"              # uses PATH
# lightpanda_binary = "/home/user/bin/lightpanda"  # absolute path
```

### Graceful degradation

If the lightpanda binary is not found, Light Bulb Maker:
1. Logs a warning naming which browser sources are being skipped
2. Continues with all JSON-API sources (Reddit, HN, llm-brainstorm) — no crash
3. Returns partial results from available sources

You will see a warning like:
```
WARNING: lightpanda binary not found at 'lightpanda' — skipping browser-rendered
sources: github-trending, product-hunt, indie-hackers.
See config.example.toml or DOCS.md for installation instructions.
```

### Lightpanda serve mode (advanced — not used by default)

Lightpanda also supports a **CDP server mode** for persistent browser automation:

```bash
lightpanda serve --host 127.0.0.1 --port 9222
```

This starts a Chrome DevTools Protocol (CDP) server. You can then connect using Playwright for Python:

```python
from playwright.async_api import async_playwright

async with async_playwright() as p:
    browser = await p.chromium.connect_over_cdp("ws://127.0.0.1:9222")
    page = await browser.new_page()
    await page.goto("https://github.com/trending")
    html = await page.content()
    await browser.close()
```

Serve mode is faster when scraping many pages in one session (avoids binary startup overhead per URL). Light Bulb Maker currently uses fetch mode for simplicity. If you need to scrape large numbers of pages, serve mode + Playwright is the recommended upgrade path.

### Resources

- **GitHub**: [github.com/lightpanda-io/browser](https://github.com/lightpanda-io/browser)
- **Website**: [lightpanda.io](https://lightpanda.io)
- **Docs**: [lightpanda.io/docs](https://lightpanda.io/docs)
- **Releases**: [github.com/lightpanda-io/browser/releases](https://github.com/lightpanda-io/browser/releases)
- **Docker Hub**: [hub.docker.com/r/lightpanda/browser](https://hub.docker.com/r/lightpanda/browser)

---

*Light Bulb Maker is MIT licensed. See [LICENSE](LICENSE) for details.*

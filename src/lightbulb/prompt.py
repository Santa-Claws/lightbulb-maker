"""Prompt construction and LLM output parsing for Light Bulb Maker."""

from __future__ import annotations

import re

from lightbulb.models import GeneratedIdea, IdeaRequest

SYSTEM_PROMPT = """\
You are a creative software project mentor. Your role is to generate \
well-scoped, inspiring project ideas tailored to the user's constraints.

For EACH idea, output EXACTLY this structure (no extra text before or after):

## Idea [N]: {title}
**Tagline:** {one sentence hook}
**Description:** {2-3 paragraphs explaining the concept}
**Key Features:**
- {feature 1}
- {feature 2}
- {feature 3}
- {feature 4}
**Suggested Stack:** {comma-separated technologies}
**Stretch Goals:**
- {stretch goal 1}
- {stretch goal 2}
**Estimated Effort:** {e.g. "~20 hours over a weekend"}

Do not add any preamble, postamble, or commentary outside these sections. \
Replace [N] with the idea number starting from 1.\
"""


def build_user_prompt(req: IdeaRequest) -> str:
    """Assemble the user-facing prompt from an IdeaRequest."""
    tech = req.tech_stack.strip() or "any"
    novelty_desc = {
        "practical": "practical (solves a real-world problem)",
        "creative": "creative (experimental or fun)",
        "learning": "learning (pedagogical, skill-building focus)",
    }.get(req.novelty.value, req.novelty.value)

    lines = [
        f"Generate {req.num_ideas} project idea(s) with these constraints:",
        "",
        f"Theme / Prompt:  {req.prompt}",
        f"Difficulty:      {req.difficulty.value}",
        f"Domain:          {req.domain.value}",
        f"Time Budget:     {req.time_budget.value}",
        f"Team Size:       {req.team_size.value}",
        f"Tech Stack:      {tech}",
        f"Focus:           {novelty_desc}",
    ]

    if req.inspiration_context.strip():
        lines += [
            "",
            "--- Trending Inspiration ---",
            req.inspiration_context.strip(),
            "---",
        ]

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Output parser
# ---------------------------------------------------------------------------

_IDEA_HEADER_RE = re.compile(r"##\s+Idea\s+\[?\d+\]?:\s*(.+)", re.IGNORECASE)
_TAGLINE_RE = re.compile(r"\*\*Tagline:\*\*\s*(.+)", re.IGNORECASE)
_EFFORT_RE = re.compile(r"\*\*Estimated Effort:\*\*\s*(.+)", re.IGNORECASE)
_SECTION_RE = re.compile(
    r"\*\*(Description|Key Features|Suggested Stack|Stretch Goals):\*\*",
    re.IGNORECASE,
)


def _parse_bullet_list(text: str) -> list[str]:
    """Extract bullet points from a block of text."""
    items = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("- "):
            items.append(line[2:].strip())
        elif line.startswith("* "):
            items.append(line[2:].strip())
    return items


def _parse_comma_list(text: str) -> list[str]:
    """Split a comma/bullet list into individual items."""
    # First try bullets
    bullets = _parse_bullet_list(text)
    if bullets:
        return bullets
    # Fall back to comma-separated
    return [item.strip() for item in text.split(",") if item.strip()]


def parse_ideas(raw: str) -> list[GeneratedIdea]:
    """Parse raw LLM output into a list of GeneratedIdea objects.

    Tolerant of minor formatting variations — splits on '## Idea' headers.
    Returns an empty list if parsing fails completely.
    """
    # Split raw output into per-idea blocks
    blocks = re.split(r"(?=##\s+Idea\s+)", raw.strip())
    ideas: list[GeneratedIdea] = []

    for block in blocks:
        block = block.strip()
        if not block:
            continue

        header_match = _IDEA_HEADER_RE.match(block)
        if not header_match:
            continue

        title = header_match.group(1).strip()

        tagline = ""
        description = ""
        key_features: list[str] = []
        suggested_stack: list[str] = []
        stretch_goals: list[str] = []
        estimated_effort = ""

        tagline_match = _TAGLINE_RE.search(block)
        if tagline_match:
            tagline = tagline_match.group(1).strip()

        effort_match = _EFFORT_RE.search(block)
        if effort_match:
            estimated_effort = effort_match.group(1).strip()

        # Split block into labelled sections
        current_section: str | None = None
        section_lines: list[str] = []

        def _flush_section(name: str | None, lines: list[str]) -> None:
            nonlocal description, key_features, suggested_stack, stretch_goals
            if not name:
                return
            content = "\n".join(lines).strip()
            nl = name.lower()
            if "description" in nl:
                description = content
            elif "key features" in nl:
                key_features = _parse_bullet_list(content)
            elif "suggested stack" in nl:
                suggested_stack = _parse_comma_list(content)
            elif "stretch goals" in nl:
                stretch_goals = _parse_bullet_list(content)

        for line in block.splitlines():
            section_match = _SECTION_RE.search(line)
            if section_match:
                _flush_section(current_section, section_lines)
                current_section = section_match.group(1)
                # Capture any inline value on the same line as the header
                inline = line[section_match.end():].lstrip(": ").strip()
                section_lines = [inline] if inline else []
            elif _IDEA_HEADER_RE.match(line) or _TAGLINE_RE.match(line) or _EFFORT_RE.match(line):
                _flush_section(current_section, section_lines)
                current_section = None
                section_lines = []
            else:
                section_lines.append(line)

        _flush_section(current_section, section_lines)

        ideas.append(
            GeneratedIdea(
                title=title,
                tagline=tagline,
                description=description,
                key_features=key_features or ["(see description)"],
                suggested_stack=suggested_stack,
                stretch_goals=stretch_goals,
                estimated_effort=estimated_effort,
            )
        )

    return ideas

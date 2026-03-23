"""Deterministic story parser — extracts user stories from raw text using
regex patterns only.  No LLM calls.

Handles common formats:
- "As a [role], I want [goal], So that [benefit]"
- Story IDs like US-001, US-1, STORY-1, #1, etc.
- Acceptance criteria: "Given/When/Then", bullet lists, numbered items
- Stories separated by blank lines, headings, or numbered lists
"""

import re
from typing import Optional

# ── Story pattern matching ──────────────────────────────────────

# "As a …, I want …, So that …" — captures role, goal, benefit
_AS_A_RE = re.compile(
    r"[Aa]s\s+(?:a|an)\s+(?P<role>.+?)"
    r",?\s+I\s+want\s+(?P<goal>.+?)"
    r"(?:,?\s+[Ss]o\s+that\s+(?P<benefit>.+?))?$",
    re.MULTILINE | re.DOTALL,
)

# Story IDs: US-001, US_1, STORY-1, #1, ID: US-001, etc.
_STORY_ID_RE = re.compile(
    r"(?:(?:US|User[\s_-]?Story|STORY|REQ)[\s_-]*(\d+))",
    re.IGNORECASE,
)

# Section heading that indicates a new story
_HEADING_RE = re.compile(
    r"^(?:#{1,4}\s+|(?:User\s+)?Story\s*[\d#:]+|US[-_]?\d+)",
    re.IGNORECASE | re.MULTILINE,
)

# Acceptance criteria markers
_AC_HEADER_RE = re.compile(
    r"(?:acceptance\s+criteria|AC|criteria)\s*:?\s*$",
    re.IGNORECASE | re.MULTILINE,
)

_GWT_RE = re.compile(
    r"^\s*[-*•]?\s*(?:Given|When|Then|And|But)\b.+",
    re.IGNORECASE | re.MULTILINE,
)

_BULLET_RE = re.compile(r"^\s*[-*•]\s+(.+)", re.MULTILINE)
_NUMBERED_RE = re.compile(r"^\s*\d+[.)]\s+(.+)", re.MULTILINE)


def _extract_story_id(block: str, index: int) -> str:
    """Extract or generate a story ID from a text block."""
    m = _STORY_ID_RE.search(block)
    if m:
        num = m.group(1)
        return f"US-{num.zfill(3)}"
    return f"US-{str(index + 1).zfill(3)}"


def _extract_acceptance_criteria(block: str) -> list[str]:
    """Extract acceptance criteria from a story block."""
    criteria = []

    # Look for Given/When/Then chains
    gwt_matches = _GWT_RE.findall(block)
    if gwt_matches:
        # Group consecutive GWT lines into single criteria
        current = []
        for line in gwt_matches:
            line = line.strip().lstrip("-*• ")
            if line.lower().startswith(("given", "when")) and current:
                criteria.append(" ".join(current))
                current = [line]
            elif line.lower().startswith("then") and current:
                current.append(line)
                criteria.append(" ".join(current))
                current = []
            else:
                current.append(line)
        if current:
            criteria.append(" ".join(current))

    if criteria:
        return criteria

    # Fall back to bullet/numbered items after "Acceptance Criteria" header
    ac_match = _AC_HEADER_RE.search(block)
    if ac_match:
        after_header = block[ac_match.end():]
        bullets = _BULLET_RE.findall(after_header) or _NUMBERED_RE.findall(after_header)
        if bullets:
            return [b.strip() for b in bullets if b.strip()]

    return criteria


def _parse_as_a_story(block: str, index: int) -> Optional[dict]:
    """Try to parse a block as a single user story."""
    m = _AS_A_RE.search(block)
    if not m:
        return None

    role = m.group("role").strip().rstrip(",.")
    goal = m.group("goal").strip().rstrip(",.")
    benefit = (m.group("benefit") or "").strip().rstrip(",.")

    description = f"As a {role}, I want {goal}"
    if benefit:
        description += f", So that {benefit}"

    return {
        "story_id": _extract_story_id(block, index),
        "title": goal[:80] if goal else f"Story {index + 1}",
        "description": description,
        "acceptance_criteria": _extract_acceptance_criteria(block),
    }


def _split_into_blocks(text: str) -> list[str]:
    """Split text into candidate story blocks.

    Strategy: split at story boundaries (story IDs, headings, or "As a"
    patterns) rather than at blank lines, so acceptance criteria stay
    attached to their parent story.
    """
    # Try splitting by story-ID headings first
    parts = re.split(
        r"(?=\b(?:US|User[\s_-]?Story|STORY)[\s_-]*\d+\b)",
        text,
        flags=re.IGNORECASE,
    )
    blocks = [p.strip() for p in parts if p.strip()]

    if len(blocks) > 1:
        return blocks

    # Try splitting by markdown headings
    parts = re.split(r"(?=^#{1,4}\s+)", text, flags=re.MULTILINE)
    blocks = [p.strip() for p in parts if p.strip()]
    if len(blocks) > 1:
        return blocks

    # Try splitting at each "As a/an" boundary (keeps AC with its story)
    parts = re.split(r"(?=\bAs\s+(?:a|an)\s+)", text, flags=re.IGNORECASE)
    blocks = [p.strip() for p in parts if p.strip()]
    if len(blocks) > 1:
        return blocks

    # Try splitting by numbered list items (1. 2. 3.)
    parts = re.split(r"(?=^\d+[.)]\s+)", text, flags=re.MULTILINE)
    blocks = [p.strip() for p in parts if p.strip()]
    if len(blocks) > 1:
        return blocks

    return [text]


def parse_user_stories(text: str) -> list[dict]:
    """Parse user stories from raw text deterministically (no LLM).

    Returns a list of story dicts with keys:
      story_id, title, description, acceptance_criteria
    """
    if not text or not text.strip():
        return []

    blocks = _split_into_blocks(text)
    stories = []

    for i, block in enumerate(blocks):
        story = _parse_as_a_story(block, len(stories))
        if story:
            stories.append(story)

    # If regex found nothing, wrap the entire text as a single story
    if not stories:
        stories.append({
            "story_id": "US-001",
            "title": "Imported story",
            "description": text.strip()[:500],
            "acceptance_criteria": _extract_acceptance_criteria(text),
        })

    return stories


def is_user_story_document(text: str) -> bool:
    """Fast heuristic: does this text look like a user-story document?

    Returns True if the text contains multiple "As a … I want …" patterns
    or explicit story IDs.
    """
    as_a_count = len(re.findall(r"\bAs\s+(?:a|an)\s+", text, re.IGNORECASE))
    i_want_count = len(re.findall(r"\bI\s+want\b", text, re.IGNORECASE))
    story_id_count = len(_STORY_ID_RE.findall(text))
    ac_count = len(re.findall(r"\b(?:acceptance\s+criteria|given\s+.+when\s+.+then)\b", text, re.IGNORECASE))

    # Strong signal: multiple "As a" patterns
    if as_a_count >= 2 and i_want_count >= 2:
        return True

    # Medium signal: story IDs + at least one "As a"
    if story_id_count >= 2 and as_a_count >= 1:
        return True

    # Weak but sufficient: single story with acceptance criteria
    if as_a_count >= 1 and ac_count >= 1:
        return True

    return False

"""Strip thinking/scratchpad tags from LLM responses."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


# ---------------------------------------------------------------------------
# Strip result
# ---------------------------------------------------------------------------

@dataclass
class StripResult:
    """Result of stripping thinking tags from text.

    Attributes:
        text: the output text with thinking blocks removed.
        thoughts: list of extracted thinking block contents (in order).
        stripped_count: number of thinking blocks removed.
    """

    text: str
    thoughts: list[str]
    stripped_count: int

    @property
    def had_thoughts(self) -> bool:
        """True if any thinking blocks were found."""
        return self.stripped_count > 0


# ---------------------------------------------------------------------------
# Core strip function
# ---------------------------------------------------------------------------

# Tags we recognize (case-insensitive, extensible)
_DEFAULT_TAGS = ("thinking", "think", "scratchpad", "reasoning", "thought")


def strip_thoughts(
    text: str,
    *,
    tags: tuple[str, ...] | list[str] = _DEFAULT_TAGS,
    keep_whitespace: bool = False,
) -> StripResult:
    """Remove thinking/scratchpad block tags from LLM response text.

    Handles:
    - ``<thinking>...</thinking>``
    - ``<think>...</think>``
    - ``<scratchpad>...</scratchpad>``
    - ``<reasoning>...</reasoning>``
    - ``<thought>...</thought>``

    Nested and malformed tags (unclosed, interleaved) are handled gracefully —
    we use a greedy regex that captures the innermost match and cleans up.

    Args:
        text: the raw LLM response text.
        tags: tuple of tag names to strip. Default covers common thinking tags.
        keep_whitespace: if False (default), collapse multiple blank lines left
            behind by stripping into a single blank line.

    Returns:
        StripResult with cleaned text, extracted thoughts, and count.
    """
    thoughts: list[str] = []
    result = text
    total_removed = 0

    for tag in tags:
        pattern = re.compile(
            rf"<{re.escape(tag)}>(.*?)</{re.escape(tag)}>",
            re.DOTALL | re.IGNORECASE,
        )
        while True:
            match = pattern.search(result)
            if not match:
                break
            thoughts.append(match.group(1))
            result = result[: match.start()] + result[match.end() :]
            total_removed += 1

    if not keep_whitespace:
        # Collapse 3+ consecutive newlines to 2
        result = re.sub(r"\n{3,}", "\n\n", result)
        result = result.strip()

    return StripResult(
        text=result,
        thoughts=thoughts,
        stripped_count=total_removed,
    )


# ---------------------------------------------------------------------------
# Strip from Anthropic content blocks
# ---------------------------------------------------------------------------

def strip_thoughts_from_blocks(
    content: list[dict[str, Any]],
    *,
    tags: tuple[str, ...] | list[str] = _DEFAULT_TAGS,
    keep_whitespace: bool = False,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Strip thinking tags from Anthropic-style content blocks.

    For each ``{"type": "text", "text": "..."}`` block, strip thinking tags
    from the ``text`` field. Blocks of type ``"thinking"`` are removed entirely
    (Anthropic's native thinking block type).

    Args:
        content: list of Anthropic content block dicts.
        tags: tag names to strip from text blocks.
        keep_whitespace: passed through to strip_thoughts.

    Returns:
        Tuple of (cleaned_blocks, all_extracted_thoughts).
    """
    cleaned: list[dict[str, Any]] = []
    all_thoughts: list[str] = []

    for block in content:
        if not isinstance(block, dict):
            cleaned.append(block)
            continue
        block_type = block.get("type", "")
        # Native Anthropic thinking blocks — drop entirely, capture content
        if block_type == "thinking":
            thinking_text = block.get("thinking", block.get("text", ""))
            if thinking_text:
                all_thoughts.append(str(thinking_text))
            continue
        # Text blocks — strip inline tags
        if block_type == "text":
            text = block.get("text", "")
            result = strip_thoughts(text, tags=tags, keep_whitespace=keep_whitespace)
            all_thoughts.extend(result.thoughts)
            new_block = {**block, "text": result.text}
            cleaned.append(new_block)
        else:
            cleaned.append(block)

    return cleaned, all_thoughts


# ---------------------------------------------------------------------------
# Convenience: extract just the visible text
# ---------------------------------------------------------------------------

def visible_text(text: str, **kwargs: Any) -> str:
    """Return the text with all thinking blocks removed."""
    return strip_thoughts(text, **kwargs).text

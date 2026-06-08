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


def _strip_one_tag(tag: str, text: str) -> tuple[str, list[str], int]:
    """Strip every block of a single ``tag`` from ``text``.

    Unlike a naive ``<tag>(.*?)</tag>`` regex, this is *nesting aware*: when the
    same tag is nested (``<t>outer <t>inner</t> more</t>``) the entire outer
    block is removed and captured as one thought, rather than matching the first
    inner closing tag and leaving a dangling ``</t>`` behind.

    Unclosed (malformed) opening tags with no matching closer are left untouched
    so that stray ``<`` characters in normal prose are never silently deleted.

    Returns:
        A tuple of (cleaned_text, extracted_thoughts, blocks_removed).
    """
    open_re = re.compile(rf"<{re.escape(tag)}\s*>", re.IGNORECASE)
    close_re = re.compile(rf"</{re.escape(tag)}\s*>", re.IGNORECASE)

    out: list[str] = []
    thoughts: list[str] = []
    removed = 0
    pos = 0
    n = len(text)

    while pos < n:
        open_match = open_re.search(text, pos)
        if open_match is None:
            out.append(text[pos:])
            break

        # Emit everything before this opening tag verbatim.
        out.append(text[pos:open_match.start()])

        # Walk forward tracking nesting depth until the matching close tag.
        depth = 1
        content_start = open_match.end()
        cursor = content_start
        block_close_end: int | None = None
        while cursor < n:
            next_open = open_re.search(text, cursor)
            next_close = close_re.search(text, cursor)
            if next_close is None:
                # Unclosed block — bail out, keep the original text intact.
                break
            if next_open is not None and next_open.start() < next_close.start():
                depth += 1
                cursor = next_open.end()
                continue
            depth -= 1
            cursor = next_close.end()
            if depth == 0:
                block_close_end = cursor
                thoughts.append(text[content_start:next_close.start()])
                removed += 1
                break

        if block_close_end is None:
            # Malformed/unclosed: keep the opening tag and everything after as-is.
            out.append(text[open_match.start():])
            break

        pos = block_close_end

    return "".join(out), thoughts, removed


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

    Matching is case-insensitive and nesting aware: a thinking block that nests
    another block of the same tag is removed in its entirety, rather than
    stopping at the first inner closing tag. Unclosed (malformed) opening tags
    with no matching closer are left untouched so that stray ``<`` characters in
    ordinary prose are never deleted.

    Args:
        text: the raw LLM response text.
        tags: tuple of tag names to strip. Default covers common thinking tags.
        keep_whitespace: if False (default), tidy up the whitespace left behind
            by stripping: horizontal gaps where an inline block was removed are
            collapsed to a single space, three-or-more consecutive newlines are
            collapsed to a blank line, and leading/trailing whitespace is
            trimmed. If True, the text is returned with the blocks removed but
            no further whitespace normalisation.

    Returns:
        StripResult with cleaned text, extracted thoughts, and count.
    """
    thoughts: list[str] = []
    result = text
    total_removed = 0

    for tag in tags:
        result, tag_thoughts, removed = _strip_one_tag(tag, result)
        thoughts.extend(tag_thoughts)
        total_removed += removed

    if not keep_whitespace:
        # Collapse a horizontal gap left by an inline removal (e.g. spaces or
        # tabs on either side of where a block used to be) down to one space,
        # but never touch newlines here.
        result = re.sub(r"[ \t]{2,}", " ", result)
        # Collapse 3+ consecutive newlines to a single blank line.
        result = re.sub(r"\n{3,}", "\n\n", result)
        # Drop trailing horizontal whitespace at end of each line.
        result = re.sub(r"[ \t]+\n", "\n", result)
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

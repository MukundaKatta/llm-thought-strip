"""llm-thought-strip: strip thinking/scratchpad tags from LLM responses.

Public API:
    strip_thoughts(text, *, tags, keep_whitespace) -> StripResult
    strip_thoughts_from_blocks(content, ...) -> (blocks, thoughts)
    visible_text(text, ...) -> str
    StripResult   — text, thoughts, stripped_count, had_thoughts
"""

from .core import (
    StripResult,
    strip_thoughts,
    strip_thoughts_from_blocks,
    visible_text,
)

__all__ = [
    "strip_thoughts",
    "strip_thoughts_from_blocks",
    "visible_text",
    "StripResult",
]
__version__ = "0.1.0"

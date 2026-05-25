"""Tests for llm-thought-strip."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../src"))

from llm_thought_strip import (
    StripResult,
    strip_thoughts,
    strip_thoughts_from_blocks,
    visible_text,
)


# ---------------------------------------------------------------------------
# strip_thoughts — basic
# ---------------------------------------------------------------------------

def test_no_tags_unchanged():
    text = "Hello, world!"
    result = strip_thoughts(text)
    assert result.text == "Hello, world!"
    assert result.stripped_count == 0
    assert result.thoughts == []


def test_strips_thinking_tag():
    text = "<thinking>internal thought</thinking>The answer is 42."
    result = strip_thoughts(text)
    assert "thinking" not in result.text.lower()
    assert "internal thought" not in result.text
    assert "The answer is 42." in result.text


def test_extracted_thought_content():
    text = "<thinking>my reasoning</thinking>Done."
    result = strip_thoughts(text)
    assert result.thoughts == ["my reasoning"]


def test_stripped_count_one():
    text = "<thinking>x</thinking>y"
    result = strip_thoughts(text)
    assert result.stripped_count == 1


def test_had_thoughts_true():
    text = "<thinking>x</thinking>y"
    result = strip_thoughts(text)
    assert result.had_thoughts is True


def test_had_thoughts_false():
    result = strip_thoughts("plain text")
    assert result.had_thoughts is False


def test_strips_think_tag():
    text = "<think>reasoning</think>Result."
    result = strip_thoughts(text)
    assert "<think>" not in result.text
    assert "Result." in result.text


def test_strips_scratchpad_tag():
    text = "<scratchpad>notes</scratchpad>Answer."
    result = strip_thoughts(text)
    assert "<scratchpad>" not in result.text
    assert "Answer." in result.text


def test_strips_reasoning_tag():
    text = "<reasoning>step 1 step 2</reasoning>Final."
    result = strip_thoughts(text)
    assert "<reasoning>" not in result.text
    assert "Final." in result.text


def test_strips_thought_tag():
    text = "<thought>hmm</thought>Done."
    result = strip_thoughts(text)
    assert "<thought>" not in result.text


def test_case_insensitive():
    text = "<THINKING>caps thought</THINKING>Out."
    result = strip_thoughts(text)
    assert "caps thought" not in result.text
    assert "Out." in result.text


def test_multiline_thinking():
    text = "<thinking>\nline 1\nline 2\n</thinking>After."
    result = strip_thoughts(text)
    assert "line 1" not in result.text
    assert "After." in result.text


def test_multiple_thinking_blocks():
    text = "<thinking>a</thinking>mid<thinking>b</thinking>end"
    result = strip_thoughts(text)
    assert "a" not in result.text
    assert "b" not in result.text
    assert "mid" in result.text
    assert "end" in result.text
    assert result.stripped_count == 2
    assert set(result.thoughts) == {"a", "b"}


def test_multiple_blocks_order():
    text = "<thinking>first</thinking>x<thinking>second</thinking>y"
    result = strip_thoughts(text)
    assert result.thoughts[0] == "first"
    assert result.thoughts[1] == "second"


def test_thinking_at_end():
    text = "Answer: 42.<thinking>check: yes</thinking>"
    result = strip_thoughts(text)
    assert "Answer: 42." in result.text
    assert "check: yes" not in result.text


def test_no_double_blank_lines():
    text = "<thinking>thought</thinking>\n\n\n\nAfter paragraph."
    result = strip_thoughts(text)
    assert "\n\n\n" not in result.text


def test_keep_whitespace_false():
    text = "<thinking>t</thinking>\n\n\n\nText."
    result = strip_thoughts(text, keep_whitespace=False)
    assert "\n\n\n" not in result.text


def test_keep_whitespace_true():
    text = "<thinking>t</thinking>\n\n\n\nText."
    result = strip_thoughts(text, keep_whitespace=True)
    # whitespace not collapsed
    assert "\n\n\n" in result.text


def test_custom_tags():
    text = "<internal>private</internal>Public."
    result = strip_thoughts(text, tags=("internal",))
    assert "private" not in result.text
    assert "Public." in result.text


def test_custom_tags_default_not_stripped():
    text = "<thinking>x</thinking>Out."
    result = strip_thoughts(text, tags=("internal",))
    # thinking is not in custom tags
    assert "<thinking>x</thinking>" in result.text


# ---------------------------------------------------------------------------
# visible_text
# ---------------------------------------------------------------------------

def test_visible_text_strips():
    text = "<thinking>hidden</thinking>Visible."
    assert visible_text(text) == "Visible."


def test_visible_text_no_tags():
    assert visible_text("plain") == "plain"


# ---------------------------------------------------------------------------
# strip_thoughts_from_blocks
# ---------------------------------------------------------------------------

def test_blocks_text_block_stripped():
    blocks = [{"type": "text", "text": "<thinking>t</thinking>Answer."}]
    cleaned, thoughts = strip_thoughts_from_blocks(blocks)
    assert cleaned[0]["text"] == "Answer."
    assert "t" in thoughts


def test_blocks_native_thinking_removed():
    blocks = [
        {"type": "thinking", "thinking": "internal step"},
        {"type": "text", "text": "Final answer."},
    ]
    cleaned, thoughts = strip_thoughts_from_blocks(blocks)
    assert len(cleaned) == 1
    assert cleaned[0]["type"] == "text"
    assert "internal step" in thoughts


def test_blocks_native_thinking_text_field():
    blocks = [{"type": "thinking", "text": "thought content"}]
    cleaned, thoughts = strip_thoughts_from_blocks(blocks)
    assert len(cleaned) == 0
    assert "thought content" in thoughts


def test_blocks_non_text_blocks_passed_through():
    blocks = [
        {"type": "tool_use", "name": "search"},
        {"type": "image", "source": {"url": "http://..."}},
    ]
    cleaned, thoughts = strip_thoughts_from_blocks(blocks)
    assert cleaned == blocks
    assert thoughts == []


def test_blocks_empty():
    cleaned, thoughts = strip_thoughts_from_blocks([])
    assert cleaned == []
    assert thoughts == []


def test_blocks_mixed():
    blocks = [
        {"type": "thinking", "thinking": "native"},
        {"type": "text", "text": "<think>inline</think>Out."},
        {"type": "tool_use", "name": "calc"},
    ]
    cleaned, thoughts = strip_thoughts_from_blocks(blocks)
    assert len(cleaned) == 2
    assert cleaned[0]["type"] == "text"
    assert cleaned[0]["text"] == "Out."
    assert cleaned[1]["type"] == "tool_use"
    assert set(thoughts) == {"native", "inline"}


def test_blocks_preserves_other_fields():
    blocks = [{"type": "text", "text": "<thinking>t</thinking>A.", "extra": "val"}]
    cleaned, _ = strip_thoughts_from_blocks(blocks)
    assert cleaned[0]["extra"] == "val"

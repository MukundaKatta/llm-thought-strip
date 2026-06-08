"""Tests for llm-thought-strip.

Written with the standard-library :mod:`unittest` so the suite runs with no
third-party dependencies via::

    python3 -m unittest discover -s tests
"""

import os
import sys
import unittest

# Make the package importable from the source tree without installation.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from llm_thought_strip import (  # noqa: E402
    StripResult,
    strip_thoughts,
    strip_thoughts_from_blocks,
    visible_text,
)


class StripThoughtsBasicTests(unittest.TestCase):
    def test_no_tags_unchanged(self):
        result = strip_thoughts("Hello, world!")
        self.assertEqual(result.text, "Hello, world!")
        self.assertEqual(result.stripped_count, 0)
        self.assertEqual(result.thoughts, [])

    def test_returns_strip_result(self):
        self.assertIsInstance(strip_thoughts("x"), StripResult)

    def test_strips_thinking_tag(self):
        result = strip_thoughts("<thinking>internal thought</thinking>The answer is 42.")
        self.assertNotIn("thinking", result.text.lower())
        self.assertNotIn("internal thought", result.text)
        self.assertIn("The answer is 42.", result.text)

    def test_extracted_thought_content(self):
        result = strip_thoughts("<thinking>my reasoning</thinking>Done.")
        self.assertEqual(result.thoughts, ["my reasoning"])

    def test_stripped_count_one(self):
        self.assertEqual(strip_thoughts("<thinking>x</thinking>y").stripped_count, 1)

    def test_had_thoughts_true(self):
        self.assertTrue(strip_thoughts("<thinking>x</thinking>y").had_thoughts)

    def test_had_thoughts_false(self):
        self.assertFalse(strip_thoughts("plain text").had_thoughts)

    def test_strips_think_tag(self):
        result = strip_thoughts("<think>reasoning</think>Result.")
        self.assertNotIn("<think>", result.text)
        self.assertIn("Result.", result.text)

    def test_strips_scratchpad_tag(self):
        result = strip_thoughts("<scratchpad>notes</scratchpad>Answer.")
        self.assertNotIn("<scratchpad>", result.text)
        self.assertIn("Answer.", result.text)

    def test_strips_reasoning_tag(self):
        result = strip_thoughts("<reasoning>step 1 step 2</reasoning>Final.")
        self.assertNotIn("<reasoning>", result.text)
        self.assertIn("Final.", result.text)

    def test_strips_thought_tag(self):
        result = strip_thoughts("<thought>hmm</thought>Done.")
        self.assertNotIn("<thought>", result.text)

    def test_case_insensitive(self):
        result = strip_thoughts("<THINKING>caps thought</THINKING>Out.")
        self.assertNotIn("caps thought", result.text)
        self.assertIn("Out.", result.text)

    def test_mixed_case_open_and_close(self):
        result = strip_thoughts("<Thinking>x</THINKING>Out.")
        self.assertEqual(result.text, "Out.")
        self.assertEqual(result.stripped_count, 1)

    def test_multiline_thinking(self):
        result = strip_thoughts("<thinking>\nline 1\nline 2\n</thinking>After.")
        self.assertNotIn("line 1", result.text)
        self.assertIn("After.", result.text)


class StripThoughtsMultipleTests(unittest.TestCase):
    def test_multiple_thinking_blocks(self):
        result = strip_thoughts("<thinking>a</thinking>mid<thinking>b</thinking>end")
        self.assertNotIn(">a<", result.text)
        self.assertIn("mid", result.text)
        self.assertIn("end", result.text)
        self.assertEqual(result.stripped_count, 2)
        self.assertEqual(set(result.thoughts), {"a", "b"})

    def test_multiple_blocks_order(self):
        result = strip_thoughts("<thinking>first</thinking>x<thinking>second</thinking>y")
        self.assertEqual(result.thoughts[0], "first")
        self.assertEqual(result.thoughts[1], "second")

    def test_thinking_at_end(self):
        result = strip_thoughts("Answer: 42.<thinking>check: yes</thinking>")
        self.assertIn("Answer: 42.", result.text)
        self.assertNotIn("check: yes", result.text)

    def test_two_different_tags(self):
        result = strip_thoughts("<think>a</think>X<scratchpad>b</scratchpad>Y")
        self.assertEqual(result.text, "XY")
        self.assertEqual(result.stripped_count, 2)
        self.assertEqual(set(result.thoughts), {"a", "b"})


class NestedAndMalformedTests(unittest.TestCase):
    """Regression tests for nesting-aware stripping and malformed input."""

    def test_nested_same_tag_removed_entirely(self):
        result = strip_thoughts(
            "<thinking>outer <thinking>inner</thinking> more</thinking>Answer."
        )
        # The whole outer block must be gone — no dangling closing tag.
        self.assertEqual(result.text, "Answer.")
        self.assertNotIn("</thinking>", result.text)
        self.assertEqual(result.stripped_count, 1)

    def test_nested_thought_captures_full_inner(self):
        result = strip_thoughts(
            "<thinking>a <thinking>b</thinking> c</thinking>End."
        )
        self.assertEqual(result.thoughts, ["a <thinking>b</thinking> c"])

    def test_deeply_nested(self):
        text = "<think><think><think>deep</think></think></think>visible"
        result = strip_thoughts(text)
        self.assertEqual(result.text, "visible")
        self.assertEqual(result.stripped_count, 1)

    def test_unclosed_tag_left_untouched(self):
        result = strip_thoughts("<thinking>never closed, answer is here")
        self.assertEqual(result.text, "<thinking>never closed, answer is here")
        self.assertEqual(result.stripped_count, 0)

    def test_stray_close_tag_left_untouched(self):
        result = strip_thoughts("plain </thinking> text")
        self.assertEqual(result.text, "plain </thinking> text")
        self.assertEqual(result.stripped_count, 0)

    def test_closed_block_before_unclosed_one(self):
        result = strip_thoughts("<think>done</think>Visible<think>dangling")
        self.assertEqual(result.stripped_count, 1)
        self.assertIn("Visible", result.text)
        self.assertIn("<think>dangling", result.text)

    def test_tag_with_inner_whitespace(self):
        result = strip_thoughts("<thinking >x</thinking >Out.")
        self.assertEqual(result.text, "Out.")
        self.assertEqual(result.stripped_count, 1)


class WhitespaceTests(unittest.TestCase):
    def test_no_triple_blank_lines(self):
        result = strip_thoughts("<thinking>thought</thinking>\n\n\n\nAfter paragraph.")
        self.assertNotIn("\n\n\n", result.text)

    def test_keep_whitespace_false(self):
        result = strip_thoughts("<thinking>t</thinking>\n\n\n\nText.", keep_whitespace=False)
        self.assertNotIn("\n\n\n", result.text)

    def test_keep_whitespace_true(self):
        result = strip_thoughts("<thinking>t</thinking>\n\n\n\nText.", keep_whitespace=True)
        self.assertIn("\n\n\n", result.text)

    def test_inline_gap_collapsed(self):
        # Removing an inline block must not leave a double space behind.
        result = strip_thoughts("Before <thinking>x</thinking> After")
        self.assertEqual(result.text, "Before After")

    def test_keep_whitespace_preserves_inline_gap(self):
        result = strip_thoughts(
            "Before <thinking>x</thinking> After", keep_whitespace=True
        )
        self.assertEqual(result.text, "Before  After")


class CustomTagsTests(unittest.TestCase):
    def test_custom_tags(self):
        result = strip_thoughts("<internal>private</internal>Public.", tags=("internal",))
        self.assertNotIn("private", result.text)
        self.assertIn("Public.", result.text)

    def test_custom_tags_default_not_stripped(self):
        result = strip_thoughts("<thinking>x</thinking>Out.", tags=("internal",))
        self.assertIn("<thinking>x</thinking>", result.text)

    def test_custom_tags_accept_list(self):
        result = strip_thoughts("<a>1</a><b>2</b>tail", tags=["a", "b"])
        self.assertEqual(result.text, "tail")
        self.assertEqual(result.stripped_count, 2)


class VisibleTextTests(unittest.TestCase):
    def test_visible_text_strips(self):
        self.assertEqual(visible_text("<thinking>hidden</thinking>Visible."), "Visible.")

    def test_visible_text_no_tags(self):
        self.assertEqual(visible_text("plain"), "plain")

    def test_visible_text_passes_kwargs(self):
        out = visible_text("<thinking>t</thinking>\n\n\n\nX.", keep_whitespace=True)
        self.assertIn("\n\n\n", out)


class BlocksTests(unittest.TestCase):
    def test_blocks_text_block_stripped(self):
        blocks = [{"type": "text", "text": "<thinking>t</thinking>Answer."}]
        cleaned, thoughts = strip_thoughts_from_blocks(blocks)
        self.assertEqual(cleaned[0]["text"], "Answer.")
        self.assertIn("t", thoughts)

    def test_blocks_native_thinking_removed(self):
        blocks = [
            {"type": "thinking", "thinking": "internal step"},
            {"type": "text", "text": "Final answer."},
        ]
        cleaned, thoughts = strip_thoughts_from_blocks(blocks)
        self.assertEqual(len(cleaned), 1)
        self.assertEqual(cleaned[0]["type"], "text")
        self.assertIn("internal step", thoughts)

    def test_blocks_native_thinking_text_field(self):
        blocks = [{"type": "thinking", "text": "thought content"}]
        cleaned, thoughts = strip_thoughts_from_blocks(blocks)
        self.assertEqual(len(cleaned), 0)
        self.assertIn("thought content", thoughts)

    def test_blocks_non_text_blocks_passed_through(self):
        blocks = [
            {"type": "tool_use", "name": "search"},
            {"type": "image", "source": {"url": "http://..."}},
        ]
        cleaned, thoughts = strip_thoughts_from_blocks(blocks)
        self.assertEqual(cleaned, blocks)
        self.assertEqual(thoughts, [])

    def test_blocks_empty(self):
        cleaned, thoughts = strip_thoughts_from_blocks([])
        self.assertEqual(cleaned, [])
        self.assertEqual(thoughts, [])

    def test_blocks_mixed(self):
        blocks = [
            {"type": "thinking", "thinking": "native"},
            {"type": "text", "text": "<think>inline</think>Out."},
            {"type": "tool_use", "name": "calc"},
        ]
        cleaned, thoughts = strip_thoughts_from_blocks(blocks)
        self.assertEqual(len(cleaned), 2)
        self.assertEqual(cleaned[0]["type"], "text")
        self.assertEqual(cleaned[0]["text"], "Out.")
        self.assertEqual(cleaned[1]["type"], "tool_use")
        self.assertEqual(set(thoughts), {"native", "inline"})

    def test_blocks_preserves_other_fields(self):
        blocks = [{"type": "text", "text": "<thinking>t</thinking>A.", "extra": "val"}]
        cleaned, _ = strip_thoughts_from_blocks(blocks)
        self.assertEqual(cleaned[0]["extra"], "val")

    def test_blocks_non_dict_passed_through(self):
        blocks = ["raw string", {"type": "text", "text": "Hi."}]
        cleaned, thoughts = strip_thoughts_from_blocks(blocks)
        self.assertEqual(cleaned[0], "raw string")
        self.assertEqual(cleaned[1]["text"], "Hi.")

    def test_blocks_empty_thinking_not_appended(self):
        blocks = [{"type": "thinking", "thinking": ""}]
        cleaned, thoughts = strip_thoughts_from_blocks(blocks)
        self.assertEqual(cleaned, [])
        self.assertEqual(thoughts, [])


if __name__ == "__main__":
    unittest.main()

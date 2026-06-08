# llm-thought-strip

[![CI](https://github.com/MukundaKatta/llm-thought-strip/actions/workflows/ci.yml/badge.svg)](https://github.com/MukundaKatta/llm-thought-strip/actions/workflows/ci.yml)

Strip thinking/scratchpad tags from LLM responses — works on raw text and Anthropic content blocks.

Models that "think out loud" wrap their reasoning in tags like `<thinking>...</thinking>`
before giving the user-facing answer. This library removes those blocks so you can show
the clean answer, while still keeping the extracted reasoning if you want it for logging
or debugging.

Zero dependencies. Python 3.10+. MIT.

## Install

```bash
pip install llm-thought-strip
```

## Usage

### Raw text

```python
from llm_thought_strip import strip_thoughts, visible_text

text = """
<thinking>
Let me reason through this carefully...
Step 1: ...
Step 2: ...
</thinking>

The capital of France is Paris.
"""

result = strip_thoughts(text)
print(result.text)            # "The capital of France is Paris."
print(result.thoughts)        # ['\nLet me reason through this carefully...\n...\n']
print(result.stripped_count)  # 1
print(result.had_thoughts)    # True

# One-liner — just the cleaned, user-facing text
clean = visible_text(text)    # "The capital of France is Paris."
```

The entries in `result.thoughts` are the exact contents of each block, verbatim
(including any surrounding newlines); call `.strip()` on them if you want them tidied.

### Anthropic content blocks

```python
from llm_thought_strip import strip_thoughts_from_blocks

# Response with native thinking blocks (extended thinking)
content = [
    {"type": "thinking", "thinking": "internal reasoning"},
    {"type": "text", "text": "The answer is 42."},
]

cleaned, thoughts = strip_thoughts_from_blocks(content)
# cleaned = [{"type": "text", "text": "The answer is 42."}]
# thoughts = ["internal reasoning"]
```

Also strips inline `<thinking>` tags inside text blocks.

## Supported tags

Default: `thinking`, `think`, `scratchpad`, `reasoning`, `thought`

Custom:

```python
result = strip_thoughts(text, tags=("thinking", "internal", "scratch"))
```

## Nested and malformed tags

Matching is **nesting aware**. A block that nests another block of the same tag
is removed in its entirety rather than stopping at the first inner closing tag:

```python
strip_thoughts("<thinking>a <thinking>b</thinking> c</thinking>Answer.").text
# "Answer."   (not "c</thinking>Answer.")
```

An opening tag with **no matching closer is left untouched**, so stray `<`
characters in ordinary prose are never silently deleted:

```python
strip_thoughts("<thinking>oops, no closing tag here").text
# "<thinking>oops, no closing tag here"  (stripped_count == 0)
```

Whitespace inside the tag delimiters (e.g. `<thinking >`) is tolerated.

## Whitespace

By default (`keep_whitespace=False`), the text left behind is tidied up:

- a horizontal gap left where an *inline* block was removed (e.g. spaces on both
  sides of the tag) is collapsed to a single space,
- three-or-more consecutive newlines are collapsed to a single blank line,
- trailing whitespace and leading/trailing blank lines are trimmed.

Pass `keep_whitespace=True` to skip all of this and get the raw text with only
the blocks removed.

## API

### `strip_thoughts(text, *, tags=..., keep_whitespace=False) -> StripResult`

```python
@dataclass
class StripResult:
    text: str             # cleaned text
    thoughts: list[str]   # extracted block contents
    stripped_count: int
    had_thoughts: bool    # property
```

### `strip_thoughts_from_blocks(content, *, tags=..., keep_whitespace=False) -> (blocks, thoughts)`

Remove thinking blocks from Anthropic-style content block lists.

### `visible_text(text, **kwargs) -> str`

Return only the cleaned text (no StripResult wrapper). Extra keyword arguments
(`tags`, `keep_whitespace`) are forwarded to `strip_thoughts`.

## Development

The library has no runtime dependencies and the test suite uses only the Python
standard-library `unittest`, so no install step is required to run it:

```bash
python -m unittest discover -s tests
```

CI (see `.github/workflows/ci.yml`) byte-compiles the sources, runs the test
suite across Python 3.10–3.13, and builds the package on every push and pull
request.

## License

MIT

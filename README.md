# llm-thought-strip

Strip thinking/scratchpad tags from LLM responses — works on raw text and Anthropic content blocks.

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
print(result.text)         # "The capital of France is Paris."
print(result.thoughts)     # ["Let me reason through this carefully..."]
print(result.stripped_count)  # 1
print(result.had_thoughts)    # True

# One-liner
clean = visible_text(text)
```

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

## Whitespace

After stripping, multiple consecutive blank lines are collapsed into one.
Use `keep_whitespace=True` to disable.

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

Return only the cleaned text (no StripResult wrapper).

## License

MIT

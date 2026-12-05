# Structured Output – Task 02

A small Python script that makes a language model return JSON your code can rely on.
It turns a free-text product review into a **validated, typed** `ReviewAnalysis` object.
Bad output is never returned. It is either repaired or rejected with a clear error.

**Author:** Rajat Sharma · Intern ID UIN-DEC26-0271 · Artificial Intelligence & Generative AI

## What it covers

| Requirement | Where |
| --- | --- |
| A schema the output must match | `schema.py`: a Pydantic model (`ReviewAnalysis`) with types, an enum, number ranges, length limits and `extra="forbid"`. Its JSON Schema is put in the model's prompt. |
| Validation that rejects bad output | `structured_output.py` → `parse_and_validate()`: strict Pydantic validation (no silent type coercion, so `"5"` is not accepted as `5`). |
| A retry or repair path when it fails | `structured_output.py` → `get_structured()`: (1) local repair strips code fences and extra text; (2) if validation still fails, the exact errors are sent back to the model to fix, up to 3 attempts; (3) after that it raises `StructuredOutputError`. |

## The schema

```json
{
  "product":   "string (required, non-empty)",
  "sentiment": "positive | negative | mixed | neutral",
  "rating":    "integer 1-5",
  "pros":      ["string", "... up to 5"],
  "cons":      ["string", "... up to 5"],
  "summary":   "string, max 200 characters"
}
```

No other fields are allowed.

## How it works

```
review text
   │
   ▼
model call (JSON Schema in system prompt)
   │
   ▼
local repair: strip ``` fences / extra text
   │
   ▼
strict validation ──valid──► typed ReviewAnalysis object
   │
 invalid
   │
   ▼
send errors back to model ──► retry (max 3) ──► StructuredOutputError
```

## How to run

Requires Python 3.10+.

```bash
git clone <this-repo-url>
cd <repo-folder>
pip install -r requirements.txt
```

**1. Offline demo (no API key needed).** A scripted fake model first returns bad JSON, then fixes it:

```bash
python main.py --mock
```

Expected output:

```
[attempt 1] rejected:
- confidence: Extra inputs are not permitted
- sentiment: Input should be 'positive', 'negative', 'mixed' or 'neutral'
- rating: Input should be a valid integer
[attempt 2] valid

Typed result: ReviewAnalysis (rating is int)
{
  "product": "X200 Headphones",
  "sentiment": "mixed",
  "rating": 3,
  ...
}
```

**2. Tests.**

```bash
python -m pytest -q
```

14 tests cover valid output, local repair, eight kinds of bad output (broken JSON, wrong type, out-of-range number, bad enum value, missing field, extra field, too-long text, no JSON), retry success, errors being sent back to the model, and giving up after the attempt limit.

**3. With a real model (Anthropic API).**

```bash
export ANTHROPIC_API_KEY=your-key        # Windows PowerShell: $env:ANTHROPIC_API_KEY="your-key"
python main.py "The X200 headphones sound great but the battery dies in 3 hours."
python main.py --file examples/review.txt
```

Optional: set `MODEL` to choose a different Claude model (default `claude-haiku-5-5`).

## Files

```
schema.py              the schema (Pydantic model)
structured_output.py   prompt building, local repair, validation, retry loop
models.py              real model (Anthropic) and offline mock model
main.py                command-line entry point
tests/                 pytest tests
examples/review.txt    sample input
```

## Decisions I made

- **Pydantic for the schema.** One class gives the JSON Schema for the prompt, the validator, and the typed object, so they can never drift apart.
- **Strict mode.** Lax validation would quietly turn `"4"` into `4`. Strict mode makes the model's mistakes visible and lets the repair step fix them properly.
- **Two-level repair.** Cheap local fixes (code fences, extra text) first, so a correct answer wrapped in markdown does not cost another API call. Only real errors go back to the model.
- **Errors fed back word for word.** The retry message lists each failing field and why, which gives the model a specific fix to make instead of just asking again.
- **Fail loudly.** After 3 attempts the script raises an error. It never returns unvalidated data.
- **Model is swappable.** Any function `(system, messages) -> str` works, so another provider can be added in `models.py` without touching the validation code.
- **Mock model for review.** The reviewer can see the whole validate-reject-repair cycle without an API key.

## Note

The code and tests were written with help from Claude (Anthropic). The offline demo and all tests were run and pass. The real-API path uses the official Anthropic SDK but was not run during development because no API key was available.

"""Get JSON from a language model that is guaranteed to match a schema.

Flow for each attempt:
  1. Ask the model for JSON (the JSON Schema is in the system prompt).
  2. Cheap local repair: strip markdown code fences and surrounding text.
  3. Strict validation with Pydantic.
  4. If validation fails, send the exact errors back to the model and ask
     it to fix its answer (retry / repair path).
After `max_attempts` failures we raise StructuredOutputError.
We never return data that has not passed validation.
"""

import json
import re
from collections.abc import Callable
from typing import TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

# A model function takes (system_prompt, messages) and returns the reply text.
ModelFn = Callable[[str, list[dict]], str]


class StructuredOutputError(Exception):
    """Raised when the model cannot produce valid output within the attempt limit."""

    def __init__(self, message: str, attempts: list[dict]):
        super().__init__(message)
        self.attempts = attempts  # [{"attempt": n, "raw": ..., "error": ...}, ...]


def build_system_prompt(schema_cls: type[BaseModel]) -> str:
    schema = json.dumps(schema_cls.model_json_schema(), indent=2)
    return (
        "You are a data extraction assistant.\n"
        "Reply with ONE JSON object that matches this JSON Schema exactly.\n"
        "Rules:\n"
        "- Output only the JSON object. No markdown, no code fences, no explanation.\n"
        "- Use only the fields in the schema. Do not add extra fields.\n"
        "- Use the exact types and allowed values in the schema.\n\n"
        f"JSON Schema:\n{schema}"
    )


def extract_json(text: str) -> str:
    """Local repair: pull the JSON object out of fences or extra text."""
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ValueError("No JSON object found in the model output.")
    return text[start : end + 1]


def parse_and_validate(raw: str, schema_cls: type[T]) -> T:
    """Return a typed object, or raise ValueError / ValidationError."""
    candidate = extract_json(raw)
    # strict=True: no silent type coercion, e.g. the string "5" is NOT accepted as an int.
    return schema_cls.model_validate_json(candidate, strict=True)


def describe_error(err: Exception) -> str:
    if isinstance(err, ValidationError):
        lines = []
        for e in err.errors():
            location = ".".join(str(p) for p in e["loc"]) or "(root)"
            lines.append(f"- {location}: {e['msg']}")
        return "\n".join(lines)
    return f"- {err}"


def get_structured(
    user_input: str,
    schema_cls: type[T],
    call_model: ModelFn,
    max_attempts: int = 3,
    verbose: bool = False,
) -> T:
    system = build_system_prompt(schema_cls)
    messages: list[dict] = [{"role": "user", "content": user_input}]
    attempts: list[dict] = []

    for attempt in range(1, max_attempts + 1):
        raw = call_model(system, messages)
        try:
            result = parse_and_validate(raw, schema_cls)
            if verbose:
                print(f"[attempt {attempt}] valid")
            return result
        except (ValueError, ValidationError) as err:
            error_text = describe_error(err)
            attempts.append({"attempt": attempt, "raw": raw, "error": error_text})
            if verbose:
                print(f"[attempt {attempt}] rejected:\n{error_text}")
            # Repair path: show the model its own answer and the exact errors.
            messages = messages + [
                {"role": "assistant", "content": raw},
                {
                    "role": "user",
                    "content": (
                        "Your previous reply failed validation:\n"
                        f"{error_text}\n\n"
                        "Return the corrected JSON object only, matching the schema."
                    ),
                },
            ]

    raise StructuredOutputError(
        f"No valid output after {max_attempts} attempts.", attempts
    )

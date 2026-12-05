import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import mock_model  # noqa: E402
from schema import ReviewAnalysis, Sentiment  # noqa: E402
from structured_output import (  # noqa: E402
    StructuredOutputError,
    extract_json,
    get_structured,
    parse_and_validate,
)

VALID = (
    '{"product": "Phone", "sentiment": "positive", "rating": 5,'
    ' "pros": ["Fast"], "cons": [], "summary": "A fast phone."}'
)


def run(replies, attempts=3):
    return get_structured("any review", ReviewAnalysis, mock_model(replies), attempts)


# ---------- valid output ----------

def test_valid_first_try_returns_typed_object():
    result = run([VALID])
    assert isinstance(result, ReviewAnalysis)
    assert result.sentiment is Sentiment.positive
    assert result.rating == 5


def test_code_fence_and_extra_text_are_repaired_locally():
    result = run([f"Sure! Here it is:\n```json\n{VALID}\n```\nHope this helps."])
    assert result.product == "Phone"


# ---------- validation rejects bad output ----------

@pytest.mark.parametrize(
    "bad",
    [
        "not json at all",
        '{"product": "Phone"',                                           # broken JSON
        VALID.replace('"rating": 5', '"rating": "5"'),                    # wrong type (no coercion)
        VALID.replace('"rating": 5', '"rating": 9'),                      # out of range
        VALID.replace('"positive"', '"happy"'),                           # not an allowed enum value
        VALID.replace('"product": "Phone", ', ""),                        # missing required field
        VALID.replace('"rating": 5', '"rating": 5, "extra": 1'),          # extra field
        VALID.replace('"A fast phone."', '"' + "x" * 201 + '"'),          # too long
    ],
)
def test_validation_rejects_bad_output(bad):
    with pytest.raises(ValueError):  # pydantic.ValidationError is a ValueError
        parse_and_validate(bad, ReviewAnalysis)


def test_extract_json_raises_when_no_object():
    with pytest.raises(ValueError):
        extract_json("no braces here")


# ---------- retry / repair path ----------

def test_retry_succeeds_after_bad_output():
    result = run(['{"rating": "five"}', VALID])
    assert result.rating == 5


def test_validation_errors_are_sent_back_to_model():
    seen = []

    def spy(system, messages):
        seen.append(messages)
        return VALID.replace('"rating": 5', '"rating": 9') if len(seen) == 1 else VALID

    get_structured("review", ReviewAnalysis, spy)
    repair_message = seen[1][-1]["content"]
    assert "failed validation" in repair_message
    assert "rating" in repair_message


def test_gives_up_after_max_attempts():
    with pytest.raises(StructuredOutputError) as info:
        run(["bad", "still bad", "nope"], attempts=3)
    assert len(info.value.attempts) == 3

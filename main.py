"""Command-line entry point.

Examples:
  python main.py --mock
  python main.py "The X200 headphones sound great but the battery dies in 3 hours."
  python main.py --file examples/review.txt
"""

import argparse
import sys

from models import anthropic_model, mock_model
from schema import ReviewAnalysis
from structured_output import StructuredOutputError, get_structured

# Scripted bad-then-good replies for the offline demo.
MOCK_REPLIES = [
    # Attempt 1: wrapped in a code fence (repaired locally), but rating is a
    # string, sentiment is not an allowed value, and there is an extra field.
    '```json\n{"product": "X200 Headphones", "sentiment": "good", "rating": "4",'
    ' "pros": ["Great sound"], "cons": ["Short battery life"],'
    ' "summary": "Good sound, weak battery.", "confidence": 0.9}\n```',
    # Attempt 2: corrected after seeing the validation errors.
    '{"product": "X200 Headphones", "sentiment": "mixed", "rating": 3,'
    ' "pros": ["Great sound"], "cons": ["Battery lasts only 3 hours"],'
    ' "summary": "Great sound quality, but the battery life is too short."}',
]

DEMO_REVIEW = "The X200 headphones sound great but the battery dies in 3 hours."


def main() -> int:
    parser = argparse.ArgumentParser(description="Review text -> validated, typed JSON.")
    parser.add_argument("review", nargs="?", help="Review text to analyse")
    parser.add_argument("--file", help="Read the review text from a file")
    parser.add_argument("--mock", action="store_true", help="Run offline with a scripted fake model")
    parser.add_argument("--attempts", type=int, default=3, help="Maximum attempts (default 3)")
    args = parser.parse_args()

    if args.file:
        with open(args.file, encoding="utf-8") as f:
            text = f.read()
    else:
        text = args.review or DEMO_REVIEW

    call_model = mock_model(MOCK_REPLIES) if args.mock else anthropic_model()

    try:
        result = get_structured(text, ReviewAnalysis, call_model, args.attempts, verbose=True)
    except StructuredOutputError as err:
        print(f"FAILED: {err}", file=sys.stderr)
        return 1

    # `result` is a typed ReviewAnalysis object, not a dict.
    print(f"\nTyped result: {type(result).__name__} (rating is {type(result.rating).__name__})")
    print(result.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""The schema the model's output must match.

Pydantic gives us three things from one class:
  1. a JSON Schema to show the model (ReviewAnalysis.model_json_schema()),
  2. strict validation that rejects bad output,
  3. a typed Python object for the rest of our code to use.
"""

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class Sentiment(str, Enum):
    positive = "positive"
    negative = "negative"
    mixed = "mixed"
    neutral = "neutral"


class ReviewAnalysis(BaseModel):
    """Structured analysis of one customer product review."""

    # Reject any field that is not listed below.
    model_config = ConfigDict(extra="forbid")

    product: str = Field(min_length=1, description="Name of the product being reviewed")
    sentiment: Sentiment = Field(description="Overall sentiment of the review")
    rating: int = Field(ge=1, le=5, description="Estimated star rating from 1 to 5")
    pros: list[str] = Field(max_length=5, description="Positive points (up to 5, may be empty)")
    cons: list[str] = Field(max_length=5, description="Negative points (up to 5, may be empty)")
    summary: str = Field(min_length=1, max_length=200, description="One-sentence summary, max 200 characters")

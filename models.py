"""Model backends. Each returns a function (system, messages) -> reply text."""

import os


def anthropic_model(model: str | None = None):
    """Real model via the Anthropic API. Needs ANTHROPIC_API_KEY in the environment."""
    import anthropic

    client = anthropic.Anthropic()
    model = model or os.getenv("MODEL", "claude-haiku-5-5")

    def call(system: str, messages: list[dict]) -> str:
        response = client.messages.create(
            model=model,
            max_tokens=1024,
            temperature=0,
            system=system,
            messages=messages,
        )
        return "".join(block.text for block in response.content if block.type == "text")

    return call


def mock_model(responses: list[str]):
    """Offline fake model that returns scripted replies in order.

    Used by the tests and by `--mock` so the validation and repair path can be
    shown without an API key.
    """
    replies = iter(responses)

    def call(system: str, messages: list[dict]) -> str:
        return next(replies)

    return call

"""Anthropic evaluation client tests."""

import asyncio
from types import SimpleNamespace
from typing import Any, cast

from anthropic import AsyncAnthropic
from evals.evaluator import Evaluator
from evals.schemas import ScoreSchema


class FakeMessages:
    """Capture Anthropic message requests and return a fake response."""

    def __init__(self, response: object):
        """Store the response that the fake client should return."""
        self.response = response
        self.request: dict[str, Any] = {}

    async def create(self, **kwargs: Any) -> object:
        """Capture a request and return the configured response."""
        self.request = kwargs
        return self.response


def test_evaluator_requests_and_validates_anthropic_tool_score() -> None:
    """Parse Anthropic's required tool call into the evaluation schema."""
    messages = FakeMessages(
        SimpleNamespace(
            content=[
                SimpleNamespace(
                    type="tool_use",
                    input={"score": 0.9, "reasoning": "The answer is accurate."},
                )
            ]
        )
    )
    evaluator = Evaluator.__new__(Evaluator)
    evaluator.client = cast(AsyncAnthropic, SimpleNamespace(messages=messages))

    score = asyncio.run(evaluator._call_anthropic("Judge accuracy.", "question", "answer"))

    assert score == ScoreSchema(score=0.9, reasoning="The answer is accurate.")
    assert messages.request["tool_choice"] == {"type": "tool", "name": "submit_score"}
    assert messages.request["tools"][0]["input_schema"] == ScoreSchema.model_json_schema()

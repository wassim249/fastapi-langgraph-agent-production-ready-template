"""Tests for provider-specific LLM fallback behavior."""

import asyncio

import pytest

from app.services.llm.registry import LLMRegistry
from app.services.llm.service import LLMService
from app.core.config import settings


@pytest.mark.parametrize("model_name", [None, "claude-sonnet-4-20250514"])
def test_fallback_stays_within_anthropic_models(
    monkeypatch: pytest.MonkeyPatch,
    model_name: str | None,
) -> None:
    """Do not cross providers when an Anthropic model fails."""
    configs = [
        {"name": "gpt-5.6-luna", "model": "gpt-5.6-luna", "kwargs": {}},
        {
            "name": "claude-sonnet-4-20250514",
            "model": "anthropic:claude-sonnet-4-20250514",
            "kwargs": {},
        },
        {"name": "claude-sonnet-5-5", "model": "anthropic:claude-sonnet-5-5", "kwargs": {}},
        {"name": "claude-haiku-5-5", "model": "anthropic:claude-haiku-5-5", "kwargs": {}},
    ]
    models = [{"name": config["name"], "llm": object()} for config in configs]
    monkeypatch.setattr(LLMRegistry, "LLM_CONFIGS", configs)
    monkeypatch.setattr(LLMRegistry, "LLMS", models)
    if model_name:
        models_by_name = {model["name"]: model["llm"] for model in models}
        monkeypatch.setattr(LLMRegistry, "get", lambda name, **kwargs: models_by_name[name])

    service = LLMService.__new__(LLMService)
    service._current_model_index = 1
    service._llm = models[1]["llm"]
    service._bound_tools = []
    attempted: list[object] = []

    async def fail_invoke(llm: object, messages: list) -> None:
        attempted.append(llm)
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(service, "_invoke_with_retry", fail_invoke)

    with pytest.raises(RuntimeError, match="after trying 3 models"):
        asyncio.run(service._call_with_fallback([], model_name, None, {}))

    assert attempted == [model["llm"] for model in models[1:]]
    expected_current_index = 1 if model_name else 3
    assert service._current_model_index == expected_current_index


def test_registry_contains_only_anthropic_models() -> None:
    """Keep the production registry restricted to Claude."""
    assert LLMRegistry.get_all_names() == [
        "claude-sonnet-4-20250514",
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
    ]
    assert all(LLMRegistry.get_provider(name) == "anthropic" for name in LLMRegistry.get_all_names())


def test_unknown_default_model_fails_instead_of_falling_back(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject stale model settings rather than silently using another model."""
    monkeypatch.setattr(settings, "DEFAULT_LLM_MODEL", "not-a-registered-model")

    with pytest.raises(ValueError, match="not registered"):
        LLMService()

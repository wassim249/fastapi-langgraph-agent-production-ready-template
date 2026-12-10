"""Memory provider configuration tests."""

import asyncio
from typing import Any

from langchain_voyageai import VoyageAIEmbeddings
from mem0 import AsyncMemory
import pytest

from app.core.config import settings
from app.services.memory import MemoryService
from mem0.configs.base import MemoryConfig


def test_mem0_uses_anthropic_and_voyage(monkeypatch: pytest.MonkeyPatch) -> None:
    """Use Anthropic for memory extraction and Voyage for vector embeddings."""
    captured_config: dict[str, Any] = {}
    memory = object()

    async def fake_from_config(cls: type[AsyncMemory], config_dict: dict[str, Any]) -> object:
        captured_config.update(config_dict)
        return memory

    monkeypatch.setattr(AsyncMemory, "from_config", classmethod(fake_from_config))
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "anthropic-test-key")
    monkeypatch.setattr(settings, "VOYAGE_API_KEY", "voyage-test-key")

    result = asyncio.run(MemoryService()._get_memory())

    assert result is memory
    assert captured_config["llm"]["provider"] == "anthropic"
    assert captured_config["llm"]["config"]["model"] == settings.LONG_TERM_MEMORY_MODEL
    assert captured_config["embedder"]["provider"] == "langchain"
    embedding_model = captured_config["embedder"]["config"]["model"]
    assert isinstance(embedding_model, VoyageAIEmbeddings)
    assert embedding_model.model == settings.LONG_TERM_MEMORY_EMBEDDER_MODEL
    assert captured_config["vector_store"]["config"]["embedding_model_dims"] == 1024
    MemoryConfig(**captured_config)

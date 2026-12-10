"""LLM model registry with pre-initialized instances."""

from typing import (
    Any,
    Dict,
    List,
)

from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import SecretStr

from app.core.config import settings
from app.core.logging import logger


def _is_openai_model(model: str) -> bool:
    """Return whether `model` resolves to the OpenAI provider.

    Mirrors `init_chat_model`'s own inference: a bare `gpt-*` name (no
    `provider:` prefix) is OpenAI, same as an explicit `openai:` prefix.
    """
    return model.startswith("openai:") or (":" not in model and model.startswith("gpt-"))


def _model_provider(model: str) -> str:
    if ":" in model:
        return model.split(":", 1)[0].lower()
    if _is_openai_model(model):
        return "openai"
    return "unknown"


def _build_llm(model: str, **kwargs: Any) -> BaseChatModel:
    """Construct an Anthropic chat model via `init_chat_model`."""
    if _model_provider(model) != "anthropic":
        raise ValueError(f"model '{model}' must use the anthropic provider")
    kwargs.setdefault("api_key", SecretStr(settings.ANTHROPIC_API_KEY))
    return init_chat_model(model, **kwargs)


class LLMRegistry:
    """Registry of available LLM models with pre-initialized instances.

    This class maintains a list of LLM configurations and provides
    methods to retrieve them by name with optional argument overrides.
    """

    # Fallback order stays within Anthropic so failures never switch providers.
    LLM_CONFIGS: List[Dict[str, Any]] = [
        {
            "name": "claude-sonnet-4-20250514",
            "model": "anthropic:claude-sonnet-4-20250514",
            "kwargs": {"max_tokens": settings.MAX_TOKENS, "temperature": settings.DEFAULT_LLM_TEMPERATURE},
        },
        {
            "name": "claude-sonnet-5-5",
            "model": "anthropic:claude-sonnet-5-5",
            "kwargs": {"max_tokens": settings.MAX_TOKENS, "temperature": settings.DEFAULT_LLM_TEMPERATURE},
        },
        {
            "name": "claude-haiku-5-5",
            "model": "anthropic:claude-haiku-5-5",
            "kwargs": {"max_tokens": settings.MAX_TOKENS, "temperature": settings.DEFAULT_LLM_TEMPERATURE},
        },
    ]

    LLMS: List[Dict[str, Any]] = [
        {"name": config["name"], "llm": _build_llm(config["model"], **config.get("kwargs", {}))}
        for config in LLM_CONFIGS
    ]

    @classmethod
    def get(cls, model_name: str, **kwargs) -> BaseChatModel:
        """Get an LLM by name with optional argument overrides.

        When kwargs are provided a fresh model instance is returned with
        those overrides applied, leaving the shared registry entry untouched.

        Args:
            model_name: Name of the model to retrieve.
            **kwargs: Optional arguments to override default model configuration.

        Returns:
            BaseChatModel instance.

        Raises:
            ValueError: If model_name is not found in LLM_CONFIGS.
        """
        config = next((c for c in cls.LLM_CONFIGS if c["name"] == model_name), None)

        if not config:
            available = ", ".join(c["name"] for c in cls.LLM_CONFIGS)
            raise ValueError(f"model '{model_name}' not found in registry. available models: {available}")

        if kwargs:
            # Take the model id from the config rather than reusing the registry
            # name, so a name that ever diverges from its model can't send an
            # unknown id to the API.
            logger.debug(
                "creating_llm_with_custom_args",
                model_name=model_name,
                model=config["model"],
                custom_args=list(kwargs.keys()),
            )
            override_kwargs: Dict[str, Any] = dict(kwargs)
            override_kwargs.setdefault("max_tokens", settings.MAX_TOKENS)
            return _build_llm(config["model"], **override_kwargs)

        logger.debug("using_default_llm_instance", model_name=model_name)
        return next(entry["llm"] for entry in cls.LLMS if entry["name"] == model_name)

    @classmethod
    def get_all_names(cls) -> List[str]:
        """Return all registered model names in order.

        Returns:
            List of model name strings.
        """
        return [config["name"] for config in cls.LLM_CONFIGS]

    @classmethod
    def get_provider(cls, model_name: str) -> str:
        """Return the provider for a registered model name."""
        config = next((entry for entry in cls.LLM_CONFIGS if entry["name"] == model_name), None)
        if config is None:
            raise ValueError(f"model '{model_name}' is not registered")
        return _model_provider(config["model"])

    @classmethod
    def get_model_at_index(cls, index: int) -> Dict[str, Any]:
        """Return the model entry at a specific index, wrapping to 0 if out of range.

        Args:
            index: Index into LLMS.

        Returns:
            Model entry dict.
        """
        if 0 <= index < len(cls.LLMS):
            return cls.LLMS[index]
        return cls.LLMS[0]

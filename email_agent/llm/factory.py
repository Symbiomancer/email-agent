"""LLM Provider factory."""
import os
from typing import Literal

from .base import LLMProvider
from .openrouter import OpenRouterProvider


ProviderType = Literal["openrouter"]

_PROVIDERS: dict[str, type[LLMProvider]] = {
    "openrouter": OpenRouterProvider,
}

PROVIDER_ENV_VARS: dict[str, list[str]] = {
    "openrouter": ["OPENROUTER_API_KEY"],
}


def get_provider(
    provider_type: ProviderType = "openrouter",
    api_key: str | None = None,
    model: str | None = None,
) -> LLMProvider:
    """Create an LLM provider instance with auto-discovered credentials."""
    provider_class = _PROVIDERS.get(provider_type)
    if provider_class is None:
        raise ValueError(f"Unknown provider: {provider_type}")

    if api_key is None:
        env_vars = PROVIDER_ENV_VARS.get(provider_type, [])
        for var in env_vars:
            api_key = os.environ.get(var)
            if api_key:
                break

    if not api_key:
        raise ValueError(f"No API key found for provider: {provider_type}")

    if model:
        return provider_class(api_key=api_key, model=model)
    return provider_class(api_key=api_key)

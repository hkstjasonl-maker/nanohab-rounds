"""LLM client factory. Provider chosen at startup by env (default: mock)."""
from __future__ import annotations

from ..config import get_settings
from .base import LLMClient, Message
from .mock import MockLLM

_client: LLMClient | None = None


def get_llm() -> LLMClient:
    global _client
    if _client is not None:
        return _client
    provider = get_settings().resolved_llm_provider()
    if provider == "anthropic":
        from .anthropic_client import AnthropicLLM
        _client = AnthropicLLM()
    else:
        _client = MockLLM()
    return _client


def reset_llm() -> None:  # test hook
    global _client
    _client = None


__all__ = ["LLMClient", "Message", "MockLLM", "get_llm", "reset_llm"]

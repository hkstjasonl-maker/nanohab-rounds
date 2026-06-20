"""The LLM seam. Every agent talks to this interface; the concrete client
is chosen at startup by env. Swapping mock<->real is one env var."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TypedDict


class Message(TypedDict):
    role: str   # "user" | "assistant"
    content: str


class LLMClient(ABC):
    """One method. Given a system prompt and a message list, return text."""

    name: str = "base"

    @abstractmethod
    async def complete(
        self, system: str, messages: list[Message],
        *, meta: dict | None = None,
    ) -> str:
        """Return a completion string.

        `meta` carries structured, out-of-band context (agent name, director
        state, persona layer texts, …). The real client IGNORES it so the
        prompt stays pristine; the MockLLM uses it to produce deterministic,
        contract-valid output with no API key.
        """
        ...

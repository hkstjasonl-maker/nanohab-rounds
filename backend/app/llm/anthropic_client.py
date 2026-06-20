"""AnthropicLLM — the real client, used iff ANTHROPIC_API_KEY is present.

Same interface as MockLLM; `meta` is ignored so the prompt stays pristine.
Swapping mock->real is purely an env change (see config.resolved_llm_provider).
"""
from __future__ import annotations

from .base import LLMClient, Message
from ..config import get_settings


class AnthropicLLM(LLMClient):
    name = "anthropic"

    def __init__(self) -> None:
        # Imported lazily so the package isn't required in mock-only runs.
        from anthropic import AsyncAnthropic

        s = get_settings()
        self._client = AsyncAnthropic(api_key=s.anthropic_api_key)
        self._model = s.anthropic_model
        self._max_tokens = s.anthropic_max_tokens

    async def complete(self, system: str, messages: list[Message],
                       *, meta: dict | None = None) -> str:
        resp = await self._client.messages.create(
            model=self._model,
            max_tokens=self._max_tokens,
            system=system,
            messages=[{"role": m["role"], "content": m["content"]} for m in messages],
        )
        parts = [b.text for b in resp.content if getattr(b, "type", None) == "text"]
        return "".join(parts).strip()

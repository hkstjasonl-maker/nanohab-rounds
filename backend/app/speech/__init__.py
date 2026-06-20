"""Speech client factory. Default mock; real Azure iff key+region present."""
from __future__ import annotations

from ..config import get_settings
from .base import Speech, SpeechClient
from .mock import MockSpeech

_client: SpeechClient | None = None


def get_speech() -> SpeechClient:
    global _client
    if _client is not None:
        return _client
    if get_settings().resolved_speech_provider() == "azure":
        from .azure import AzureSpeech
        _client = AzureSpeech()
    else:
        _client = MockSpeech()
    return _client


def reset_speech() -> None:
    global _client
    _client = None


__all__ = ["Speech", "SpeechClient", "get_speech", "reset_speech"]

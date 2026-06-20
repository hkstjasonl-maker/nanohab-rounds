"""Speech seam for front-end lip-sync.

Integration point: getSpeech(text) -> { audioUrl, visemes: [{offsetMs, visemeId}] }
The mouth swaps shape on each viseme offsetMs. Voice is opt-in; the text path
works fully without it.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TypedDict


class Viseme(TypedDict):
    offsetMs: int
    visemeId: int   # 0..7 (8 mouth shapes; Azure ids folded into this range)


class Speech(TypedDict):
    audioUrl: str | None
    visemes: list[Viseme]
    provider: str


class SpeechClient(ABC):
    name = "base"

    @abstractmethod
    async def synthesize(self, text: str) -> Speech:
        ...

"""Mock speech: deterministic, timed viseme sequence derived from the text so
the avatar's mouth animates with no Azure key. No audio is produced (audioUrl
is null); the front-end animates visemes on a timer and the text path stands
alone.
"""
from __future__ import annotations

from .base import Speech, SpeechClient, Viseme

# Map characters to one of 8 coarse mouth shapes (0 = closed/rest).
_SHAPE = {
    **{c: 1 for c in "aend"},      # open-ish
    **{c: 2 for c in "io"},        # rounded
    **{c: 3 for c in "uw"},        # tight round
    **{c: 4 for c in "mbp"},       # closed lips
    **{c: 5 for c in "fv"},        # lip-teeth
    **{c: 6 for c in "lt s"},      # tongue/sibilant
    **{c: 7 for c in "rh"},        # misc
}
_MS_PER_CHAR = 55


class MockSpeech(SpeechClient):
    name = "mock"

    async def synthesize(self, text: str) -> Speech:
        visemes: list[Viseme] = []
        t = 0
        for ch in text.lower():
            shape = _SHAPE.get(ch, 0)
            visemes.append({"offsetMs": t, "visemeId": shape})
            t += _MS_PER_CHAR
        visemes.append({"offsetMs": t, "visemeId": 0})  # close mouth at end
        return {"audioUrl": None, "visemes": visemes, "provider": "mock"}

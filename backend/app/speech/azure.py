"""Real Azure Speech TTS path with viseme events (production path).

Selected iff AZURE_SPEECH_KEY + region are present. Keys stay server-side: the
backend synthesizes and returns audio + viseme timings; the front-end never
sees the key. Azure emits ~22 viseme ids; we fold them into our 8 mouth shapes.

This path is implemented but not exercised in the credential-free build. It
requires the `azure-cognitiveservices-speech` SDK (kept out of requirements.txt
so the mock build stays dependency-light; install when wiring real voice).
"""
from __future__ import annotations

import base64

from .base import Speech, SpeechClient, Viseme
from ..config import get_settings

# Azure viseme id (0..21) -> our 8 coarse mouth shapes.
_AZURE_TO_SHAPE = {
    0: 0, 1: 1, 2: 1, 3: 2, 4: 6, 5: 7, 6: 2, 7: 3, 8: 2, 9: 1, 10: 2,
    11: 1, 12: 7, 13: 7, 14: 6, 15: 6, 16: 6, 17: 6, 18: 5, 19: 6, 20: 7, 21: 4,
}


class AzureSpeech(SpeechClient):
    name = "azure"

    def __init__(self) -> None:
        self._settings = get_settings()

    async def synthesize(self, text: str) -> Speech:
        import azure.cognitiveservices.speech as speechsdk  # lazy import

        s = self._settings
        cfg = speechsdk.SpeechConfig(subscription=s.azure_speech_key,
                                     region=s.azure_speech_region)
        cfg.speech_synthesis_voice_name = s.azure_speech_voice  # HiuMaan/HiuGaai/WanLung
        synth = speechsdk.SpeechSynthesizer(speech_config=cfg, audio_config=None)

        visemes: list[Viseme] = []

        def _on_viseme(evt) -> None:
            offset_ms = int(evt.audio_offset / 10000)  # 100-ns ticks -> ms
            visemes.append({"offsetMs": offset_ms,
                            "visemeId": _AZURE_TO_SHAPE.get(evt.viseme_id, 0)})

        synth.viseme_received.connect(_on_viseme)
        result = synth.speak_text_async(text).get()

        if result.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
            return {"audioUrl": None, "visemes": [], "provider": "azure-error"}

        audio_b64 = base64.b64encode(result.audio_data).decode("ascii")
        return {
            "audioUrl": f"data:audio/wav;base64,{audio_b64}",
            "visemes": sorted(visemes, key=lambda v: v["offsetMs"]),
            "provider": "azure",
        }

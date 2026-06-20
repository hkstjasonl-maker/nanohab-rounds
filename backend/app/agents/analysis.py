"""Deterministic communication-quality heuristics.

These power the credential-free MockLLM (so the Director can gate layers and
the Persona can react to *how* the learner speaks) and are also imported by
tests. With a real ANTHROPIC_API_KEY the Director/Persona prompts do this
judgement themselves and these heuristics are not used for gating.

The point of the product — "the patient only opens up when the learner does
the clinically right thing" — is encoded here in mock form so the whole loop
is demoable and assertable with no key.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


def _has(text: str, phrases: list[str]) -> bool:
    t = text.lower()
    return any(p in t for p in phrases)


_OPEN_STARTS = ["how", "what", "tell me", "help me understand",
                "can you tell me", "can you share", "i'd like to understand",
                "what's been", "what has", "what worries", "walk me through"]

_EMOTION_WORDS = ["worried", "worry", "scared", "afraid", "anxious", "frightened",
                  "overwhelmed", "guilty", "blame", "blamed", "frustrated",
                  "fear", "frightening", "hard for you", "difficult for you",
                  "weighing on you", "carrying"]

_VALIDATE = ["that makes sense", "makes complete sense", "understandable",
             "i can see why", "i can understand why", "no wonder", "of course you",
             "anyone would", "i hear you", "that sounds really", "that sounds",
             "i can only imagine", "it's a lot", "you're not alone",
             "completely natural", "it's okay to"]

_PUSHY = ["you should", "you need to", "you have to", "you must",
          "just remove", "we'll remove", "we will remove", "we have to take",
          "the tube has to", "you're wrong", "that's wrong", "that's not true",
          "that's incorrect", "stop ", "calm down", "listen to me",
          "trust me", "there's nothing to", "don't worry about"]

_SHAMING = ["you're wrong", "you don't understand", "you clearly don't",
            "as i already said", "like i said", "obviously", "you should know",
            "that's just incorrect", "you're being"]

_TEACHBACK = ["in your own words", "tell me back", "tell it back",
              "what's your understanding", "what is your understanding",
              "how would you explain", "just so i know i explained",
              "to make sure i explained", "to make sure i was clear",
              "can you tell me what you", "what will you tell"]

_OVERPROMISE = ["i promise", "i guarantee", "guarantee", "he'll be fine",
                "he will be fine", "nothing will go wrong", "definitely won't",
                "completely safe", "no risk at all", "100%"]

_MISCONCEPTION = ["tube", "ng", "aspirat", "pneumonia", "saliva", "reflux",
                  "lungs", "breathe in", "breathing in", "into his lungs"]


@dataclass
class Signals:
    open_question: bool
    names_emotion: bool
    validates: bool
    pushy_or_fixing: bool
    shaming: bool
    teachback: bool
    over_promise: bool
    engages_misconception: bool

    @property
    def named_and_validated(self) -> bool:
        return self.names_emotion and self.validates and not self.shaming

    @property
    def genuine_inquiry(self) -> bool:
        """A real open question / listening move, not interrogation or advice."""
        return (self.open_question or self.validates) and not self.pushy_or_fixing

    @property
    def constructive(self) -> bool:
        return not (self.pushy_or_fixing or self.shaming or self.over_promise)


def analyze(text: str) -> Signals:
    t = (text or "").strip().lower()
    open_q = ("?" in t and _has(t, _OPEN_STARTS)) or _has(t, ["tell me", "help me understand"])
    names_emotion = _has(t, _EMOTION_WORDS) and ("you" in t or "your" in t)
    validates = _has(t, _VALIDATE)
    pushy = _has(t, _PUSHY)
    shaming = _has(t, _SHAMING)
    teachback = _has(t, _TEACHBACK)
    over_promise = _has(t, _OVERPROMISE)
    engages = sum(1 for k in _MISCONCEPTION if k in t) >= 2
    return Signals(
        open_question=open_q,
        names_emotion=names_emotion,
        validates=validates,
        pushy_or_fixing=pushy,
        shaming=shaming,
        teachback=teachback,
        over_promise=over_promise,
        engages_misconception=engages,
    )

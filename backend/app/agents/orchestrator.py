"""Orchestration: per learner turn → Director (allowed_layer, flags, end?) →
Persona (reply bounded by allowed_layer). On end → Evaluator → Coach.

Works identically with MockLLM (deterministic) and AnthropicLLM (real). For
the real client we parse the JSON the agent prompts ask for; for the mock the
structured `meta` already carries everything.
"""
from __future__ import annotations

import json
import re
from typing import Any

from . import director_engine, prompts
from ..llm.base import LLMClient, Message


def _extract_json(text: str) -> dict[str, Any]:
    """Tolerant JSON extraction from a model reply."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            pass
    raise ValueError(f"could not parse JSON from model reply: {text[:200]!r}")


def _persona_messages(transcript: list[dict[str, Any]], learner_text: str | None) -> list[Message]:
    msgs: list[Message] = []
    for t in transcript:
        role = "user" if t["speaker"] == "learner" else "assistant"
        msgs.append({"role": role, "content": t["content"]})
    if learner_text is not None:
        msgs.append({"role": "user", "content": learner_text})
    if not msgs:
        # Opening line: give the model something to respond to in-character.
        msgs.append({"role": "user", "content": "(The clinician sits down across from you.)"})
    return msgs


def _transcript_text(transcript: list[dict[str, Any]]) -> str:
    lines = []
    for t in transcript:
        who = "Learner" if t["speaker"] == "learner" else "Mei-ling"
        lines.append(f"{who}: {t['content']}")
    return "\n".join(lines)


class Orchestrator:
    def __init__(self, llm: LLMClient, ctx: dict[str, Any]):
        self.llm = llm
        self.ctx = ctx  # case/encounter/stakeholder/persona/misconception/...

    # -- opening -----------------------------------------------------------
    async def opening_line(self) -> str:
        return await self._persona(allowed_layer=1, transcript=[], learner_text=None,
                                   turn_index=0, ended_on=None)

    # -- one learner turn --------------------------------------------------
    async def turn(self, prior_state: dict[str, Any], learner_text: str,
                   transcript: list[dict[str, Any]]) -> tuple[dict[str, Any], str]:
        state = await self._director(prior_state, learner_text, transcript)
        reply = await self._persona(
            allowed_layer=state["allowed_layer"],
            transcript=transcript,
            learner_text=learner_text,
            turn_index=state.get("turn_count", len(transcript)),
            ended_on=state.get("ended_on"),
        )
        return state, reply

    # -- end: evaluator then coach ----------------------------------------
    async def debrief(self, final_state: dict[str, Any],
                      transcript: list[dict[str, Any]]
                      ) -> tuple[dict[str, Any], dict[str, Any]]:
        evaluation = await self._evaluator(final_state, transcript)
        coach = await self._coach(final_state, transcript)
        return evaluation, coach

    # ---- individual agents ----------------------------------------------
    async def _persona(self, *, allowed_layer: int, transcript, learner_text,
                       turn_index: int, ended_on: str | None) -> str:
        system = prompts.persona_system(
            stk=self.ctx["stakeholder"], persona=self.ctx["persona"],
            misconception=self.ctx["misconception"], allowed_layer=allowed_layer)
        meta = {
            "agent": "persona", "allowed_layer": allowed_layer,
            "turn_index": turn_index, "learner_text": learner_text or "",
            "ended_on": ended_on,
        }
        reply = await self.llm.complete(system, _persona_messages(transcript, learner_text), meta=meta)
        return reply.strip()

    async def _director(self, prior_state, learner_text, transcript) -> dict[str, Any]:
        system = prompts.director_system(
            learning_objectives=self.ctx["learning_objectives"],
            misconception=self.ctx["misconception"],
            hidden_agenda=self.ctx["stakeholder"].get("hidden_agenda", ""),
            struggle_budget=self.ctx["struggle_budget"],
            turn_cap=self.ctx["turn_cap"])
        convo = _transcript_text(transcript)
        user = (f"Conversation so far:\n{convo}\n\nLatest learner message:\n{learner_text}\n\n"
                f"Prior director state: {json.dumps(prior_state)}\n\nReturn the updated JSON state.")
        meta = {
            "agent": "director", "prior_state": prior_state,
            "learner_text": learner_text,
            "struggle_budget": self.ctx["struggle_budget"],
            "turn_cap": self.ctx["turn_cap"],
        }
        raw = await self.llm.complete(system, [{"role": "user", "content": user}], meta=meta)
        state = _extract_json(raw)
        # Normalise / harden against a real model omitting fields.
        return _normalise_state(prior_state, state)

    async def _evaluator(self, final_state, transcript) -> dict[str, Any]:
        system = prompts.evaluator_system(sc3_ruling=self.ctx.get("sc3_ruling"))
        user = f"Transcript:\n{_transcript_text(transcript)}\n\nProduce the evaluation JSON."
        meta = {"agent": "evaluator", "final_state": final_state, "transcript": transcript}
        raw = await self.llm.complete(system, [{"role": "user", "content": user}], meta=meta)
        return _extract_json(raw)

    async def _coach(self, final_state, transcript) -> dict[str, Any]:
        system = prompts.coach_system(ended_on=final_state.get("ended_on"))
        user = f"Transcript:\n{_transcript_text(transcript)}\n\nProduce the debrief JSON."
        meta = {"agent": "coach", "final_state": final_state, "transcript": transcript}
        raw = await self.llm.complete(system, [{"role": "user", "content": user}], meta=meta)
        return _extract_json(raw)


def _normalise_state(prior: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    base = director_engine.initial_state()
    base.update(prior or {})
    base.update(state or {})
    # keep turn_count monotonic even if a real model forgets it
    base["turn_count"] = max(int(prior.get("turn_count", 0)) + 1, int(state.get("turn_count", 0)))
    return base

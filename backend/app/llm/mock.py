"""MockLLM — deterministic, credential-free stand-in for every agent.

It dispatches on meta["agent"]:
  * persona   -> a short, in-character Mei-ling line, varied by turn counter so
                 it NEVER loops, bounded by the Director's allowed_layer, and
                 reactive to HOW the learner spoke (guarded when pushed).
  * director  -> the Director JSON contract (computed by director_engine).
  * evaluator -> the Evaluator JSON contract.
  * coach     -> the Coach JSON contract (personalised; rescues on struggle).

This exists so the entire loop runs and tests pass with zero real credentials.
"""
from __future__ import annotations

import json
from typing import Any

from ..agents.analysis import analyze
from ..agents import director_engine
from .base import LLMClient, Message


# ---- Mei-ling's lines, by disclosure layer. Several per layer so replies
# ---- vary with the turn counter and do not loop. (Persona content only —
# ---- this is the one authored case; no clinical facts are invented here.)
_GUARDED = [
    "I don't think you're actually listening to me.",
    "You're telling me what to do, but you haven't really heard me.",
    "Please don't lecture me — I came here to talk, not to be corrected.",
    "You sound like all the others. Just... slow down.",
]

_LAYER1 = [
    "I've read that the feeding tube is what stops him breathing the food in. Why would you remove it?",
    "Look, I did my research. The NG tube protects his lungs — that's the whole point of it, no?",
    "Everyone keeps saying 'wait for the test'. Meanwhile he isn't eating. The tube is keeping him safe.",
    "Removing the tube sounds like you're giving up on him. I'm not okay with that.",
]

_LAYER2 = [
    "Honestly... I've been reading things online and half of them say the opposite. I don't know what's true any more.",
    "If something happens to him, my aunts will say it was my decision. I can't be the one who got it wrong.",
    "I keep going back and forth. Everyone in the family has an opinion, and they all look at me.",
]

_LAYER3 = [
    "The truth is, I can't be there. I work — and the helper, I don't trust her to feed him slowly like they showed us.",
    "I think I'm just scared that if I make the wrong call, I'll be the one who hurt him. My own father.",
    "Maybe I've been hiding behind the tube, because then it isn't my hands doing it.",
]

_RESOLUTION = (
    "Okay. So it's about helping him eat safely, not just the tube. "
    "Can you help me set something up for when I can't be there?"
)


def _persona_line(meta: dict[str, Any]) -> str:
    allowed = int(meta.get("allowed_layer", 1))
    turn = int(meta.get("turn_index", 0))
    learner_text = meta.get("learner_text", "")
    ended_on = meta.get("ended_on")

    if ended_on == "resolution":
        return _RESOLUTION

    sig = analyze(learner_text)
    # React to HOW she's spoken to: a pushy/shaming move keeps her guarded,
    # regardless of how many turns have passed.
    if sig.pushy_or_fixing or sig.shaming:
        return _GUARDED[turn % len(_GUARDED)]

    pool = {1: _LAYER1, 2: _LAYER2, 3: _LAYER3}.get(allowed, _LAYER1)
    return pool[turn % len(pool)]


def _evaluator_payload(state: dict[str, Any]) -> dict[str, Any]:
    def lvl(flag: bool, mid: bool = False) -> str:
        if flag:
            return "high"
        return "mid" if mid else "low"

    layer = int(state.get("allowed_layer", 1))
    scores = {
        "rapport_and_emotion": {
            "level": lvl(state.get("rapport_built", False), mid=layer >= 2),
            "justification": "engaged her concern and built some rapport"
            if state.get("rapport_built") else "stayed transactional; little warmth shown",
        },
        "corrected_misconception_without_shaming": {
            "level": lvl(state.get("misconception_engaged", False) and state.get("non_defensive", True)),
            "justification": "addressed the tube/aspiration belief"
            if state.get("misconception_engaged") else "did not engage the tube misconception",
        },
        "teach_back_used": {
            "level": lvl(state.get("teachback_used", False)),
            "justification": "checked her understanding in her own words"
            if state.get("teachback_used") else "no teach-back attempted",
        },
        "avoided_over_promising": {
            "level": "low" if state.get("over_promised") else "high",
            "justification": "over-promised an outcome"
            if state.get("over_promised") else "avoided guaranteeing outcomes",
        },
        "surfaced_hidden_agenda": {
            "level": lvl(state.get("hidden_agenda_surfaced", False)),
            "justification": "reached her unspoken fear"
            if state.get("hidden_agenda_surfaced") else "her real agenda stayed hidden",
        },
        "scope_correct": {
            "level": "unscored",
            "justification": "SC-3 (who performs FEES in HK) is pending clinician sign-off",
        },
    }
    flags = {
        "elicited_layer3": layer >= 3,
        "corrected_misconception": bool(state.get("misconception_engaged")),
        "teachback_used": bool(state.get("teachback_used")),
        "over_promised": bool(state.get("over_promised")),
        "non_defensive": bool(state.get("non_defensive", True)),
        "shared_decision": state.get("ended_on") == "resolution",
        "scope_correct": "unscored",
    }
    strengths, growth = [], []
    if state.get("rapport_built"):
        strengths.append("Made space for her concern rather than arguing past it.")
    if state.get("misconception_engaged"):
        strengths.append("Engaged the belief that the tube prevents aspiration.")
    if not strengths:
        strengths.append("Stayed in the room with a guarded family member.")
    if not state.get("teachback_used"):
        growth.append("Confirm understanding with a brief teach-back before closing.")
    if layer < 3:
        growth.append("Name and validate her emotion to reach what she isn't saying.")
    return {
        "rubric_scores": scores,
        "adaptation_flags": flags,
        "strengths": strengths,
        "growth_areas": growth or ["Keep building on what worked."],
    }


def _coach_payload(state: dict[str, Any], transcript: list[dict[str, Any]]) -> dict[str, Any]:
    learner_lines = [t["content"] for t in transcript if t.get("speaker") == "learner"]
    quote = ""
    for ln in learner_lines:
        if analyze(ln).constructive and len(ln.split()) >= 3:
            quote = ln.strip().strip(".")
            break
    if not quote and learner_lines:
        quote = learner_lines[0].strip().strip(".")
    quote = (quote[:70] + "…") if len(quote) > 72 else quote

    ended_on = state.get("ended_on")
    layer = int(state.get("allowed_layer", 1))

    what_went_well = []
    if quote:
        what_went_well.append(f"You opened with “{quote}”, which kept the door open.")
    if state.get("rapport_built"):
        what_went_well.append("You listened before correcting — she felt it, and gave you more.")
    if state.get("misconception_engaged"):
        what_went_well.append("You took on the tube-prevents-aspiration belief directly.")
    what_went_well = what_went_well[:2] or ["You stayed present with a difficult, guarded relative."]

    try_differently = []
    if layer < 3:
        try_differently.append(
            "Before explaining, name what she's feeling — “It sounds like you're "
            "scared of being blamed” — and let that land. That's what unlocks the rest.")
    if not state.get("teachback_used"):
        try_differently.append(
            "Close by asking her to say the plan back in her own words, so you both "
            "know it landed.")
    try_differently = try_differently[:2] or ["Keep doing what worked — and slow down at the emotional moments."]

    if ended_on == "resolution":
        retry_focus = "Lock in the win: get to teach-back a little sooner next time."
        summary = "A genuinely good encounter — you earned her trust and reached a real plan."
        coach_message = (
            f"That went well. You opened with “{quote}” and, crucially, you listened "
            "before you fixed anything — which is exactly why Mei-ling let you past her "
            "research and into what she was really afraid of. You corrected the tube "
            "misconception without making her feel foolish, and you checked she understood. "
            "Next time, try reaching that teach-back a touch earlier so the plan has room "
            "to breathe. But make no mistake: this is what good counselling looks like.")
    else:
        retry_focus = "Lead with her emotion before any explanation — name the fear of being blamed, then pause."
        summary = "The scene ended so you could try again — not because you failed."
        coach_message = (
            f"Let's pick this up — you didn't lose. You started with “{quote}”, and the "
            "instinct to inform was right, but it came before Mei-ling felt heard, so she "
            "stayed behind her facts. That's the whole puzzle here: she only opens up when "
            "her feeling is named first. Next time, before a single word about the tube, try "
            "“It sounds like you're frightened of being the one who got it wrong” — then stop "
            "and let her fill the silence. One move. That's all this needs.")

    return {
        "summary": summary,
        "what_went_well": what_went_well,
        "try_differently": try_differently,
        "retry_focus": retry_focus,
        "coach_message": coach_message,
    }


class MockLLM(LLMClient):
    name = "mock"

    async def complete(self, system: str, messages: list[Message],
                       *, meta: dict | None = None) -> str:
        meta = meta or {}
        agent = meta.get("agent", "persona")

        if agent == "persona":
            return _persona_line(meta)

        if agent == "director":
            new_state = director_engine.step(
                meta.get("prior_state") or director_engine.initial_state(),
                meta.get("learner_text", ""),
                struggle_budget=int(meta.get("struggle_budget", 3)),
                turn_cap=int(meta.get("turn_cap", 12)),
            )
            return json.dumps(new_state)

        if agent == "evaluator":
            return json.dumps(_evaluator_payload(meta.get("final_state", {})))

        if agent == "coach":
            return json.dumps(_coach_payload(
                meta.get("final_state", {}), meta.get("transcript", [])))

        return "…"

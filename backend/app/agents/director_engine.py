"""Deterministic Director logic for mock mode.

Encodes the two non-negotiable product rules:
  * Earned success — Mei-ling advances a disclosure layer ONLY on a genuinely
    good communication move (open question / real listening to reach L2; naming
    AND validating her emotion to reach L3). Layers are never skipped, and
    persistence alone earns nothing.
  * Struggle budget — the scene ends on a real resolution, OR after a tunable
    number of distinct failed approaches / the turn cap, in which case it ends
    on "struggle" and the Coach (not the persona) rescues the learner.

With a real LLM the Director *prompt* performs this judgement instead; this
module is the credential-free stand-in and the single source of truth tests
assert against.
"""
from __future__ import annotations

from typing import Any

from .analysis import analyze


def initial_state() -> dict[str, Any]:
    return {
        "allowed_layer": 1,
        "rapport_built": False,
        "misconception_engaged": False,
        "hidden_agenda_surfaced": False,
        "teachback_used": False,
        "over_promised": False,
        "non_defensive": True,
        "failed_approaches": 0,
        "turn_count": 0,
        "end_encounter": False,
        "ended_on": None,
        "director_note": "scene opened at layer 1",
    }


def step(prior: dict[str, Any], learner_text: str, *,
         struggle_budget: int, turn_cap: int) -> dict[str, Any]:
    s = analyze(learner_text)
    layer = int(prior.get("allowed_layer", 1))
    note = ""

    # --- disclosure gating (never skip a layer) --------------------------
    if layer < 2 and s.genuine_inquiry:
        layer = 2
        note = "advanced to L2: genuine open question / real listening"
    elif layer >= 2 and layer < 3 and s.named_and_validated:
        layer = 3
        note = "advanced to L3: named AND validated her emotion without judgement"
    else:
        if s.pushy_or_fixing:
            note = f"held at L{layer}: learner pushed/advised before earning it"
        elif s.shaming:
            note = f"held at L{layer}: learner was shaming/defensive"
        else:
            note = f"held at L{layer}: no qualifying move this turn"

    # --- sticky outcome flags --------------------------------------------
    rapport_built = bool(prior.get("rapport_built")) or layer >= 2
    misconception_engaged = bool(prior.get("misconception_engaged")) or s.engages_misconception
    hidden_agenda_surfaced = bool(prior.get("hidden_agenda_surfaced")) or layer >= 3
    teachback_used = bool(prior.get("teachback_used")) or s.teachback
    over_promised = bool(prior.get("over_promised")) or s.over_promise
    non_defensive = bool(prior.get("non_defensive", True)) and not s.shaming

    # --- struggle accounting ---------------------------------------------
    failed = int(prior.get("failed_approaches", 0))
    if not s.constructive:
        failed += 1  # a distinct unhelpful approach (pushy / shaming / over-promise)

    turn_count = int(prior.get("turn_count", 0)) + 1

    # --- end conditions ---------------------------------------------------
    resolution = layer >= 3 and teachback_used and misconception_engaged
    end_encounter = False
    ended_on: str | None = None
    if resolution:
        end_encounter, ended_on = True, "resolution"
        note = "resolution: reached her real concern, corrected the belief, checked understanding"
    elif failed >= struggle_budget or turn_count >= turn_cap:
        end_encounter, ended_on = True, "struggle"
        why = "struggle budget exhausted" if failed >= struggle_budget else "turn cap reached"
        note = f"ending on struggle ({why}) — hand to Coach to rescue, persona does NOT capitulate"

    return {
        "allowed_layer": layer,
        "rapport_built": rapport_built,
        "misconception_engaged": misconception_engaged,
        "hidden_agenda_surfaced": hidden_agenda_surfaced,
        "teachback_used": teachback_used,
        "over_promised": over_promised,
        "non_defensive": non_defensive,
        "failed_approaches": failed,
        "turn_count": turn_count,
        "end_encounter": end_encounter,
        "ended_on": ended_on,
        "director_note": note,
    }

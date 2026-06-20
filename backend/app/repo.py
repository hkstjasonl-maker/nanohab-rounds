"""Data access for the runtime loop. The backend runs as the trusted service
tier (service_role / BYPASSRLS), so it can preview the draft seed case to drive
the demo; RLS still protects any direct client access (see DECISIONS.md)."""
from __future__ import annotations

from typing import Any

from . import db

CASE_CODE = "HK-D12-01"


async def load_case_context(case_code: str = CASE_CODE) -> dict[str, Any]:
    """Assemble everything the agents need for the playable encounter."""
    case = await db.fetchrow("SELECT * FROM cases WHERE code = $1", case_code)
    if case is None:
        raise LookupError(f"case {case_code} not seeded")

    enc = await db.fetchrow(
        "SELECT * FROM case_encounters WHERE case_id = $1 ORDER BY ref LIMIT 1", case["id"])
    if enc is None:
        raise LookupError(f"case {case_code} has no playable encounter")

    stk = await db.fetchrow(
        "SELECT * FROM case_stakeholders WHERE case_id = $1 AND ref = $2",
        case["id"], enc["stakeholder_ref"])

    persona = await db.fetchrow("SELECT * FROM lib_personas WHERE id = $1", stk["persona_id"])
    misc = await db.fetchrow("SELECT * FROM lib_misconceptions WHERE id = $1", stk["misconception_id"])
    ruling = await db.fetchrow("SELECT ruling FROM global_rulings WHERE code = 'SC-3'")

    return {
        "case_id": case["id"],
        "case_code": case["code"],
        "case_title": case["title"],
        "case_status": case["status"],
        "encounter_id": enc["id"],
        "encounter_ref": enc["ref"],
        "stakeholder": dict(stk),
        "persona": dict(persona),
        "misconception": dict(misc),
        "learning_objectives": list(enc["learning_objectives"]),
        "task_ids": list(enc["task_ids"]),
        "turn_cap": enc["turn_cap"],
        "struggle_budget": enc["struggle_budget"],
        "sc3_ruling": ruling["ruling"] if ruling else None,
    }


# ---- sessions ----------------------------------------------------------
async def create_session(owner_id: str, case_encounter_id, *,
                         retry_of=None, retry_focus: str | None = None) -> dict[str, Any]:
    row = await db.fetchrow(
        """INSERT INTO sessions (case_encounter_id, owner_id, retry_of, retry_focus, director_state)
           VALUES ($1, $2, $3, $4, $5) RETURNING *""",
        case_encounter_id, owner_id, retry_of, retry_focus, {})
    return dict(row)


async def get_session(session_id, owner_id: str) -> dict[str, Any] | None:
    row = await db.fetchrow(
        "SELECT * FROM sessions WHERE id = $1 AND owner_id = $2", session_id, owner_id)
    return dict(row) if row else None


async def update_director_state(session_id, state: dict[str, Any]) -> None:
    await db.execute("UPDATE sessions SET director_state = $2 WHERE id = $1",
                     session_id, state)


async def end_session(session_id, ended_on: str) -> None:
    await db.execute(
        "UPDATE sessions SET status='ended', ended_on=$2, ended_at=now() WHERE id=$1",
        session_id, ended_on)


# ---- turns -------------------------------------------------------------
async def list_turns(session_id) -> list[dict[str, Any]]:
    rows = await db.fetch(
        "SELECT * FROM turns WHERE session_id = $1 ORDER BY idx", session_id)
    return [dict(r) for r in rows]


async def next_idx(session_id) -> int:
    row = await db.fetchrow(
        "SELECT COALESCE(MAX(idx), -1) + 1 AS n FROM turns WHERE session_id = $1", session_id)
    return int(row["n"])


async def add_turn(session_id, owner_id: str, idx: int, speaker: str,
                   content: str, director: dict | None = None) -> None:
    await db.execute(
        """INSERT INTO turns (session_id, owner_id, idx, speaker, content, director)
           VALUES ($1,$2,$3,$4,$5,$6)""",
        session_id, owner_id, idx, speaker, content, director)


# ---- evaluation / debrief ---------------------------------------------
async def save_evaluation(session_id, owner_id: str, payload: dict) -> None:
    await db.execute(
        "INSERT INTO evaluations (session_id, owner_id, payload) VALUES ($1,$2,$3)",
        session_id, owner_id, payload)


async def save_debrief(session_id, owner_id: str, payload: dict, retry_focus: str) -> None:
    await db.execute(
        """INSERT INTO debriefs (session_id, owner_id, payload, retry_focus)
           VALUES ($1,$2,$3,$4)""",
        session_id, owner_id, payload, retry_focus)


async def get_debrief(session_id) -> dict[str, Any] | None:
    row = await db.fetchrow(
        "SELECT * FROM debriefs WHERE session_id = $1 ORDER BY created_at DESC LIMIT 1",
        session_id)
    return dict(row) if row else None

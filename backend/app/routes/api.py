"""HTTP surface for the rehearsal loop:
  POST /api/sessions            start a session -> persona opening line
  POST /api/sessions/{id}/turn  learner text -> Director then Persona
  POST /api/sessions/{id}/end   Evaluator then Coach -> debrief
  POST /api/sessions/{id}/retry new linked session, surfaces prior retry focus
  POST /api/speech              text -> {audioUrl, visemes} for lip-sync
  GET  /api/case                case framing for the UI
"""
from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException

from .. import repo
from ..agents import director_engine
from ..agents.orchestrator import Orchestrator
from ..config import get_settings
from ..llm import get_llm
from ..models import (DebriefResponse, PersonaInfo, SessionState, SpeechRequest,
                      StartSessionRequest, TurnRequest, TurnResponse)
from ..speech import get_speech

router = APIRouter(prefix="/api")


def _owner(x_user_id: str | None) -> str:
    return x_user_id or get_settings().demo_user_id


def _persona_info(ctx) -> PersonaInfo:
    stk = ctx["stakeholder"]
    return PersonaInfo(
        display_name=stk["display_name"], role=stk["role"],
        demographics=stk.get("demographics"), languages=stk.get("languages"),
        persona_title=ctx["persona"]["title"])


def _public_director(state: dict) -> dict:
    """What the UI may see. The Director's steering is hidden; the depth meter
    only needs allowed_layer + the outcome booleans."""
    keys = ("allowed_layer", "rapport_built", "misconception_engaged",
            "hidden_agenda_surfaced", "teachback_used", "non_defensive",
            "failed_approaches", "end_encounter", "ended_on")
    return {k: state.get(k) for k in keys}


@router.get("/health")
async def health():
    s = get_settings()
    return {"status": "ok", "llm": s.resolved_llm_provider(),
            "speech": s.resolved_speech_provider()}


@router.get("/case")
async def case_info(case_code: str = "HK-D12-01"):
    try:
        ctx = await repo.load_case_context(case_code)
    except LookupError as e:
        raise HTTPException(404, str(e))
    return {
        "case_code": ctx["case_code"], "case_title": ctx["case_title"],
        "case_status": ctx["case_status"], "encounter_ref": ctx["encounter_ref"],
        "persona": _persona_info(ctx).model_dump(),
        "learning_objectives": ctx["learning_objectives"],
        "turn_cap": ctx["turn_cap"], "struggle_budget": ctx["struggle_budget"],
        "scope_scored": ctx["sc3_ruling"] is not None,
    }


@router.post("/sessions", response_model=SessionState)
async def start_session(req: StartSessionRequest,
                        x_user_id: str | None = Header(default=None)):
    owner = _owner(x_user_id)
    try:
        ctx = await repo.load_case_context(req.case_code)
    except LookupError as e:
        raise HTTPException(404, str(e))

    session = await repo.create_session(owner, ctx["encounter_id"])
    await repo.update_director_state(session["id"], director_engine.initial_state())

    orch = Orchestrator(get_llm(), ctx)
    opening = await orch.opening_line()
    await repo.add_turn(session["id"], owner, 0, "persona", opening, None)

    return SessionState(
        session_id=str(session["id"]), persona=_persona_info(ctx),
        opening_line=opening, allowed_layer=1, turn_cap=ctx["turn_cap"],
        turn_index=0, retry_focus=session.get("retry_focus"),
        retry_of=str(session["retry_of"]) if session.get("retry_of") else None,
        case_code=ctx["case_code"], case_title=ctx["case_title"])


@router.post("/sessions/{session_id}/turn", response_model=TurnResponse)
async def take_turn(session_id: str, req: TurnRequest,
                    x_user_id: str | None = Header(default=None)):
    owner = _owner(x_user_id)
    session = await repo.get_session(session_id, owner)
    if session is None:
        raise HTTPException(404, "session not found")
    if session["status"] == "ended":
        raise HTTPException(409, "session already ended")

    ctx = await repo.load_case_context()
    transcript = await repo.list_turns(session_id)
    prior_state = session["director_state"] or director_engine.initial_state()

    orch = Orchestrator(get_llm(), ctx)
    state, reply = await orch.turn(prior_state, req.text, transcript)

    # persist: learner turn (with the director output), then persona reply
    idx = await repo.next_idx(session_id)
    await repo.add_turn(session_id, owner, idx, "learner", req.text, state)
    await repo.add_turn(session_id, owner, idx + 1, "persona", reply, None)
    await repo.update_director_state(session_id, state)
    if state.get("end_encounter"):
        await repo.end_session(session_id, state.get("ended_on") or "struggle")

    return TurnResponse(
        persona_reply=reply, allowed_layer=state["allowed_layer"],
        turn_index=state.get("turn_count", idx), end_encounter=bool(state.get("end_encounter")),
        ended_on=state.get("ended_on"), director=_public_director(state))


@router.post("/sessions/{session_id}/end", response_model=DebriefResponse)
async def end_session(session_id: str, x_user_id: str | None = Header(default=None)):
    owner = _owner(x_user_id)
    session = await repo.get_session(session_id, owner)
    if session is None:
        raise HTTPException(404, "session not found")

    ctx = await repo.load_case_context()
    transcript = await repo.list_turns(session_id)
    final_state = session["director_state"] or director_engine.initial_state()
    # If the learner ends manually before a natural end, settle ended_on.
    ended_on = session.get("ended_on") or final_state.get("ended_on") or "struggle"
    final_state["ended_on"] = ended_on

    orch = Orchestrator(get_llm(), ctx)
    evaluation, coach = await orch.debrief(final_state, transcript)

    retry_focus = coach.get("retry_focus", "")
    await repo.save_evaluation(session_id, owner, evaluation)
    await repo.save_debrief(session_id, owner, coach, retry_focus)
    if session["status"] != "ended":
        await repo.end_session(session_id, ended_on)

    return DebriefResponse(ended_on=ended_on, evaluation=evaluation,
                           coach=coach, retry_focus=retry_focus)


@router.post("/sessions/{session_id}/retry", response_model=SessionState)
async def retry_session(session_id: str, x_user_id: str | None = Header(default=None)):
    owner = _owner(x_user_id)
    prior = await repo.get_session(session_id, owner)
    if prior is None:
        raise HTTPException(404, "session not found")
    debrief = await repo.get_debrief(session_id)
    retry_focus = (debrief or {}).get("retry_focus") or prior.get("retry_focus")

    ctx = await repo.load_case_context()
    session = await repo.create_session(
        owner, ctx["encounter_id"], retry_of=prior["id"], retry_focus=retry_focus)
    await repo.update_director_state(session["id"], director_engine.initial_state())

    orch = Orchestrator(get_llm(), ctx)
    opening = await orch.opening_line()
    await repo.add_turn(session["id"], owner, 0, "persona", opening, None)

    return SessionState(
        session_id=str(session["id"]), persona=_persona_info(ctx),
        opening_line=opening, allowed_layer=1, turn_cap=ctx["turn_cap"],
        turn_index=0, retry_focus=retry_focus,
        retry_of=str(prior["id"]), case_code=ctx["case_code"], case_title=ctx["case_title"])


@router.post("/speech")
async def speech(req: SpeechRequest):
    return await get_speech().synthesize(req.text)

"""End-to-end API tests of the full rehearsal loop (mock LLM, real local DB)."""
import pytest

GOOD = [
    "Thanks for coming in. Can you tell me what worries you most about his feeding right now?",
    "It sounds like you're really frightened of being blamed. That makes complete sense, anyone would.",
    "Many families believe the tube stops food going into the lungs, but the NG tube doesn't prevent saliva or reflux aspiration. Can you tell me back in your own words what you understand?",
]

PUSHY = [
    "You're wrong, the tube doesn't prevent aspiration. You need to accept that.",
    "Listen to me, you have to let us remove it. Trust me.",
    "You should just stop worrying, there's nothing to worry about.",
    "I already told you, you have to remove it.",
]


async def test_health_reports_mock_by_default(client):
    r = await client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["llm"] == "mock"


async def test_case_is_draft_and_scope_unscored(client):
    r = await client.get("/api/case")
    body = r.json()
    assert body["case_code"] == "HK-D12-01"
    assert body["case_status"] == "draft"          # never published by the build
    assert body["scope_scored"] is False           # SC-3 pending


async def test_good_transcript_reaches_resolution_and_persona_never_loops(client):
    s = (await client.post("/api/sessions", json={})).json()
    sid = s["session_id"]
    assert s["opening_line"]
    replies = [s["opening_line"]]
    last = None
    for t in GOOD:
        r = (await client.post(f"/api/sessions/{sid}/turn", json={"text": t})).json()
        replies.append(r["persona_reply"])
        last = r
    assert last["end_encounter"] is True
    assert last["ended_on"] == "resolution"
    assert last["allowed_layer"] == 3
    # Persona must NOT loop.
    assert len(set(replies)) == len(replies)

    d = (await client.post(f"/api/sessions/{sid}/end")).json()
    assert d["ended_on"] == "resolution"
    assert d["retry_focus"]
    assert d["evaluation"]["adaptation_flags"]["elicited_layer3"] is True
    assert d["evaluation"]["rubric_scores"]["scope_correct"]["level"] == "unscored"


async def test_pushy_transcript_ends_on_struggle_with_rescue(client):
    s = (await client.post("/api/sessions", json={})).json()
    sid = s["session_id"]
    ended = None
    for t in PUSHY:
        r = (await client.post(f"/api/sessions/{sid}/turn", json={"text": t})).json()
        if r["end_encounter"]:
            ended = r
            break
    assert ended is not None
    assert ended["ended_on"] == "struggle"
    assert ended["allowed_layer"] == 1            # never opened up
    d = (await client.post(f"/api/sessions/{sid}/end")).json()
    assert d["ended_on"] == "struggle"
    # The Coach rescues: a concrete, achievable retry focus + supportive prose.
    assert d["retry_focus"]
    assert "lose" not in d["coach"]["coach_message"].lower() or "didn't lose" in d["coach"]["coach_message"].lower()
    assert d["evaluation"]["adaptation_flags"]["elicited_layer3"] is False


async def test_retry_links_and_surfaces_prior_focus(client):
    s = (await client.post("/api/sessions", json={})).json()
    sid = s["session_id"]
    for t in PUSHY:
        await client.post(f"/api/sessions/{sid}/turn", json={"text": t})
    d = (await client.post(f"/api/sessions/{sid}/end")).json()
    rt = (await client.post(f"/api/sessions/{sid}/retry")).json()
    assert rt["retry_of"] == sid
    assert rt["retry_focus"] == d["retry_focus"]
    assert rt["turn_index"] == 0


async def test_speech_mock_returns_visemes(client):
    r = await client.post("/api/speech", json={"text": "I can't be there to feed him."})
    body = r.json()
    assert body["provider"] == "mock"
    assert len(body["visemes"]) > 5
    assert all(0 <= v["visemeId"] <= 7 for v in body["visemes"])
    assert body["visemes"] == sorted(body["visemes"], key=lambda v: v["offsetMs"])

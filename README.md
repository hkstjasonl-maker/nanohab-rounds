# NanoHab Rounds — MVP

A text-first clinical-communication rehearsal simulator. A speech-therapy
learner has a typed conversation with a simulated patient's family member,
then receives a structured, personal debrief and can retry.

**Locale:** Hong Kong · **Domain:** adult dysphagia · **Case:** `HK-D12-01`
(the learner counsels Mei-ling, the patient's daughter, who wants a feeding
tube kept for reasons she won't volunteer).

The whole system **builds, runs, and passes tests with zero real credentials**
— it ships with a `MockLLM` and a mock speech/viseme generator. Add an
`ANTHROPIC_API_KEY` (and optionally Azure Speech) to swap in the real clients;
no code change beyond environment variables.

---

## Quick start

### Option A — Docker (one command)
```bash
docker compose up --build
# → Postgres (schema applied + HK-D12-01 seeded, status=draft)
# → API + SPA at http://localhost:8000
```

### Option B — local dev (Postgres + backend + Vite)
```bash
# 1. Postgres with the migrations applied (any local Postgres works):
psql "$DATABASE_URL" -f db/migrations/000_roles.sql
psql "$DATABASE_URL" -f db/migrations/001_rounds_mvp_schema.sql
psql "$DATABASE_URL" -f db/migrations/002_seed_mvp.sql

# 2. Backend
cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgresql://rounds:rounds@localhost:5432/rounds
uvicorn app.main:app --reload --port 8000

# 3. Frontend (separate terminal) — proxies /api to :8000
cd frontend
npm install
npm run dev   # http://localhost:5173
```

For a single-container demo, `npm run build` in `frontend/` and the FastAPI
service will serve `frontend/dist` itself at `/`.

---

## The loop

```
POST /api/sessions            start → persona's opening line
POST /api/sessions/{id}/turn  learner text → Director (gating) then Persona (reply)
POST /api/sessions/{id}/end   Evaluator then Coach → debrief
POST /api/sessions/{id}/retry new linked session, surfaces the prior retry focus
POST /api/speech              text → { audioUrl, visemes } for avatar lip-sync
GET  /api/case                case framing for the UI
```

### Four agents
- **Persona** (every turn) voices *one person*, Mei-ling. Never knows it is a
  training tool, never relents to unearned effort. Reveals up to the layer the
  Director permits.
- **Director** (every turn, hidden) steers toward the learning outcomes, gates
  the three disclosure layers (**earned success** — never skipped, persistence
  alone earns nothing), and ends the scene on a real resolution *or* when the
  **struggle budget** is exhausted.
- **Evaluator** (encounter end) scores a fixed formative rubric — no grade, no
  pass/fail. `scope_correct` stays **unscored** until SC-3 is ruled.
- **Coach** (encounter end) gives the warm, specific debrief the product lives
  on, and on a struggle ending *rescues* the learner with one achievable focus.

The Persona and Director are deliberately **split**: a struggling learner is
rescued by the Coach ending the scene — never by the patient caving.

---

## Tests
```bash
cd backend && . .venv/bin/activate
export DATABASE_URL=postgresql://rounds:rounds@localhost:5432/rounds
pytest -q
```
Covers: the earned-success path reaching Layer 3 + resolution; a pushy/flailing
path never advancing and ending on struggle with a rescuing debrief; the
non-looping persona; RLS isolation; and the publish gate refusing an unsigned
case.

---

## Configuration
See `.env.example`. Key switches:
- `LLM_PROVIDER=auto|mock|anthropic` (+ `ANTHROPIC_API_KEY`)
- `SPEECH_PROVIDER=auto|mock|azure` (+ `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION`)
- `DATABASE_URL` — **local/Dockerised Postgres only.**

## Deploy
`deploy.sh` is a Cloud Run (asia-southeast1) template — a morning one-liner
that needs your gcloud auth and a provisioned database. The build does **not**
deploy. `HK-D12-01` ships as **draft** and cannot be published until a
registered clinician signs it off and SC-3 is ruled (see `MORNING.md`).

See `DECISIONS.md` for engineering choices and `MORNING.md` for the handoff.

# ☀️ MORNING.md — NanoHab Rounds

Good morning. The MVP is built, runs, and tests green — **no credentials
required**. Here's the state of things.

---

## ✅ Built & verified

- **Full rehearsal loop, end-to-end, on mocks:** start → multi-turn
  conversation → debrief → retry. Verified via the API and the built SPA.
- **Earned success works.** A "good" transcript (open question → name +
  validate emotion → teach-back) climbs **Layer 1 → 2 → 3** and ends on a real
  **resolution**. A "pushy/flailing" transcript **never advances past Layer 1**
  and ends on **struggle**, with a *rescuing* Coach debrief — the patient never
  caves. (Tests assert both.)
- **Persona does not loop** — replies vary by turn counter (asserted).
- **Database:** schema + `HK-D12-01` seed apply cleanly to Postgres. Case is
  **`draft`** and was never published.
- **Security:** RLS forced on every table; authenticated users can't read the
  draft case or other users' sessions; can't write protected tables; can't
  execute the publish RPC; and the publish RPC **refuses the unsigned case**
  (two locks: version-bound sign-off + no open SC-3 flag). All asserted.
- **Single container, one URL:** FastAPI serves the API and the React SPA.
- **20/20 tests passing.**

```
backend/  FastAPI + 4 agents + LLM/speech adapters + tests
db/       000_roles, 001_schema, 002_seed (HK-D12-01)
frontend/ React/Vite SPA (avatar + viseme lip-sync + depth meter + debrief)
Dockerfile · docker-compose.yml · deploy.sh · .env.example
```

## ▶️ Run the demo

```bash
# easiest — one command (needs a working Docker daemon):
docker compose up --build           # → http://localhost:8000

# or local dev:
#  apply db/migrations/*.sql to a local Postgres, then:
cd backend && python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgresql://rounds:rounds@localhost:5432/rounds
uvicorn app.main:app --port 8000
cd ../frontend && npm install && npm run dev   # → http://localhost:5173

# tests:
cd backend && . .venv/bin/activate && pytest -q
```

> Note for this build environment: the Docker **daemon wasn't available**, so I
> validated everything against a **local Postgres 16** cluster instead (schema,
> seed, RLS, publish gate, and the full API loop all pass against it). The
> Docker/compose files are written and correct but were not run here — please
> `docker compose up --build` once on a machine with Docker to confirm the
> container path. Backend tests + frontend build were run and pass.

## 🔧 Key decisions (full list in `DECISIONS.md`)
- Mock-first spine: `LLMClient` interface, default `MockLLM`; deterministic
  pedagogy (`agents/analysis.py` + `agents/director_engine.py`) so the loop is
  runnable and assertable with no key. Swap to real with one env var.
- Struggle budget & turn cap are **DB columns** (tunable), not buried constants.
- Backend runs as `service_role` so it can preview the draft case for the demo;
  RLS still blocks direct client access to drafts.
- Abstract SVG avatar (not a real person), viseme lip-sync, in-memory state only.

## ⚠️ NEEDS YOU (human-gated by design)

1. **Secrets (optional — all mocked today).** Add to `.env` to go live:
   - `ANTHROPIC_API_KEY` → real Persona/Director/Evaluator/Coach.
   - `AZURE_SPEECH_KEY` + `AZURE_SPEECH_REGION` → real TTS visemes (also
     `pip install azure-cognitiveservices-speech`, kept out of requirements to
     keep the mock build light).
2. **Dr Wang must sign off `HK-D12-01` before it can be published.** The gate is
   built but not fired. To publish (as `service_role`):
   ```sql
   SELECT svc_record_signoff(id,'Dr Wang','registered clinician')
     FROM cases WHERE code='HK-D12-01';
   -- then resolve the SC-3 SIGN_OFF flag, then:
   SELECT svc_publish_case(id) FROM cases WHERE code='HK-D12-01';
   ```
   Until then the case stays **draft** and is invisible to end users.
3. **SC-3 must be ruled before scope is scored.** "Who performs FEES in HK" is
   unresolved (`global_rulings`), so the Evaluator marks `scope_correct` as
   **`unscored`** rather than guessing. Rule it, then update the ruling row.
4. **Deploy is a one-liner you run.** It needs your gcloud auth + a provisioned
   DB (local/Cloud SQL/Supabase — apply `db/migrations/*` first):
   ```bash
   DATABASE_URL=... PROJECT_ID=... ./deploy.sh   # Cloud Run, asia-southeast1
   ```
5. **Cap. 651 re-review trigger date: 31 July 2026** (recorded as an ethics flag
   on the case). Calendar it; `svc_flag_for_rereview` reverts the case to draft
   when the time comes.

## 🚫 What I did NOT do (by design)
No clinical content invented · no case published · no prod/cloud DB touched ·
no real patient data · no deploy. Only the one fictional seed case was wired.

— built overnight; left clean and stopped.

# DECISIONS — NanoHab Rounds MVP build

Engineering choices made autonomously during the overnight build. Where the
brief left a fork, I took the simpler, more standard option and noted it here.

## Stack & shape
- **FastAPI (async) + asyncpg**, no ORM. The schema is hand-written SQL (the
  brief wants Supabase-compatible SQL + RLS + SECURITY DEFINER RPCs, which an
  ORM would only obscure). asyncpg is the lean async Postgres driver.
- **One container, one URL.** FastAPI serves the built React SPA from
  `frontend/dist` at `/` and the API under `/api`, so hosting later is a single
  Cloud Run deploy behind one subdomain (per the brief).
- **React + Vite, plain CSS** (no Tailwind/UI kit) to keep the build
  dependency-light and the design tokens explicit. In-memory state only — no
  localStorage/sessionStorage, as required.

## The mock-first spine
- **`LLMClient` interface with `complete(system, messages, *, meta)`.** The
  real `AnthropicLLM` ignores `meta` so the prompt stays pristine; the
  `MockLLM` uses `meta` (agent name, director state, transcript) to produce
  deterministic, contract-valid output with no key. Provider chosen at startup
  by env; default **mock** (auto-promotes to real iff a key is present).
- **The pedagogy lives in deterministic, testable Python for mock mode:**
  - `agents/analysis.py` — communication-quality heuristics (open question,
    naming+validating emotion, pushy/fixing, shaming, teach-back, …).
  - `agents/director_engine.py` — the earned-success + struggle-budget rules.
  This is the single source of truth tests assert against. With a real key the
  Director/Persona *prompts* do this judgement instead; the engine isn't used
  for gating. This is what lets the whole loop run and be asserted all night
  with no credentials.
- **Struggle budget & turn cap are DB columns** on `case_encounters`
  (`struggle_budget`, `turn_cap`), not magic numbers buried in a prompt — so
  they're tunable for the pilot, as the brief insists.

## Security model
- **RLS enabled + FORCED on every table.** Authenticated users can read only
  `status='approved'` cases and their **own** runtime rows. All privileged
  writes go through four `SECURITY DEFINER` RPCs
  (`svc_publish_case`, `svc_record_signoff`, `svc_bump_case_version`,
  `svc_flag_for_rereview`) with `EXECUTE` revoked from public/anon/authenticated
  and granted only to `service_role`.
- **Auth shim for local Postgres.** Real Supabase provides `auth.uid()`; locally
  I added a minimal `auth.uid()` that reads a JWT claim or the `app.user_id`
  GUC. On real Supabase the shim is harmlessly shadowed.
- **The publish gate has two locks:** it refuses unless (a) a clinician sign-off
  exists **bound to the case's current version**, and (b) no open `SIGN_OFF`
  verify flag remains (SC-3). Any case edit bumps the version and reverts
  `approved → draft`, invalidating a stale sign-off.
- **Backend runs as `service_role` (BYPASSRLS).** This mirrors a Supabase
  backend using the service key. *Consequence:* the trusted backend can preview
  the **draft** seed case to drive the demo, while RLS still blocks any direct
  client (anon/authenticated) access to drafts. Tests exercise the
  authenticated path directly against the DB to prove the policies hold
  independently of the app tier.

## Migrations run privileged
- Postgres `FORCE ROW LEVEL SECURITY` blocks even the table owner, so
  schema/seed apply as a **superuser** (as they do in Supabase migrations and
  in the Docker init-scripts path). `000_roles.sql` bootstraps the
  anon/authenticated/service_role roles idempotently so a fresh Dockerised
  Postgres matches Supabase.

## Speech / lip-sync
- **`getSpeech(text) -> { audioUrl, visemes }`** is the integration point. Mock
  returns a deterministic, text-derived viseme timeline (8 mouth shapes) so the
  avatar animates with no Azure key and audioUrl is null. The real `AzureSpeech`
  path is implemented (viseme events, keys server-side, 22→8 shape folding) and
  selected iff key+region are present; its SDK is intentionally left out of
  `requirements.txt` to keep the mock build light (install when wiring voice).
  Voice is opt-in; the text path stands alone.

## Front-end
- **Abstract SVG avatar** (explicitly not a photo of a real person) with a
  viseme-driven mouth, a speaking indicator, and the concentric-ring
  **disclosure-depth meter** as the one bold element. Palette and type per the
  brief. Responsive, visible focus rings, `prefers-reduced-motion` honoured.

## Scope discipline (what I deliberately did NOT do)
- Wired up **exactly one** authored case (`HK-D12-01`). No cases 2–66, no
  invented clinical/legal facts, no "improved" clinical wording.
- Left the case **`draft`**; built the publish gate but never fired it.
- Used **local Postgres only**; did not touch any cloud/prod DB. (`ANTHROPIC_*`
  base URL was the only relevant env var present; no DB or Azure secrets were
  found or used.)
- Produced deploy artifacts but **did not deploy**.

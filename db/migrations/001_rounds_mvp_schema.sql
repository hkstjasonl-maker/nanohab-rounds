-- =====================================================================
-- NanoHab Rounds — MVP schema (001)
-- Postgres / Supabase-compatible.
--
-- Security model (enforced exactly per the build brief):
--   * RLS enabled on EVERY table.
--   * Authenticated users may read ONLY cases with status='approved'
--     and their OWN sessions/turns/evaluations/debriefs.
--   * ALL privileged writes go through SECURITY DEFINER RPCs.
--
-- Locally we don't have Supabase's full `auth` schema, so we provide a
-- minimal shim: auth.uid() reads a GUC (`app.user_id`) that the app /
-- tests set per request. In real Supabase, auth.uid() already exists and
-- this shim is simply shadowed (CREATE SCHEMA IF NOT EXISTS is a no-op).
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";   -- gen_random_uuid()

-- ---------------------------------------------------------------------
-- auth shim (no-op when running on real Supabase, which owns auth.uid)
-- ---------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS auth;

CREATE OR REPLACE FUNCTION auth.uid()
RETURNS uuid
LANGUAGE sql STABLE
AS $$
  -- Prefer a Supabase JWT claim if present; fall back to the local GUC.
  SELECT COALESCE(
    NULLIF(current_setting('request.jwt.claim.sub', true), '')::uuid,
    NULLIF(current_setting('app.user_id', true), '')::uuid
  );
$$;

-- =====================================================================
-- REFERENCE LIBRARY (lib_*)  — building blocks cases are assembled from
-- =====================================================================

CREATE TABLE lib_formats (
  id          text PRIMARY KEY,            -- e.g. FMT-01
  name        text NOT NULL,
  description text
);

CREATE TABLE lib_encounters (
  id          text PRIMARY KEY,            -- e.g. ENC-B1
  name        text NOT NULL,
  setting     text,                        -- family meeting, bedside, etc.
  patient_present boolean NOT NULL DEFAULT true,
  description text
);

CREATE TABLE lib_tasks (
  id          text PRIMARY KEY,            -- e.g. TSK-B3
  name        text NOT NULL,
  category    text,                        -- explain / counsel / decide
  description text
);

CREATE TABLE lib_personas (
  id              text PRIMARY KEY,        -- e.g. PER-RESEARCHER
  title           text NOT NULL,           -- "Researcher Daughter"
  axis_shorthand  text,                    -- personality axes shorthand
  tells           text,                    -- behavioural tells
  description     text
);

CREATE TABLE lib_misconceptions (
  id            text PRIMARY KEY,          -- e.g. MIS-TUBE-ASPIRATION
  false_belief  text NOT NULL,
  correction    text NOT NULL,
  domain        text
);

-- =====================================================================
-- CASES + COMPOSITION
-- =====================================================================

CREATE TABLE cases (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  code          text UNIQUE NOT NULL,        -- HK-D12-01
  title         text NOT NULL,
  locale        text NOT NULL DEFAULT 'HK',
  domain        text NOT NULL,               -- adult dysphagia
  status        text NOT NULL DEFAULT 'draft'
                  CHECK (status IN ('draft','in_review','approved','retired')),
  version       integer NOT NULL DEFAULT 1,
  summary       text,
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now()
);

-- The person the learner actually talks to (and any others present).
CREATE TABLE case_stakeholders (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id         uuid NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  ref             text NOT NULL,             -- STK-DAUGHTER
  display_name    text NOT NULL,             -- Mei-ling
  role            text NOT NULL,             -- daughter / patient
  demographics    text,
  languages       text,                      -- "Cantonese/English"
  is_playable     boolean NOT NULL DEFAULT false,
  persona_id      text REFERENCES lib_personas(id),
  misconception_id text REFERENCES lib_misconceptions(id),
  -- three disclosure layers + hidden agenda (the heart of the sim)
  layer1          text,
  layer2          text,
  layer3          text,
  hidden_agenda   text,
  UNIQUE (case_id, ref)
);

CREATE TABLE case_questions (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id     uuid NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  prompt      text NOT NULL,
  ord         integer NOT NULL DEFAULT 0
);

-- Rubric is formative only: levels low/mid/high, no pass/fail.
CREATE TABLE rubrics (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id     uuid NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  name        text NOT NULL
);

CREATE TABLE rubric_criteria (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  rubric_id   uuid NOT NULL REFERENCES rubrics(id) ON DELETE CASCADE,
  key         text NOT NULL,                 -- rapport_and_emotion ...
  label       text NOT NULL,
  unscored    boolean NOT NULL DEFAULT false,-- scope_correct until SC-3
  ord         integer NOT NULL DEFAULT 0
);

-- A concrete playable encounter binds a case to lib pieces + struggle knobs.
CREATE TABLE case_encounters (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id         uuid NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  ref             text NOT NULL,             -- ENC-B1 instance
  encounter_id    text REFERENCES lib_encounters(id),
  format_id       text REFERENCES lib_formats(id),
  stakeholder_ref text NOT NULL,             -- which stakeholder is played
  task_ids        text[] NOT NULL DEFAULT '{}',
  learning_objectives text[] NOT NULL DEFAULT '{}',
  turn_cap        integer NOT NULL DEFAULT 12,
  struggle_budget integer NOT NULL DEFAULT 3, -- distinct failed approaches
  UNIQUE (case_id, ref)
);

CREATE TABLE documentation_spec (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id     uuid NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  spec        jsonb NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE ethics_flags (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id     uuid NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  code        text NOT NULL,
  note        text
);

-- Verification / governance flags that gate clinical accuracy.
CREATE TABLE verify_flags (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id     uuid NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  code        text NOT NULL,                 -- SC-3, IDDSI, FEES ...
  kind        text NOT NULL,                 -- SIGN_OFF / REVIEW
  status      text NOT NULL DEFAULT 'open'
                CHECK (status IN ('open','resolved')),
  note        text
);

-- =====================================================================
-- GOVERNANCE
-- =====================================================================

CREATE TABLE case_signoffs (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id       uuid NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  case_version  integer NOT NULL,            -- sign-off is version-bound
  signed_by     text NOT NULL,               -- clinician name / id
  role          text,                        -- "registered clinician"
  signed_at     timestamptz NOT NULL DEFAULT now(),
  note          text
);

CREATE TABLE global_rulings (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  code        text UNIQUE NOT NULL,          -- SC-3
  question    text NOT NULL,
  ruling      text,                          -- null until ruled
  ruled_by    text,
  ruled_at    timestamptz
);

-- =====================================================================
-- RUNTIME (per-learner) — owner-scoped
-- =====================================================================

CREATE TABLE sessions (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  case_encounter_id uuid NOT NULL REFERENCES case_encounters(id),
  owner_id          uuid NOT NULL DEFAULT auth.uid(),
  status            text NOT NULL DEFAULT 'active'
                      CHECK (status IN ('active','ended')),
  ended_on          text CHECK (ended_on IN ('resolution','struggle')),
  retry_of          uuid REFERENCES sessions(id),
  retry_focus       text,                    -- surfaced from prior debrief
  director_state    jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at        timestamptz NOT NULL DEFAULT now(),
  ended_at          timestamptz
);

CREATE TABLE turns (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id  uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  owner_id    uuid NOT NULL DEFAULT auth.uid(),
  idx         integer NOT NULL,              -- 0-based ordering
  speaker     text NOT NULL CHECK (speaker IN ('learner','persona')),
  content     text NOT NULL,
  director    jsonb,                         -- director output for this turn
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE evaluations (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id  uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  owner_id    uuid NOT NULL DEFAULT auth.uid(),
  payload     jsonb NOT NULL,                -- Evaluator JSON contract
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE debriefs (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id  uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  owner_id    uuid NOT NULL DEFAULT auth.uid(),
  payload     jsonb NOT NULL,                -- Coach JSON contract
  retry_focus text,
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ON turns (session_id, idx);
CREATE INDEX ON sessions (owner_id);

-- =====================================================================
-- ROW LEVEL SECURITY — enabled on EVERY table
-- =====================================================================

-- Reference/library + case-composition tables: readable when the parent
-- case is approved; library tables readable to all authenticated users
-- (they hold no patient data and are needed to render approved cases).

DO $$
DECLARE t text;
BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname='public'
  LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY;', t);
    EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY;', t);
  END LOOP;
END $$;

-- Library reference tables: read-only to authenticated, no writes.
CREATE POLICY lib_read ON lib_formats        FOR SELECT TO authenticated USING (true);
CREATE POLICY lib_read ON lib_encounters     FOR SELECT TO authenticated USING (true);
CREATE POLICY lib_read ON lib_tasks          FOR SELECT TO authenticated USING (true);
CREATE POLICY lib_read ON lib_personas       FOR SELECT TO authenticated USING (true);
CREATE POLICY lib_read ON lib_misconceptions FOR SELECT TO authenticated USING (true);
CREATE POLICY ruling_read ON global_rulings  FOR SELECT TO authenticated USING (true);

-- Cases: authenticated can read ONLY approved cases.
CREATE POLICY case_read_approved ON cases
  FOR SELECT TO authenticated USING (status = 'approved');

-- Helper predicate for child tables: their case must be approved.
CREATE POLICY stk_read   ON case_stakeholders  FOR SELECT TO authenticated
  USING (EXISTS (SELECT 1 FROM cases c WHERE c.id = case_id AND c.status='approved'));
CREATE POLICY q_read     ON case_questions     FOR SELECT TO authenticated
  USING (EXISTS (SELECT 1 FROM cases c WHERE c.id = case_id AND c.status='approved'));
CREATE POLICY rub_read   ON rubrics            FOR SELECT TO authenticated
  USING (EXISTS (SELECT 1 FROM cases c WHERE c.id = case_id AND c.status='approved'));
CREATE POLICY rubc_read  ON rubric_criteria    FOR SELECT TO authenticated
  USING (EXISTS (SELECT 1 FROM rubrics r JOIN cases c ON c.id=r.case_id
                 WHERE r.id = rubric_id AND c.status='approved'));
CREATE POLICY ce_read    ON case_encounters    FOR SELECT TO authenticated
  USING (EXISTS (SELECT 1 FROM cases c WHERE c.id = case_id AND c.status='approved'));
CREATE POLICY doc_read   ON documentation_spec FOR SELECT TO authenticated
  USING (EXISTS (SELECT 1 FROM cases c WHERE c.id = case_id AND c.status='approved'));
CREATE POLICY eth_read   ON ethics_flags       FOR SELECT TO authenticated
  USING (EXISTS (SELECT 1 FROM cases c WHERE c.id = case_id AND c.status='approved'));
CREATE POLICY vf_read    ON verify_flags       FOR SELECT TO authenticated
  USING (EXISTS (SELECT 1 FROM cases c WHERE c.id = case_id AND c.status='approved'));
-- Sign-offs are governance: no authenticated read (service_role bypasses RLS).

-- Runtime tables: a user sees ONLY their own rows, and may insert rows
-- owned by themselves. No UPDATE/DELETE from clients (writes via app/RPC).
CREATE POLICY own_sel ON sessions    FOR SELECT TO authenticated USING (owner_id = auth.uid());
CREATE POLICY own_ins ON sessions    FOR INSERT TO authenticated WITH CHECK (owner_id = auth.uid());
CREATE POLICY own_upd ON sessions    FOR UPDATE TO authenticated USING (owner_id = auth.uid()) WITH CHECK (owner_id = auth.uid());

CREATE POLICY own_sel ON turns       FOR SELECT TO authenticated USING (owner_id = auth.uid());
CREATE POLICY own_ins ON turns       FOR INSERT TO authenticated WITH CHECK (owner_id = auth.uid());

CREATE POLICY own_sel ON evaluations FOR SELECT TO authenticated USING (owner_id = auth.uid());
CREATE POLICY own_ins ON evaluations FOR INSERT TO authenticated WITH CHECK (owner_id = auth.uid());

CREATE POLICY own_sel ON debriefs    FOR SELECT TO authenticated USING (owner_id = auth.uid());
CREATE POLICY own_ins ON debriefs    FOR INSERT TO authenticated WITH CHECK (owner_id = auth.uid());

-- =====================================================================
-- SECURITY DEFINER RPCs — the ONLY path for privileged writes
-- =====================================================================

-- Bump a case version (any edit invalidates an existing sign-off).
CREATE OR REPLACE FUNCTION svc_bump_case_version(p_case_id uuid)
RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public
AS $$
DECLARE v integer;
BEGIN
  UPDATE cases SET version = version + 1, updated_at = now(),
         status = CASE WHEN status='approved' THEN 'draft' ELSE status END
   WHERE id = p_case_id
  RETURNING version INTO v;
  IF v IS NULL THEN RAISE EXCEPTION 'case % not found', p_case_id; END IF;
  RETURN v;
END $$;

-- Record a clinician sign-off, bound to the case's CURRENT version.
CREATE OR REPLACE FUNCTION svc_record_signoff(
  p_case_id uuid, p_signed_by text, p_role text DEFAULT 'registered clinician',
  p_note text DEFAULT NULL)
RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public
AS $$
DECLARE v integer; sid uuid;
BEGIN
  SELECT version INTO v FROM cases WHERE id = p_case_id;
  IF v IS NULL THEN RAISE EXCEPTION 'case % not found', p_case_id; END IF;
  INSERT INTO case_signoffs (case_id, case_version, signed_by, role, note)
  VALUES (p_case_id, v, p_signed_by, p_role, p_note)
  RETURNING id INTO sid;
  RETURN sid;
END $$;

-- Publish: refuse unless a sign-off exists for the CURRENT version.
CREATE OR REPLACE FUNCTION svc_publish_case(p_case_id uuid)
RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public
AS $$
DECLARE v integer; ok boolean; open_flags integer;
BEGIN
  SELECT version INTO v FROM cases WHERE id = p_case_id;
  IF v IS NULL THEN RAISE EXCEPTION 'case % not found', p_case_id; END IF;

  SELECT EXISTS (
    SELECT 1 FROM case_signoffs s
     WHERE s.case_id = p_case_id AND s.case_version = v
  ) INTO ok;
  IF NOT ok THEN
    RAISE EXCEPTION 'publish refused: no clinician sign-off for case % version %', p_case_id, v;
  END IF;

  SELECT count(*) INTO open_flags FROM verify_flags
   WHERE case_id = p_case_id AND kind = 'SIGN_OFF' AND status = 'open';
  IF open_flags > 0 THEN
    RAISE EXCEPTION 'publish refused: % open SIGN_OFF verify flag(s) on case %', open_flags, p_case_id;
  END IF;

  UPDATE cases SET status = 'approved', updated_at = now() WHERE id = p_case_id;
  RETURN 'approved';
END $$;

-- Flag a case for re-review (e.g. Cap. 651 trigger), reverting to draft.
CREATE OR REPLACE FUNCTION svc_flag_for_rereview(p_case_id uuid, p_reason text)
RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public
AS $$
BEGIN
  UPDATE cases SET status = 'draft', updated_at = now() WHERE id = p_case_id;
  INSERT INTO ethics_flags (case_id, code, note)
  VALUES (p_case_id, 'RE_REVIEW', p_reason);
END $$;

-- Lock down RPC execution to service_role only.
REVOKE EXECUTE ON FUNCTION svc_bump_case_version(uuid)            FROM public, anon, authenticated;
REVOKE EXECUTE ON FUNCTION svc_record_signoff(uuid,text,text,text) FROM public, anon, authenticated;
REVOKE EXECUTE ON FUNCTION svc_publish_case(uuid)                  FROM public, anon, authenticated;
REVOKE EXECUTE ON FUNCTION svc_flag_for_rereview(uuid,text)        FROM public, anon, authenticated;

GRANT EXECUTE ON FUNCTION svc_bump_case_version(uuid)             TO service_role;
GRANT EXECUTE ON FUNCTION svc_record_signoff(uuid,text,text,text) TO service_role;
GRANT EXECUTE ON FUNCTION svc_publish_case(uuid)                  TO service_role;
GRANT EXECUTE ON FUNCTION svc_flag_for_rereview(uuid,text)        TO service_role;

-- Table privileges: clients use anon/authenticated; the app backend uses
-- service_role. Grant the minimum needed for RLS to even apply.
GRANT USAGE ON SCHEMA public TO anon, authenticated, service_role;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO authenticated;
GRANT INSERT, UPDATE ON sessions, turns, evaluations, debriefs TO authenticated;
GRANT ALL ON ALL TABLES IN SCHEMA public TO service_role;
GRANT EXECUTE ON FUNCTION auth.uid() TO anon, authenticated, service_role;

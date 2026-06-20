-- =====================================================================
-- 000 — bootstrap the Supabase-style roles the policies reference.
-- Idempotent; safe to run on a fresh Dockerised Postgres or an existing DB.
-- (On real Supabase these roles already exist and this is a no-op.)
-- =====================================================================
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='anon') THEN
    CREATE ROLE anon NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='authenticated') THEN
    CREATE ROLE authenticated NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='service_role') THEN
    CREATE ROLE service_role NOLOGIN BYPASSRLS; END IF;
END $$;

-- Let the application login role assume the service / authenticated roles.
-- (CURRENT_USER is the role running this init — POSTGRES_USER in Docker.)
DO $$
DECLARE me text := current_user;
BEGIN
  EXECUTE format('GRANT anon, authenticated, service_role TO %I', me);
EXCEPTION WHEN OTHERS THEN
  RAISE NOTICE 'role grant skipped: %', SQLERRM;
END $$;

"""Security model: RLS isolation + the publish gate.

These exercise the DB directly as the `authenticated` and `service_role` roles
(the login role `rounds` is a member of both), proving the policies and the
SECURITY DEFINER RPCs behave as specified — independent of the app tier.
"""
import uuid

import asyncpg
import pytest

USER_A = "00000000-0000-0000-0000-00000000aaaa"
USER_B = "00000000-0000-0000-0000-00000000bbbb"


async def _as_authenticated(conn, user_id):
    await conn.execute("RESET ROLE")
    await conn.execute("SELECT set_config('app.user_id', $1, false)", user_id)
    await conn.execute('SET ROLE "authenticated"')


async def _as_service(conn):
    await conn.execute("RESET ROLE")
    await conn.execute('SET ROLE "service_role"')


async def test_authenticated_cannot_read_draft_case(raw_conn):
    await _as_authenticated(raw_conn, USER_A)
    n = await raw_conn.fetchval("SELECT count(*) FROM cases")
    assert n == 0, "draft case must be invisible to authenticated users"


async def test_authenticated_cannot_read_others_sessions(raw_conn):
    # service tier seeds a session owned by USER_A
    await _as_service(raw_conn)
    ce = await raw_conn.fetchval("SELECT id FROM case_encounters LIMIT 1")
    sid = await raw_conn.fetchval(
        "INSERT INTO sessions (case_encounter_id, owner_id) VALUES ($1,$2) RETURNING id",
        ce, uuid.UUID(USER_A))

    # USER_B must not see it
    await _as_authenticated(raw_conn, USER_B)
    seen = await raw_conn.fetchval("SELECT count(*) FROM sessions WHERE id=$1", sid)
    assert seen == 0

    # USER_A sees their own
    await _as_authenticated(raw_conn, USER_A)
    seen_own = await raw_conn.fetchval("SELECT count(*) FROM sessions WHERE id=$1", sid)
    assert seen_own == 1

    await _as_service(raw_conn)
    await raw_conn.execute("DELETE FROM sessions WHERE id=$1", sid)


async def test_authenticated_cannot_write_protected_tables(raw_conn):
    await _as_authenticated(raw_conn, USER_A)
    with pytest.raises(asyncpg.PostgresError):
        await raw_conn.execute(
            "INSERT INTO cases (code,title,domain) VALUES ('X','x','x')")


async def test_authenticated_cannot_execute_publish_rpc(raw_conn):
    await _as_authenticated(raw_conn, USER_A)
    cid = await raw_conn.fetchval("SELECT id FROM cases WHERE code='HK-D12-01'")
    # even fetching the id may be blocked; get it via service if needed
    if cid is None:
        await _as_service(raw_conn)
        cid = await raw_conn.fetchval("SELECT id FROM cases WHERE code='HK-D12-01'")
        await _as_authenticated(raw_conn, USER_A)
    with pytest.raises(asyncpg.PostgresError):
        await raw_conn.fetchval("SELECT svc_publish_case($1)", cid)


async def test_publish_refuses_unsigned_case(raw_conn):
    await _as_service(raw_conn)
    cid = await raw_conn.fetchval("SELECT id FROM cases WHERE code='HK-D12-01'")
    with pytest.raises(asyncpg.PostgresError, match="no clinician sign-off"):
        await raw_conn.fetchval("SELECT svc_publish_case($1)", cid)


async def test_publish_still_refuses_with_open_signoff_flag(raw_conn):
    """Sign-off recorded, but the SC-3 SIGN_OFF verify flag is still open ->
    publish must still refuse (the gate has two locks)."""
    await _as_service(raw_conn)
    cid = await raw_conn.fetchval("SELECT id FROM cases WHERE code='HK-D12-01'")
    # record a sign-off for the current version
    await raw_conn.execute(
        "SELECT svc_record_signoff($1,'Dr Wang','registered clinician','test')", cid)
    with pytest.raises(asyncpg.PostgresError, match="open SIGN_OFF"):
        await raw_conn.fetchval("SELECT svc_publish_case($1)", cid)
    # cleanup the test sign-off so the seed stays pristine
    await raw_conn.execute("DELETE FROM case_signoffs WHERE case_id=$1 AND note='test'", cid)


async def test_case_stays_draft_after_failed_publishes(raw_conn):
    await _as_service(raw_conn)
    status = await raw_conn.fetchval("SELECT status FROM cases WHERE code='HK-D12-01'")
    assert status == "draft"

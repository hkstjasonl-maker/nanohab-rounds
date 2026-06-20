"""Async Postgres access via asyncpg.

The backend is the trusted service tier. It assumes the `service_role`
(BYPASSRLS) for its work — exactly like a Supabase backend using the
service key — while RLS remains in force for any direct client access.
Owner scoping is still written explicitly on every runtime row, and the
governance writes go exclusively through the SECURITY DEFINER RPCs.
"""
from __future__ import annotations

import json
from contextlib import asynccontextmanager
from typing import Any

import asyncpg

from .config import get_settings

_pool: asyncpg.Pool | None = None


async def _init_conn(conn: asyncpg.Connection) -> None:
    # Decode/encode jsonb transparently as Python objects.
    await conn.set_type_codec(
        "jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog"
    )
    role = get_settings().db_service_role
    # Assume the trusted service role for backend operations.
    try:
        await conn.execute(f'SET ROLE "{role}"')
    except asyncpg.PostgresError:
        # Role may not exist in a minimal DB; continue as the login role.
        pass


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            dsn=get_settings().database_url,
            min_size=1,
            max_size=10,
            init=_init_conn,
        )
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


@asynccontextmanager
async def acquire():
    pool = await get_pool()
    async with pool.acquire() as conn:
        yield conn


async def fetchrow(query: str, *args: Any) -> asyncpg.Record | None:
    async with acquire() as conn:
        return await conn.fetchrow(query, *args)


async def fetch(query: str, *args: Any) -> list[asyncpg.Record]:
    async with acquire() as conn:
        return await conn.fetch(query, *args)


async def execute(query: str, *args: Any) -> str:
    async with acquire() as conn:
        return await conn.execute(query, *args)

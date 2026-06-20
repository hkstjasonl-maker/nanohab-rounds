import os

import asyncpg
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ.setdefault("DATABASE_URL",
                      "postgresql://rounds:rounds@localhost:5432/rounds")
os.environ.setdefault("LLM_PROVIDER", "mock")

from app.main import app          # noqa: E402
from app.config import get_settings  # noqa: E402
from app import db                 # noqa: E402


@pytest_asyncio.fixture(autouse=True)
async def _reset_pool():
    # pytest-asyncio uses a fresh event loop per test; close the lazily-created
    # pool at teardown so the next test builds its own on its own loop.
    yield
    await db.close_pool()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def raw_conn():
    """A raw connection that does NOT assume service_role — used to exercise the
    authenticated-client RLS path directly against the DB."""
    conn = await asyncpg.connect(dsn=get_settings().database_url)
    try:
        yield conn
    finally:
        await conn.close()

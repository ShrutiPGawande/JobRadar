# Shared test fixtures: in-memory SQLite DB (+ PG-type shim), AsyncClient, auth_headers.
import json
import uuid as _uuid

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.dialects.postgresql import ARRAY as PGARRAY
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import CHAR, TEXT, TypeDecorator

from app.core.database import Base, get_db
from app import models as _models  # noqa: F401 — registers all six models on Base.metadata
from app.main import app


# --- SQLite test shim (QUALITY.md "Resolved open item" + DoD-19) -----------------------
# Models use PostgreSQL ARRAY/UUID types. For the SQLite test DB we map ARRAY -> JSON text
# and UUID -> CHAR(32). This is applied only in the test process; production models are untouched.
class _JSONArray(TypeDecorator):
    impl = TEXT
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else json.dumps(list(value))

    def process_result_value(self, value, dialect):
        return None if value is None else json.loads(value)


class _StrUUID(TypeDecorator):
    impl = CHAR(32)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return value.hex if isinstance(value, _uuid.UUID) else _uuid.UUID(str(value)).hex

    def process_result_value(self, value, dialect):
        return None if value is None else _uuid.UUID(value)


def _apply_sqlite_shim():
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, PGARRAY):
                col.type = _JSONArray()
            elif isinstance(col.type, PGUUID):
                col.type = _StrUUID()


_apply_sqlite_shim()


@pytest_asyncio.fixture
async def db_engine():
    # In-memory SQLite with a single shared connection (StaticPool) → a fresh, isolated DB per test.
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine):
    async with AsyncSession(db_engine, expire_on_commit=False) as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def client(db_session):
    # The endpoints and the test share one session so inserts are visible to requests.
    app.dependency_overrides[get_db] = lambda: db_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def auth_headers(client):
    res = await client.post(
        "/auth/register",
        json={"email": "testuser@test.com", "name": "Test User", "password": "password123"},
    )
    token = res.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}

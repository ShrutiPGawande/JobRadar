# Async SQLAlchemy engine, session factory, declarative Base, and get_db dependency (Source: ARCH.md §3.5/§5)
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import declarative_base

from app.core.config import settings

# Native async engine over the postgresql+asyncpg driver.
engine = create_async_engine(settings.DATABASE_URL, future=True)

# Per-request/background session factory; expire_on_commit=False keeps objects usable after commit.
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# Declarative base; all six models subclass this and are registered for Alembic autodiscovery.
Base = declarative_base()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield one AsyncSession per request and close it when the request completes."""
    async with AsyncSessionLocal() as session:
        yield session

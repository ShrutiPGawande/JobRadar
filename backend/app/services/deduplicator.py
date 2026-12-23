# Service — compute_hash() (SHA-256 of title|company|location) and is_duplicate() (Source: ARCH.md §3.6, DATA-MODEL.md).
import hashlib

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import Job


def compute_hash(title: str, company: str, location: str | None) -> str:
    """Deterministic SHA-256 of normalized title|company|location."""
    raw = (
        f"{title.lower().strip()}"
        f"|{company.lower().strip()}"
        f"|{(location or '').lower().strip()}"
    )
    return hashlib.sha256(raw.encode()).hexdigest()


async def is_duplicate(hash_: str, db: AsyncSession) -> bool:
    """Return True if a job with this hash already exists."""
    result = await db.execute(select(Job.id).where(Job.hash == hash_))
    return result.scalar_one_or_none() is not None

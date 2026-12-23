# Tests for services/deduplicator.py (QUALITY.md §5 deduplicator).
from app.models.job import Job
from app.services.deduplicator import compute_hash, is_duplicate


def test_hash_is_deterministic():
    assert compute_hash("Engineer", "Stripe", "Remote") == compute_hash("Engineer", "Stripe", "Remote")


def test_hash_case_and_whitespace_insensitive():
    assert compute_hash("engineer", "stripe", "remote") == compute_hash(
        "  Engineer  ", "  Stripe  ", "  Remote  "
    )


async def test_is_duplicate_false_for_new_hash(db_session):
    assert await is_duplicate("hash-that-does-not-exist", db_session) is False


async def test_is_duplicate_true_after_insert(db_session):
    h = compute_hash("Engineer", "Stripe", "Remote")
    db_session.add(
        Job(
            title="Engineer",
            company="Stripe",
            location="Remote",
            description="desc",
            url="https://example.com/1",
            source="remoteok",
            hash=h,
        )
    )
    await db_session.flush()
    assert await is_duplicate(h, db_session) is True

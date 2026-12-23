# Tests for routers/jobs.py (QUALITY.md §5 jobs router). Uses client + auth_headers fixtures.
import uuid

from sqlalchemy import select

from app.models.job import Job
from app.models.job_match import JobMatch
from app.models.user import User


async def _make_job(db_session) -> Job:
    job = Job(
        title="Backend Engineer",
        company="Stripe",
        location="Remote",
        description="desc",
        url="https://example.com/1",
        source="remoteok",
        hash=uuid.uuid4().hex,
        is_remote=True,
    )
    db_session.add(job)
    await db_session.flush()
    return job


async def test_get_jobs_envelope(client, auth_headers):
    res = await client.get("/jobs", headers=auth_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert {"success", "data", "meta"} <= set(body.keys())
    assert {"total", "page", "page_size", "total_pages"} <= set(body["meta"].keys())


async def test_get_jobs_without_token_401(client):
    res = await client.get("/jobs")
    assert res.status_code == 401
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "UNAUTHORIZED"


async def test_save_job_returns_201(client, auth_headers, db_session):
    job = await _make_job(db_session)
    user = (
        await db_session.execute(select(User).where(User.email == "testuser@test.com"))
    ).scalar_one()
    db_session.add(
        JobMatch(job_id=job.id, user_id=user.id, score=90, reasons=["r"], highlights=["h"], concerns=[])
    )
    await db_session.commit()

    res = await client.post(f"/jobs/{job.id}/save", headers=auth_headers)
    assert res.status_code == 201
    assert "saved_job_id" in res.json()["data"]


async def test_save_job_duplicate_409(client, auth_headers, db_session):
    job = await _make_job(db_session)
    await db_session.commit()

    first = await client.post(f"/jobs/{job.id}/save", headers=auth_headers)
    assert first.status_code == 201

    second = await client.post(f"/jobs/{job.id}/save", headers=auth_headers)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "JOB_ALREADY_SAVED"

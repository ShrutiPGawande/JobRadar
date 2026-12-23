# Tests for services/alerter.py (QUALITY.md §5 alerts system). No live WebSocket/email.
import uuid

from sqlalchemy import func, select

from app.core.security import hash_password
from app.models.alert import Alert
from app.models.job import Job
from app.models.job_match import JobMatch
from app.models.user import User
from app.services.alerter import send_alert


async def _seed(db_session):
    # email_alerts=False so, with no active WS connection, sent_via resolves to "websocket".
    user = User(
        email="alertuser@test.com",
        name="Alert User",
        hashed_password=hash_password("password123"),
        email_alerts=False,
    )
    db_session.add(user)
    await db_session.flush()
    job = Job(
        title="Backend Engineer",
        company="Stripe",
        location="Remote",
        description="desc",
        url="https://example.com/1",
        source="remoteok",
        hash=uuid.uuid4().hex,
    )
    db_session.add(job)
    await db_session.flush()
    match = JobMatch(job_id=job.id, user_id=user.id, score=88, reasons=["r1"], highlights=[], concerns=[])
    db_session.add(match)
    await db_session.flush()
    return user, job, match


async def test_send_alert_creates_alert_row(db_session):
    user, job, match = await _seed(db_session)
    await send_alert(user, job, match, db_session)

    alerts = (
        await db_session.execute(select(Alert).where(Alert.user_id == user.id))
    ).scalars().all()
    assert len(alerts) == 1
    assert alerts[0].sent_via == "websocket"
    assert alerts[0].score == match.score


async def test_duplicate_alert_not_sent(db_session):
    user, job, match = await _seed(db_session)
    await send_alert(user, job, match, db_session)
    await send_alert(user, job, match, db_session)

    count = await db_session.scalar(
        select(func.count()).select_from(Alert).where(Alert.user_id == user.id)
    )
    assert count == 1

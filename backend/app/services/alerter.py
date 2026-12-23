# Service — real-time WebSocket alerts + email alerts. ConnectionManager is a single module-level instance.
# (Source: ARCH.md §7, API-CONTRACTS.md §5, cursorrules WEBSOCKET RULES.)
import logging
from uuid import uuid4

from fastapi import WebSocket
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.alert import Alert
from app.models.job import Job
from app.models.job_match import JobMatch
from app.models.user import User

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}

    async def connect(self, user_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[str(user_id)] = websocket

    def disconnect(self, user_id: str):
        self.active_connections.pop(str(user_id), None)

    async def send_alert(self, user_id: str, payload: dict):
        ws = self.active_connections.get(str(user_id))
        if ws:
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect(str(user_id))


# Single module-level instance — never create more than one.
manager = ConnectionManager()


async def send_alert(user: User, job: Job, match: JobMatch, db: AsyncSession) -> None:
    """Dedup-check, push over WebSocket and/or email, and persist the Alert row. Never raises."""
    try:
        existing = await db.execute(
            select(Alert.id).where(Alert.user_id == user.id, Alert.job_id == job.id)
        )
        if existing.scalar_one_or_none() is not None:
            return  # never send a duplicate alert for the same (user, job)

        # One id shared by the pushed payload and the persisted row (API-CONTRACTS.md §5: alert_id = alerts.id).
        alert_id = uuid4()
        payload = {
            "type": "new_match",
            "alert_id": str(alert_id),
            "job": {
                "id": str(job.id),
                "title": job.title,
                "company": job.company,
                "location": job.location,
                "url": job.url,
                "source": job.source,
            },
            "score": match.score,
            "reasons": match.reasons or [],
        }

        ws_sent = False
        email_sent = False

        if str(user.id) in manager.active_connections:
            await manager.send_alert(str(user.id), payload)
            ws_sent = True

        if user.email_alerts is True:
            await send_email_alert(user, job, match)
            email_sent = True

        if ws_sent and email_sent:
            sent_via = "both"
        elif ws_sent:
            sent_via = "websocket"
        elif email_sent:
            sent_via = "email"
        else:
            sent_via = "websocket"

        alert = Alert(
            id=alert_id,
            user_id=user.id,
            job_id=job.id,
            score=match.score,
            sent_via=sent_via,
            is_read=False,
        )
        db.add(alert)
        await db.flush()
    except Exception as e:
        logger.error("send_alert failed for user=%s job=%s: %s", user.id, job.id, e)


async def send_email_alert(user: User, job: Job, match: JobMatch) -> None:
    """Send the alert email via Resend. Never raises."""
    try:
        import resend

        resend.api_key = settings.RESEND_API_KEY
        score = match.score
        reasons_html = "".join(f"<li>{r}</li>" for r in (match.reasons or []))
        html = f"""
        <h2>🎯 {score}% match — {job.title} at {job.company}</h2>
        <p><strong>Location:</strong> {job.location or 'Not specified'}</p>
        <ul>{reasons_html}</ul>
        <a href="{job.url}">View &amp; Apply</a>
        <hr>
        <small>Update your alert settings in JobRadar.</small>
        """
        resend.Emails.send(
            {
                "from": settings.FROM_EMAIL,
                "to": user.email,
                "subject": f"🎯 {score}% match — {job.title} at {job.company}",
                "html": html,
            }
        )
    except Exception as e:
        logger.error("send_email_alert failed for user=%s: %s", user.id, e)

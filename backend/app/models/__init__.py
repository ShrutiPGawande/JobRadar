# Models package — imports all six ORM models so Alembic autodiscovers them on Base.metadata.
from app.models.user import User
from app.models.user_profile import UserProfile
from app.models.job import Job
from app.models.job_match import JobMatch
from app.models.saved_job import SavedJob
from app.models.alert import Alert

__all__ = ["User", "UserProfile", "Job", "JobMatch", "SavedJob", "Alert"]

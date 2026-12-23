# Source of truth: DATA-MODEL.md — users table
import uuid

from sqlalchemy import Boolean, Column, DateTime, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    hashed_password = Column(String, nullable=True)  # null for Google OAuth users
    google_id = Column(String, nullable=True, unique=True)
    avatar_url = Column(String, nullable=True)
    alert_threshold = Column(Integer, nullable=False, default=80)
    email_alerts = Column(Boolean, nullable=False, default=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    profile = relationship("UserProfile", back_populates="user", uselist=False)
    matches = relationship("JobMatch", back_populates="user")
    saved_jobs = relationship("SavedJob", back_populates="user")
    alerts = relationship("Alert", back_populates="user")

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r}>"

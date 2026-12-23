# Source of truth: DATA-MODEL.md — jobs table
import uuid

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class Job(Base):
    __tablename__ = "jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(500), nullable=False)
    company = Column(String(255), nullable=False)
    location = Column(String(255), nullable=True)
    description = Column(Text, nullable=False)
    url = Column(String(2048), nullable=False)
    source = Column(String(50), nullable=False)  # indeed | remoteok | hn_hiring | wellfound
    hash = Column(String(64), unique=True, nullable=False, index=True)  # SHA-256 of title+company+location
    is_remote = Column(Boolean, default=False)
    # Minimum years of experience the posting asks for, parsed from the title/description by the
    # normalizer. NULL means "unknown / not stated" — such jobs are kept visible under any
    # experience filter so we never hide a posting just because we couldn't parse a number.
    min_experience_years = Column(Integer, nullable=True)
    salary_range = Column(String(255), nullable=True)
    tags = Column(ARRAY(String), nullable=True)
    posted_at = Column(DateTime(timezone=True), nullable=True)
    scraped_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True, index=True)  # 30-day TTL cleanup flag

    matches = relationship("JobMatch", back_populates="job")
    saved_by = relationship("SavedJob", back_populates="job")
    alerts = relationship("Alert", back_populates="job")

    def __repr__(self) -> str:
        return f"<Job id={self.id} title={self.title!r} company={self.company!r}>"

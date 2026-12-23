# Service — normalize_job(raw) maps a raw scraper dict to a JobCreateSchema (Source: ARCH.md §3.6, cursorrules).
import re
from datetime import datetime, timezone

from dateutil import parser as date_parser

from app.schemas.job import JobCreateSchema

MAX_DESCRIPTION_CHARS = 3000  # cursorrules: truncate descriptions before any processing

# Sane ceiling so a stray "100 years" or salary figure never lands in the experience field.
_MAX_REASONABLE_EXP_YEARS = 40

# Match phrases like "5+ years", "3-5 years experience", "minimum 2 yrs of experience".
# We require the word "experien" / "exp" nearby so we don't pick up unrelated year counts
# (e.g. "founded 10 years ago"). Two complementary patterns cover "N years ... experience"
# and "experience ... N years".
_EXP_BEFORE = re.compile(
    r"(\d{1,2})\s*(?:\+|to|-|–)?\s*\d{0,2}\s*(?:\+)?\s*(?:years?|yrs?)"
    r"(?:[^.\n]{0,30}?(?:experience|exp\b))",
    re.IGNORECASE,
)
_EXP_AFTER = re.compile(
    r"(?:experience|exp)(?:[^.\n]{0,30}?)(\d{1,2})\s*(?:\+)?\s*(?:years?|yrs?)",
    re.IGNORECASE,
)

# Fresher / entry-level signals → a minimum requirement of 0 years, so these surface under the
# "Fresher / Entry" filter even when the posting never states a number.
_FRESHER_RE = re.compile(
    r"\b(?:freshers?|entry[\s-]?level|no\s+(?:prior\s+|relevant\s+)?experience"
    r"|experience\s*[:\-]?\s*(?:not\s+required|nil|none|0)\b"
    r"|new\s+grad(?:uate)?s?|recent\s+graduates?|fresh\s+graduates?|graduate\s+trainee"
    r"|campus\s+(?:hire|recruit)|0\s*(?:-|to|–)?\s*[12]?\s*(?:years?|yrs?))\b",
    re.IGNORECASE,
)


def extract_min_experience(text: str | None) -> int | None:
    """Parse the minimum years of experience a posting asks for, or None if not stated.

    For a range like "3-5 years" we keep the lower bound (3), since that is the threshold
    to be eligible to apply. Fresher/entry-level postings resolve to 0. Returns None when
    nothing parseable is found.
    """
    if not text:
        return None
    candidates: list[int] = []
    for pattern in (_EXP_BEFORE, _EXP_AFTER):
        for match in pattern.finditer(text):
            try:
                value = int(match.group(1))
            except (TypeError, ValueError):
                continue
            if 0 <= value <= _MAX_REASONABLE_EXP_YEARS:
                candidates.append(value)
    if _FRESHER_RE.search(text):
        candidates.append(0)
    return min(candidates) if candidates else None

# Clamp scraped strings to the DATA-MODEL column widths so oversized source data never
# overflows a VARCHAR column (which would otherwise abort the insert).
_TITLE_MAX = 500
_COMPANY_MAX = 255
_LOCATION_MAX = 255
_URL_MAX = 2048
_SOURCE_MAX = 50
_SALARY_MAX = 255


def _clip(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    return value[:limit]


def normalize_job(raw: dict) -> JobCreateSchema:
    """Map a raw scraper dict to a JobCreateSchema, tolerating missing/None/oversized fields."""
    source = raw.get("_source", "")
    location = raw.get("location")
    title = raw.get("title") or ""
    description = (raw.get("description") or "")[:MAX_DESCRIPTION_CHARS]
    is_remote = (
        bool(raw.get("is_remote"))
        or source in {"remoteok", "remotive", "jobicy"}
        or "remote" in (location or "").lower()
    )
    # Prefer an explicit value from the source if it provides one; otherwise parse the text.
    min_exp = raw.get("min_experience_years")
    if min_exp is None:
        min_exp = extract_min_experience(f"{title}\n{description}")

    return JobCreateSchema(
        title=_clip(title, _TITLE_MAX),
        company=_clip(raw.get("company") or "", _COMPANY_MAX),
        location=_clip(location, _LOCATION_MAX),
        description=description,
        url=_clip(raw.get("url") or "", _URL_MAX),
        source=_clip(source, _SOURCE_MAX),
        is_remote=is_remote,
        min_experience_years=min_exp,
        salary_range=_clip(raw.get("salary_range"), _SALARY_MAX),
        tags=raw.get("tags") or [],
        posted_at=_parse_posted_at(raw.get("posted_at")),
    )


def _parse_posted_at(value) -> datetime | None:
    parsed: datetime | None = None
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = date_parser.parse(value)
        except (ValueError, OverflowError, TypeError):
            return None
    if parsed is None:
        return None
    # Always return a timezone-aware (UTC) datetime so it stores cleanly in the timestamptz
    # column and compares safely against other aware datetimes (some sources, e.g. Amazon,
    # yield naive dates like "June 19, 2026").
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed

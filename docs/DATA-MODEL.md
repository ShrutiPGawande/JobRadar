# JobRadar — Data Model (DATA-MODEL.md)

> Single source of truth for the database. Every SQLAlchemy model is generated from this document; no field is invented during coding. All field names are taken verbatim from `JOBRADAR_PROJECT_DOCS.md` §5 (the six model blocks) plus the explicit business rule at §15 rule 8.
>
> **Source of truth:** `JOBRADAR_PROJECT_DOCS.md` §5 (model fields), §15 (business rules), §4 (env), and the prior docs (`PRD.md`, `ARCH.md`, `BACKLOG.md`).
>
> **Provenance of `Job.is_active`:** This field is **not** in the §5 `Job` code block, but it **is** mandated by Project Docs §15 rule 8 ("Add an `is_active` boolean field to the `Job` model"). It is therefore spec-defined, not invented. Every other field below appears verbatim in §5.
>
> **Interpretation tags:** Where §5 is silent on a detail (nullability, ON DELETE behavior, timestamp defaults, enum storage), the chosen behavior is tagged **[INTERPRETATION]** with the reasoning, so it can be reviewed.

---

## 1. Database Overview

| Aspect | Decision |
|---|---|
| Database | PostgreSQL 15+ |
| ORM | SQLAlchemy 2.x async (declarative `Base`) |
| Driver | asyncpg (DSN scheme `postgresql+asyncpg://`) |
| Migration tool | Alembic (autogenerate) |
| UUID strategy | `uuid.uuid4` for all primary keys; PostgreSQL `UUID(as_uuid=True)`; Python type `uuid.UUID` |
| Timestamp strategy | All timestamps UTC; `DateTime(timezone=True)` on every datetime column |
| Soft delete strategy | `is_active` (bool) on **users** and **jobs** only. No soft delete on `user_profiles`, `job_matches`, `saved_jobs`, `alerts` |

**Timestamp defaults [INTERPRETATION]:** §5 explicitly sets only `Job.scraped_at` to `default=now`. §5 §249 mandates UTC + `timezone=True` for all datetime columns but does not state per-column defaults for the other timestamps. This document sets: `created_at`/`saved_at`/`sent_at` → `server_default=func.now()`; `updated_at` → `server_default=func.now()` plus `onupdate=func.now()`; `posted_at` → no default (nullable, sourced from the scraper). Reason: these are the conventional, least-surprising defaults and they satisfy the UTC rule.

**Soft delete semantics [INTERPRETATION]:** "soft delete" means rows are never physically removed by the cleanup job; instead `is_active` is flipped to `False`. The daily cleanup sets `Job.is_active = False` where `posted_at < now() − 60 days` (`MAX_JOB_AGE_DAYS = 60`; Project Docs §15 rule 8). `User.is_active` is the account-active flag (Project Docs §5 §264). The feed should filter to `Job.is_active = True` [INTERPRETATION], so soft-deleted jobs drop out of results without losing the historical row.

---

## 2. Entity Relationship Diagram

Cardinality is written as `(parent) 1 ──< N (child)`. Every relationship is rooted at `users` or `jobs`.

```
                          +-------------------+
                          |      users        |
                          |  PK id (uuid)     |
                          +-------------------+
                           | 1      | 1     | 1        | 1
                           |        |       |          |
              user_id (1:1)|        |       |          | user_id (1:N)
                           v 1      |       |          v N
                  +-----------------+|       |   +-------------------+
                  |  user_profiles  ||       |   |     alerts        |
                  |  PK id          ||       |   |  PK id            |
                  |  FK user_id  ⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯+   |  FK user_id  ⎯⎯⎯⎯⎯⎯+
                  |  (UNIQUE)       ||       |   |  FK job_id   ⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯+
                  +-----------------+|       |   +-------------------+        |
                                     |       |                               |
                       user_id (1:N) |       | user_id (1:N)                 |
                                     v N     v N                             |
                          +-------------------+   +-------------------+      |
                          |   job_matches     |   |    saved_jobs     |      |
                          |  PK id            |   |  PK id            |      |
                          |  FK job_id   ⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯+ FK job_id   ⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯+ |
                          |  FK user_id       |   |  FK user_id       |    | |
                          |  UNIQUE(job_id,   |   |  UNIQUE(user_id,  |    | |
                          |         user_id)  |   |         job_id)   |    | |
                          +-------------------+   +-------------------+    | |
                                     ^ N                   ^ N             | |
                          job_id(1:N)|         job_id(1:N) |               | |
                                     |                     |               | |
                          +--------------------------------------------------+ |
                          |                      jobs                          |<+
                          |  PK id (uuid)                                      |
                          +----------------------------------------------------+
```

Relationship summary (direction = child holds the FK pointing at the parent):

| Parent | Child | FK column (on child) | Cardinality |
|---|---|---|---|
| users.id | user_profiles.user_id | `user_id` (UNIQUE) | one-to-one |
| users.id | job_matches.user_id | `user_id` | one-to-many |
| users.id | saved_jobs.user_id | `user_id` | one-to-many |
| users.id | alerts.user_id | `user_id` | one-to-many |
| jobs.id | job_matches.job_id | `job_id` | one-to-many |
| jobs.id | saved_jobs.job_id | `job_id` | one-to-many |
| jobs.id | alerts.job_id | `job_id` | one-to-many |

---

## 3. Table Definitions

### users
**SQLAlchemy model file:** `app/models/user.py`

| Column | Python Type | SQLAlchemy Type | Constraints | Default | Notes |
|---|---|---|---|---|---|
| id | uuid.UUID | `UUID(as_uuid=True)` | PK | `uuid.uuid4` | §5 §256 |
| email | str | `String(255)` | unique, not null, indexed | — | §5 §257; login identity |
| name | str | `String(255)` | not null | — | §5 §258 |
| hashed_password | str \| None | `String` | nullable | `None` | §5 §259; null for Google OAuth users |
| google_id | str \| None | `String` | nullable, unique | `None` | §5 §260 |
| avatar_url | str \| None | `String` | nullable | `None` | §5 §261 |
| alert_threshold | int | `Integer` | not null | `80` | §5 §262; range 50–100 enforced at the application layer (Pydantic); no DB CHECK constraint |
| email_alerts | bool | `Boolean` | not null | `True` | §5 §263 |
| is_active | bool | `Boolean` | not null | `True` | §5 §264; account-active flag (soft delete) |
| created_at | datetime | `DateTime(timezone=True)` | not null | `func.now()` | §5 §265 |
| updated_at | datetime | `DateTime(timezone=True)` | not null | `func.now()`, `onupdate=func.now()` | §5 §266 |

**Indexes:** `email` (unique index — login/lookup by email, FR-AUTH-01/02); `google_id` (unique index — OAuth identity lookup, FR-AUTH-03).
**Unique Constraints:** `email` (single-column); `google_id` (single-column, nullable — multiple NULLs allowed in PostgreSQL).
**Foreign Keys and Cascade Behavior:** none (root table).
**Relationships:**
- `profile` → `UserProfile`, one-to-one, `back_populates="user"`, `uselist=False`.
- `matches` → `list[JobMatch]`, one-to-many, `back_populates="user"`.
- `saved_jobs` → `list[SavedJob]`, one-to-many, `back_populates="user"`.
- `alerts` → `list[Alert]`, one-to-many, `back_populates="user"`.

---

### user_profiles
**SQLAlchemy model file:** `app/models/user_profile.py`

| Column | Python Type | SQLAlchemy Type | Constraints | Default | Notes |
|---|---|---|---|---|---|
| id | uuid.UUID | `UUID(as_uuid=True)` | PK | `uuid.uuid4` | §5 §280 |
| user_id | uuid.UUID | `UUID(as_uuid=True)` | FK → users.id, unique, not null | — | §5 §281; enforces 1:1 |
| skills | list[str] | `ARRAY(String)` | not null | `[]` (`server_default='{}'`) | §5 §282; e.g. ["Python","FastAPI","React"]. Not-null + empty default [INTERPRETATION] so `is_complete` logic never hits NULL |
| target_roles | list[str] | `ARRAY(String)` | not null | `[]` (`server_default='{}'`) | §5 §283; e.g. ["Backend Engineer"] |
| salary_min | int \| None | `Integer` | nullable | `None` | §5 §284; USD/year |
| salary_max | int \| None | `Integer` | nullable | `None` | §5 §285; USD/year |
| location | str \| None | `String` | nullable | `None` | §5 §286; e.g. "Pune, India" or "Remote" |
| remote_ok | bool | `Boolean` | not null | `True` | §5 §287 |
| experience_years | int \| None | `Integer` | nullable | `None` | §5 §288 |
| bio | str \| None | `Text` | nullable | `None` | §5 §289; free text. `Text` (not `String`) since length is unbounded [INTERPRETATION] |
| is_complete | bool | `Boolean` | not null | `False` | §5 §290; True when skills + target_roles filled |
| updated_at | datetime | `DateTime(timezone=True)` | not null | `func.now()`, `onupdate=func.now()` | §5 §291 |

**Indexes:** `user_id` (covered by its unique constraint — used to fetch a user's profile).
**Unique Constraints:** `user_id` (single-column — enforces the one-to-one with `users`).
**Foreign Keys and Cascade Behavior:** `user_id` → `users.id`, **ON DELETE CASCADE** [INTERPRETATION] — a profile has no meaning without its user; §5 is silent on cascade.
**Relationships:**
- `user` → `User`, one-to-one, `back_populates="profile"`.

---

### jobs
**SQLAlchemy model file:** `app/models/job.py`

| Column | Python Type | SQLAlchemy Type | Constraints | Default | Notes |
|---|---|---|---|---|---|
| id | uuid.UUID | `UUID(as_uuid=True)` | PK | `uuid.uuid4` | §5 §301 |
| title | str | `String(500)` | not null | — | §5 §302 |
| company | str | `String(255)` | not null | — | §5 §303 |
| location | str \| None | `String(255)` | nullable | `None` | §5 §304 |
| description | str | `Text` | not null | — | §5 §305; full posting text. `Text` since unbounded [INTERPRETATION] |
| url | str | `String(2048)` | not null | — | §5 §306; direct apply link |
| source | str | `String(50)` | not null | — | §5 §307; values: indeed/remoteok/hn_hiring/wellfound (see §4); stored as plain varchar, values validated at the application layer |
| hash | str | `String(64)` | unique, not null, indexed | — | §5 §308; SHA-256 of title+company+location |
| is_remote | bool | `Boolean` | not null | `False` | §5 §309 |
| min_experience_years | int \| None | `Integer` | nullable | `None` | minimum years of experience parsed from the posting; `NULL` = unknown |
| salary_range | str \| None | `String(255)` | nullable | `None` | §5 §310; raw string e.g. "$80k–$120k" |
| tags | list[str] \| None | `ARRAY(String)` | nullable | `None` | §5 §311; tech tags from description |
| posted_at | datetime \| None | `DateTime(timezone=True)` | nullable | `None` | §5 §312; original source post date |
| scraped_at | datetime | `DateTime(timezone=True)` | not null | `func.now()` | §5 §313 (explicit `default=now`) |
| is_active | bool | `Boolean` | not null, indexed | `True` | **§15 rule 8** (not in §5 code block) — soft-delete flag set False by daily cleanup |

**Indexes:** `hash` (unique index — dedup lookup on every ingest, FR-DEDUP-02); `posted_at` (index — feed sort/`posted_within_days` filter and the cleanup scan, FR-FEED-02/FR-CLEANUP-01) [recommended/INTERPRETATION]; `is_active` (index — feed filters active jobs) [recommended/INTERPRETATION].
**Unique Constraints:** `hash` (single-column).
**Foreign Keys and Cascade Behavior:** none (root table).
**Relationships:**
- `matches` → `list[JobMatch]`, one-to-many, `back_populates="job"`.
- (`saved_jobs`, `alerts` back-references are optional; the spec lists only `matches` on `Job` (§5 §316). Declared as needed for ORM convenience, but `matches` is the only one §5 mandates.)

---

### job_matches
**SQLAlchemy model file:** `app/models/job_match.py`

> **CURRENT-STATE NOTE:** This table still exists in the schema, but it is **not populated** in the current version. The AI/Claude match-scoring feature that would have created these rows has been **removed**. The columns and constraints below are retained for schema history; no code currently writes to `job_matches`.

| Column | Python Type | SQLAlchemy Type | Constraints | Default | Notes |
|---|---|---|---|---|---|
| id | uuid.UUID | `UUID(as_uuid=True)` | PK | `uuid.uuid4` | §5 §324 |
| job_id | uuid.UUID | `UUID(as_uuid=True)` | FK → jobs.id, not null | — | §5 §325 |
| user_id | uuid.UUID | `UUID(as_uuid=True)` | FK → users.id, not null | — | §5 §326 |
| score | int | `Integer` | not null | — | §5 §327; range validated at the application layer; no DB CHECK constraint |
| reasons | list[str] | `ARRAY(String)` | not null | `[]` | §5 §328; formerly Claude-generated bullet strings (feature removed) |
| highlights | list[str] | `ARRAY(String)` | not null | `[]` | §5 §329; matching skills/requirements (feature removed) |
| concerns | list[str] | `ARRAY(String)` | not null | `[]` | §5 §330; gaps/mismatches (feature removed) |
| created_at | datetime | `DateTime(timezone=True)` | not null | `func.now()` | §5 §331 |

**Indexes:** composite unique index on `(job_id, user_id)` (serves the uniqueness rule and existence checks, FR-SCORE-06); `(user_id, score)` (index — feed filters by user then `min_score`/sorts by score, FR-FEED-01/02) [recommended/INTERPRETATION]; `job_id` (FK index for joins) [recommended/INTERPRETATION].
**Unique Constraints:** `UniqueConstraint("job_id", "user_id")` (composite — one match per job per user, §5 §334).
**Foreign Keys and Cascade Behavior:** `job_id` → `jobs.id`, **ON DELETE CASCADE** [INTERPRETATION]; `user_id` → `users.id`, **ON DELETE CASCADE** [INTERPRETATION]. A match is meaningless without both parents.
**Relationships:**
- `job` → `Job`, many-to-one, `back_populates="matches"`.
- `user` → `User`, many-to-one, `back_populates="matches"`.

---

### saved_jobs
**SQLAlchemy model file:** `app/models/saved_job.py`

| Column | Python Type | SQLAlchemy Type | Constraints | Default | Notes |
|---|---|---|---|---|---|
| id | uuid.UUID | `UUID(as_uuid=True)` | PK | `uuid.uuid4` | §5 §342 |
| user_id | uuid.UUID | `UUID(as_uuid=True)` | FK → users.id, not null | — | §5 §343 |
| job_id | uuid.UUID | `UUID(as_uuid=True)` | FK → jobs.id, not null | — | §5 §344 |
| status | str | `String(50)` | not null | `"saved"` | §5 §345; values saved/applied/interview/offer/rejected (see §4); stored as plain varchar, values validated at the application layer |
| notes | str \| None | `Text` | nullable | `None` | §5 §346; user notes. `Text` since unbounded [INTERPRETATION] |
| saved_at | datetime | `DateTime(timezone=True)` | not null | `func.now()` | §5 §347 |
| updated_at | datetime | `DateTime(timezone=True)` | not null | `func.now()`, `onupdate=func.now()` | §5 §348 |

**Indexes:** composite unique index on `(user_id, job_id)`; `user_id` (FK index — `GET /saved` lists a user's saved jobs) [recommended/INTERPRETATION].
**Unique Constraints:** `UniqueConstraint("user_id", "job_id")` (composite — a job is saved at most once per user, §5 §351; backs the 409 on duplicate save, FR-SAVED-01).
**Foreign Keys and Cascade Behavior:** `user_id` → `users.id`, **ON DELETE CASCADE** [INTERPRETATION]; `job_id` → `jobs.id`, **ON DELETE CASCADE** [INTERPRETATION].
**Relationships:**
- `user` → `User`, many-to-one, `back_populates="saved_jobs"`.
- `job` → `Job`, many-to-one (back-reference optional; not mandated by §5).

---

### alerts
**SQLAlchemy model file:** `app/models/alert.py`

> **CURRENT-STATE NOTE:** Alert rows are **not generated** in the current version. The scoring/alert-triggering logic that would create them was **removed** along with the AI match-scoring feature. The table and its columns are retained, but no code currently inserts rows.

| Column | Python Type | SQLAlchemy Type | Constraints | Default | Notes |
|---|---|---|---|---|---|
| id | uuid.UUID | `UUID(as_uuid=True)` | PK | `uuid.uuid4` | §5 §359; exposed as `alert_id` in WS payload (FR-ALERTS-02) |
| user_id | uuid.UUID | `UUID(as_uuid=True)` | FK → users.id, not null | — | §5 §360 |
| job_id | uuid.UUID | `UUID(as_uuid=True)` | FK → jobs.id, not null | — | §5 §361 |
| score | int | `Integer` | not null | — | §5 §362; score at time of alert. Not-null [INTERPRETATION] — always set on send |
| sent_via | str | `String(20)` | not null | — | §5 §363; values websocket/email/both; stored as plain varchar, values validated at the application layer |
| is_read | bool | `Boolean` | not null | `False` | §5 §364 |
| sent_at | datetime | `DateTime(timezone=True)` | not null | `func.now()` | §5 §365 |

**Indexes:** `(user_id, job_id)` (index — duplicate-prevention existence check before sending, FR-ALERTS-05) [recommended/INTERPRETATION]; `(user_id, sent_at)` (index — `GET /alerts` newest-first per user, FR-ALERTS-06) [recommended/INTERPRETATION].
**Unique Constraints:** none in §5. Duplicate prevention is enforced in application logic (check-before-send), **not** a DB unique constraint [INTERPRETATION — §5 §354–366 declares no `__table_args__` for alerts]. If stricter guarantees are wanted later, a `UniqueConstraint(user_id, job_id)` could be added, but that is a schema change beyond the current spec.
**Foreign Keys and Cascade Behavior:** `user_id` → `users.id`, **ON DELETE CASCADE** [INTERPRETATION]; `job_id` → `jobs.id`, **ON DELETE CASCADE** [INTERPRETATION].
**Relationships:**
- `user` → `User`, many-to-one, `back_populates="alerts"`.
- `job` → `Job`, many-to-one (back-reference optional; not mandated by §5).

---

## 4. Enum-like String Values

These three sets of enum-like values are declared as **Python `str`-based `enum.Enum` classes** for use in the application code, but they are stored in the database as **plain `VARCHAR`** columns — **not** native PostgreSQL `ENUM` types and **not** with any DB-level `CHECK` constraint. The set of valid values is enforced **only at the application layer** (Pydantic / service validation).

**Why plain VARCHAR + app-level validation (not native PG ENUM, no DB CHECK):** §5 types every one of these columns as `str (enum: ...)`, i.e. stored as a string. Native PostgreSQL `ENUM` types are painful to evolve under Alembic (adding/removing a value needs manual DDL), and DB `CHECK` constraints add migration friction for the same reason. Keeping the columns as plain varchar and validating the value set in Pydantic/service code honors the spec's `str` typing, keeps migrations trivial, and centralizes the allowed-values rule in one place.

```python
# app/models/enums.py
from enum import Enum

class JobSource(str, Enum):
    INDEED = "indeed"
    REMOTEOK = "remoteok"
    HN_HIRING = "hn_hiring"
    WELLFOUND = "wellfound"

class SavedJobStatus(str, Enum):
    SAVED = "saved"
    APPLIED = "applied"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"

class AlertChannel(str, Enum):
    WEBSOCKET = "websocket"
    EMAIL = "email"
    BOTH = "both"
```

| Enum | Used by | Valid values |
|---|---|---|
| JobSource | `jobs.source` | indeed, remoteok, hn_hiring, wellfound |
| SavedJobStatus | `saved_jobs.status` (default `saved`) | saved, applied, interview, offer, rejected |
| AlertChannel | `alerts.sent_via` | websocket, email, both |

Column declaration pattern (plain varchar, no DB-level enum/CHECK; the `str` Enum is used only in Python/Pydantic):

```python
from sqlalchemy import String
source: Mapped[str] = mapped_column(String(50), nullable=False)
```

---

## 5. ARRAY Column Usage

All array columns hold strings (`ARRAY(String)` → Python `list[str]`).

| Table.Column | Element type | Nullable | Default | Example value |
|---|---|---|---|---|
| user_profiles.skills | str | No | `[]` | `["Python", "FastAPI", "React"]` |
| user_profiles.target_roles | str | No | `[]` | `["Backend Engineer", "Full Stack Developer"]` |
| jobs.tags | str | Yes | `None` | `["python", "django", "remote"]` |
| job_matches.reasons | str | No | `[]` | `["Strong Python match", "Remote OK", "Salary in range"]` |
| job_matches.highlights | str | No | `[]` | `["5+ yrs Python", "FastAPI experience"]` |
| job_matches.concerns | str | No | `[]` | `["Requires Kubernetes (not listed)"]` |

**Nullability of `skills`/`target_roles`/`reasons`/`highlights`/`concerns` is [INTERPRETATION]:** §5 marks only `jobs.tags` as nullable. The profile arrays back the `is_complete` rule and the `job_matches` arrays were formerly populated by the (now-removed) match-scoring feature; making them NOT NULL with an empty-list default avoids NULL-vs-empty ambiguity in the completeness check and in serialization. `jobs.tags` stays nullable exactly as §5 §311 states.

**PostgreSQL ARRAY handling in SQLAlchemy:**

```python
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

skills: Mapped[list[str]] = mapped_column(
    ARRAY(String), nullable=False, server_default="{}"
)
tags: Mapped[list[str] | None] = mapped_column(ARRAY(String), nullable=True)
```

Notes: import `ARRAY` from `sqlalchemy.dialects.postgresql` (the generic `sqlalchemy.ARRAY` also works on PG, but the dialect import is explicit). The empty-array server default literal is `'{}'`. ARRAY is PostgreSQL-specific — see §7 for the Alembic implication and the §17 SQLite test caveat below.

> **SQLite test caveat (carried from ARCH.md §5):** the test harness in Project Docs §17 uses in-memory SQLite, which has no `ARRAY` type. The test DB must use a PostgreSQL-compatible target (e.g. testcontainers/Postgres) or a JSON-encoded array fallback for tests. Tracked for QUALITY.md; do not let ARRAY columns silently break under SQLite.

---

## 6. Indexing Strategy

| Table | Column(s) | Index Type | Reason |
|---|---|---|---|
| users | email | Unique | Login / lookup by email (FR-AUTH-01/02); spec-mandated "indexed" (§5 §257) |
| users | google_id | Unique | OAuth identity lookup (FR-AUTH-03); from unique constraint (§5 §260) |
| user_profiles | user_id | Unique | Fetch a user's profile; enforces 1:1 (§5 §281) |
| jobs | hash | Unique | Dedup existence check on every ingest (FR-DEDUP-02); spec-mandated (§5 §308) |
| jobs | posted_at | B-tree | Feed sort + `posted_within_days` filter (FR-FEED-02) and daily cleanup scan (FR-CLEANUP-01) [recommended] |
| jobs | is_active | B-tree | Feed restricts to active jobs (FR-CLEANUP-01) [recommended] |
| job_matches | (job_id, user_id) | Unique composite | One match per job per user (FR-SCORE-06); spec-mandated (§5 §334) |
| job_matches | (user_id, score) | B-tree composite | Feed filters by user then `min_score` and sorts by score (FR-FEED-01/02) [recommended] |
| job_matches | job_id | B-tree | Join from jobs; FK index [recommended] |
| saved_jobs | (user_id, job_id) | Unique composite | One save per job per user; backs 409 (FR-SAVED-01); spec-mandated (§5 §351) |
| saved_jobs | user_id | B-tree | `GET /saved` lists a user's saved jobs (FR-SAVED-02) [recommended] |
| alerts | (user_id, job_id) | B-tree | Duplicate-prevention check before send (FR-ALERTS-05) [recommended] |
| alerts | (user_id, sent_at) | B-tree | `GET /alerts` newest-first per user (FR-ALERTS-06) [recommended] |

Rows marked **spec-mandated** come directly from §5 declarations/constraints. Rows marked **[recommended]** are this document's performance additions for the queries the PRD requires; they are safe to add in the same migration and should be reviewed if write volume ever dominates.

---

## 7. Migration Strategy

**Autogenerate command** (run from `backend/` after any model change):

```bash
alembic revision --autogenerate -m "<short_snake_case_description>"
alembic upgrade head
```

**Migration file naming convention:** Alembic prefixes each file with a generated revision hash; the human-readable suffix is the `-m` message in `snake_case`, e.g. `a1b2c3d4e5f6_add_is_active_to_jobs.py`. Keep messages imperative and specific (`add_user_profiles`, `add_job_matches_unique_constraint`). One logical change per migration.

**What to check after autogenerate, before running `upgrade`:**
1. The diff only contains intended changes (no spurious drops/recreates — common when types differ subtly).
2. ARRAY columns render as `postgresql.ARRAY(sa.String())` and the migration imports `from sqlalchemy.dialects import postgresql`.
3. UUID columns render as `postgresql.UUID(as_uuid=True)` with the `postgresql` import present.
4. Enum-like columns (`source`, `status`, `sent_via`) render as plain `sa.String(...)` — no native `ENUM` type creation and no `CHECK` constraint (valid values are enforced only at the application layer).
5. Unique constraints `(job_id, user_id)` and `(user_id, job_id)` and the recommended indexes are present.
6. No DB-level `CHECK` constraints are generated for `alert_threshold` or `score` — those ranges are validated in application code only.
7. `server_default` values for `is_active`/`email_alerts`/timestamps/empty arrays are present.

**ARRAY & UUID in Alembic:** autogenerate references these via the `postgresql` dialect module, so generated migrations must include `from sqlalchemy.dialects import postgresql` and use `postgresql.ARRAY(sa.String())` / `postgresql.UUID(as_uuid=True)`. If Alembic omits the import (it sometimes does for hand-edited files), add it manually or the migration will fail at runtime. `alembic/env.py` must import `Base.metadata` (with all six models registered in `models/__init__.py`) and target the async engine (ARCH.md §5; BACKLOG EPIC-INFRA-02).

---

## 8. Seed Data

Minimal local-test fixtures as Python dict literals (UUIDs shown as readable placeholders; generate real `uuid4` at seed time). One user, one profile, five jobs, five matches.

> **NOTE:** The `MATCHES` fixture below is retained for reference/testing only. In the current version the match-scoring feature has been removed, so `job_matches` rows are **not** produced by the running application.

```python
import uuid
from datetime import datetime, timedelta, timezone

now = datetime.now(timezone.utc)

USER = {
    "id": uuid.UUID("00000000-0000-0000-0000-0000000000a1"),
    "email": "dev@jobradar.test",
    "name": "Dev Tester",
    "hashed_password": "<bcrypt-hash-of 'password123'>",
    "google_id": None,
    "avatar_url": None,
    "alert_threshold": 80,
    "email_alerts": True,
    "is_active": True,
}

PROFILE = {
    "id": uuid.UUID("00000000-0000-0000-0000-0000000000b1"),
    "user_id": USER["id"],
    "skills": ["Python", "FastAPI", "PostgreSQL", "React"],
    "target_roles": ["Backend Engineer", "Full Stack Developer"],
    "salary_min": 90000,
    "salary_max": 140000,
    "location": "Remote",
    "remote_ok": True,
    "experience_years": 5,
    "bio": "Backend-leaning full-stack engineer who likes async Python.",
    "is_complete": True,
}

JOBS = [
    {
        "id": uuid.UUID("00000000-0000-0000-0000-0000000000c1"),
        "title": "Senior Backend Engineer",
        "company": "Stripe",
        "location": "Remote",
        "description": "Build async Python services with FastAPI and PostgreSQL...",
        "url": "https://example.com/jobs/c1",
        "source": "remoteok",
        "hash": "hash_c1_senior_backend_stripe_remote",
        "is_remote": True,
        "salary_range": "$130k–$170k",
        "tags": ["python", "fastapi", "postgresql"],
        "posted_at": now - timedelta(hours=2),
        "scraped_at": now,
        "is_active": True,
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-0000000000c2"),
        "title": "Full Stack Developer",
        "company": "Linear",
        "location": "Remote",
        "description": "React + Python full-stack role on a small team...",
        "url": "https://example.com/jobs/c2",
        "source": "wellfound",
        "hash": "hash_c2_fullstack_linear_remote",
        "is_remote": True,
        "salary_range": "$110k–$150k",
        "tags": ["react", "python", "typescript"],
        "posted_at": now - timedelta(hours=6),
        "scraped_at": now,
        "is_active": True,
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-0000000000c3"),
        "title": "Backend Engineer (Django)",
        "company": "Doximity",
        "location": "San Francisco, CA",
        "description": "Django/Postgres backend; some Kubernetes ops...",
        "url": "https://example.com/jobs/c3",
        "source": "indeed",
        "hash": "hash_c3_backend_django_doximity_sf",
        "is_remote": False,
        "salary_range": "$120k–$160k",
        "tags": ["python", "django", "kubernetes"],
        "posted_at": now - timedelta(days=1),
        "scraped_at": now,
        "is_active": True,
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-0000000000c4"),
        "title": "Platform Engineer",
        "company": "HN Startup",
        "location": None,
        "description": "We're hiring a platform engineer; Go and Python...",
        "url": "https://news.ycombinator.com/item?id=999001",
        "source": "hn_hiring",
        "hash": "hash_c4_platform_hnstartup",
        "is_remote": True,
        "salary_range": None,
        "tags": ["go", "python", "aws"],
        "posted_at": now - timedelta(days=2),
        "scraped_at": now,
        "is_active": True,
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-0000000000c5"),
        "title": "Frontend Engineer",
        "company": "Vercel",
        "location": "Remote",
        "description": "React/Next.js frontend role; design-system focus...",
        "url": "https://example.com/jobs/c5",
        "source": "remoteok",
        "hash": "hash_c5_frontend_vercel_remote",
        "is_remote": True,
        "salary_range": "$100k–$140k",
        "tags": ["react", "nextjs", "typescript"],
        "posted_at": now - timedelta(days=3),
        "scraped_at": now,
        "is_active": True,
    },
]

MATCHES = [
    {
        "id": uuid.UUID("00000000-0000-0000-0000-0000000000d1"),
        "job_id": JOBS[0]["id"], "user_id": USER["id"], "score": 92,
        "reasons": ["Strong Python/FastAPI match", "Remote", "Salary in range"],
        "highlights": ["FastAPI", "PostgreSQL", "async Python"],
        "concerns": [],
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-0000000000d2"),
        "job_id": JOBS[1]["id"], "user_id": USER["id"], "score": 85,
        "reasons": ["Full-stack fit", "React + Python", "Remote"],
        "highlights": ["React", "Python"],
        "concerns": ["TypeScript depth unclear"],
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-0000000000d3"),
        "job_id": JOBS[2]["id"], "user_id": USER["id"], "score": 68,
        "reasons": ["Python backend", "Django not in profile", "On-site"],
        "highlights": ["Python"],
        "concerns": ["Requires Kubernetes", "Not remote"],
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-0000000000d4"),
        "job_id": JOBS[3]["id"], "user_id": USER["id"], "score": 74,
        "reasons": ["Python platform work", "Remote", "Go not in profile"],
        "highlights": ["Python", "AWS"],
        "concerns": ["Go required"],
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-0000000000d5"),
        "job_id": JOBS[4]["id"], "user_id": USER["id"], "score": 55,
        "reasons": ["Frontend-only", "React match", "Less backend"],
        "highlights": ["React"],
        "concerns": ["No backend component", "Below target seniority"],
    },
]
```

This set exercises the feed score buckets (green ≥80: d1/d2; yellow 60–79: d3/d4; gray <60: d5), the remote filter, all four sources, and a nullable `location` (JOBS[3]).

---

## 9. Consistency Check

Cross-reference of every DB-backed field named in PRD acceptance criteria against this model.

**Result: no gaps. Every PRD AC field that maps to a stored column exists in this model.**

Verified field coverage by table:

- **users:** `id`, `email`, `name`, `hashed_password`, `google_id`, `alert_threshold` (default 80, 50–100), `email_alerts`, `is_active` — all present (FR-AUTH-01..06, FR-PROFILE-04).
- **user_profiles:** `skills`, `target_roles`, `salary_min`, `salary_max`, `location`, `remote_ok`, `experience_years`, `bio`, `is_complete`, `user_id` — all present (FR-PROFILE-01..05, FR-AUTH-06).
- **jobs:** `title`, `company`, `location`, `description`, `url`, `source`, `hash`, `is_remote`, `min_experience_years`, `salary_range`, `tags`, `posted_at`, `scraped_at`, `is_active` — all present (FR-SCRAPER, FR-DEDUP, FR-FEED, FR-CLEANUP-01).
- **job_matches:** `job_id`, `user_id`, `score`, `reasons`, `highlights`, `concerns` + `UniqueConstraint(job_id, user_id)` — all present (FR-SCORE-02/03/06, FR-FEED-01).
- **saved_jobs:** `status` (5 values), `notes`, `user_id`, `job_id` + `UniqueConstraint(user_id, job_id)` — all present (FR-SAVED-01..06).
- **alerts:** `id` (as `alert_id`), `user_id`, `job_id`, `score`, `sent_via`, `is_read`, `sent_at` — all present (FR-ALERTS-02/04/05/06).

**Computed/derived values referenced by PRD ACs that are intentionally NOT columns (not gaps):**

| PRD reference | Why it is not a column |
|---|---|
| `is_saved` flag on feed jobs (FR-FEED-01) | Derived per-request from existence of a `SavedJob` for `(user, job)`. |
| `match` embedded object in feed/detail (FR-FEED-01/04) | A serialized join of `job_matches` fields, not a stored column. |
| `total`, `page`, `page_size` (FR-FEED-03) | Pagination metadata computed at query time. |
| `unread_count` (FR-ALERTS-06) | Computed `COUNT` of `alerts` where `is_read = False`. |
| `generated_at`, `summary`, `insights`, `top_companies_hiring`, `jobs_this_week`, `avg_match_score`, `high_match_count` (FR-INSIGHTS-01) | Weekly-insights response is computed/aggregated at request time and from Claude; nothing is persisted. |
| `access_token`, `refresh_token`, `token_type` (FR-AUTH-01..04) | JWTs are minted at runtime, never stored server-side. |

**Field present in the model but not exercised by any PRD AC (not a gap, just noted):** `users.avatar_url` (§5 §261) — stored for Google OAuth avatars; no AC depends on it.

This section is empty of gaps. **Proceed to API-CONTRACTS.md.**

---

*Ref: JOBRADAR_PROJECT_DOCS.md §5 + §15, docs/PRD.md, docs/ARCH.md, docs/BACKLOG.md — single sources of truth. Items tagged [INTERPRETATION] resolve details §5 leaves unstated and should be reviewed before code generation.*

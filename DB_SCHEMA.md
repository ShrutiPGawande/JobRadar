# JobRadar — Database Schema Reference

**Engine:** PostgreSQL 15+ (verified against local PostgreSQL 16/17)
**Driver / ORM:** SQLAlchemy 2.x async (`asyncpg`), migrations via Alembic
**Schema:** `public`
**Local DSN:** `postgresql+asyncpg://jobradar:jobradar@localhost:5432/jobradar`

This document is the source of truth for writing SQL to test/inspect the database. Every column,
type, constraint, and index below was verified against the live schema. All timestamps are
`TIMESTAMPTZ` (timezone-aware, UTC). All primary keys are `UUID` (server default via app, not DB).

---

## Table of contents

1. [Entity relationship diagram](#entity-relationship-diagram)
2. [Tables](#tables)
   - [users](#1-users)
   - [user_profiles](#2-user_profiles)
   - [jobs](#3-jobs)
   - [saved_jobs](#4-saved_jobs)
   - [job_matches](#5-job_matches)
   - [alerts](#6-alerts)
3. [Enumerated string values](#enumerated-string-values)
4. [Relationship & cascade summary](#relationship--cascade-summary)
5. [SQL queries to test the database](#sql-queries-to-test-the-database)

---

## Entity relationship diagram

```mermaid
erDiagram
    users            ||--o| user_profiles : "has one"
    users            ||--o{ saved_jobs    : "saves"
    users            ||--o{ job_matches   : "scored for"
    users            ||--o{ alerts        : "receives"
    jobs             ||--o{ saved_jobs    : "saved as"
    jobs             ||--o{ job_matches   : "scored as"
    jobs             ||--o{ alerts        : "alerted as"

    users {
        uuid id PK
        varchar255 email UK
        varchar255 name
        varchar hashed_password "null for OAuth"
        varchar google_id UK "nullable"
        varchar avatar_url
        int alert_threshold "default 80"
        bool email_alerts "default true"
        bool is_active "default true"
        timestamptz created_at
        timestamptz updated_at
    }
    user_profiles {
        uuid id PK
        uuid user_id FK,UK
        varchar_array skills
        varchar_array target_roles
        int salary_min
        int salary_max
        varchar location
        bool remote_ok "default true"
        int experience_years
        text bio
        bool is_complete "default false"
        timestamptz updated_at
    }
    jobs {
        uuid id PK
        varchar500 title
        varchar255 company
        varchar255 location
        text description
        varchar2048 url
        varchar50 source
        varchar64 hash UK "SHA-256"
        bool is_remote "default false"
        int min_experience_years
        varchar255 salary_range
        varchar_array tags
        timestamptz posted_at
        timestamptz scraped_at
        bool is_active "default true, indexed"
    }
    saved_jobs {
        uuid id PK
        uuid user_id FK
        uuid job_id FK
        varchar50 status "default saved"
        text notes
        timestamptz saved_at
        timestamptz updated_at
    }
    job_matches {
        uuid id PK
        uuid job_id FK
        uuid user_id FK
        int score
        varchar_array reasons
        varchar_array highlights
        varchar_array concerns
        timestamptz created_at
    }
    alerts {
        uuid id PK
        uuid user_id FK
        uuid job_id FK
        int score
        varchar20 sent_via
        bool is_read "default false"
        timestamptz sent_at
    }
```

---

## Tables

### 1. `users`

Registered accounts (password-based **or** Google OAuth). `hashed_password` is `NULL` for OAuth-only users; `google_id` is `NULL` for password-only users.

| Column | Type | Null | Default | Constraints / Notes |
|---|---|---|---|---|
| `id` | `UUID` | NO | app-generated | **PK** |
| `email` | `VARCHAR(255)` | NO | — | **UNIQUE**, indexed (`ix_users_email`) |
| `name` | `VARCHAR(255)` | NO | — | |
| `hashed_password` | `VARCHAR` | YES | — | bcrypt hash; NULL for OAuth users |
| `google_id` | `VARCHAR` | YES | — | **UNIQUE** (`users_google_id_key`) |
| `avatar_url` | `VARCHAR` | YES | — | |
| `alert_threshold` | `INTEGER` | NO | `80` | app-validated range 50–100 |
| `email_alerts` | `BOOLEAN` | NO | `true` | |
| `is_active` | `BOOLEAN` | NO | `true` | |
| `created_at` | `TIMESTAMPTZ` | NO | `now()` | |
| `updated_at` | `TIMESTAMPTZ` | NO | `now()` | auto-updates on change |

**Indexes:** `users_pkey (id)`, `ix_users_email (email)`, `users_google_id_key (google_id)`

---

### 2. `user_profiles`

One-to-one extension of a user with job-matching preferences. Deleted with the user (CASCADE).

| Column | Type | Null | Default | Constraints / Notes |
|---|---|---|---|---|
| `id` | `UUID` | NO | app-generated | **PK** |
| `user_id` | `UUID` | NO | — | **FK → users.id** (ON DELETE CASCADE), **UNIQUE** |
| `skills` | `VARCHAR[]` | YES | — | Postgres text array |
| `target_roles` | `VARCHAR[]` | YES | — | text array |
| `salary_min` | `INTEGER` | YES | — | |
| `salary_max` | `INTEGER` | YES | — | |
| `location` | `VARCHAR` | YES | — | |
| `remote_ok` | `BOOLEAN` | YES | `true` | |
| `experience_years` | `INTEGER` | YES | — | |
| `bio` | `TEXT` | YES | — | |
| `is_complete` | `BOOLEAN` | NO | `false` | true once profile sufficiently filled |
| `updated_at` | `TIMESTAMPTZ` | NO | `now()` | auto-updates |

**Indexes:** `user_profiles_pkey (id)`, `user_profiles_user_id_key (user_id, UNIQUE)`

---

### 3. `jobs`

Scraped job postings from ~17 sources (Greenhouse, Lever, Workday, Ashby, RemoteOK, Adzuna, etc.). Deduplicated by `hash`. `is_active=false` retires stale/aged postings (60-day TTL).

| Column | Type | Null | Default | Constraints / Notes |
|---|---|---|---|---|
| `id` | `UUID` | NO | app-generated | **PK** |
| `title` | `VARCHAR(500)` | NO | — | |
| `company` | `VARCHAR(255)` | NO | — | |
| `location` | `VARCHAR(255)` | YES | — | |
| `description` | `TEXT` | NO | — | |
| `url` | `VARCHAR(2048)` | NO | — | live apply/source URL |
| `source` | `VARCHAR(50)` | NO | — | e.g. `greenhouse`, `lever`, `adzuna` (see [enums](#enumerated-string-values)) |
| `hash` | `VARCHAR(64)` | NO | — | **UNIQUE**, indexed; SHA-256 of `title+company+location` |
| `is_remote` | `BOOLEAN` | YES | `false` | |
| `min_experience_years` | `INTEGER` | YES | — | parsed; NULL = unknown (shown under any filter) |
| `salary_range` | `VARCHAR(255)` | YES | — | free text |
| `tags` | `VARCHAR[]` | YES | — | text array |
| `posted_at` | `TIMESTAMPTZ` | YES | — | NULL = unknown; used for 60-day recency cap |
| `scraped_at` | `TIMESTAMPTZ` | NO | `now()` | when first ingested |
| `is_active` | `BOOLEAN` | NO | `true` | **indexed**; feed only shows `true` |

**Indexes:** `jobs_pkey (id)`, `ix_jobs_hash (hash, UNIQUE)`, `ix_jobs_is_active (is_active)`

---

### 4. `saved_jobs`

A user's saved postings and their application-tracker (kanban) status. Deleted with either parent (CASCADE).

| Column | Type | Null | Default | Constraints / Notes |
|---|---|---|---|---|
| `id` | `UUID` | NO | app-generated | **PK** |
| `user_id` | `UUID` | NO | — | **FK → users.id** (CASCADE) |
| `job_id` | `UUID` | NO | — | **FK → jobs.id** (CASCADE) |
| `status` | `VARCHAR(50)` | NO | `'saved'` | one of `saved\|applied\|interview\|offer\|rejected` |
| `notes` | `TEXT` | YES | — | |
| `saved_at` | `TIMESTAMPTZ` | NO | `now()` | |
| `updated_at` | `TIMESTAMPTZ` | NO | `now()` | auto-updates on status change |

**Composite unique:** `uq_saved_job_user_job (user_id, job_id)` — a user can save a job only once.
**Indexes:** `saved_jobs_pkey (id)`, `uq_saved_job_user_job (user_id, job_id)`

---

### 5. `job_matches`

Per-user AI match score for a job (0–100) with reasons/highlights/concerns. One row per (job, user).

| Column | Type | Null | Default | Constraints / Notes |
|---|---|---|---|---|
| `id` | `UUID` | NO | app-generated | **PK** |
| `job_id` | `UUID` | NO | — | **FK → jobs.id** (CASCADE) |
| `user_id` | `UUID` | NO | — | **FK → users.id** (CASCADE) |
| `score` | `INTEGER` | NO | — | 0–100 match score |
| `reasons` | `VARCHAR[]` | YES | — | text array |
| `highlights` | `VARCHAR[]` | YES | — | text array |
| `concerns` | `VARCHAR[]` | YES | — | text array |
| `created_at` | `TIMESTAMPTZ` | NO | `now()` | |

**Composite unique:** `uq_job_match_job_user (job_id, user_id)`
**Indexes:** `job_matches_pkey (id)`, `uq_job_match_job_user (job_id, user_id)`

---

### 6. `alerts`

Notifications raised when a job scores at/above the user's `alert_threshold`. Delivered in-app (WebSocket) and/or email.

| Column | Type | Null | Default | Constraints / Notes |
|---|---|---|---|---|
| `id` | `UUID` | NO | app-generated | **PK** |
| `user_id` | `UUID` | NO | — | **FK → users.id** (CASCADE) |
| `job_id` | `UUID` | NO | — | **FK → jobs.id** (CASCADE) |
| `score` | `INTEGER` | NO | — | match score that triggered the alert |
| `sent_via` | `VARCHAR(20)` | NO | — | `websocket \| email \| both` |
| `is_read` | `BOOLEAN` | NO | `false` | |
| `sent_at` | `TIMESTAMPTZ` | NO | `now()` | |

**Indexes:** `alerts_pkey (id)`

> Note: `alerts` has **no** composite-unique on (user_id, job_id) — the same job can alert a user more than once.

---

## Enumerated string values

These are enforced in the application layer (not DB `CHECK`/`ENUM` constraints), so SQL that inserts other values will succeed at the DB level — useful to know when testing data validation vs API validation.

| Table.Column | Allowed values |
|---|---|
| `saved_jobs.status` | `saved`, `applied`, `interview`, `offer`, `rejected` |
| `alerts.sent_via` | `websocket`, `email`, `both` |
| `jobs.source` | `greenhouse`, `lever`, `workday`, `smartrecruiters`, `ashby`, `amazon`, `himalayas`, `weworkremotely`, `remoteok`, `remotive`, `arbeitnow`, `jobicy`, `themuse`, `hn_hiring`, `indeed`, `wellfound`, `adzuna`, `jsearch` |
| `users.alert_threshold` | integer 50–100 (API-validated) |
| `job_matches.score` / `alerts.score` | integer 0–100 (conventional) |

---

## Relationship & cascade summary

| Parent | Child | FK column | On delete |
|---|---|---|---|
| `users` | `user_profiles` | `user_id` (UNIQUE → 1:1) | CASCADE |
| `users` | `saved_jobs` | `user_id` | CASCADE |
| `users` | `job_matches` | `user_id` | CASCADE |
| `users` | `alerts` | `user_id` | CASCADE |
| `jobs` | `saved_jobs` | `job_id` | CASCADE |
| `jobs` | `job_matches` | `job_id` | CASCADE |
| `jobs` | `alerts` | `job_id` | CASCADE |

Deleting a **user** removes their profile, saved jobs, matches, and alerts. Deleting a **job** removes its saved rows, matches, and alerts.

---

## SQL queries to test the database

Connect with any client, e.g.:

```bash
psql "postgresql://jobradar:jobradar@localhost:5432/jobradar"
```

### A. Schema / integrity sanity checks

```sql
-- A1. All expected tables exist
SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename;

-- A2. Column definitions for a table
SELECT column_name, data_type, character_maximum_length, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema = 'public' AND table_name = 'jobs'
ORDER BY ordinal_position;

-- A3. All foreign keys and their delete rules
SELECT tc.table_name, kcu.column_name, ccu.table_name AS ref_table,
       ccu.column_name AS ref_col, rc.delete_rule
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name
JOIN information_schema.constraint_column_usage ccu ON tc.constraint_name = ccu.constraint_name
JOIN information_schema.referential_constraints rc ON tc.constraint_name = rc.constraint_name
WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'public'
ORDER BY tc.table_name;

-- A4. All indexes
SELECT tablename, indexname, indexdef FROM pg_indexes
WHERE schemaname = 'public' ORDER BY tablename, indexname;

-- A5. Current Alembic migration version
SELECT version_num FROM alembic_version;
```

### B. Row counts & health

```sql
-- B1. Row count per table
SELECT 'users' t, count(*) FROM users
UNION ALL SELECT 'user_profiles', count(*) FROM user_profiles
UNION ALL SELECT 'jobs', count(*) FROM jobs
UNION ALL SELECT 'saved_jobs', count(*) FROM saved_jobs
UNION ALL SELECT 'job_matches', count(*) FROM job_matches
UNION ALL SELECT 'alerts', count(*) FROM alerts;

-- B2. Active vs inactive jobs
SELECT is_active, count(*) FROM jobs GROUP BY is_active;

-- B3. Jobs per source (+ freshness)
SELECT source, count(*) AS jobs,
       max(posted_at) AS latest_posted,
       max(scraped_at) AS last_scraped
FROM jobs GROUP BY source ORDER BY jobs DESC;
```

### C. Data-freshness / "live data" tests

```sql
-- C1. Active jobs posted within the last 7 / 30 / 60 days
SELECT
  count(*) FILTER (WHERE posted_at >= now() - interval '7 days')  AS last_7d,
  count(*) FILTER (WHERE posted_at >= now() - interval '30 days') AS last_30d,
  count(*) FILTER (WHERE posted_at >= now() - interval '60 days') AS last_60d
FROM jobs WHERE is_active = true;

-- C2. VIOLATION CHECK: active jobs older than the 60-day cap (should trend toward 0 after cleanup)
SELECT count(*) AS stale_active
FROM jobs
WHERE is_active = true AND posted_at IS NOT NULL
  AND posted_at < now() - interval '60 days';

-- C3. Most recently scraped jobs (did the startup/30-min pipeline run?)
SELECT title, company, source, posted_at, scraped_at
FROM jobs ORDER BY scraped_at DESC LIMIT 10;

-- C4. How long since the last scrape of any job
SELECT now() - max(scraped_at) AS time_since_last_scrape FROM jobs;
```

### D. Deduplication / uniqueness tests

```sql
-- D1. VIOLATION CHECK: duplicate job hashes (should be 0 — hash is UNIQUE)
SELECT hash, count(*) FROM jobs GROUP BY hash HAVING count(*) > 1;

-- D2. VIOLATION CHECK: same user saved the same job twice (should be 0)
SELECT user_id, job_id, count(*) FROM saved_jobs
GROUP BY user_id, job_id HAVING count(*) > 1;

-- D3. VIOLATION CHECK: duplicate (job,user) match rows (should be 0)
SELECT job_id, user_id, count(*) FROM job_matches
GROUP BY job_id, user_id HAVING count(*) > 1;

-- D4. VIOLATION CHECK: duplicate emails (should be 0 — email is UNIQUE)
SELECT lower(email), count(*) FROM users GROUP BY lower(email) HAVING count(*) > 1;
```

### E. Referential-integrity / orphan tests

```sql
-- E1. Orphan saved_jobs (should be 0 — FKs + CASCADE prevent this)
SELECT s.id FROM saved_jobs s
LEFT JOIN users u ON u.id = s.user_id
LEFT JOIN jobs  j ON j.id = s.job_id
WHERE u.id IS NULL OR j.id IS NULL;

-- E2. Users without a profile (feature gap check, not necessarily an error)
SELECT u.id, u.email FROM users u
LEFT JOIN user_profiles p ON p.user_id = u.id
WHERE p.id IS NULL;

-- E3. Alerts referencing missing user/job (should be 0)
SELECT a.id FROM alerts a
LEFT JOIN users u ON u.id = a.user_id
LEFT JOIN jobs  j ON j.id = a.job_id
WHERE u.id IS NULL OR j.id IS NULL;
```

### F. Value / enum validation tests

```sql
-- F1. VIOLATION CHECK: saved_jobs.status outside allowed set
SELECT id, status FROM saved_jobs
WHERE status NOT IN ('saved','applied','interview','offer','rejected');

-- F2. VIOLATION CHECK: alerts.sent_via outside allowed set
SELECT id, sent_via FROM alerts
WHERE sent_via NOT IN ('websocket','email','both');

-- F3. VIOLATION CHECK: users.alert_threshold outside 50-100
SELECT id, email, alert_threshold FROM users
WHERE alert_threshold < 50 OR alert_threshold > 100;

-- F4. VIOLATION CHECK: match/alert score outside 0-100
SELECT 'job_matches' src, id, score FROM job_matches WHERE score < 0 OR score > 100
UNION ALL
SELECT 'alerts', id, score FROM alerts WHERE score < 0 OR score > 100;

-- F5. OAuth vs password integrity: a user must have at least one credential
SELECT id, email FROM users
WHERE hashed_password IS NULL AND google_id IS NULL;
```

### G. Feature / business-logic queries (mirror the API)

```sql
-- G1. The job feed the API returns (active + 60-day recency, newest first)
SELECT id, title, company, location, source, posted_at
FROM jobs
WHERE is_active = true
  AND (posted_at >= now() - interval '60 days' OR posted_at IS NULL)
ORDER BY posted_at DESC NULLS LAST
LIMIT 20;

-- G2. Keyword search (title/company/location/description), case-insensitive
SELECT id, title, company FROM jobs
WHERE is_active = true
  AND (title ILIKE '%python%' OR company ILIKE '%python%'
       OR location ILIKE '%python%' OR description ILIKE '%python%')
LIMIT 20;

-- G3. Remote-only jobs
SELECT count(*) FROM jobs WHERE is_active = true AND is_remote = true;

-- G4. A user's application-tracker board grouped by status
SELECT s.status, count(*) FROM saved_jobs s
WHERE s.user_id = '<USER_UUID>' GROUP BY s.status;

-- G5. A user's saved jobs with job details (what GET /saved returns)
SELECT s.id, s.status, s.saved_at, j.title, j.company, j.url
FROM saved_jobs s JOIN jobs j ON j.id = s.job_id
WHERE s.user_id = '<USER_UUID>'
ORDER BY s.saved_at DESC;

-- G6. Unread alert count for a user (drives the notification bell)
SELECT count(*) FROM alerts WHERE user_id = '<USER_UUID>' AND is_read = false;

-- G7. High matches above a user's threshold
SELECT m.score, j.title, j.company
FROM job_matches m
JOIN jobs j ON j.id = m.job_id
JOIN users u ON u.id = m.user_id
WHERE m.user_id = '<USER_UUID>' AND m.score >= u.alert_threshold
ORDER BY m.score DESC;

-- G8. Distinct active sources with counts (drives the source filter UI)
SELECT source, count(*) FROM jobs
WHERE is_active = true GROUP BY source ORDER BY count(*) DESC;
```

### H. Cleanup / seed helpers for testing (use with care)

```sql
-- H1. Deactivate jobs aged past the 60-day cap (mirrors the pipeline's retire step)
UPDATE jobs SET is_active = false
WHERE is_active = true AND posted_at IS NOT NULL
  AND posted_at < now() - interval '60 days';

-- H2. Remove a test user and everything they own (CASCADE handles children)
DELETE FROM users WHERE email = 'testuser2@example.com';

-- H3. Insert a synthetic active job for UI testing
INSERT INTO jobs (id, title, company, location, description, url, source, hash,
                  is_remote, posted_at, scraped_at, is_active)
VALUES (gen_random_uuid(), 'QA Test Engineer', 'Acme QA', 'Remote',
        'Synthetic posting for testing.', 'https://example.com/apply',
        'greenhouse', encode(sha256(random()::text::bytea), 'hex'),
        true, now(), now(), true);

-- H4. Mark all of a user's alerts as read (mirrors POST /alerts/mark-read)
UPDATE alerts SET is_read = true WHERE user_id = '<USER_UUID>';
```

> **Tip:** Replace `<USER_UUID>` with a real id: `SELECT id, email FROM users LIMIT 5;`
> `gen_random_uuid()` requires the `pgcrypto` extension (bundled with modern Postgres); enable with `CREATE EXTENSION IF NOT EXISTS pgcrypto;` if needed.

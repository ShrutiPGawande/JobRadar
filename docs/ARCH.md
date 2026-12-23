# JobRadar — Architecture Document (ARCH.md)

> Defines every structural and layering decision. A developer should be able to read this and know exactly where each piece of code lives and why. `.cursorrules` references the folder paths here — they are exact and authoritative.
>
> **Source of truth:** `JOBRADAR_PROJECT_DOCS.md` (Project Docs §N), `CLAUDE_PROJECT_INSTRUCTIONS.md`, `docs/PRD.md`, `docs/BACKLOG.md`, `docs/overview.md`.
>
> **One important clarification on layering:** the canonical folder structure in Project Docs §3 defines five backend packages — `core/`, `models/`, `schemas/`, `routers/`, `services/`. There is **no `repositories/` directory**. Data access (the "repository" responsibility) is performed *inside services* using `select(...)` + `await session.execute(...)`. This document shows the Repository as a *logical* layer for clarity, but no `repositories/` folder is created. Do not reference one in code or in `.cursorrules`.

---

## 1. Architecture Overview

JobRadar is an **async layered monolith** on the backend (a single FastAPI process with a clear router → service → data-access → model layering, plus an in-process APScheduler running the background pipeline) paired with a **client-rendered React single-page application (SPA)** on the frontend. Backend and frontend are deployed independently (Railway and Vercel respectively) and communicate over HTTP/JSON for request-response traffic and a WebSocket for server-pushed alerts. Everything in the backend is asynchronous end to end — async route handlers, async SQLAlchemy with asyncpg, and async httpx for scraping (Ref: Project Docs §2; Project Instructions "Project context").

> **Current-version note:** the earlier AI layer (Claude/Anthropic match scoring and weekly market insights) has been **removed**. There is no Anthropic integration, no AI model, and no `ANTHROPIC_API_KEY` anywhere in the current build. The scoring step is not wired into the pipeline, and the alerting service is present but dormant (see the notes throughout this document).

**The three most important architectural decisions:**

1. **In-process scheduling, not an external queue.** The scrape → deduplicate → insert pipeline runs on APScheduler inside the FastAPI lifespan — no Redis, no Celery, no broker. This is right-sized for the MVP user scale (tens of users) and removes an entire class of infrastructure. The cost is that the design is single-instance: it does not horizontally scale as-is (Ref: PRD §5.1.6, NFR-SCALE-01; Project Instructions "Common mistakes to avoid").

2. **Async everywhere with a per-request DB session.** Because the system spends most of its time waiting on network I/O (the scrapers, Resend email), blocking calls would stall the event loop and serialize work that should overlap. Async SQLAlchemy + asyncpg keeps DB I/O non-blocking (Ref: Project Docs §9; Project Instructions "5 critical rules" #7).

3. **The `/ai` router is intentionally empty in the current build.** Claude/Anthropic-based match scoring (`services/scorer.py`) and weekly insights (`routers/ai.py`) have been removed; no module calls any AI provider. The feed reads jobs directly from the `jobs` table (see §3.4). A `job_matches` table and an alerting service remain in the codebase but are not populated or triggered by the current pipeline.

---

## 2. System Context Diagram

```
                        +---------------------------+
                        |       User Browser        |
                        +---------------------------+
                          |    ^              |    ^
        static assets     |    |  HTTP/JSON   |    |  WebSocket
        (HTML/JS/CSS)     |    |  (REST,JWT)  |    |  (endpoint present)
                          v    |              v    |
        +------------------------+         +------------------------------+
        |   React SPA (Vercel)   |  HTTPS  |   FastAPI Backend (Railway)  |
        |  Vite static build     | ------> |   async; routers/services    |
        +------------------------+  REST   |   + APScheduler (in-process) |
                                           +------------------------------+
                                            |        |          |        |
                                  SQL       |        |          |        | HTTPS
                              (asyncpg)     |        |          |        | scrape
                                            v        |          |        v
                              +-------------------+  |          |  +---------------------------+
                              |   PostgreSQL      |  |          |  |  Job Sources (17 + JSearch)|
                              |  (Railway addon)  |  |          |  |  Adzuna, Greenhouse, Lever|
                              +-------------------+  |          |  |  Workday, SmartRecruiters,|
                                                     |          |  |  Ashby, Amazon, Himalayas,|
                                                     |          |  |  WeWorkRemotely, RemoteOK,|
                                                     |          |  |  Remotive, Arbeitnow,     |
                                                     |          |  |  Jobicy, TheMuse, HN      |
                                                     |          |  |  Hiring, Indeed, Wellfound|
                                                     |          |  |  + JSearch (RapidAPI)     |
                                                     |          |  +---------------------------+
                                                     |          |
                                                     |          | HTTPS API call
                                                     v          | (Resend SDK)
                                                                v
                                                          +----------------------+
                                                          |  Resend (email API)  |
                                                          +----------------------+
```

Connection legend:

- **User Browser ⇄ React SPA**: browser loads the static Vite build served by Vercel (HTTPS, static assets).
- **User Browser ⇄ FastAPI**: REST over HTTP/JSON carrying a JWT bearer token (Ref: Project Docs §6, §14).
- **User Browser ⇄ FastAPI (WebSocket)**: the `/ws/alerts/{user_id}` WebSocket endpoint exists, but because no scoring/alert generation runs in the current version, no `new_match` payloads are actually produced (Ref: Project Docs §11; §7 of this doc).
- **FastAPI → PostgreSQL**: async SQL over the asyncpg driver (Ref: Project Docs §2, §5).
- **FastAPI → Job Sources**: scheduled HTTPS fetches via httpx — the 17 standard scrapers run on startup and every 30 minutes; JSearch (RapidAPI) runs on startup and every `JSEARCH_INTERVAL_HOURS` (default 12h) (Ref: Project Docs §7, §10).
- **FastAPI → Resend**: transactional email alert sends via the alerter service — present in the codebase but not triggered in the current version (Ref: Project Docs §12).
- **Railway** hosts the FastAPI process and the PostgreSQL add-on; **Vercel** hosts the static SPA (Ref: Project Docs §18).

> **Note:** the earlier Anthropic Claude API dependency (scoring/insights) has been removed and is no longer part of the system context.

---

## 3. Backend Architecture

### 3.1 Layer Diagram

```
   HTTP request
        |
        v
  +------------+   Routers      Responsible for: HTTP concerns only — parse/validate input,
  |  ROUTERS   |                call a service, shape the response.
  +------------+                Must NEVER: contain business logic, run queries, or call Resend.
        |
        v
  +------------+   Services     Responsible for: all business logic — scraping, dedup, scheduling,
  |  SERVICES  |                and orchestrating data access.
  +------------+                Must NEVER: touch the HTTP request/response objects or import FastAPI routing.
        |
        v
  +------------+   Repository   Responsible for: data access (the select/insert/update statements).
  | (in        |   (logical)    In this codebase this lives INSIDE services — there is no repositories/ folder.
  |  services) |                Must NEVER: be a separate package; must NEVER hold business rules.
  +------------+
        |
        v
  +------------+   Models       Responsible for: the ORM table definitions (SQLAlchemy declarative).
  |   MODELS   |                Must NEVER: contain business logic, queries, or external calls.
  +------------+
        |
        v
  +------------+   Database     Responsible for: durable storage (PostgreSQL).
  |  DATABASE  |                Must NEVER: be reached except through the async session/get_db dependency.
  +------------+
```

Schemas (`schemas/`) sit beside this stack as the **data-contract layer**: Pydantic v2 models that define request and response shapes, used by routers for validation/serialization and by services as typed payloads (e.g. `JobCreate`). Core (`core/`) sits underneath everything: config, the async engine/session, and security helpers.

### 3.2 Complete Backend Folder Structure

Exact structure per Project Docs §3. `__init__.py` is added to **every** package folder so Alembic autodiscovers models and imports resolve (Project Instructions, "Backend conventions").

```
backend/
├── .env                          # Local secrets — never committed
├── .env.example                  # Template listing every variable from Project Docs §4
├── requirements.txt              # All dependencies from Project Docs §2
├── railway.toml                  # Railway build/start config (Project Docs §18)
├── alembic.ini                   # Alembic configuration
├── alembic/
│   ├── env.py                    # Targets the async engine; imports Base.metadata
│   └── versions/                 # Generated migration files (one per model change)
├── tests/
│   ├── conftest.py               # Shared fixtures: in-memory test DB, client, auth_headers
│   ├── test_scrapers.py          # Scraper fixtures + error-resilience tests
│   ├── test_deduplicator.py      # Hash determinism + is_duplicate tests
│   ├── test_jobs_api.py          # Feed filtering/pagination/save tests
│   └── test_alerts.py            # Alert payload + duplicate-prevention tests
└── app/
    ├── __init__.py
    ├── main.py                   # FastAPI app, lifespan (scheduler start/stop; pipeline runs on startup), router includes, CORS, global exception handlers
    ├── core/
    │   ├── __init__.py
    │   ├── config.py             # pydantic_settings.BaseSettings — `settings` loaded from .env
    │   ├── database.py           # Async engine, async session factory, get_db dependency
    │   └── security.py           # JWT create/decode, password hash/verify, get_current_user
    ├── models/
    │   ├── __init__.py           # Imports all 6 models for Alembic autodiscovery
    │   ├── user.py               # User ORM model
    │   ├── user_profile.py       # UserProfile ORM model (one-to-one with User)
    │   ├── job.py                # Job ORM model (unique `hash`, `is_active`)
    │   ├── job_match.py          # JobMatch ORM model (UniqueConstraint job_id, user_id)
    │   ├── saved_job.py          # SavedJob ORM model (UniqueConstraint user_id, job_id)
    │   └── alert.py              # Alert ORM model
    ├── schemas/
    │   ├── __init__.py
    │   ├── user.py               # UserCreate, UserLogin, UserRead, token responses
    │   ├── profile.py            # ProfileCreate, ProfileRead, ProfileUpdate
    │   ├── job.py                # JobCreate, JobRead, JobFilter
    │   ├── job_match.py          # JobMatchRead
    │   ├── saved_job.py          # SavedJobRead, StatusUpdate
    │   └── alert.py              # AlertRead, MarkReadRequest
    ├── routers/
    │   ├── __init__.py
    │   ├── auth.py               # /auth/register, /auth/login, /auth/refresh, /auth/google(+callback)
    │   ├── jobs.py               # /jobs (feed), /jobs/sources, /jobs/{id}, /jobs/{id}/save
    │   ├── profile.py            # /profile (GET, PUT)
    │   ├── saved.py              # /saved, /saved/{id}/status, DELETE /saved/{id}
    │   ├── alerts.py             # /alerts, /alerts/mark-read, WS /ws/alerts/{user_id}
    │   └── ai.py                 # INTENTIONALLY EMPTY — AI scoring/insights removed in current version
    └── services/
        ├── __init__.py
        ├── scrapers/
        │   ├── __init__.py
        │   ├── base.py           # Abstract BaseScraper (fetch/scrape, error-safe)
        │   ├── ...               # 17 standard scrapers: Adzuna, Greenhouse, Lever, Workday,
        │   │                     #   SmartRecruiters, Ashby, Amazon, Himalayas, WeWorkRemotely,
        │   │                     #   RemoteOK, Remotive, Arbeitnow, Jobicy, TheMuse, HN Hiring,
        │   │                     #   Indeed, Wellfound
        │   └── jsearch.py        # JSearch (slow, rate-limited RapidAPI source)
        ├── normalizer.py         # normalize_job(raw, source) -> JobCreate
        ├── deduplicator.py       # compute_hash(), is_duplicate()
        ├── alerter.py            # ConnectionManager, send_alert(), send_email_alert() — present but not triggered
        └── scheduler.py          # AsyncIOScheduler; pipeline on startup + every 30 min; JSearch on startup + every JSEARCH_INTERVAL_HOURS
```

> Note: `railway.toml` lives at `backend/` per Project Docs §18; `vercel.json` lives at `frontend/` (see §4.1).

### 3.3 Layer Responsibilities

| Layer | Responsible For | Must Never | Example File |
|---|---|---|---|
| Router | Parse/validate HTTP input, enforce auth via `Depends`, call one service, return a response model | Hold business logic, run DB queries, call Resend | `app/routers/jobs.py` |
| Service | All business logic + orchestration of data access; scraping, dedup, scheduling | Import FastAPI routing or touch `Request`/`Response`/`WebSocket` HTTP objects beyond what the alerter needs | `app/services/scheduler.py` |
| Repository (logical) | The actual `select`/`insert`/`update` statements (lives inside services) | Be a separate package; hold business rules | (inside `app/services/deduplicator.py`, e.g. `is_duplicate`) |
| Model | SQLAlchemy table definitions, columns, constraints, relationships | Contain queries, business logic, or external calls | `app/models/job.py` |
| Schema | Pydantic v2 request/response contracts and typed payloads | Contain ORM logic or DB access; use `orm_mode` (use `ConfigDict(from_attributes=True)`) | `app/schemas/job.py` |
| Core | Config (`settings`), async engine/session/`get_db`, security helpers (`get_current_user`) | Contain feature/business logic | `app/core/security.py` |

### 3.4 Request Lifecycle — `GET /jobs`

A typical authenticated read, from React to response, touching every layer:

1. **Component → hook.** The `Feed` page renders and the `useJobs` hook fires (filter state as its dependency); it calls `getJobs(params)` in `src/api/jobs.js`.
2. **API module → Axios client.** `jobs.js` calls the shared Axios instance in `src/api/client.js`, which attaches `Authorization: Bearer <jobradar_access_token>` from `localStorage` and issues `GET /jobs?min_score=…&remote_only=…&sources=…&posted_within_days=…&sort_by=…&page=…&page_size=…`.
3. **Routing + dependencies.** FastAPI matches `app/routers/jobs.py`. `Depends(get_current_user)` (in `core/security.py`) decodes the JWT and loads the `User`; `Depends(get_db)` (in `core/database.py`) yields a per-request `AsyncSession`. A bad/expired token short-circuits with 401.
4. **Router → service.** The thin handler validates query params against the `JobFilter` schema and calls a service function with the user and filters. No logic lives in the router.
5. **Service builds the query.** The service composes `select(Job)` over active jobs plus the filter predicates (`is_remote`, `source in (...)`, `posted_at` window, etc.), ordering (`posted_at` desc), and `limit/offset` pagination (Ref: PRD FR-FEED-01). (The `job_matches` table still exists in the schema but is not populated in the current version, so the feed does not join it.)
6. **Data access (repository responsibility).** `await session.execute(stmt)` runs the query through asyncpg; a parallel count query produces `total`. An `is_saved` flag is derived per job from `SavedJob`.
7. **Serialization.** Rows are mapped to `JobRead` via Pydantic v2 `from_attributes`; the service returns the paginated payload `{ total, page, page_size, jobs[] }`.
8. **Response.** The router returns the response model; FastAPI serializes to JSON (wrapped in the `{success, data, message}` envelope). Axios resolves, `useJobs` sets state, and `Feed` re-renders `JobCard`s. No scoring or AI call occurs anywhere in this path (scoring has been removed).

### 3.5 Async Strategy

- **Why async.** The workload is I/O-bound: scraping many sources, sending email, and serving DB-backed reads. Synchronous handlers or sync SQLAlchemy would block the event loop and serialize independent waits. All route handlers and service functions are `async def`; all DB calls use `await` (Ref: PRD NFR-MAINT-01; Project Instructions).
- **DB session management.** `core/database.py` exposes an async engine and an async sessionmaker. `get_db` is an async-generator dependency that yields one `AsyncSession` per request and closes it on completion. Background tasks (scheduler) open their own session via an `async with` context (`get_db_session()`), independent of any request (Ref: Project Docs §10).
- **No sync escapes.** Never `session.query(...)` (1.x style) — always `select(...) + await session.execute(...)`. Never a blocking HTTP client in an async path — always httpx async.

### 3.6 Background Jobs

APScheduler's `AsyncIOScheduler` is created at module scope in `services/scheduler.py` and started/stopped through the FastAPI **lifespan** context manager in `main.py` (never `@app.on_event`, which is deprecated). The main pipeline runs **immediately on startup and then every 30 minutes** (with `coalesce=True`, `max_instances=1`); the JSearch source runs on startup and then every `JSEARCH_INTERVAL_HOURS` (default 12h) (Ref: Project Docs §10; PRD FR-SCRAPER-05, FR-CLEANUP-01).

> **Current-version note:** the pipeline does **not** score jobs and does **not** trigger alerts — there is no scoring step wired in. Steps 8–10 below (scoring, `JobMatch` creation, and alerting) describe removed/dormant behavior and are retained only for historical context; they do not run in the current build.

**Scrape → normalize → dedup → insert pipeline (`scrape_and_score_pipeline`), numbered:**

1. Open a background `AsyncSession`.
2. Run all 17 standard scrapers concurrently (Adzuna, Greenhouse, Lever, Workday, SmartRecruiters, Ashby, Amazon, Himalayas, WeWorkRemotely, RemoteOK, Remotive, Arbeitnow, Jobicy, TheMuse, HN Hiring, Indeed, Wellfound). Each `scrape()` is error-safe and returns `[]` on failure, so one bad source never aborts the run (Ref: PRD FR-SCRAPER-06). JSearch runs on its own separate (slower) schedule.
3. For each raw job, call `normalize_job(raw, source)` → a `JobCreate`.
4. Compute `compute_hash(title, company, location)` (SHA-256 of title+company+location).
5. Call `is_duplicate(hash, db)`; skip if it already exists.
6. Insert each new `Job` using per-insert savepoints so a single bad row is isolated and does not abort the batch; skip postings older than `MAX_JOB_AGE_DAYS` (60 days). Collect `new_job_ids`.
7. `await db.commit()`. The pipeline also deactivates (`is_active = False`) any active jobs whose age exceeds `MAX_JOB_AGE_DAYS` (60 days), keeping the corpus fresh without hard-deleting rows.
8. *(Removed)* Scoring of new jobs is no longer wired in.
9. *(Removed)* `JobMatch` rows are no longer produced; the `job_matches` table exists but is not populated.
10. *(Dormant)* The alerting service (`ConnectionManager` WebSocket push + Resend email in `services/alerter.py`) still exists in the codebase but is not triggered, because no matches are generated.

**Job aging / cleanup:** `MAX_JOB_AGE_DAYS = 60`. Postings older than 60 days are skipped on insert, and active jobs that age past 60 days are deactivated (`is_active = False`, a soft delete) during the pipeline run (Ref: PRD FR-CLEANUP-01; Project Docs §15.8).

---

## 4. Frontend Architecture

### 4.1 Frontend Folder Structure

Exact structure per Project Docs §3.

```
frontend/
├── .env                          # Local values — never committed
├── .env.example                  # VITE_API_BASE_URL, VITE_WS_BASE_URL, VITE_GOOGLE_CLIENT_ID
├── vite.config.js                # Vite build config
├── tailwind.config.js            # Tailwind v3 config (no component library)
├── vercel.json                   # SPA rewrites all routes → /index.html (Project Docs §18)
├── index.html                    # SPA entry HTML
└── src/
    ├── main.jsx                  # React 19 root render, Router + AuthContext providers
    ├── App.jsx                   # Route definitions (React Router v7 <Routes>/<Route>): /auth, /auth/callback, /feed, /dashboard, /saved, / -> /feed
    ├── api/
    │   ├── client.js             # Axios instance: base URL + JWT interceptor (refresh on 401)
    │   ├── auth.js               # register, login, google, refresh calls
    │   ├── jobs.js               # getJobs(params), getJob(id), saveJob(id)
    │   ├── profile.js            # getProfile(), updateProfile(body)
    │   ├── saved.js              # getSaved(), updateStatus(id, body), deleteSaved(id)
    │   └── alerts.js             # getAlerts(), markRead(body)
    ├── hooks/
    │   ├── useWebSocket.js       # Connects to /ws/alerts/{userId}; alerts + unreadCount state
    │   ├── useJobs.js            # Fetches /jobs; refetch on filter change
    │   └── useAuth.js            # Reads AuthContext (user, token, login/logout)
    ├── context/
    │   └── AuthContext.jsx       # Global auth state; token storage; provides AuthGuard
    ├── components/
    │   ├── JobCard.jsx           # Job card: badge, reasons, highlights/concerns, save/apply
    │   ├── FilterBar.jsx         # Min-score, remote, sources, posted-within, sort controls
    │   ├── NotificationBell.jsx  # Live alert bell + unread badge + dropdown
    │   ├── ScoreBadge.jsx        # Colored score pill (green/yellow/gray)
    │   ├── SkeletonCard.jsx      # Loading placeholder for the feed
    │   ├── KanbanColumn.jsx      # One status column in the Saved tracker
    │   └── WeeklyInsights.jsx    # ORPHANED — calls the removed /ai/weekly-insights endpoint; not imported by Dashboard
    └── pages/
        ├── Auth.jsx              # Login + Signup tabs, Google button, /auth/callback handling
        ├── Feed.jsx              # FilterBar + paginated JobCard grid + states
        ├── Dashboard.jsx         # Stat cards + Recharts trend chart (does not import WeeklyInsights)
        ├── Saved.jsx             # Five-column kanban (@dnd-kit/core)
        └── Profile.jsx           # Profile + alert settings form
```

### 4.2 Data Flow

**Standard fetch (`useJobs`):**

```
Feed.jsx (filter state changes)
   -> useJobs(filters)            // hooks/useJobs.js — data fetching lives in the hook, not inline useEffect
      -> getJobs(params)          // api/jobs.js
         -> client.get('/jobs')   // api/client.js (Axios; attaches Bearer access token)
            -> FastAPI GET /jobs   // returns { total, page, page_size, jobs[] }
         <- JSON response
      <- hook setState(jobs,total,loading=false)
   <- Feed re-renders JobCard list (or SkeletonCard while loading, empty-state when none)
```

All HTTP goes through `api/client.js` — components never call `fetch()` directly and never instantiate Axios themselves (Ref: Project Instructions "Common mistakes"; PRD §5.1.9).

**WebSocket (`useWebSocket`):**

```
Component mounts with userId
   -> useWebSocket(userId)                       // hooks/useWebSocket.js
      -> new WebSocket(`${VITE_WS_BASE_URL}/ws/alerts/${userId}`)
      onmessage(event):
         payload = JSON.parse(event.data)
         if payload.type === 'new_match':
            setAlerts(prev => [payload, ...prev])
            setUnreadCount(prev => prev + 1)
      onclose:
         setTimeout(reconnect, 5000)             // auto-reconnect ~5s after close
   -> NotificationBell reads { alerts, unreadCount } and re-renders the badge/dropdown
   On mount, NotificationBell also GETs /alerts for historic unread alerts
```

(Ref: Project Docs §11 frontend hook; PRD FR-ALERTS-06.)

### 4.3 Auth Flow (token storage → interceptor → 401 → refresh → retry)

1. **Storage.** On successful register/login/OAuth, the access and refresh tokens are written to `localStorage` as `jobradar_access_token` and `jobradar_refresh_token` (never `sessionStorage`) (Ref: PRD NFR-SEC-03).
2. **Request interceptor.** `api/client.js` attaches `Authorization: Bearer <jobradar_access_token>` to every outgoing request.
3. **401 handling.** A response interceptor catches `401`. If the failing request was not itself a refresh attempt, it calls `POST /auth/refresh` with the stored refresh token.
4. **Refresh.** On success the new `access_token` replaces `jobradar_access_token`, and the **original request is retried once** with the new token.
5. **Refresh failure.** If `/auth/refresh` returns 401 (refresh expired/invalid), the interceptor clears both tokens and redirects to `/auth`. `AuthGuard` (from `AuthContext`) independently redirects any protected route to `/auth` when no token is present (Ref: Project Docs §14; PRD FR-AUTH-04/05).
6. **Google OAuth callback.** The backend completes the OAuth exchange and redirects to `{FRONTEND_URL}/auth/callback?token=…&refresh=…`; the `Auth` page's callback route reads the params, stores both tokens, and redirects to `/feed` (Ref: Project Docs §14).

---

## 5. Database Architecture

**Why PostgreSQL (not SQLite, not MongoDB).** The data model is relational with foreign keys, two-column unique constraints (`JobMatch(job_id, user_id)`, `SavedJob(user_id, job_id)`), and a core join (`Job ⋈ JobMatch`) that drives the feed. It also relies on the native **`ARRAY`** type for `skills`, `target_roles`, and `tags`. MongoDB is rejected because the workload is relational and integrity-constrained, not document-shaped. SQLite is unsuitable for production: it lacks the `ARRAY` type and PostgreSQL-grade concurrency (Ref: Project Docs §2, §5).

> **Known testing caveat:** Project Docs §17 specifies an in-memory SQLite database for tests, but PostgreSQL `ARRAY` columns do not exist in SQLite. This is a real compatibility gap that the test harness (BACKLOG EPIC-INFRA-07) must resolve — e.g. by using a Postgres-compatible test database, a SQLite-compatible array shim/JSON fallback for tests, or testcontainers. Flag for resolution in QUALITY.md; do not silently let array columns break under SQLite.

**Why async SQLAlchemy + asyncpg.** asyncpg is a native async PostgreSQL driver; paired with SQLAlchemy 2.x async it keeps every DB call non-blocking so the event loop can overlap DB I/O with scraping, scoring, and email. The DSN uses the `postgresql+asyncpg://` scheme (Ref: Project Docs §2, §4).

**Migration strategy (Alembic).** Migrations are autogenerated: after any model change run `alembic revision --autogenerate -m "<desc>"`, then apply with `alembic upgrade head`. `alembic/env.py` targets the async engine and imports `Base.metadata`; `models/__init__.py` imports all six models so autogenerate sees them. On deploy, `alembic upgrade head` runs as part of the Railway build command before the server starts (Ref: Project Docs §18; Project Instructions; BACKLOG EPIC-INFRA-02).

**Connection pooling.** The async engine maintains a connection pool sized for the single-instance MVP. Per-request sessions are short-lived (opened by `get_db`, closed at request end); background-pipeline sessions are opened explicitly and closed via `async with`. Pool size should be tuned to the Railway PostgreSQL plan's connection limit; this is a deployment-time configuration, not a code concern.

---

## 6. AI Integration Architecture

**Current status: removed.** The current build has **no AI integration**. The earlier Claude/Anthropic-based match scoring (`services/scorer.py`) and weekly market insights (`routers/ai.py` → `GET /ai/weekly-insights`) have been removed. There is no Anthropic SDK dependency, no AI model, and no `ANTHROPIC_API_KEY` anywhere in the codebase or configuration.

- `services/scorer.py` — **removed.** No scoring is performed; the pipeline inserts jobs directly (see §3.6).
- `routers/ai.py` — **intentionally empty.** The `/ai` router registers no endpoints.

The feed, alerts, and saved endpoints read job data directly from the `jobs` table (Ref: Project Docs §9, §6 `/ai`).

**No rate limiting.** There is no inbound rate limiting: `slowapi` is not used and is not in `requirements.txt`. (The former `asyncio.Semaphore(5)` bound on outbound Claude calls no longer applies, since no AI calls are made.)

> The `job_matches` table and the alerting service remain in the codebase (see §7 and §3.6) but are not populated or triggered, because no scoring runs. This section is retained as a structural placeholder; if AI scoring is reintroduced it would live behind the isolation and failure-handling patterns previously documented here.

---

## 7. Real-Time Architecture

> **Current-version note:** the `/ws/alerts/{user_id}` endpoint and the `ConnectionManager` exist and function, but because no scoring/alert generation runs in the current build, **no live match alerts are actually produced**. The lifecycle below describes the connection mechanics that are present; step 3 (server push) is dormant until an alert producer is reintroduced.

**WebSocket connection lifecycle.**

1. **Connect.** The client opens `ws(s)://…/ws/alerts/{user_id}`. The endpoint validates the user; an unauthorized/unknown user connection is closed with code **4001**. A valid user is accepted and registered in the `ConnectionManager` (Ref: Project Docs §11; PRD FR-ALERTS-01).
2. **Keep-alive.** The endpoint sits in a `while True: await websocket.receive_text()` loop to hold the socket open (ping/pong text).
3. **Server push (dormant).** If the pipeline were to fire an alert, `manager.send_alert(user_id, payload)` would look up the socket and send the `new_match` JSON if the user is connected; if the send fails, the connection is dropped from the manager. In the current version no alerts are generated, so this path is never exercised.
4. **Disconnect.** On `WebSocketDisconnect` the endpoint removes the user from the manager.
5. **Reconnect.** The client's `useWebSocket` hook reconnects ~5 seconds after `onclose`, so transient drops self-heal (Ref: Project Docs §11 frontend hook).

**ConnectionManager design.** A single module-level instance in `services/alerter.py` holding an in-memory `dict[str, WebSocket]` keyed by `user_id`. It exposes `connect`, `disconnect`, and `send_alert`. Because alerts are *transient notifications* (also persisted as `Alert` rows and re-fetchable via `GET /alerts`), losing an in-memory socket entry on restart is acceptable — the client reconnects and the history endpoint backfills unread alerts.

**Why no Redis/Pub-Sub for the MVP.** The backend runs as a **single process/instance**, so an in-memory dict is sufficient and correct — every connection and every alert producer share the same process memory. Redis Pub/Sub would add infrastructure with no benefit at this scale, and the spec explicitly forbids Redis for the MVP. **When to add it:** the moment the backend is scaled to more than one instance (horizontal scaling, multiple Railway replicas). At that point an in-memory dict breaks — the producer and the user's socket can live in different processes — and a shared broker (Redis Pub/Sub) becomes necessary to fan alerts out to whichever instance holds the socket (Ref: PRD §5.1.6, §6.7; overview.md §6).

---

## 8. Security Architecture

**JWT.** HS256 tokens signed with `settings.SECRET_KEY`. An **access token expires in 60 minutes** (`ACCESS_TOKEN_EXPIRE_MINUTES`) and a **refresh token in 30 days** (`REFRESH_TOKEN_EXPIRE_DAYS`). Both are stored client-side in `localStorage` under `jobradar_access_token` / `jobradar_refresh_token`. Every route except `/auth/*` and `/health` requires a valid access token via the `get_current_user` dependency (Ref: Project Docs §14; PRD FR-AUTH-04/05, NFR-SEC-01/03).

**Google OAuth flow (backend-handled).**

1. Frontend navigates to `GET /auth/google`; the backend redirects to Google's consent screen.
2. Google redirects back to `GET /auth/google/callback?code=…`.
3. The backend exchanges the code for the Google profile, then creates a `User` (with `hashed_password = null`, non-null `google_id`) or fetches the existing one.
4. The backend issues JWTs and redirects to `{FRONTEND_URL}/auth/callback?token=…&refresh=…`.
5. The frontend callback stores both tokens and routes to `/feed` (Ref: Project Docs §14; PRD FR-AUTH-03).

**What is never logged.** Plaintext passwords, password hashes, JWT access/refresh tokens, and full PII payloads (e.g. complete email bodies or whole user objects) are never written to logs. Only the bcrypt hash is ever persisted for password auth, and it is never logged (Ref: PRD NFR-SEC-04; Project Docs §16). Secrets, URLs, and keys are never hardcoded — all come from `settings.*`, and `.env` is never committed (Ref: PRD NFR-SEC-02).

---

## 9. Deployment Architecture

**Backend — Railway.** Deploy `backend/` from GitHub with a PostgreSQL add-on (Railway sets `DATABASE_URL`; ensure the `postgresql+asyncpg://` scheme). All variables from Project Docs §4 are set in the Railway dashboard — `SECRET_KEY`, `ALGORITHM`, token TTLs, the Google OAuth trio, `RESEND_API_KEY`, `FROM_EMAIL`, `FRONTEND_URL`, `ENVIRONMENT`, and `JSEARCH_INTERVAL_HOURS`. (There is no `ANTHROPIC_API_KEY` — AI integration has been removed.) `railway.toml`:

```toml
[build]
builder = "NIXPACKS"
buildCommand = "pip install -r requirements.txt && alembic upgrade head"

[deploy]
startCommand = "uvicorn app.main:app --host 0.0.0.0 --port $PORT"
restartPolicyType = "ON_FAILURE"
```

Migrations run as part of the build (`alembic upgrade head`) so the schema is current before the server starts (Ref: Project Docs §18).

**Frontend — Vercel.** Import the repo with root directory `frontend/`; Vercel auto-detects Vite (`vite build` → `dist/`). Env vars: `VITE_API_BASE_URL` (the Railway URL) and `VITE_WS_BASE_URL` (the same host with `wss://`), plus `VITE_GOOGLE_CLIENT_ID`. `vercel.json` rewrites all routes to the SPA entry so client-side routing works on deep links/refresh:

```json
{ "rewrites": [{ "source": "/(.*)", "destination": "/index.html" }] }
```

(Ref: Project Docs §18.)

**Environment separation.** `ENVIRONMENT` distinguishes `development` from `production` (surfaced at `/health`). Local development uses `http://localhost:8000` / `ws://localhost:8000` and `http://localhost:5173`; production uses the Railway HTTPS origin and `wss://`. CORS in development allows any `localhost`/`127.0.0.1` origin (matched via regex); in production it is locked to the configured `FRONTEND_URL`. No secret values live in code; each environment supplies its own `.env` / dashboard config (Ref: Project Docs §4, §18; PRD NFR-SEC-02).

---

## 10. Key Architectural Decisions Log (ADR-style)

### ADR-01: Background scheduling — APScheduler vs Celery
- **Decision:** How to run the periodic scrape pipeline.
- **Options considered:** APScheduler in-process (`AsyncIOScheduler`); Celery with a broker (Redis/RabbitMQ) and worker processes.
- **Choice:** APScheduler, in-process, started in the FastAPI lifespan.
- **Note (current version):** the pipeline is now scrape → normalize → dedup → insert; the score/alert steps have been removed. The scheduler runs the pipeline on startup and every 30 minutes (JSearch on its own interval).
- **Reason:** MVP scale is tens of users; an interval job every 30 minutes needs no distributed task queue. APScheduler adds zero infrastructure and integrates directly with the async event loop. The spec explicitly forbids Redis/external queues for the MVP.
- **Consequences:** Simple to operate, but tied to a single process — the pipeline does not scale horizontally and does not survive as a separate worker. Migrating to Celery (or APScheduler with a persistent jobstore) becomes necessary if the backend is replicated or the job volume grows (Ref: Project Docs §10; PRD §5.1.6).

### ADR-02: Real-time fan-out — in-memory WebSocket manager vs Redis Pub/Sub
- **Decision:** How the server delivers `new_match` alerts to connected clients.
- **Options considered:** In-memory `ConnectionManager` dict in the single process; Redis Pub/Sub fanning out across instances.
- **Choice:** In-memory dict, single instance.
- **Note (current version):** the `ConnectionManager` and `/ws/alerts/{user_id}` endpoint remain, but no alert producer runs (scoring was removed), so no `new_match` alerts are currently delivered. The design below stands for when alerting is reintroduced.
- **Reason:** With one backend process, producer and socket share memory, so a dict is correct and simplest. Alerts are also persisted as `Alert` rows and re-fetchable via `GET /alerts`, so an in-memory loss on restart is non-critical. Redis is out of scope for the MVP.
- **Consequences:** Cannot horizontally scale the WebSocket layer as-is; a second instance would not see sockets held by the first. Redis Pub/Sub (or a similar shared bus) is the upgrade path once more than one instance runs (Ref: Project Docs §11; §7 of this doc).

### ADR-03: PostgreSQL driver — asyncpg vs psycopg2
- **Decision:** Which PostgreSQL driver backs SQLAlchemy.
- **Options considered:** asyncpg (native async); psycopg2 (synchronous, the historical default).
- **Choice:** asyncpg, via the `postgresql+asyncpg://` DSN.
- **Reason:** The entire backend is async; psycopg2 is blocking and would stall the event loop, defeating the concurrency the design depends on (overlapping scrapers, scoring, and reads). asyncpg is the spec'd driver.
- **Consequences:** All DB access must be async (`select(...) + await session.execute(...)`); synchronous patterns like `session.query(...)` are prohibited. Some sync-only tooling won't apply directly, and the test DB must account for the async engine (Ref: Project Docs §2, §4; PRD NFR-MAINT-01).

### ADR-04: Transactional email — Resend vs SendGrid
- **Decision:** Which provider sends alert emails.
- **Options considered:** Resend (Python SDK); SendGrid (Python SDK).
- **Choice:** Resend, using `RESEND_API_KEY` and `FROM_EMAIL`.
- **Note (current version):** the Resend integration lives in `services/alerter.py` and is present in the codebase, but it is not triggered in the current version because no match alerts are generated.
- **Reason:** Resend is the provider named in the spec, with a simple Python SDK that fits the transactional HTML-email use case (score badge, reasons, apply link). Standardizing on it keeps configuration to two env vars.
- **Consequences:** Email delivery depends on Resend availability and sending limits; a send failure must be caught so it never crashes scoring (the alert's `Alert` row and WebSocket push are independent of email success). Switching providers later means changing only `services/alerter.py` and the related env vars (Ref: Project Docs §12; PRD FR-ALERTS-04, §5.2.2).

---

*Ref: JOBRADAR_PROJECT_DOCS.md, CLAUDE_PROJECT_INSTRUCTIONS.md, docs/PRD.md, docs/BACKLOG.md, docs/overview.md — single sources of truth. Folder paths in §3.2 and §4.1 are exact and are the reference for `.cursorrules`.*

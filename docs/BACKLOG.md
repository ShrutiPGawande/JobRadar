# JobRadar — Backlog (Epics & User Stories)

> The single source of stories the team builds from. Every story traces to a Functional Requirement in `PRD.md`, is independently buildable and testable, and is scoped to ≤ 2 days.
>
> **Source of truth:** `JOBRADAR_PROJECT_DOCS.md` (Project Docs §N), `CLAUDE_PROJECT_INSTRUCTIONS.md`, `docs/PRD.md` (FR-/NFR- IDs), `docs/overview.md`.
>
> **Build order:** Story IDs roughly follow the 19-step build order in Project Instructions. Dependencies are stated explicitly per story — follow them rather than the numbering when they differ.

---

## 1. Epics Overview

| Epic ID | Epic Name | FR Coverage | Story Count | Priority | Current-version status |
|---|---|---|---|---|---|
| EPIC-INFRA | Infrastructure & Quality | FR-CLEANUP-01, FR-INSIGHTS-03, NFR-RELY-03, NFR-SEC-02/03, NFR-MAINT-01/03, deploy/health | 8 | MUST | Implemented (except EPIC-INFRA-04 rate limiting — not implemented) |
| EPIC-AUTH | Authentication & Onboarding | FR-AUTH-01..06, FR-PROFILE-01..05 | 8 | MUST | Implemented (email+password + Google OAuth) |
| EPIC-SCRAPER | Job Scraping Pipeline | FR-SCRAPER-01..06, FR-DEDUP-01..02 | 9 | MUST | Implemented (17 scrapers + JSearch; SHA-256 dedup; 30-min scheduler) |
| EPIC-SCORE | Claude Scoring Engine | FR-SCORE-01..07, FR-CLEANUP-02 | 5 | MUST | **Not implemented** (no Anthropic integration) |
| EPIC-FEED | Job Feed & Search | FR-FEED-01..06 | 6 | MUST | Implemented (feed/search/filter; match scoring not active) |
| EPIC-ALERTS | Alert System | FR-ALERTS-01..06 | 7 | MUST | **Infra only** — no alerts sent (depends on scoring) |
| EPIC-SAVED | Saved Jobs & Tracker | FR-SAVED-01..06 | 5 | MUST / SHOULD | Implemented (kanban tracker w/ drag-and-drop) |
| EPIC-INSIGHTS | AI Insights | FR-INSIGHTS-01..02 | 2 | SHOULD | **Not implemented / removed** |
| | **Total** | | **50** | | |

---

## 2. Epics & Stories

---

### EPIC-INFRA-01: Backend scaffold (app, config, database, CORS, health)
**Epic:** Infrastructure & Quality
**FR Reference:** NFR-SEC-02, NFR-MAINT-01, NFR-MAINT-04 (foundation for all backend FRs)
**As a** developer
**I want to** stand up the FastAPI app skeleton with config, async DB session, CORS, and a health endpoint
**So that** every later backend story has a working app to plug into
**Acceptance Criteria:**
- AC1: `app/main.py` creates a `FastAPI` app using a `lifespan` context manager (no `@app.on_event`).
- AC2: `app/core/config.py` defines a `pydantic_settings.BaseSettings` class loading all keys from `.env`, accessed via `from app.core.config import settings`.
- AC3: `app/core/database.py` exposes an async engine, async session factory, and a `get_db` dependency yielding `AsyncSession`.
- AC4: CORS allows the `FRONTEND_URL` origin.
- AC5: `GET /health` returns 200 with `{ "status": "ok", "environment": <ENVIRONMENT> }`.
- AC6: `requirements.txt` lists every dependency from Project Docs §2.
**Technical Notes:**
- Folder layout per Project Docs §3: `routers/`, `services/`, `models/`, `schemas/`, `core/`. Add `__init__.py` to every package.
- No secrets hardcoded — read all values from `settings.*` (NFR-SEC-02).
**Dependencies:** None

---

### EPIC-INFRA-02: Alembic setup & baseline migration
**Epic:** Infrastructure & Quality
**FR Reference:** NFR-MAINT-04 (foundation for all model stories)
**As a** developer
**I want to** configure Alembic for async autogeneration and create the baseline migration
**So that** model stories can generate and apply migrations
**Acceptance Criteria:**
- AC1: `alembic.ini` and `alembic/` exist; `env.py` targets the async engine and imports `Base.metadata`.
- AC2: `models/__init__.py` imports every model so Alembic autodiscovers them.
- AC3: `alembic revision --autogenerate -m "baseline"` produces a migration with no errors.
- AC4: `alembic upgrade head` runs cleanly against a fresh PostgreSQL database.
**Technical Notes:**
- After every model change later, run `alembic revision --autogenerate -m "<desc>"` then `alembic upgrade head` (Project Instructions).
**Dependencies:** EPIC-INFRA-01

---

### EPIC-INFRA-03: Global exception handler
**Epic:** Infrastructure & Quality
**FR Reference:** NFR-RELY-03
**As a** developer
**I want to** register a global exception handler returning a uniform error shape
**So that** unhandled errors never leak internals and always return a clean 500
**Acceptance Criteria:**
- AC1: An unhandled exception in any route returns HTTP 500 with body `{ "detail": "Internal server error" }`.
- AC2: Known HTTP errors (400/401/404/409/422/429) still return their own status and `{ "detail": ... }` shape (Project Docs §16).
- AC3: No stack trace or internal object is present in the response body.
**Technical Notes:**
- Use `@app.exception_handler(Exception)` returning `JSONResponse(status_code=500, ...)` per Project Docs §16.
**Dependencies:** EPIC-INFRA-01

---

### EPIC-INFRA-04: Rate limiting on AI routes (slowapi)
**Status: Not implemented in current version** — `slowapi` is not installed and no rate limiting is applied to any route. Kept as planned work (depends on the AI routes, which are also not yet implemented).
**Epic:** Infrastructure & Quality
**FR Reference:** FR-INSIGHTS-03
**As a** developer
**I want to** apply per-user rate limits to `/ai/*` routes
**So that** Claude usage is bounded per user
**Acceptance Criteria:**
- AC1: A 6th `GET /ai/weekly-insights` by the same user within 24h returns 429.
- AC2: The 61st request within one hour to any other `/ai/*` route by the same user returns 429.
- AC3: A request under the limit returns its normal 2xx response.
**Technical Notes:**
- Use `slowapi` keyed on the authenticated user id (Project Docs §2, §15.7). Limits: `/ai/weekly-insights` = 5/user/day; other `/ai/*` = 60/user/hour.
**Dependencies:** EPIC-INFRA-01, EPIC-AUTH-04

---

### EPIC-INFRA-05: Daily job cleanup (60-day retention)
**Epic:** Infrastructure & Quality
**FR Reference:** FR-CLEANUP-01
**As a** system scheduler
**I want to** clean up jobs older than the retention window once per day
**So that** the corpus stays fresh without losing rows hard
**Acceptance Criteria:**
- AC1: The `Job` model has an `is_active: bool` field (default `True`).
- AC2: A daily APScheduler job removes/deactivates every job older than the retention window (the current version uses a 60-day retention, not 30).
- AC3: Jobs within the retention window remain active.
**Technical Notes:**
- New field beyond Project Docs §5 `Job` definition — sourced from §15.8. Requires a migration. Register as a second APScheduler job alongside `scrape_score` (Project Docs §10).
**Dependencies:** EPIC-SCRAPER-01, EPIC-SCRAPER-08

---

### EPIC-INFRA-06: Frontend scaffold (Vite, Tailwind, Axios client, Router)
**Epic:** Infrastructure & Quality
**FR Reference:** NFR-SEC-03, NFR-MAINT-04 (foundation for all frontend FRs)
**As a** developer
**I want to** create the React+Vite app with Tailwind, the Axios client, and React Router
**So that** all frontend stories have a routed app and a single HTTP client
**Acceptance Criteria:**
- AC1: `npm run dev` serves the app; Tailwind utility classes render (no component library present).
- AC2: `src/api/client.js` is an Axios instance with base URL from `VITE_API_BASE_URL` and a JWT interceptor that calls `/auth/refresh` on 401 and retries.
- AC3: Tokens are read/written in `localStorage` under keys `jobradar_access_token` and `jobradar_refresh_token` only; no `sessionStorage` usage exists.
- AC4: Routing uses React Router v7 `<Routes>`/`<Route>` (no v5 `<Switch>`). (Current version: React 19 + Vite 8, Tailwind v3, React Router v7.)
**Technical Notes:**
- Folder layout per Project Docs §3: `pages/`, `components/`, `hooks/`, `api/`, `context/`. Never call `fetch()` directly (Project Instructions).
**Dependencies:** None

---

### EPIC-INFRA-07: Test harness & shared fixtures
**Epic:** Infrastructure & Quality
**FR Reference:** NFR-MAINT-03
**As a** developer
**I want to** set up pytest-asyncio with a test DB and shared fixtures
**So that** every backend test suite can run in isolation
**Acceptance Criteria:**
- AC1: `tests/conftest.py` provides an in-memory test DB created per session.
- AC2: A `client` fixture returns an `httpx.AsyncClient` pointed at the test app.
- AC3: An `auth_headers` fixture returns a valid JWT for a seeded test user.
- AC4: `pytest` discovers and runs an empty/placeholder test successfully.
**Technical Notes:**
- Per Project Docs §17. Mock external HTTP with `respx`/`pytest-httpx`; mock `anthropic.AsyncAnthropic.messages.create` in scorer tests.
**Dependencies:** EPIC-INFRA-01, EPIC-AUTH-02

---

### EPIC-INFRA-08: Deployment config & env templates
**Epic:** Infrastructure & Quality
**FR Reference:** NFR-SEC-02 (deploy; Project Docs §18)
**As a** developer
**I want to** add Railway/Vercel config, README, and `.env.example` files
**So that** the app deploys reproducibly and secrets are documented but never committed
**Acceptance Criteria:**
- AC1: `backend/railway.toml` has build `pip install -r requirements.txt && alembic upgrade head` and start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- AC2: `frontend/vercel.json` rewrites all routes to `/index.html`.
- AC3: `backend/.env.example` and `frontend/.env.example` list every variable from Project Docs §4 with placeholder values and no real secrets.
- AC4: `README.md` contains the local run commands from `overview.md` §8.
**Technical Notes:**
- Exact config blocks in Project Docs §18 and Project Instructions "Deployment config".
**Dependencies:** EPIC-INFRA-01, EPIC-INFRA-06

---

### EPIC-AUTH-01: User & UserProfile models
**Epic:** Authentication & Onboarding
**FR Reference:** FR-PROFILE-03, FR-AUTH-06
**As a** developer
**I want to** define the `User` and `UserProfile` ORM models with a migration
**So that** auth and profile features have backing tables
**Acceptance Criteria:**
- AC1: `User` has `id` (UUID PK), `email` (unique, indexed), `name`, `hashed_password` (nullable), `google_id` (nullable, unique), `avatar_url`, `alert_threshold` (default 80), `email_alerts` (default True), `is_active`, `created_at`, `updated_at`.
- AC2: `UserProfile` has `user_id` (FK, unique), `skills` (ARRAY), `target_roles` (ARRAY), `salary_min`, `salary_max`, `location`, `remote_ok` (default True), `experience_years`, `bio`, `is_complete` (default False), `updated_at`.
- AC3: Both models are imported in `models/__init__.py`; a migration generates and applies cleanly.
**Technical Notes:**
- Field list per Project Docs §5. UUID PKs, UTC timestamps with `timezone=True`. One-to-one `User.profile` relationship.
**Dependencies:** EPIC-INFRA-01, EPIC-INFRA-02

---

### EPIC-AUTH-02: Security helpers (JWT + password hashing)
**Epic:** Authentication & Onboarding
**FR Reference:** FR-AUTH-04
**As a** developer
**I want to** implement token creation/decoding and password hash/verify in `core/security.py`
**So that** register, login, and route protection share one implementation
**Acceptance Criteria:**
- AC1: `hash_password` returns a bcrypt hash not equal to the plaintext; `verify_password` returns True only for the matching plaintext.
- AC2: An access token created with the helper expires after `ACCESS_TOKEN_EXPIRE_MINUTES` (60); a refresh token after `REFRESH_TOKEN_EXPIRE_DAYS` (30).
- AC3: Decoding a tampered or expired token raises/returns an error path that callers can turn into a 401.
**Technical Notes:**
- `python-jose` HS256 using `settings.SECRET_KEY`/`settings.ALGORITHM`; `passlib[bcrypt]` for hashing (Project Docs §2, §14).
**Dependencies:** EPIC-INFRA-01

---

### EPIC-AUTH-03: Email/password registration & login
**Epic:** Authentication & Onboarding
**FR Reference:** FR-AUTH-01, FR-AUTH-02
**As a** job seeker
**I want to** register and log in with email and password
**So that** I can access my account and get JWT tokens
**Acceptance Criteria:**
- AC1: `POST /auth/register` with unique email/name/password returns 201 with `access_token`, `refresh_token`, `token_type: "bearer"`, and `user` (`id`, `email`, `name`).
- AC2: Registering an existing email returns 409.
- AC3: `POST /auth/login` with correct credentials returns 200 with the same token+user shape.
- AC4: Login with wrong password or unknown email returns 401.
**Technical Notes:**
- Thin router `routers/auth.py` delegating to a service; schemas `UserCreate`, `UserLogin`, `UserRead` (Project Docs §3, §6). Store only the bcrypt hash (FR-AUTH-01 AC4).
**Dependencies:** EPIC-AUTH-01, EPIC-AUTH-02

---

### EPIC-AUTH-04: JWT refresh & route protection dependency
**Epic:** Authentication & Onboarding
**FR Reference:** FR-AUTH-04, FR-AUTH-05
**As a** job seeker
**I want to** refresh my access token and have protected routes reject invalid tokens
**So that** my session stays valid without re-login and my data stays private
**Acceptance Criteria:**
- AC1: `POST /auth/refresh` with a valid refresh token returns 200 with a new `access_token`; with an expired/invalid token returns 401.
- AC2: A `get_current_user` dependency returns the authenticated user for a valid bearer token and raises 401 otherwise.
- AC3: Any protected route without a valid token returns 401; `/health` and all `/auth/*` routes work without a token.
**Technical Notes:**
- `get_current_user` is the shared `Depends` used by all protected routers (Project Docs §14, §6).
**Dependencies:** EPIC-AUTH-02, EPIC-AUTH-03

---

### EPIC-AUTH-05: Google OAuth login
**Epic:** Authentication & Onboarding
**FR Reference:** FR-AUTH-03
**As a** job seeker
**I want to** sign in with Google
**So that** I can onboard without creating a password
**Acceptance Criteria:**
- AC1: `GET /auth/google` returns a 3xx redirect to a Google consent URL.
- AC2: `GET /auth/google/callback?code=...` creates a `User` if none exists for that Google identity, else fetches the existing one; OAuth users have `hashed_password = null` and a non-null `google_id`.
- AC3: The callback ends by redirecting to `{FRONTEND_URL}/auth/callback` with access and refresh tokens as URL params.
**Technical Notes:**
- Uses `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET`/`GOOGLE_REDIRECT_URI` from settings; flow per Project Docs §14.
**Dependencies:** EPIC-AUTH-03

---

### EPIC-AUTH-06: Profile read/write & completeness gate
**Epic:** Authentication & Onboarding
**FR Reference:** FR-PROFILE-01, FR-PROFILE-02, FR-PROFILE-03, FR-PROFILE-04, FR-AUTH-06
**As a** job seeker
**I want to** view and update my profile and alert settings
**So that** the system can score jobs for me and alert me at my threshold
**Acceptance Criteria:**
- AC1: `GET /profile` returns 200 with `id`, `email`, `name`, `alert_threshold`, `email_alerts`, and a `profile` object; profile fields are `null` (not 404) when no profile exists.
- AC2: `PUT /profile` upserts; sending a subset of fields leaves omitted fields unchanged; a later `GET /profile` reflects every written value.
- AC3: After a `PUT` with non-empty `skills` and `target_roles`, `is_complete = True`; if either is empty, `is_complete = False`.
- AC4: `alert_threshold` outside 50–100 is rejected with 422; default is 80; `email_alerts` defaults to True and is toggleable.
**Technical Notes:**
- Thin `routers/profile.py`; schemas `ProfileCreate/Read/Update` (Project Docs §3, §6). Successful `PUT` should enqueue the rescore task (see EPIC-SCORE-04).
**Dependencies:** EPIC-AUTH-01, EPIC-AUTH-04

---

### EPIC-AUTH-07: Frontend auth (Auth page, AuthContext, AuthGuard)
**Epic:** Authentication & Onboarding
**FR Reference:** FR-AUTH-01, FR-AUTH-02, FR-AUTH-03, NFR-SEC-03
**As a** job seeker
**I want to** log in or sign up in the web app and stay authenticated across pages
**So that** I can reach the authenticated parts of the app
**Acceptance Criteria:**
- AC1: The `Auth` page has Login and Signup tabs and a Google OAuth button, calling `/auth/login`, `/auth/register`, and `/auth/google` via `src/api/auth.js`.
- AC2: On success, tokens are stored in `localStorage` under the two `jobradar_*` keys and the user lands on `/feed`.
- AC3: `AuthContext` exposes the current user/token; `AuthGuard` redirects to `/auth` when no token is present.
- AC4: The `/auth/callback` route reads tokens from URL params (Google flow), stores them, and redirects to `/feed`.
**Technical Notes:**
- All HTTP via the Axios client (Project Docs §3, §14; Project Instructions). No `fetch()`.
**Dependencies:** EPIC-INFRA-06, EPIC-AUTH-03, EPIC-AUTH-05

---

### EPIC-AUTH-08: Frontend Profile page
**Epic:** Authentication & Onboarding
**FR Reference:** FR-PROFILE-05, FR-PROFILE-04
**As a** job seeker
**I want to** edit my skills, roles, salary, location, remote preference, and alert settings in a form
**So that** my profile drives matching and alerts
**Acceptance Criteria:**
- AC1: `skills` and `target_roles` render as removable tags; Enter adds a tag, × removes it.
- AC2: Salary min/max inputs, location text, remote toggle, experience number, bio textarea, and an `alert_threshold` slider (50–100) with live label are present.
- AC3: Saving calls `PUT /profile` with current values and shows a success toast on 200.
**Technical Notes:**
- `pages/Profile.jsx`; API via `src/api/profile.js` (Project Docs §13 Profile page).
**Dependencies:** EPIC-AUTH-07, EPIC-AUTH-06

---

### EPIC-SCRAPER-01: Job model
**Epic:** Job Scraping Pipeline
**FR Reference:** FR-DEDUP-01 (hash column), FR-FEED-01 (feed source)
**As a** developer
**I want to** define the `Job` ORM model with a migration
**So that** scraped postings have a backing table with a unique hash
**Acceptance Criteria:**
- AC1: `Job` has `id` (UUID PK), `title`, `company`, `location` (nullable), `description`, `url`, `source` (enum covering all active sources — the current version ships 17 standard scrapers: Adzuna, Greenhouse, Lever, Workday, SmartRecruiters, Ashby, Amazon, Himalayas, WeWorkRemotely, RemoteOK, Remotive, Arbeitnow, Jobicy, TheMuse, HN Hiring, Indeed, Wellfound — plus JSearch; not just indeed/remoteok/hn_hiring/wellfound), `hash` (unique, not null), `is_remote` (default False), `salary_range` (nullable), `tags` (ARRAY, nullable), `posted_at` (nullable), `scraped_at` (default now), `is_active` (default True).
- AC2: `Job.hash` has a unique constraint.
- AC3: The model is imported in `models/__init__.py` and a migration applies cleanly.
**Technical Notes:**
- Field list per Project Docs §5; `is_active` added for FR-CLEANUP-01 (§15.8). UTC timestamps with `timezone=True`.
**Dependencies:** EPIC-INFRA-01, EPIC-INFRA-02

---

### EPIC-SCRAPER-02: BaseScraper & normalizer
**Epic:** Job Scraping Pipeline
**FR Reference:** FR-SCRAPER-06
**As a** developer
**I want to** define the abstract `BaseScraper` and the `normalize_job` function
**So that** all scrapers share an error-safe interface and a common output shape
**Acceptance Criteria:**
- AC1: `BaseScraper` is abstract with `source_name`, an abstract `async fetch()`, and a concrete `async scrape()`.
- AC2: `scrape()` calls `fetch()` inside `try/except Exception`, logs on error, and returns `[]` — it never raises.
- AC3: `normalize_job(raw, source)` maps a raw source dict to a `JobCreate` schema with `title`, `company`, `location`, `description`, `url`, `source`, `is_remote`, `salary_range`, `tags`, `posted_at`.
**Technical Notes:**
- `services/scrapers/base.py` and `services/normalizer.py` per Project Docs §7, §8. Every `scrape()` returns raw dicts; normalization happens in the pipeline.
**Dependencies:** EPIC-SCRAPER-01

---

### EPIC-SCRAPER-03: Deduplicator (hash + duplicate check)
**Epic:** Job Scraping Pipeline
**FR Reference:** FR-DEDUP-01, FR-DEDUP-02
**As a** developer
**I want to** compute a deterministic hash and check for existing jobs
**So that** the same posting from multiple sources is stored once
**Acceptance Criteria:**
- AC1: `compute_hash(title, company, location)` returns the same SHA-256 string on every call for the same inputs.
- AC2: Inputs differing only by case or surrounding whitespace produce the same hash.
- AC3: `is_duplicate(hash, db)` returns True after a job with that hash exists, False otherwise.
**Technical Notes:**
- `services/deduplicator.py`; normalize to lowercase + strip, join with `|`, SHA-256 (Project Docs §8). Use `select(Job).where(Job.hash == hash)` (async).
**Dependencies:** EPIC-SCRAPER-01

---

### EPIC-SCRAPER-04: RemoteOK scraper
**Epic:** Job Scraping Pipeline
**FR Reference:** FR-SCRAPER-02
**As a** system scheduler
**I want to** fetch and parse the RemoteOK JSON API
**So that** RemoteOK postings enter the pipeline
**Acceptance Criteria:**
- AC1: Given a fixture JSON array, the leading metadata element (index 0) is excluded.
- AC2: Returned dicts map `position`→`title` and include `company`, `location`, `description`, `url`, `posted_at`, `tags`.
- AC3: Items with `date` older than 24 hours are excluded.
**Technical Notes:**
- `services/scrapers/remoteok.py`, URL `https://remoteok.com/api`, `httpx` async GET (Project Docs §7).
**Dependencies:** EPIC-SCRAPER-02

---

### EPIC-SCRAPER-05: Indeed RSS scraper
**Epic:** Job Scraping Pipeline
**FR Reference:** FR-SCRAPER-01
**As a** system scheduler
**I want to** fetch and parse Indeed RSS across the four query terms
**So that** Indeed postings enter the pipeline
**Acceptance Criteria:**
- AC1: Given a fixture RSS response, the scraper returns dicts with `title`, `company`, `description`, `url`, `posted_at`.
- AC2: A fetch is issued for each of "software engineer", "backend developer", "frontend developer", "fullstack developer".
- AC3: XML is parsed with BeautifulSoup in XML mode (`features="xml"`).
**Technical Notes:**
- `services/scrapers/indeed.py`, URL `https://www.indeed.com/rss?q=...&sort=date`; company from `source` tag, `link`→`url`, `pubDate`→`posted_at` (Project Docs §7).
**Dependencies:** EPIC-SCRAPER-02

---

### EPIC-SCRAPER-06: HN "Who's Hiring" scraper
**Epic:** Job Scraping Pipeline
**FR Reference:** FR-SCRAPER-03
**As a** system scheduler
**I want to** resolve the latest "Who is hiring?" thread and parse its top-level comments
**So that** HN job posts enter the pipeline without re-processing
**Acceptance Criteria:**
- AC1: The scraper resolves a thread id via the Algolia search endpoint.
- AC2: It fetches the thread item and iterates its `kids` (top-level comment ids).
- AC3: Each returned job's `url` equals `https://news.ycombinator.com/item?id={comment_id}`.
- AC4: Comment ids already present in the DB are skipped.
**Technical Notes:**
- `services/scrapers/hn_hiring.py`; Algolia + HN Firebase APIs; cache the thread id to avoid re-fetching the month's comments (Project Docs §7).
**Dependencies:** EPIC-SCRAPER-02

---

### EPIC-SCRAPER-07: Wellfound HTML scraper
**Epic:** Job Scraping Pipeline
**FR Reference:** FR-SCRAPER-04
**As a** system scheduler
**I want to** scrape Wellfound job cards from HTML with a safe fallback
**So that** Wellfound postings enter the pipeline when scrapable, without crashing when not
**Acceptance Criteria:**
- AC1: Given a fixture HTML page, the scraper returns dicts with `title`, `company`, `location`, `url`.
- AC2: When fetch/parse fails, `scrape()` returns `[]` and logs a warning; no exception propagates.
**Technical Notes:**
- `services/scrapers/wellfound.py`, URL `https://wellfound.com/jobs`, BeautifulSoup with a realistic `User-Agent`; may need JS rendering — fall back to empty list (Project Docs §7).
**Dependencies:** EPIC-SCRAPER-02

---

### EPIC-SCRAPER-08: Scheduler & scrape→dedup→insert pipeline
**Epic:** Job Scraping Pipeline
**FR Reference:** FR-SCRAPER-05, FR-DEDUP-02, FR-SCRAPER-06
**As a** system scheduler
**I want to** run all scrapers concurrently every 30 minutes, deduplicate, and insert new jobs
**So that** the corpus refreshes automatically and hands new job ids to scoring
**Acceptance Criteria:**
- AC1: `scrape_and_score_pipeline` runs all scrapers (the current version has 17 standard scrapers plus JSearch, not four) via `asyncio.gather`, normalizes each raw job, computes its hash, and inserts only non-duplicates, collecting `new_job_ids`.
- AC2: APScheduler registers the pipeline with `interval` trigger `minutes=30`, id `scrape_score`, started in the FastAPI lifespan and shut down on teardown. It also runs once on startup. *(Note: the pipeline ingests jobs but does not score them, since scoring is not implemented.)*
- AC3: With one scraper raising and the rest succeeding, the successful sources are still ingested.
- AC4: After insertion, `new_job_ids` is passed to `score_new_jobs` (no-op if empty). *(Not active in the current version — scoring is not implemented.)*
**Technical Notes:**
- `services/scheduler.py`; `db.flush()` to get ids before commit (Project Docs §8, §10). Lifespan integration in `main.py` — no `@app.on_event`.
**Dependencies:** EPIC-SCRAPER-03, EPIC-SCRAPER-04, EPIC-SCRAPER-05, EPIC-SCRAPER-06, EPIC-SCRAPER-07, EPIC-SCORE-03

---

### EPIC-SCRAPER-09: Scraper & deduplicator tests
**Epic:** Job Scraping Pipeline
**FR Reference:** FR-SCRAPER-01..06, FR-DEDUP-01..02 (NFR-MAINT-03)
**As a** developer
**I want to** test each scraper against fixtures and the deduplicator's behavior
**So that** scraping and dedup regressions are caught
**Acceptance Criteria:**
- AC1: `test_scrapers.py` mocks `httpx` and asserts each scraper returns correctly shaped dicts.
- AC2: A scraper whose `fetch()` raises is asserted to return `[]` (no exception).
- AC3: `test_deduplicator.py` asserts hash determinism, case/whitespace insensitivity, and `is_duplicate` True/False paths.
**Technical Notes:**
- Use `respx`/`pytest-httpx` fixtures per Project Docs §17.
**Dependencies:** EPIC-INFRA-07, EPIC-SCRAPER-03, EPIC-SCRAPER-04, EPIC-SCRAPER-05, EPIC-SCRAPER-06, EPIC-SCRAPER-07

---

> **EPIC-SCORE (Claude Scoring Engine) — Status: Not implemented in current version.** The `/ai` router is empty, there is no Anthropic integration, and no `ANTHROPIC_API_KEY` is configured. The `job_matches` table (EPIC-SCORE-01) exists but is unpopulated — no scoring runs. Stories below remain as planned work.

### EPIC-SCORE-01: JobMatch model
**Status: Partially implemented** — the `JobMatch`/`job_matches` table exists in the schema but is never populated (no scoring runs in the current version).
**Epic:** Claude Scoring Engine
**FR Reference:** FR-SCORE-06
**As a** developer
**I want to** define the `JobMatch` model with a unique `(job_id, user_id)` constraint
**So that** scores persist without duplicates
**Acceptance Criteria:**
- AC1: `JobMatch` has `id` (UUID), `job_id` (FK), `user_id` (FK), `score` (int 0–100), `reasons` (ARRAY), `highlights` (ARRAY), `concerns` (ARRAY), `created_at`.
- AC2: `__table_args__` includes `UniqueConstraint("job_id", "user_id")`.
- AC3: The model is imported in `models/__init__.py` and a migration applies cleanly.
**Technical Notes:**
- Field list per Project Docs §5.
**Dependencies:** EPIC-INFRA-02, EPIC-AUTH-01, EPIC-SCRAPER-01

---

### EPIC-SCORE-02: `score_job` (single Claude scoring call)
**Status: Not implemented in current version** — no Anthropic/Claude integration exists.
**Epic:** Claude Scoring Engine
**FR Reference:** FR-SCORE-01, FR-SCORE-02, FR-SCORE-05
**As a** developer
**I want to** score one job against one profile via Claude and parse the JSON result
**So that** the batch process has a reusable scoring unit
**Acceptance Criteria:**
- AC1: `score_job` calls `client.messages.create` with `model="claude-sonnet-4-6"` and the exact scoring system prompt from Project Docs §9.
- AC2: The user message includes the candidate profile fields and the job posting fields; the description is truncated to exactly the first 3000 chars when longer, and sent in full when ≤3000.
- AC3: On a valid JSON response it returns a dict with `score` (int 0–100), `reasons`, `highlights`, `concerns` (string arrays).
- AC4: On invalid JSON it raises (so the caller can skip the pair).
**Technical Notes:**
- `services/scorer.py`; `max_tokens=500`; parse with `json.loads(response.content[0].text.strip())` (Project Docs §9; Project Instructions "Claude scoring").
**Dependencies:** EPIC-SCORE-01, EPIC-AUTH-01

---

### EPIC-SCORE-03: `score_new_jobs` (batch scoring with semaphore)
**Status: Not implemented in current version** — no batch scoring runs; the scheduler ingests jobs but does not score them.
**Epic:** Claude Scoring Engine
**FR Reference:** FR-SCORE-03, FR-SCORE-04, FR-SCORE-06, FR-SCORE-07, FR-AUTH-06
**As a** system scheduler
**I want to** score every new job against every complete-profile user, bounded and fault-tolerant
**So that** matches are created without duplicates and one failure never stops the batch
**Acceptance Criteria:**
- AC1: Only users with `UserProfile.is_complete = True` are scored; `is_complete = False` users produce no `JobMatch`.
- AC2: Concurrency never exceeds 5 in-flight Claude calls (`asyncio.Semaphore(5)`).
- AC3: A second match for the same `(job_id, user_id)` is skipped silently (no duplicate row, no 500).
- AC4: When a pair's Claude call fails (invalid JSON/timeout), it is logged and skipped and the remaining pairs still process.
- AC5: When a created match's `score ≥ user.alert_threshold`, `alerter.send_alert` is invoked.
**Technical Notes:**
- `services/scorer.py`; gather over `job × user` pairs; insert via `ON CONFLICT DO NOTHING` or pre-check (Project Docs §9, §15; Project Instructions "5 critical rules").
**Dependencies:** EPIC-SCORE-02, EPIC-ALERTS-03

---

### EPIC-SCORE-04: Profile-change rescore (background task)
**Status: Not implemented in current version** — depends on scoring, which is not implemented.
**Epic:** Claude Scoring Engine
**FR Reference:** FR-CLEANUP-02
**As a** job seeker
**I want to** have my recent jobs re-scored after I update my profile
**So that** my feed reflects my new skills/roles
**Acceptance Criteria:**
- AC1: A successful `PUT /profile` enqueues a background rescore task for that user.
- AC2: The task targets at most the 100 most recent jobs for that user.
- AC3: Existing `JobMatch` rows for the user are updated, not duplicated (respects the unique constraint).
**Technical Notes:**
- Triggered from `routers/profile.py` via FastAPI background task; reuses `score_job` (Project Docs §15.9).
**Dependencies:** EPIC-SCORE-02, EPIC-AUTH-06

---

### EPIC-SCORE-05: Scorer tests
**Status: Not implemented in current version** — depends on the scorer, which is not implemented.
**Epic:** Claude Scoring Engine
**FR Reference:** FR-SCORE-01, FR-SCORE-02, FR-SCORE-07 (NFR-MAINT-03)
**As a** developer
**I want to** test scoring against a mocked Claude client
**So that** scoring shape and error handling are verified without real API calls
**Acceptance Criteria:**
- AC1: With a mocked valid JSON response, `score_job` returns a dict with `score`, `reasons`, `highlights`, `concerns`.
- AC2: With a mocked invalid JSON response, `score_job` raises and `score_new_jobs` catches it without crashing.
- AC3: A test asserts the description sent to the mock is truncated to 3000 chars for an over-long description.
**Technical Notes:**
- `test_scorer.py`; mock `anthropic.AsyncAnthropic.messages.create` (Project Docs §17).
**Dependencies:** EPIC-INFRA-07, EPIC-SCORE-02, EPIC-SCORE-03

---

### EPIC-FEED-01: Scored job feed (`GET /jobs`) with filters & pagination
**Epic:** Job Feed & Search
**FR Reference:** FR-FEED-01, FR-FEED-02, FR-FEED-03
**As a** job seeker
**I want to** fetch my scored jobs with filters and pagination
**So that** I can browse only relevant, ranked postings
**Note (current version):** The searchable/filterable job feed is implemented, but because AI match scoring is not implemented, jobs are NOT gated on a `JobMatch` — the feed returns all active jobs rather than excluding unmatched ones, and the embedded `match`/score fields are not populated.
**Acceptance Criteria:**
- AC1: `GET /jobs` returns 200 with `total`, `page`, `page_size`, and `jobs`; each job embeds a `match` (`score`, `reasons`, `highlights`, `concerns`) and `is_saved`; jobs without a `JobMatch` for the user are excluded. *(Match-embedding and match-gating are not active in the current version — see note above.)*
- AC2: `min_score`, `remote_only`, `sources` (comma-sep), and `posted_within_days` filter as specified; `sort_by=score` and `sort_by=posted_at` order descending.
- AC3: `page_size` defaults to 20, is capped at 50, and `page=2` returns a non-overlapping next slice.
**Technical Notes:**
- `routers/jobs.py` thin; query joins `Job` ⋈ `JobMatch` filtered by current user (Project Docs §6 `/jobs`). Async `select(...)` only.
**Dependencies:** EPIC-SCORE-01, EPIC-AUTH-04

---

### EPIC-FEED-02: Single job detail (`GET /jobs/{id}`)
**Epic:** Job Feed & Search
**FR Reference:** FR-FEED-04
**As a** job seeker
**I want to** open one job with its full description and my match info
**So that** I can decide whether to apply
**Acceptance Criteria:**
- AC1: `GET /jobs/{job_id}` returns 200 with the full `description` and the user's `match`.
- AC2: A nonexistent id returns 404.
**Technical Notes:**
- Reuses the feed's job+match serialization (Project Docs §6).
**Dependencies:** EPIC-FEED-01

---

### EPIC-FEED-03: JobCard component (with ScoreBadge)
**Epic:** Job Feed & Search
**FR Reference:** FR-FEED-05
**As a** job seeker
**I want to** see each job as a card with a colored score badge and match reasons
**So that** I can scan fit at a glance
**Acceptance Criteria:**
- AC1: A `ScoreBadge` renders `bg-green-100 text-green-800` for ≥80, `bg-yellow-100 text-yellow-800` for 60–79, `bg-gray-100 text-gray-600` for <60.
- AC2: `JobCard` shows the badge, company, source tag, clickable title (opens `url` in a new tab), location/remote/salary, and the 3 `match.reasons`.
- AC3: An expandable details section shows `highlights` and `concerns`; a Save button is shown unless already saved (then the status badge is shown).
**Technical Notes:**
- `components/ScoreBadge.jsx`, `components/JobCard.jsx`; Tailwind utilities only (Project Docs §13).
**Dependencies:** EPIC-INFRA-06

---

### EPIC-FEED-04: FilterBar component
**Epic:** Job Feed & Search
**FR Reference:** FR-FEED-02
**As a** job seeker
**I want to** adjust feed filters in a control bar
**So that** the feed updates to my criteria
**Acceptance Criteria:**
- AC1: The bar has a min-score slider (0–100), a remote-only toggle, source checkboxes (one per active source — the current version has 17 standard sources plus JSearch, not just Indeed/RemoteOK/HN Hiring/Wellfound), a posted-within select (24h/3d/7d/30d), and a sort select (Match Score/Date Posted). *(The Match Score sort is inert in the current version since scoring is not implemented.)*
- AC2: Changing any control updates controlled state and triggers a feed refetch with the matching query params.
**Technical Notes:**
- `components/FilterBar.jsx`; maps controls to the `GET /jobs` params (Project Docs §13).
**Dependencies:** EPIC-INFRA-06

---

### EPIC-FEED-05: Feed page, `useJobs` hook & states
**Epic:** Job Feed & Search
**FR Reference:** FR-FEED-01, FR-FEED-06
**As a** job seeker
**I want to** view my filtered feed with loading, empty, and incomplete-profile states
**So that** the feed is usable in every condition
**Acceptance Criteria:**
- AC1: `useJobs` (a custom hook, not inline `useEffect`) fetches `/jobs` and refetches on filter change.
- AC2: Skeleton cards show while loading; an empty-state message shows when zero jobs match.
- AC3: When the profile is incomplete, a "Complete your profile" banner shows instead of scores.
**Technical Notes:**
- `pages/Feed.jsx`, `hooks/useJobs.js`, `components/SkeletonCard.jsx`; data fetching lives in the hook (Project Instructions "Common mistakes").
**Dependencies:** EPIC-FEED-01, EPIC-FEED-03, EPIC-FEED-04, EPIC-AUTH-07

---

### EPIC-FEED-06: Jobs API tests
**Epic:** Job Feed & Search
**FR Reference:** FR-FEED-01, FR-FEED-02, FR-FEED-03 (NFR-MAINT-03)
**As a** developer
**I want to** test the feed endpoint with seeded data
**So that** filtering, pagination, and save behavior are verified
**Acceptance Criteria:**
- AC1: With seeded jobs+matches, `GET /jobs` returns the correct shape and only matched jobs.
- AC2: `GET /jobs?min_score=80` and `?remote_only=true` return only the expected subsets.
- AC3: `POST /jobs/{id}/save` creates a `SavedJob`; a duplicate save returns 409.
**Technical Notes:**
- `test_jobs_api.py` per Project Docs §17.
**Dependencies:** EPIC-INFRA-07, EPIC-FEED-01, EPIC-SAVED-02

---

> **EPIC-ALERTS (Alert System) — Status: Infrastructure only; no alerts are actually sent in the current version.** The WebSocket infra (ConnectionManager + `/ws/alerts` endpoint) and Resend email infra exist, but nothing triggers them: active match alerts depend on AI scoring (EPIC-SCORE), which is not implemented, so `send_alert` is never invoked and no WebSocket/email alerts go out.

### EPIC-ALERTS-01: Alert model
**Epic:** Alert System
**FR Reference:** FR-ALERTS-05
**As a** developer
**I want to** define the `Alert` model
**So that** alert history and duplicate prevention have a backing table
**Acceptance Criteria:**
- AC1: `Alert` has `id` (UUID), `user_id` (FK), `job_id` (FK), `score`, `sent_via` (enum: websocket/email/both), `is_read` (default False), `sent_at`.
- AC2: The model is imported in `models/__init__.py` and a migration applies cleanly.
**Technical Notes:**
- Field list per Project Docs §5. Duplicate prevention checks `(user_id, job_id)` before sending (FR-ALERTS-05).
**Dependencies:** EPIC-INFRA-02, EPIC-AUTH-01, EPIC-SCRAPER-01

---

### EPIC-ALERTS-02: ConnectionManager & WebSocket endpoint
**Epic:** Alert System
**FR Reference:** FR-ALERTS-01, FR-ALERTS-02
**As a** job seeker
**I want to** keep an open WebSocket that validates my user id
**So that** I can receive real-time match alerts
**Acceptance Criteria:**
- AC1: Connecting to `/ws/alerts/{user_id}` for a nonexistent user closes with code 4001.
- AC2: Connecting for a valid user accepts and registers the socket in the `ConnectionManager`; disconnect removes it.
- AC3: A message pushed via the manager matches the `new_match` payload shape (`type`, `alert_id`, `job{id,title,company,location,url,source}`, `score`, `reasons`).
**Technical Notes:**
- `services/alerter.py` (`ConnectionManager`) + `routers/alerts.py` (WS endpoint) per Project Docs §11.
**Dependencies:** EPIC-ALERTS-01

---

### EPIC-ALERTS-03: `send_alert` (threshold, dedup, WS push, persist)
**Status: Not triggered in current version** — `send_alert` is not invoked because it is called from `score_new_jobs`, and scoring is not implemented, so no alerts are sent.
**Epic:** Alert System
**FR Reference:** FR-ALERTS-03, FR-ALERTS-05
**As a** system scheduler
**I want to** fire an alert when a match meets the threshold, once per job/user
**So that** users are notified immediately without duplicates
**Acceptance Criteria:**
- AC1: `send_alert` is invoked only when `match.score ≥ user.alert_threshold`.
- AC2: Before sending, an existing `Alert` for `(user_id, job_id)` causes the send to be skipped (no second row, no message/email).
- AC3: On send, an `Alert` row is persisted with the appropriate `sent_via` and the `new_match` payload is pushed over the WebSocket if connected.
**Technical Notes:**
- `services/alerter.py`; called from `score_new_jobs` (Project Docs §9, §11; Project Instructions "5 critical rules" #4).
**Dependencies:** EPIC-ALERTS-02

---

### EPIC-ALERTS-04: Email alerts via Resend
**Status: Not triggered in current version** — the Resend integration exists but no email is ever sent, since alerting depends on scoring (not implemented).
**Epic:** Alert System
**FR Reference:** FR-ALERTS-04
**As a** job seeker
**I want to** receive an email for high-scoring matches when email alerts are on
**So that** I am notified even when not in the app
**Acceptance Criteria:**
- AC1: With `email_alerts = True` and score ≥ threshold, a Resend send is invoked; with `email_alerts = False`, no email is sent.
- AC2: The subject is `🎯 {score}% match — {title} at {company}`.
- AC3: An email send failure is caught and does not crash scoring.
**Technical Notes:**
- `send_email_alert` in `services/alerter.py` using `RESEND_API_KEY`/`FROM_EMAIL`; HTML template with score badge, reasons, and an apply link (Project Docs §12).
**Dependencies:** EPIC-ALERTS-03

---

### EPIC-ALERTS-05: Alert history & read state (`GET /alerts`, mark-read)
**Epic:** Alert System
**FR Reference:** FR-ALERTS-06
**As a** job seeker
**I want to** see my recent alerts and mark them read
**So that** I can track and clear notifications
**Acceptance Criteria:**
- AC1: `GET /alerts` returns at most 50 alerts newest-first plus an `unread_count`.
- AC2: `POST /alerts/mark-read` with `{ "alert_ids": [...] }` sets those alerts `is_read = true`.
- AC3: `POST /alerts/mark-read` with `{ "all": true }` marks all of the user's alerts read.
**Technical Notes:**
- `routers/alerts.py`; schema `AlertRead` (Project Docs §6 `/alerts`).
**Dependencies:** EPIC-ALERTS-01, EPIC-AUTH-04

---

### EPIC-ALERTS-06: Frontend `useWebSocket` hook & NotificationBell
**Epic:** Alert System
**FR Reference:** FR-ALERTS-01, FR-ALERTS-06
**As a** job seeker
**I want to** see live alerts in a bell with an unread count
**So that** I notice new matches without refreshing
**Acceptance Criteria:**
- AC1: `useWebSocket(userId)` connects to `VITE_WS_BASE_URL/ws/alerts/{userId}`, appends `new_match` payloads, increments unread, and reconnects ~5s after close.
- AC2: `NotificationBell` shows an unread badge and a dropdown of the last 5 alerts (title, company, score badge, time-ago) with a "Mark all read" action calling `/alerts/mark-read`.
- AC3: On mount the bell fetches `/alerts` to show historic unread alerts.
**Technical Notes:**
- `hooks/useWebSocket.js`, `components/NotificationBell.jsx` (Project Docs §11, §13).
**Dependencies:** EPIC-INFRA-06, EPIC-ALERTS-02, EPIC-ALERTS-05

---

### EPIC-ALERTS-07: Alerts tests
**Epic:** Alert System
**FR Reference:** FR-ALERTS-02, FR-ALERTS-05 (NFR-MAINT-03)
**As a** developer
**I want to** test alert payloads and duplicate prevention
**So that** alerting regressions are caught
**Acceptance Criteria:**
- AC1: Triggering `send_alert` over a mock WebSocket asserts the exact `new_match` payload.
- AC2: When an `Alert` already exists for `(user_id, job_id)`, no second alert is sent.
**Technical Notes:**
- `test_alerts.py` per Project Docs §17.
**Dependencies:** EPIC-INFRA-07, EPIC-ALERTS-03

---

### EPIC-SAVED-01: SavedJob model
**Epic:** Saved Jobs & Tracker
**FR Reference:** FR-SAVED-01
**As a** developer
**I want to** define the `SavedJob` model with a unique `(user_id, job_id)` constraint
**So that** saves and statuses persist without duplicates
**Acceptance Criteria:**
- AC1: `SavedJob` has `id` (UUID), `user_id` (FK), `job_id` (FK), `status` (enum: saved/applied/interview/offer/rejected, default saved), `notes` (nullable), `saved_at`, `updated_at`.
- AC2: `__table_args__` includes `UniqueConstraint("user_id", "job_id")`.
- AC3: The model is imported in `models/__init__.py` and a migration applies cleanly.
**Technical Notes:**
- Field list per Project Docs §5.
**Dependencies:** EPIC-INFRA-02, EPIC-AUTH-01, EPIC-SCRAPER-01

---

### EPIC-SAVED-02: Save a job (`POST /jobs/{id}/save`)
**Epic:** Saved Jobs & Tracker
**FR Reference:** FR-SAVED-01
**As a** job seeker
**I want to** save a job from the feed
**So that** I can track it later
**Acceptance Criteria:**
- AC1: `POST /jobs/{job_id}/save` creates a `SavedJob` with `status = "saved"` and returns success.
- AC2: A second save of the same job by the same user returns 409.
**Technical Notes:**
- Lives in `routers/jobs.py` (Project Docs §6). Enforced by the unique constraint from EPIC-SAVED-01.
**Dependencies:** EPIC-SAVED-01, EPIC-FEED-01

---

### EPIC-SAVED-03: Grouped saved list (`GET /saved`)
**Epic:** Saved Jobs & Tracker
**FR Reference:** FR-SAVED-02
**As a** job seeker
**I want to** retrieve my saved jobs grouped by status
**So that** the kanban board can render its five columns
**Acceptance Criteria:**
- AC1: `GET /saved` returns keys `saved`, `applied`, `interview`, `offer`, `rejected`.
- AC2: Each item includes `saved_job_id`, a `job` object, a `match` score, `notes`, `saved_at`, `updated_at`.
**Technical Notes:**
- `routers/saved.py`; schema `SavedJobRead` (Project Docs §6 `/saved`).
**Dependencies:** EPIC-SAVED-01, EPIC-AUTH-04

---

### EPIC-SAVED-04: Update status & remove saved job
**Epic:** Saved Jobs & Tracker
**FR Reference:** FR-SAVED-03, FR-SAVED-04
**As a** job seeker
**I want to** change a saved job's status (and notes) or remove it
**So that** I can track applications accurately
**Acceptance Criteria:**
- AC1: `PUT /saved/{saved_job_id}/status` with a valid status returns 200 and the updated record; an optional `notes` field is persisted.
- AC2: A status outside {saved, applied, interview, offer, rejected} returns 422.
- AC3: `DELETE /saved/{saved_job_id}` removes the record (gone from a later `GET /saved`); deleting a nonexistent id returns 404.
**Technical Notes:**
- `routers/saved.py`; schema `StatusUpdate` (Project Docs §6).
**Dependencies:** EPIC-SAVED-03

---

### EPIC-SAVED-05: Kanban board (frontend, drag-and-drop, notes)
**Epic:** Saved Jobs & Tracker
**FR Reference:** FR-SAVED-05, FR-SAVED-06
**As a** job seeker
**I want to** drag saved jobs across status columns and edit notes
**So that** I can manage my pipeline visually
**Acceptance Criteria:**
- AC1: The Saved page renders five `KanbanColumn`s (Saved/Applied/Interview/Offer/Rejected) populated from `GET /saved`.
- AC2: Dropping a card into a column issues `PUT /saved/{id}/status` with that column's status; after reload the card appears under its persisted status.
- AC3: Editing a card's notes persists the text (visible after reload).
**Technical Notes:**
- `pages/Saved.jsx`, `components/KanbanColumn.jsx`, drag-and-drop via `@dnd-kit/core` (Project Docs §13).
**Dependencies:** EPIC-INFRA-06, EPIC-SAVED-03, EPIC-SAVED-04, EPIC-AUTH-07

---

> **EPIC-INSIGHTS (AI Insights) — Status: Not implemented / removed in current version.** The `/ai` router is empty and there is no Anthropic integration, so `GET /ai/weekly-insights` does not exist. The frontend `WeeklyInsights` component that called this endpoint is orphaned (the endpoint was removed). Stories below remain as planned work.

### EPIC-INSIGHTS-01: Weekly insights endpoint (`GET /ai/weekly-insights`)
**Status: Not implemented in current version** — endpoint does not exist (empty `/ai` router, no Claude integration).
**Epic:** AI Insights
**FR Reference:** FR-INSIGHTS-01, FR-INSIGHTS-02
**As a** job seeker
**I want to** get an AI summary of the last 7 days against my profile
**So that** I understand market trends and gaps
**Acceptance Criteria:**
- AC1: `GET /ai/weekly-insights` returns 200 with `generated_at`, `summary`, `insights`, `top_companies_hiring`, `jobs_this_week`, `avg_match_score`, `high_match_count`.
- AC2: `insights` is an array of objects each with `type` and `text`, with `type` drawn from {`trend`, `salary`, `skill_gap`, `recommendation`}.
- AC3: The call is async and does not block other requests while Claude runs (3–5s).
**Technical Notes:**
- `routers/ai.py`; aggregates last-7-day jobs/matches for the user, then one Claude call (`claude-sonnet-4-6`). Rate limit applied by EPIC-INFRA-04 (Project Docs §6 `/ai`, §15.7).
**Dependencies:** EPIC-SCORE-01, EPIC-AUTH-04, EPIC-INFRA-04

---

### EPIC-INSIGHTS-02: Dashboard page (stats, trend chart, WeeklyInsights)
**Status: Partially implemented** — stat cards and the Recharts trend chart may render, but the `WeeklyInsights` component is orphaned because its `/ai/weekly-insights` endpoint was removed and AI insights are not implemented.
**Epic:** AI Insights
**FR Reference:** FR-INSIGHTS-01
**As a** job seeker
**I want to** see stat cards, a 7-day trend chart, and my weekly insights
**So that** I get an at-a-glance view of my search
**Acceptance Criteria:**
- AC1: A stats row shows Jobs today, Avg match score, High matches (80+), and Alerts sent.
- AC2: A Recharts `LineChart` plots job count per day for the last 7 days.
- AC3: A `WeeklyInsights` component calls `/ai/weekly-insights` and renders one card per insight by `type`.
**Technical Notes:**
- `pages/Dashboard.jsx`, `components/WeeklyInsights.jsx`; charts via Recharts (Project Docs §13).
**Dependencies:** EPIC-INFRA-06, EPIC-INSIGHTS-01, EPIC-AUTH-07

---

*Ref: JOBRADAR_PROJECT_DOCS.md, CLAUDE_PROJECT_INSTRUCTIONS.md, docs/PRD.md, docs/overview.md — single sources of truth. Every story above traces to one or more FR-/NFR- IDs in PRD.md.*

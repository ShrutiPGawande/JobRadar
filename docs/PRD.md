# JobRadar — Product Requirements Document (PRD)

> This document locks down **what** JobRadar is and **why**. Every feature in the codebase must trace back to a requirement (FR-/NFR-) defined here. If a behaviour is not in this PRD, it is not being built (see §6).
>
> **Source of truth:** `JOBRADAR_PROJECT_DOCS.md` (technical spec) and `CLAUDE_PROJECT_INSTRUCTIONS.md` (conventions and rules). `docs/overview.md` provides the orientation summary. Section references below (`Project Docs §N`) point into those files.
>
> **Note on provenance:** Requirements derived directly from the spec are marked nowhere special — they are the default. Where this PRD sets a value the source docs do **not** specify (e.g. some latency targets, MVP user count, coverage %), it is tagged **[PRD-PROPOSED]** and must be confirmed before it becomes binding.

---

## 1. Purpose and Scope

### 1.1 What this PRD covers

This PRD defines the complete functional and non-functional requirement set for **JobRadar V1** — a single-sided, job-seeker-facing SaaS that scrapes many job sources every 30 minutes, deduplicates postings, scores each new posting against each user's profile with Claude AI, and delivers real-time and email alerts plus a filterable feed, an application kanban tracker, and weekly AI insights (Ref: Project Docs §1).

> **Status note (2026-07-02):** The AI scoring engine, weekly AI insights, and active match-alerting described in this PRD are **NOT implemented in the current version**. What ships today is: accounts (email/password + Google OAuth), ingestion from 17 standard scrapers plus JSearch, a searchable/filterable job feed (all active jobs within 60 days, not a Claude-scored feed), job detail with apply/source link, saved jobs, a drag-and-drop application kanban tracker, and user profile/preferences. See the per-requirement status tags below. The current ingestion count is **17 standard sources + JSearch**, not "four sources".

It covers: authentication and profile management; the scrape → deduplicate → score → alert pipeline; the job feed and its filters; real-time WebSocket and email alerting; the saved-jobs kanban tracker; weekly AI insights; and background cleanup/rescore jobs. **Status: The scoring, alerting, and weekly-insights portions of this vision are not implemented in the current version — see the individual FR sections. What is implemented today is the scrape → deduplicate → ingest pipeline, the searchable/filterable feed, saved jobs, and the kanban tracker.**

### 1.2 What this PRD does not cover

Scope boundaries are defined authoritatively in `docs/overview.md` §6 ("What this system does NOT do") and restated in §6 of this PRD. In short: no employer side, no in-app application submission, no resume parsing/hosting, no payments, no teams/multi-user accounts, no mobile/native apps, and no Redis/external queue (Ref: overview.md §6; Project Docs §1, §7; Project Instructions "Common mistakes to avoid"). (Note: the original "no job sources beyond the four specified" boundary no longer holds — the current version ingests from 17 standard scrapers plus JSearch.)

---

## 2. Users and Roles

JobRadar has one human role and one system actor. There is no employer, recruiter, admin, or team role (Ref: Project Docs §1; overview.md §6).

### 2.1 Job Seeker (human user)

- **Who they are:** An individual developer, designer, or product manager actively or passively looking for a new role (Ref: Project Docs §1, "Who it is for").
- **Primary goals:** Be among the first to apply to genuinely matching openings; avoid manually polling multiple boards; judge fit quickly via an objective score; track applications in one place.
- **Pain points solved:** Manual polling across Indeed/RemoteOK/HN/Wellfound; re-reading duplicate listings; subjective and slow fit assessment; seeing good roles late; scattered application tracking (Ref: Project Docs §1; overview.md §1).

### 2.2 System / Scheduler (automated actor)

- **Who it is:** The in-process APScheduler job (`scrape_and_score_pipeline`) plus the cleanup/rescore background tasks. No human triggers these (Ref: Project Docs §10, §15.8, §15.9).
- **Primary goals:** Keep the job corpus fresh (scrape every 30 min; JSearch every 12h), keep it deduplicated, keep every complete-profile user's matches scored and current, and fire alerts the moment a high match appears. **Status: Only the scrape/dedup/ingest goals are active in the current version — the scoring and alerting goals are not (no job scoring runs today).**
- **Pain points solved (on the user's behalf):** Removes the need for any human to poll sources, deduplicate, or re-score after a profile change.

---

## 3. Functional Requirements (FR)

Each module below opens with a summary table (ID | Title | Priority | Description), followed by the testable acceptance criteria (AC) for every requirement. Priorities use MoSCoW: **MUST** / **SHOULD** / **COULD**. Every AC is a binary pass/fail statement.

---

### 3.1 FR-AUTH — Authentication & Access Control

(Ref: Project Docs §6 `/auth`, §14; Project Instructions §3 build order, "5 critical rules" #5.)

| ID | Title | Priority | Description |
|---|---|---|---|
| FR-AUTH-01 | Email/password registration | MUST | Register a new user via `POST /auth/register` and return JWT tokens + user object. |
| FR-AUTH-02 | Email/password login | MUST | Authenticate via `POST /auth/login` and return JWT tokens + user object. |
| FR-AUTH-03 | Google OAuth login | MUST | Authenticate via Google OAuth2 (`GET /auth/google` → `GET /auth/google/callback`), creating or fetching the user. |
| FR-AUTH-04 | JWT access/refresh tokens | MUST | Issue a 60-min access token and a 30-day refresh token; refresh via `POST /auth/refresh`. |
| FR-AUTH-05 | Route protection | MUST | All routes except `/auth/*` and `/health` require a valid access token. |
| FR-AUTH-06 | Profile-completeness gate | MUST | Only users with `UserProfile.is_complete = True` are eligible for scoring/alerts. (Note: the completeness flag is computed, but it currently gates nothing observable since scoring/alerts are not implemented — see FR-SCORE / FR-ALERTS.) |

**FR-AUTH-01 — Acceptance Criteria**
1. `POST /auth/register` with a unique email, name, and password returns HTTP 201.
2. The 201 response body contains `access_token`, `refresh_token`, `token_type: "bearer"`, and a `user` object with `id`, `email`, `name`.
3. Registering with an email that already exists returns a non-2xx status (409 conflict).
4. The stored `hashed_password` is not equal to the plaintext password (bcrypt hash present).

**FR-AUTH-02 — Acceptance Criteria**
1. `POST /auth/login` with correct email + password returns HTTP 200 with the same token+user shape as register.
2. Login with a wrong password returns 401.
3. Login with an unregistered email returns 401.

**FR-AUTH-03 — Acceptance Criteria**
1. `GET /auth/google` returns a redirect (3xx) to a Google consent URL.
2. `GET /auth/google/callback` with a valid `code` creates a new `User` if none exists for that Google identity, else fetches the existing one.
3. A user created via Google OAuth has `hashed_password = null` and a non-null `google_id`.
4. The callback ends by redirecting to `{FRONTEND_URL}/auth/callback` with access and refresh tokens as URL params.

**FR-AUTH-04 — Acceptance Criteria**
1. The access token expires 60 minutes after issue (`ACCESS_TOKEN_EXPIRE_MINUTES`).
2. The refresh token expires 30 days after issue (`REFRESH_TOKEN_EXPIRE_DAYS`).
3. `POST /auth/refresh` with a valid refresh token returns 200 with a new `access_token`.
4. `POST /auth/refresh` with an expired or invalid refresh token returns 401.

**FR-AUTH-05 — Acceptance Criteria**
1. A request to any protected route with no `Authorization` header returns 401.
2. A request with an expired access token returns 401.
3. `/health` returns 200 with no token.
4. `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/google`, `/auth/google/callback` are reachable with no token.

**FR-AUTH-06 — Acceptance Criteria**
1. A user whose profile has empty `skills` or empty `target_roles` has `is_complete = False`.
2. The scoring batch (`score_new_jobs`) selects only users where `is_complete = True` (verified by query/unit test).
3. No `JobMatch` row is ever created for a user with `is_complete = False`.

---

### 3.2 FR-PROFILE — Profile Management

(Ref: Project Docs §5 UserProfile, §6 `/profile`, §13 Profile page, §15.1.)

| ID | Title | Priority | Description |
|---|---|---|---|
| FR-PROFILE-01 | Get current profile | MUST | `GET /profile` returns the user + profile; profile fields are `null` if no profile exists. |
| FR-PROFILE-02 | Create/update profile | MUST | `PUT /profile` upserts profile fields and account settings. |
| FR-PROFILE-03 | Completeness computation | MUST | Set `is_complete = True` iff `skills` and `target_roles` are both non-empty. |
| FR-PROFILE-04 | Alert settings | MUST | Persist `alert_threshold` (50–100, default 80) and `email_alerts` (bool). |
| FR-PROFILE-05 | Skills & roles tag input | SHOULD | Frontend lets the user add/remove `skills` and `target_roles` as tags. |

**FR-PROFILE-01 — Acceptance Criteria**
1. `GET /profile` with a valid token returns 200 with `id`, `email`, `name`, `alert_threshold`, `email_alerts`, and a `profile` object.
2. For a user who has never saved a profile, the `profile` fields are returned as `null` (not a 404).
3. `GET /profile` with no token returns 401.

**FR-PROFILE-02 — Acceptance Criteria**
1. `PUT /profile` with valid body returns 200 and the updated user+profile.
2. Sending only a subset of fields updates only those fields (partial update); omitted fields retain prior values.
3. A second `GET /profile` reflects every value written by the preceding `PUT`.

**FR-PROFILE-03 — Acceptance Criteria**
1. After `PUT /profile` with non-empty `skills` and non-empty `target_roles`, `is_complete = True`.
2. After `PUT /profile` where either `skills` or `target_roles` is empty, `is_complete = False`.

**FR-PROFILE-04 — Acceptance Criteria**
1. `alert_threshold` values within 50–100 are accepted and persisted.
2. `alert_threshold` values outside 50–100 are rejected (422).
3. Default `alert_threshold` for a new user is 80.
4. `email_alerts` defaults to `True` and is toggleable via `PUT /profile`.

**FR-PROFILE-05 — Acceptance Criteria**
1. The Profile page renders existing `skills` and `target_roles` as removable tags.
2. Pressing Enter in the tag input adds a tag; clicking × removes it.
3. Saving sends the current tag arrays to `PUT /profile`.

---

### 3.3 FR-SCRAPER — Source Scraping & Scheduling

(Ref: Project Docs §7, §10; Project Instructions "5 critical rules" #1, "Scraper sources".)

> **Status note:** The original spec envisioned four sources (Indeed, RemoteOK, HN, Wellfound). The **current version runs 17 standard scrapers every cycle** — Adzuna, Greenhouse, Lever, Workday, SmartRecruiters, Ashby, Amazon, Himalayas, WeWorkRemotely, RemoteOK, Remotive, Arbeitnow, Jobicy, TheMuse, HN Hiring, Indeed, Wellfound — **plus JSearch** (slow/rate-limited, run every 12h). Indeed, RemoteOK, HN, and Wellfound are all still present; the FR rows below describe those four, but the source set is much larger than four.

| ID | Title | Priority | Description |
|---|---|---|---|
| FR-SCRAPER-01 | Indeed scraper | MUST | Fetch and parse Indeed listings across the configured query terms. (Still present in the current 17-scraper set.) |
| FR-SCRAPER-02 | RemoteOK JSON scraper | MUST | Fetch the RemoteOK JSON API, skip the leading metadata object, keep recent items. (Still present.) |
| FR-SCRAPER-03 | HN Who's Hiring scraper | MUST | Resolve the latest "Who is hiring?" thread and parse its top-level comments as jobs. (Still present.) |
| FR-SCRAPER-04 | Wellfound HTML scraper | SHOULD | Scrape Wellfound job cards via BeautifulSoup; fall back to empty list if it fails. (Still present.) |
| FR-SCRAPER-05 | Scheduled run | MUST | APScheduler runs the pipeline on startup + every 30 minutes, inside the FastAPI lifespan (JSearch every 12h). |
| FR-SCRAPER-06 | Scraper error resilience | MUST | A failing scraper logs and returns `[]`; it never raises out of `scrape()` or crashes the pipeline. |

**FR-SCRAPER-01 — Acceptance Criteria**
1. Given a fixture RSS response, the scraper returns a list of dicts each containing `title`, `company`, `description`, `url`, and `posted_at`.
2. The scraper issues a fetch for each of the four query terms ("software engineer", "backend developer", "frontend developer", "fullstack developer").
3. XML is parsed with BeautifulSoup in XML mode.

**FR-SCRAPER-02 — Acceptance Criteria**
1. Given a fixture JSON array, the first (metadata) element is excluded from the returned jobs.
2. Returned dicts map `position`→`title` and include `company`, `location`, `description`, `url`, `posted_at`, and `tags`.
3. Items with a `date` older than 24 hours are excluded.

**FR-SCRAPER-03 — Acceptance Criteria**
1. The scraper resolves a thread ID via the Algolia search endpoint.
2. It fetches the thread item and iterates its `kids` (top-level comment IDs).
3. Each returned job has `url` equal to `https://news.ycombinator.com/item?id={comment_id}`.
4. Comment IDs already present in the DB are not re-processed.

**FR-SCRAPER-04 — Acceptance Criteria**
1. Given a fixture HTML page, the scraper returns dicts with `title`, `company`, `location`, and `url`.
2. When the fetch/parse fails, `scrape()` returns `[]` and logs a warning; no exception propagates.

**FR-SCRAPER-05 — Acceptance Criteria**
1. The scheduler registers the scrape/ingest pipeline with an `interval` trigger of `minutes=30`; the pipeline also runs once on startup, and JSearch runs on a separate ~12h interval. (Note: the current pipeline scrapes and ingests only — it does not score, so the "score" half of the original `scrape_and_score_pipeline` is not active.)
2. The scheduler starts during FastAPI startup (lifespan) and shuts down on teardown.
3. `@app.on_event(...)` is not used (lifespan context manager only).

**FR-SCRAPER-06 — Acceptance Criteria**
1. A scraper whose `fetch()` raises causes `scrape()` to return `[]` (unit test with a raising mock).
2. With one scraper raising and three succeeding, the pipeline still ingests the three successful sources.

---

### 3.4 FR-DEDUP — Deduplication

(Ref: Project Docs §8; Project Instructions "5 critical rules" #3.)

| ID | Title | Priority | Description |
|---|---|---|---|
| FR-DEDUP-01 | Deterministic hash | MUST | `compute_hash(title, company, location)` returns a stable SHA-256 of normalized inputs. |
| FR-DEDUP-02 | Duplicate skip on ingest | MUST | A job whose hash already exists in `jobs` is not inserted again. |

**FR-DEDUP-01 — Acceptance Criteria**
1. `compute_hash("Senior Engineer", "Stripe", "Remote")` returns the same string on every call.
2. Inputs differing only by case or surrounding whitespace produce the same hash.
3. The `Job.hash` column has a unique constraint.

**FR-DEDUP-02 — Acceptance Criteria**
1. After inserting a job, `is_duplicate(same_hash, db)` returns `True`.
2. `is_duplicate(new_hash, db)` returns `False`.
3. In a pipeline run containing two raw jobs with identical hash, only one `Job` row is created.

---

### 3.5 FR-SCORE — Claude Scoring Engine

> **Status: Not implemented in the current version.** There is NO Anthropic/Claude integration — the `/ai` router is empty, there is no `ANTHROPIC_API_KEY`, and nothing calls Claude. The `job_matches` table exists in the schema but is never populated. Because no scoring runs, nothing downstream that depends on a match score (scored feed, threshold alerts, profile-change rescore) is active. The requirements below are retained as product intent for a future version.

(Ref: Project Docs §9, §15.2, §15.5, §15.6; Project Instructions "5 critical rules" #2, #3, "Claude scoring".)

| ID | Title | Priority | Description |
|---|---|---|---|
| FR-SCORE-01 | Single-job scoring | MUST | `score_job(job, profile, client)` calls Claude (`claude-sonnet-4-6`) and returns a score dict. |
| FR-SCORE-02 | Structured JSON output | MUST | The result has `score` (int 0–100), `reasons`, `highlights`, `concerns` (string arrays). |
| FR-SCORE-03 | Batch scoring of new jobs | MUST | `score_new_jobs` scores every new job × every complete-profile user. |
| FR-SCORE-04 | Concurrency limit | MUST | Batch scoring uses `asyncio.Semaphore(5)` to cap concurrent Claude calls. |
| FR-SCORE-05 | Description truncation | MUST | Job descriptions are truncated to 3000 chars before being sent to Claude. |
| FR-SCORE-06 | No duplicate JobMatch | MUST | At most one `JobMatch` exists per `(job_id, user_id)`. |
| FR-SCORE-07 | Claude failure resilience | MUST | Invalid JSON / timeout is caught and logged; that job×user pair is skipped, pipeline continues. |

**FR-SCORE-01 — Acceptance Criteria**
1. `score_job` calls `client.messages.create` with `model="claude-sonnet-4-6"`.
2. The call includes the exact scoring system prompt from Project Docs §9.
3. The user message contains the candidate profile fields and the job posting fields.

**FR-SCORE-02 — Acceptance Criteria**
1. With a mocked valid Claude JSON response, `score_job` returns a dict with keys `score`, `reasons`, `highlights`, `concerns`.
2. `score` is an integer between 0 and 100 inclusive.
3. `reasons`, `highlights`, `concerns` are each lists of strings.

**FR-SCORE-03 — Acceptance Criteria**
1. Given N new jobs and M complete-profile users, scoring is attempted for N×M pairs.
2. Users with `is_complete = False` are excluded from the candidate set.
3. Each successful pair results in exactly one persisted `JobMatch`.

**FR-SCORE-04 — Acceptance Criteria**
1. The number of in-flight Claude calls never exceeds 5 at any moment (verified via instrumented mock).

**FR-SCORE-05 — Acceptance Criteria**
1. For a job whose description exceeds 3000 chars, the text sent to Claude is exactly the first 3000 chars.
2. For a job whose description is ≤3000 chars, the full description is sent unchanged.

**FR-SCORE-06 — Acceptance Criteria**
1. `job_matches` has a `UniqueConstraint("job_id", "user_id")`.
2. Attempting to insert a second match for the same `(job_id, user_id)` is skipped silently (no 500, no duplicate row).

**FR-SCORE-07 — Acceptance Criteria**
1. When the mocked Claude response is invalid JSON, `score_job` raises, and `score_new_jobs` catches it without crashing.
2. After a failed pair, scoring proceeds to the remaining pairs.
3. No partial/garbage `JobMatch` row is written for the failed pair.

---

### 3.6 FR-FEED — Job Feed

(Ref: Project Docs §6 `/jobs`, §13 Feed page, JobCard, FilterBar, ScoreBadge, §15.10.)

> **Status note:** In the current version the feed is a **searchable/filterable feed of all active jobs within the last 60 days** — it is NOT a Claude-scored feed. `GET /jobs` supports keyword search (across title/company/location/description), and filters for company, location, work mode (remote/onsite), experience range, source, posted-within-days, sort (by `posted_at`/`scraped_at`), and pagination. Match-score-dependent behavior (score-only feed, `min_score` filter, `sort_by=score`, embedded `match` object, score badges) is **not implemented** because scoring (FR-SCORE) is not implemented.

| ID | Title | Priority | Description |
|---|---|---|---|
| FR-FEED-01 | Scored feed | MUST | `GET /jobs` returns only jobs that have a `JobMatch` for the current user, with match embedded. **Status: Not implemented — the current feed returns all active jobs within 60 days, without match scoring.** |
| FR-FEED-02 | Feed filters | MUST | Support `min_score`, `remote_only`, `sources`, `posted_within_days`, `sort_by`. **Status (current version):** keyword, company, location, work mode (remote/onsite), experience range, source, `posted_within_days`, and sort by `posted_at`/`scraped_at`, plus pagination — are implemented. `min_score` and `sort_by=score` are **not** (no scoring). |
| FR-FEED-03 | Pagination | MUST | Support `page` and `page_size` (max 50); response carries `total`, `page`, `page_size`. |
| FR-FEED-04 | Single job detail | MUST | `GET /jobs/{job_id}` returns full description plus apply/source link. (Match info is **not** included in the current version — see FR-SCORE.) |
| FR-FEED-05 | Score badge rendering | SHOULD | Frontend renders a colored score badge: green ≥80, yellow 60–79, gray <60. **Status: Not implemented in the current version (no scores to render).** |
| FR-FEED-06 | Feed empty/loading/incomplete states | SHOULD | Show skeleton cards while loading, an empty-state message, and a "complete your profile" banner. |

**FR-FEED-01 — Acceptance Criteria**
1. `GET /jobs` returns 200 with `total`, `page`, `page_size`, and a `jobs` array.
2. Each job object embeds a `match` object with `score`, `reasons`, `highlights`, `concerns`, plus an `is_saved` flag.
3. Jobs with no `JobMatch` for the current user do not appear.

**FR-FEED-02 — Acceptance Criteria**
1. `GET /jobs?min_score=80` returns only jobs whose match score is ≥80.
2. `GET /jobs?remote_only=true` returns only jobs where `is_remote = true`.
3. `GET /jobs?sources=remoteok,indeed` returns only jobs from those sources.
4. `GET /jobs?posted_within_days=3` excludes jobs posted more than 3 days ago.
5. `sort_by=score` orders by descending score; `sort_by=posted_at` orders by descending post date.

**FR-FEED-03 — Acceptance Criteria**
1. `page_size` defaults to 20 and is capped at 50 (a request for >50 returns at most 50).
2. `total` equals the count of all matching jobs for the user (independent of the current page).
3. Requesting `page=2` returns the next slice with no overlap with `page=1`.

**FR-FEED-04 — Acceptance Criteria**
1. `GET /jobs/{job_id}` returns 200 with the full `description` and the user's `match`.
2. `GET /jobs/{job_id}` for a nonexistent id returns 404.

**FR-FEED-05 — Acceptance Criteria**
1. A score of 80+ renders with classes `bg-green-100 text-green-800`.
2. A score of 60–79 renders with `bg-yellow-100 text-yellow-800`.
3. A score below 60 renders with `bg-gray-100 text-gray-600`.

**FR-FEED-06 — Acceptance Criteria**
1. While the feed request is pending, skeleton cards are shown.
2. When zero jobs match the filters, an empty-state message is shown.
3. When the user's profile is incomplete, a "Complete your profile" banner is shown instead of scores.

---

### 3.7 FR-ALERTS — Real-Time & Email Alerts

> **Status: Not active in the current version.** The alert infrastructure exists in code — the WebSocket channel (`WS /ws/alerts/{user_id}`) and the Resend email path are present — but **no match alerts are ever fired**, because nothing scores jobs (see FR-SCORE). With no score, the threshold trigger (FR-ALERTS-03) never runs. Users do not currently receive real match alerts. The requirements below describe the intended behavior once scoring lands.

(Ref: Project Docs §11, §12, §6 `/alerts`; Project Instructions "5 critical rules" #4, "WebSocket alert payload shape".)

| ID | Title | Priority | Description |
|---|---|---|---|
| FR-ALERTS-01 | WebSocket channel | MUST | `WS /ws/alerts/{user_id}` validates the user and pushes alert payloads. |
| FR-ALERTS-02 | Alert payload shape | MUST | Pushed payloads match the exact `new_match` shape. |
| FR-ALERTS-03 | Threshold trigger | MUST | An alert fires when `match.score ≥ user.alert_threshold`. |
| FR-ALERTS-04 | Email alert | MUST | Send an email via Resend when score ≥ threshold and `email_alerts = True`. |
| FR-ALERTS-05 | Duplicate prevention | MUST | At most one alert per `(user_id, job_id)`; existing alert ⇒ skip. |
| FR-ALERTS-06 | Alert history & read state | MUST | `GET /alerts` returns last 50 + `unread_count`; `POST /alerts/mark-read` marks read. |

**FR-ALERTS-01 — Acceptance Criteria**
1. Connecting to `/ws/alerts/{user_id}` for a nonexistent user closes with code 4001.
2. Connecting for a valid user accepts the connection and registers it in the connection manager.
3. Disconnect removes the connection from the manager.

**FR-ALERTS-02 — Acceptance Criteria**
1. The pushed JSON has top-level `type: "new_match"`, `alert_id`, `job`, `score`, `reasons`.
2. The `job` object contains `id`, `title`, `company`, `location`, `url`, `source`.
3. `score` is the integer match score and `reasons` is a string array.

**FR-ALERTS-03 — Acceptance Criteria**
1. A match with `score ≥ alert_threshold` triggers `send_alert`.
2. A match with `score < alert_threshold` triggers no alert.

**FR-ALERTS-04 — Acceptance Criteria**
1. With `email_alerts = True` and score ≥ threshold, a Resend send is invoked.
2. With `email_alerts = False`, no email is sent even when score ≥ threshold.
3. The email subject is `🎯 {score}% match — {title} at {company}`.

**FR-ALERTS-05 — Acceptance Criteria**
1. Before sending, the system checks for an existing `Alert` for `(user_id, job_id)`.
2. When an alert already exists for that pair, no second alert row is created and no message/email is sent.

**FR-ALERTS-06 — Acceptance Criteria**
1. `GET /alerts` returns at most 50 alerts, newest first, plus an `unread_count`.
2. `POST /alerts/mark-read` with `{ "alert_ids": [...] }` sets those alerts `is_read = true`.
3. `POST /alerts/mark-read` with `{ "all": true }` marks all of the user's alerts read.

---

### 3.8 FR-SAVED — Saved Jobs & Kanban Tracker

(Ref: Project Docs §6 `/jobs/{id}/save`, `/saved`, §13 Saved page, KanbanColumn; Project Instructions "5 critical rules" #3.)

| ID | Title | Priority | Description |
|---|---|---|---|
| FR-SAVED-01 | Save a job | MUST | `POST /jobs/{job_id}/save` creates a `SavedJob` with `status="saved"`; 409 if already saved. |
| FR-SAVED-02 | Grouped saved list | MUST | `GET /saved` returns saved jobs grouped by the five statuses. |
| FR-SAVED-03 | Status update | MUST | `PUT /saved/{saved_job_id}/status` updates status (and optional notes). |
| FR-SAVED-04 | Remove saved job | MUST | `DELETE /saved/{saved_job_id}` removes the saved job. |
| FR-SAVED-05 | Kanban drag-and-drop | SHOULD | Frontend kanban moves cards across columns via @dnd-kit/core, persisting via FR-SAVED-03. |
| FR-SAVED-06 | Per-card notes | COULD | User can edit free-text notes on a saved job. |

**FR-SAVED-01 — Acceptance Criteria**
1. `POST /jobs/{job_id}/save` creates a `SavedJob` with `status = "saved"`.
2. A second save of the same job by the same user returns 409.
3. `saved_jobs` has a `UniqueConstraint("user_id", "job_id")`.

**FR-SAVED-02 — Acceptance Criteria**
1. `GET /saved` returns keys `saved`, `applied`, `interview`, `offer`, `rejected`.
2. Each item includes `saved_job_id`, a `job` object, a `match` score, `notes`, `saved_at`, `updated_at`.

**FR-SAVED-03 — Acceptance Criteria**
1. `PUT /saved/{id}/status` with a valid status returns 200 and the updated record.
2. Status values outside {saved, applied, interview, offer, rejected} are rejected (422).
3. An optional `notes` field in the body is persisted.

**FR-SAVED-04 — Acceptance Criteria**
1. `DELETE /saved/{id}` removes the record; a subsequent `GET /saved` no longer lists it.
2. `DELETE` of a nonexistent saved job returns 404.

**FR-SAVED-05 — Acceptance Criteria**
1. Dropping a card into a new column issues `PUT /saved/{id}/status` with that column's status.
2. After reload, the card appears under the column matching its persisted status.

**FR-SAVED-06 — Acceptance Criteria**
1. Editing a card's notes and saving persists the text (visible after reload).

---

### 3.9 FR-INSIGHTS — Weekly AI Insights

> **Status: Not implemented in the current version.** The `/ai` router is empty and there is no Claude integration, so `GET /ai/weekly-insights` does not exist. The frontend `WeeklyInsights` component still calls the removed `/ai/weekly-insights` endpoint and is therefore **orphaned**. There is also **no rate limiting** in the current version (no `slowapi`), so FR-INSIGHTS-03 is not implemented.

(Ref: Project Docs §6 `/ai/weekly-insights`, §15.7, §13 Dashboard/WeeklyInsights.)

| ID | Title | Priority | Description |
|---|---|---|---|
| FR-INSIGHTS-01 | Weekly insights endpoint | SHOULD | `GET /ai/weekly-insights` analyzes the last 7 days vs the profile and calls Claude. |
| FR-INSIGHTS-02 | Insight categories | SHOULD | Returned insights include the `trend`, `salary`, `skill_gap`, `recommendation` types. |
| FR-INSIGHTS-03 | Rate limiting | MUST | `/ai/weekly-insights` is limited to 5 requests per user per day; other `/ai/*` to 60/user/hour. |

**FR-INSIGHTS-01 — Acceptance Criteria**
1. `GET /ai/weekly-insights` returns 200 with `generated_at`, `summary`, `insights`, `top_companies_hiring`, `jobs_this_week`, `avg_match_score`, `high_match_count`.
2. `insights` is an array of objects each with `type` and `text`.

**FR-INSIGHTS-02 — Acceptance Criteria**
1. The set of `type` values produced is drawn from {`trend`, `salary`, `skill_gap`, `recommendation`}.

**FR-INSIGHTS-03 — Acceptance Criteria**
1. A 6th `GET /ai/weekly-insights` by the same user within 24h returns 429.
2. The 61st request/hour to any other `/ai/*` route by the same user returns 429.

---

### 3.10 FR-CLEANUP — Retention & Rescore

(Ref: Project Docs §15.8, §15.9.)

| ID | Title | Priority | Description |
|---|---|---|---|
| FR-CLEANUP-01 | 60-day job TTL | SHOULD | Old jobs are aged out on a ~60-day recency/retention window; only active jobs within 60 days are shown in the feed. (Note: the current window is **60 days**, not the originally specified 30.) |
| FR-CLEANUP-02 | Profile-change rescore | SHOULD | `PUT /profile` triggers a background rescore of the user's last 100 jobs. **Status: Not implemented in the current version (there is no scoring to re-run).** |

**FR-CLEANUP-01 — Acceptance Criteria**
1. The `Job` model has an `is_active` boolean field.
2. After cleanup runs, every job older than 60 days is aged out (not shown as active).
3. Jobs newer than 60 days remain active. (Window corrected from 30 → 60 days to match the current version.)

**FR-CLEANUP-02 — Acceptance Criteria**
1. A successful `PUT /profile` enqueues a background rescore task for that user.
2. The rescore targets at most the 100 most recent jobs for that user.
3. Rescore respects FR-SCORE-06 (no duplicate `JobMatch`) — existing matches are updated, not duplicated.

---

## 4. Non-Functional Requirements (NFR)

| ID | Title | Priority | Requirement |
|---|---|---|---|
| NFR-PERF-01 | Endpoint latency | SHOULD | Read endpoints (`/jobs`, `/saved`, `/alerts`, `/profile`) respond in < 500 ms p95 under MVP load. **[PRD-PROPOSED]** |
| NFR-PERF-02 | Insights latency | MUST | `/ai/weekly-insights` may take 3–5 s (Claude call) and must not block other requests (async). **Status: N/A in the current version — no AI insights endpoint (FR-INSIGHTS not implemented).** |
| NFR-PERF-03 | Alert latency | SHOULD | A WebSocket alert is delivered within seconds of scoring, in the same pipeline run. **Status: N/A in the current version — no scoring/alerting runs (FR-ALERTS not active).** |
| NFR-SCALE-01 | MVP user count | SHOULD | Designed for a small MVP user base (order of tens of users) on in-process scheduling, no queue. **[PRD-PROPOSED]** |
| NFR-SEC-01 | Auth on all data routes | MUST | Every route except `/auth/*` and `/health` requires a valid JWT (FR-AUTH-05). |
| NFR-SEC-02 | Secret handling | MUST | No secrets, URLs, or keys hardcoded; all read from `settings` / `.env`; `.env` never committed. |
| NFR-SEC-03 | Token storage | MUST | Frontend stores tokens in `localStorage` as `jobradar_access_token` / `jobradar_refresh_token`; never `sessionStorage`. |
| NFR-SEC-04 | No PII in logs | MUST | Logs must not contain plaintext passwords or full email/PII payloads. **[PRD-PROPOSED]** |
| NFR-RELY-01 | Scraper fault tolerance | MUST | A single scraper failure never crashes the pipeline (FR-SCRAPER-06). |
| NFR-RELY-02 | Claude fault tolerance | MUST | A Claude failure never crashes scoring (FR-SCORE-07). **Status: N/A in the current version — no Claude integration exists (FR-SCORE not implemented).** |
| NFR-RELY-03 | Global exception handler | MUST | Unhandled exceptions return a 500 with `{ "detail": "Internal server error" }`. |
| NFR-MAINT-01 | Async-only backend | MUST | All route handlers and service functions are `async`; no synchronous SQLAlchemy / `session.query()`. |
| NFR-MAINT-02 | Max file size | SHOULD | Source files target ≤ 200 lines; larger files are split. **[PRD-PROPOSED — not in source docs; introduced by this PRD]** |
| NFR-MAINT-03 | Test coverage | SHOULD | The five spec'd test suites (scrapers, deduplicator, scorer, jobs API, alerts) exist and pass; target ≥ 70% line coverage on `services/`. **[PRD-PROPOSED coverage %]** |
| NFR-MAINT-04 | Convention compliance | MUST | Pydantic v2 (`ConfigDict(from_attributes=True)`), FastAPI lifespan (no `on_event`), thin routers delegating to services. |

**NFR acceptance notes (testable forms):**
- NFR-PERF-02: a load/integration test confirms concurrent requests succeed while an insights call is in flight.
- NFR-SEC-02: a static check finds no literal secret/URL strings in source; config is accessed via `settings.*`.
- NFR-SEC-03: frontend code references only the two `localStorage` keys; no `sessionStorage` usage exists.
- NFR-MAINT-01: a lint/grep check finds no `def ` route handlers without `async` and no `session.query(`.
- NFR-MAINT-04: a check finds no `orm_mode` and no `@app.on_event`.

---

## 5. Constraints

### 5.1 Technical constraints

(Ref: Project Docs §2; Project Instructions "Project context", "Common mistakes to avoid".)

> **Current stack (verified 2026-07-02):** Frontend — React 19 + Vite 8, Tailwind v3, React Router v7, Recharts 3, @dnd-kit. Backend — FastAPI, Python 3.11+, SQLAlchemy 2 async + asyncpg, Alembic, PostgreSQL, APScheduler. Auth — JWT HS256 (access 60 min / refresh 30 d) via passlib bcrypt, plus Google OAuth2 (Authlib). Deploy — Railway (backend + Postgres), Vercel (frontend). There is **no Anthropic/Claude integration** and **no rate limiting (no `slowapi`)** in the current version.

1. Python 3.11+; async throughout — no synchronous SQLAlchemy or synchronous route handlers.
2. SQLAlchemy 2.x async with asyncpg; use `select(...)` + `await session.execute(...)`, never `session.query()`.
3. All primary keys are UUIDs; all timestamps are UTC (`timezone=True` on DateTime columns).
4. Pydantic v2 only — `model_config = ConfigDict(from_attributes=True)`, never `class Config: orm_mode`.
5. FastAPI `lifespan` context manager for startup/shutdown — never `@app.on_event`.
6. No Redis and no external message queue for the MVP — APScheduler runs in-process.
7. Frontend: plain Tailwind utility classes only — no component library (no shadcn/MUI/Chakra).
8. The LLM model for all in-app Claude calls is exactly `claude-sonnet-4-6`. **Status: N/A in the current version — there are no in-app Claude calls and no `ANTHROPIC_API_KEY` (FR-SCORE / FR-INSIGHTS not implemented).**
9. Frontend never calls `fetch()` directly — all calls go through the Axios client in `src/api/client.js`.

### 5.2 External dependencies

(Ref: Project Docs §2, §7, §9, §12.)

1. **Anthropic API** — scoring and insights depend on Claude availability and rate limits; mitigated by `Semaphore(5)`, 3000-char truncation, and FR-SCORE-07 error handling. **Status: Not a live dependency in the current version — there is no Anthropic/Claude integration and no `ANTHROPIC_API_KEY` (FR-SCORE / FR-INSIGHTS not implemented).**
2. **Resend API** — email alert delivery depends on Resend availability and sending limits; a send failure must not crash scoring.
3. **Scraping targets' ToS / availability** — Indeed RSS, RemoteOK API, HN APIs, and Wellfound HTML may change shape, rate-limit, or require JS rendering; mitigated by FR-SCRAPER-06 resilience and the Wellfound empty-list fallback.
4. **Google OAuth2** — login via Google depends on valid client credentials and redirect URI configuration.

---

## 6. Out of Scope for V1

Anything not specified in this PRD is not being built. The following are explicitly excluded (Ref: overview.md §6; Project Docs §1, §7; Project Instructions "Common mistakes to avoid"):

1. Employer/recruiter side — no job posting, applicant management, or company dashboard.
2. In-app application submission — "Apply" is only an external link to the source URL.
3. Resume parsing, hosting, or building — profiles are manual structured fields; no file upload.
4. Payments, billing, subscriptions, or plan tiers — no monetization layer.
5. Teams, organizations, or multi-user accounts — every account is one individual.
6. Mobile or native apps — the only client is the React web app on Vercel.
7. Redis or any external message queue — APScheduler stays in-process for the MVP.
8. ~~Any job source beyond the four specified — adding a fifth scraper requires a spec change.~~ **Obsolete: the current version already ingests from 17 standard scrapers plus JSearch (see FR-SCRAPER). This out-of-scope boundary no longer applies.**

---

*Ref: JOBRADAR_PROJECT_DOCS.md and CLAUDE_PROJECT_INSTRUCTIONS.md — single sources of truth. Items tagged **[PRD-PROPOSED]** set values not present in the source docs and require sign-off before they become binding.*

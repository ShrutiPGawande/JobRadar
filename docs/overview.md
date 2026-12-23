# JobRadar — Project Overview

> Orientation document for developers, contributors, and AI coding agents. Read this first. It should bring you to a working mental model of the system in under five minutes.
>
> Source of truth: `JOBRADAR_PROJECT_DOCS.md` (technical spec) and `CLAUDE_PROJECT_INSTRUCTIONS.md` (conventions and rules). Section references below point into those files.

---

## 1. What is JobRadar

### Product description

JobRadar is a full-stack web application that scrapes job postings from many sources every 30 minutes, deduplicates them, and presents them in one searchable, filterable live feed. It serves individual job seekers — developers, designers, and product managers — who want a single aggregated view of openings without manually checking multiple job boards. The core value proposition is aggregation plus organization: relevant jobs surfaced automatically in one place, with save and application-tracking tools to manage the search. (Ref: Project Docs §1.)

### The problem it solves

Job seekers monitor several boards (Indeed, RemoteOK, HackerNews, Wellfound) by hand, re-reading the same duplicated listings and manually judging fit. This is slow, repetitive, and means good matches are often seen late — after the best roles have already filled. JobRadar removes the manual polling, the cross-board duplication, and the per-listing relevance judgment. (Ref: Project Docs §1, "Who it is for".)

### What makes it different

Conventional job boards return keyword search results scattered across many sites, each with its own duplicated listings, requiring the user to poll each board separately. JobRadar instead aggregates across 17+ sources into one deduplicated feed with rich search and filtering (keyword, company, location, work mode, experience, source, recency, and sort). It also tracks the full application lifecycle on a kanban board with drag-and-drop. (Ref: Project Docs §1, §13 Saved page.)

---

## 2. Core User Journey

End-to-end flow from signup to application tracking, no technical jargon (Ref: Project Docs §1, "Core user journey"):

1. The user signs up (email + password or Google OAuth) and sets up their profile — skills, target roles, salary range, location, and remote preference.
2. JobRadar scrapes job postings from its sources every 30 minutes in the background.
3. Each new job is normalized and deduplicated before being added to the feed.
4. The user opens the job feed, searches and filters the listings, and views job details with an apply link to the source.
5. The user saves jobs of interest directly from the feed.
6. The user tracks every application on a kanban board, moving cards through Saved → Applied → Interview → Offer / Rejected.

---

## 3. System at a Glance

Arrows are labeled with what flows across them.

```
                                            +-----------------------------+
                                            |   External Job Sources      |
                                            |  17 standard sources +      |
                                            |  JSearch, e.g. RemoteOK,    |
                                            |  Indeed, HN Hiring,         |
                                            |  Wellfound, Greenhouse,     |
                                            |  Lever, Adzuna, ...         |
                                            +-----------------------------+
                                                       ^
                                                       | HTTPS scrape (httpx)
                                                       | every 30 min via APScheduler
                                                       |
+-----------+   HTTP (REST/JSON, JWT)    +------------------------------+
|           | -------------------------> |                              |
|  Browser  |                            |      FastAPI Backend         |
|  (client) | <------------------------- |   (async; routers/services)  |
|           |   HTTP responses (JSON)    |                              |
|           |                            |   - scrapers -> normalizer   |
|           |                            |   - deduplicator (SHA-256)   |
|           |                            |   - insert new / age out old |
|           |                            |                              |
+-----------+                            +------------------------------+
      ^                                     |
      |                                     | SQL
      | static assets (HTML/JS/CSS)         | (asyncpg)
      |                                     v
+-----------------------+        +-----------------+
|   React Frontend      |        |   PostgreSQL    |
|  (Vite build)         |        |  (jobs, users,  |
|  served to Browser    |        |   saved, etc)   |
+-----------------------+        +-----------------+
```

Flow summary:

- Browser ⇄ FastAPI: HTTP REST requests carrying JWT bearer tokens; JSON responses (Ref: Project Docs §6, §14).
- Browser ⇄ FastAPI: WebSocket endpoint `/ws/alerts/{user_id}` exists in the backend but is not active in the current version — no alert payloads are pushed (Ref: Project Docs §11).
- Browser ⇐ React Frontend: static Vite build served to the browser (Ref: Project Docs §18).
- FastAPI ⇄ PostgreSQL: async SQL over the asyncpg driver (Ref: Project Docs §2, §5).
- FastAPI → External Job Sources: scheduled scrape fetches via httpx, main pipeline every 30 minutes (plus JSearch every 12 hours) (Ref: Project Docs §7, §10).

---

## 4. Tech Stack Summary

(Ref: Project Docs §2.)

| Layer | Technology |
|---|---|
| Frontend framework | React 19 + Vite 8 |
| Frontend styling | Tailwind CSS v3 (no component library) |
| Frontend routing | React Router v7 |
| Frontend HTTP client | Axios (base URL + JWT interceptor) |
| Frontend charts | Recharts |
| Frontend drag-and-drop | @dnd-kit/core |
| Real-time (client) | Native browser WebSocket via `useWebSocket` hook |
| Backend framework | FastAPI (async throughout) |
| Backend runtime | Python 3.11+ |
| ORM | SQLAlchemy 2.x async (asyncpg driver) |
| DB migrations | Alembic (auto-generated revisions) |
| Database | PostgreSQL 15+ (ARRAY type for skills/roles) |
| Scheduler | APScheduler (AsyncIOScheduler, in FastAPI lifespan) |
| Scraping HTTP client | httpx (async, with timeouts) |
| HTML parsing | BeautifulSoup4 (lxml parser) |
| Auth | JWT HS256 + passlib (bcrypt); Google OAuth2 via Authlib |
| Email | Resend Python SDK (present in code but not active in the current version) |

---

## 5. Key Features

Written from the user's perspective (Ref: Project Docs §1, §6, §13):

- I create an account with email + password or Google sign-in, and set up a profile with my skills, target roles, salary range, location, and remote preference.
- I get one combined feed of jobs pulled from 17+ sources (RemoteOK, Indeed, HackerNews Who's Hiring, Wellfound, Greenhouse, Lever, Adzuna, and more), with duplicates removed.
- I search and filter the feed by keyword, company, location, work mode (remote/onsite), experience, source, posting recency, and sort order.
- I open a job's detail view and follow the apply link to the source.
- I save jobs directly from the feed.
- I track every application on a kanban board with drag-and-drop across Saved, Applied, Interview, Offer, and Rejected.
- I see a dashboard of stats and a trend chart.

---

## 6. What this system does NOT do (scope boundaries)

Explicit out-of-scope items to prevent scope creep. These are not in the spec and must not be built without a documented decision:

- No employer or recruiter side. There is no posting, applicant-management, or company dashboard — JobRadar is single-sided, for job seekers only (Ref: Project Docs §1, "Who it is for").
- No in-app application submission. The "Apply" action is an external link to the source URL; JobRadar never submits applications on the user's behalf (Ref: Project Docs §13 JobCard).
- No resume parsing, resume hosting, or resume builder. Profiles are entered manually as structured fields; no document upload is in scope (Ref: Project Docs §5 UserProfile, §13 Profile page).
- No payments, billing, subscriptions, or plan tiers. There is no monetization layer in the spec.
- No team, organization, or multi-user accounts. Every account is a single individual job seeker (Ref: Project Docs §5 User).
- No mobile or native apps. The only client is the React web app served via Vercel (Ref: Project Docs §2, §18).
- No external message queue or Redis. APScheduler runs in-process for the MVP — do not add a queue (Ref: Project Instructions, "Common mistakes to avoid").
- No AI match scoring, no weekly AI insights, and no active match alerts. These are not part of the current version. Some infrastructure (the `job_matches` table, the WebSocket + Resend alert service) remains in code but is not populated or triggered.

---

## 7. Repository Structure

Top-level map with a one-line description per folder (Ref: Project Docs §3):

```
jobradar/
├── CLAUDE.md        # Agent context and rules for Claude Code sessions
├── README.md        # Project readme
├── docs/            # Planning documents (this file lives here)
├── backend/         # FastAPI application, scrapers, pipeline, scheduler, tests
└── frontend/        # React + Vite single-page app
```

Backend internals (`backend/app/`):

| Folder | Purpose |
|---|---|
| `core/` | config (settings from `.env`), async database engine/session, security helpers (JWT, hashing) |
| `models/` | SQLAlchemy ORM models (User, UserProfile, Job, JobMatch, SavedJob, Alert) |
| `schemas/` | Pydantic v2 request/response schemas |
| `routers/` | Thin FastAPI HTTP handlers — delegate all logic to services |
| `services/` | All business logic: `scrapers/`, `normalizer`, `deduplicator`, `scheduler` (an `alerter` also exists but is not active in the current version) |
| `alembic/` | Database migration files |
| `tests/` | pytest suites and shared `conftest.py` fixtures |

Frontend internals (`frontend/src/`):

| Folder | Purpose |
|---|---|
| `pages/` | Full page components, one per route (Auth, Feed, Dashboard, Saved) |
| `components/` | Reusable UI pieces (JobCard, FilterBar, etc.; a `ScoreBadge` and `WeeklyInsights` also exist but are orphaned — no scores are produced and the insights endpoint is removed) |
| `hooks/` | Custom React hooks (useWebSocket, useJobs, useAuth) |
| `api/` | Axios functions per resource, all routed through `client.js` |
| `context/` | Global auth state (AuthContext) |

---

## 8. How to run locally

(Ref: Project Docs §3 "Running locally"; Project Instructions "How to run locally".)

```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                               # then fill in secrets
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

```bash
# Frontend (separate terminal)
cd frontend
npm install
cp .env.example .env                               # then fill in values
npm run dev
```

---

## 9. Key Contacts / Ownership

> Placeholder — fill in before handoff.

| Area | Owner |
|---|---|
| Backend owner | [name] |
| Frontend owner | [name] |
| Database / migrations | [name] |
| Scrapers / data pipeline | [name] |
| DevOps / deployment | [name] |
| Product owner | [name] |

---

*Ref: JOBRADAR_PROJECT_DOCS.md and CLAUDE_PROJECT_INSTRUCTIONS.md — single sources of truth.*

# JobRadar

## What it does

JobRadar scrapes job postings from 18 job sources every 30 minutes and deduplicates them into a single feed. It gives you a filtered, searchable job feed, job detail pages with apply links, the ability to save jobs, and an application tracker (a kanban board with saved / applied / interview / offer / rejected columns). Real-time in-app and email alert infrastructure exists in the codebase but is not active in the current version.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend framework | React 19 + Vite |
| Frontend styling | Tailwind CSS v3 |
| Frontend routing | React Router v7 |
| Frontend HTTP / realtime | Axios + native WebSocket |
| Charts / drag-drop | Recharts + @dnd-kit/core |
| Backend framework | FastAPI (async) |
| Runtime | Python 3.11+ |
| ORM | SQLAlchemy 2.x async (asyncpg) |
| Migrations | Alembic |
| Database | PostgreSQL 15+ |
| Scheduler | APScheduler (in-process) |
| Scraping | httpx + BeautifulSoup4 (lxml) |
| Auth | python-jose (JWT HS256) + passlib (bcrypt); Google OAuth2 |
| Email | Resend |
| Deploy | Railway (backend + Postgres), Vercel (frontend) |

## Local setup

**Backend**

```bash
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                               # then fill in secrets
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Run the backend tests with `pytest tests/ -v` (uses an in-memory SQLite DB; no live services).

**Frontend**

```bash
cd frontend
npm install
cp .env.example .env                               # then fill in values
npm run dev                                        # http://localhost:5173
```

## Environment variables

**Backend (`backend/.env`)**

| Variable | Description |
|---|---|
| `DATABASE_URL` | Async Postgres DSN (`postgresql+asyncpg://...`) |
| `SECRET_KEY` | JWT signing secret (HS256) |
| `ALGORITHM` | JWT algorithm (default `HS256`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token TTL in minutes (default 60) |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh-token TTL in days (default 30) |
| `GOOGLE_CLIENT_ID` | Google OAuth client id |
| `GOOGLE_CLIENT_SECRET` | Google OAuth client secret |
| `GOOGLE_REDIRECT_URI` | OAuth callback URL (`/auth/google/callback`) |
| `RESEND_API_KEY` | Resend API key (email alerts) |
| `FROM_EMAIL` | Sender address for alert emails |
| `FRONTEND_URL` | Allowed CORS origin / OAuth redirect target |
| `ENVIRONMENT` | `development` or `production` (surfaced at `/health`) |

Scraper source configuration (e.g. `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `ADZUNA_COUNTRIES`, `GREENHOUSE_COMPANIES`, `LEVER_COMPANIES`, `WORKDAY_TENANTS`, `SMARTRECRUITERS_COMPANIES`, `ASHBY_COMPANIES`, `JSEARCH_API_KEY`, `JSEARCH_QUERIES`, `JSEARCH_COUNTRY`, `JSEARCH_INTERVAL_HOURS`) also lives in `app/core/config.py` with sensible defaults.

**Frontend (`frontend/.env`)**

| Variable | Description |
|---|---|
| `VITE_API_BASE_URL` | Backend HTTP base URL (e.g. `http://localhost:8000`) |
| `VITE_WS_BASE_URL` | Backend WebSocket base URL (`ws://` dev, `wss://` prod) |
| `VITE_GOOGLE_CLIENT_ID` | Google OAuth client id (for the sign-in button) |

## Deploy

**Backend — Railway.** Deploy `backend/` from GitHub with a PostgreSQL add-on. Railway provides `DATABASE_URL` (ensure the `postgresql+asyncpg://` scheme); set all variables from `backend/.env.example` in the dashboard. `railway.toml` builds with `pip install -r requirements.txt && alembic upgrade head` so migrations run before the server starts, then launches `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.

**Frontend — Vercel.** Import the repo with root directory `frontend/`; Vercel auto-detects Vite (`vite build` → `dist/`). Set `VITE_API_BASE_URL` (the Railway origin), `VITE_WS_BASE_URL` (same host with `wss://`), and `VITE_GOOGLE_CLIENT_ID`. `vercel.json` rewrites all routes to `/index.html` so client-side routing works on deep links and refresh.

## Architecture

See [docs/ARCH.md](docs/ARCH.md) for the full architecture (layering, request lifecycle, async strategy, background pipeline, real-time, security, and ADRs).

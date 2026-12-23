# JobRadar — API Contracts (API-CONTRACTS.md)

> The most critical document: every FastAPI route, Pydantic schema, and frontend Axios call is generated from here. Nothing is invented during coding.
>
> **Source of truth:** `JOBRADAR_PROJECT_DOCS.md` §6 (routes/shapes), §11 (WebSocket), §16 (errors), §4 (env), and `docs/DATA-MODEL.md` (field names/types).

---

## ⚠️ Divergence notice — read before using this document

This document applies a **standard response envelope** (`{ success, data, message, meta }`) and a set of **`SCREAMING_SNAKE_CASE` error codes** to every HTTP endpoint. **These are a new API-contract-layer decision and they supersede two things in the source spec:**

1. **Raw response shapes in §6.** The spec returns un-enveloped bodies (e.g. `POST /auth/register` → `{ access_token, refresh_token, token_type, user }`). Here, that body becomes the **`data`** object inside the envelope. **All inner field names are preserved exactly** from §6 / DATA-MODEL.md — only the wrapper is added.
2. **Error format in §16.** The spec's global handler returns `{ "detail": "..." }`. This contract replaces that with `{ "success": false, "error": { code, message, field } }`. The global exception handler and all routers must emit the envelope form.

Two endpoint-specific tensions are flagged inline where they occur:
- **`GET /saved`** is a *grouped* object in §6 (five status buckets), not a flat list. It is therefore **not flat-paginated** despite §6-pagination listing it; the kanban board needs all cards. See its contract and §6 of this doc.
- **`GET /alerts`** carries `unread_count`, which is not a pagination field; it is surfaced inside `meta`. See its contract.

WebSocket frames (§11) are a **separate protocol** and are **not** enveloped — they use the spec's `new_match` shape verbatim. **NOTE:** in the current version nothing generates `new_match` frames (AI match scoring was removed), so this channel is effectively idle.

Everything below honors §6/§11/DATA-MODEL field names exactly; only the envelope and error codes are additive.

---

## 1. API Overview

| Aspect | Value |
|---|---|
| Base URL — development | `http://localhost:8000` |
| Base URL — production | The Railway backend HTTPS origin (e.g. `https://<app>.up.railway.app`); injected to the frontend as `VITE_API_BASE_URL` |
| WebSocket base — dev / prod | `ws://localhost:8000` / `wss://<app>.up.railway.app`; injected as `VITE_WS_BASE_URL` |
| Versioning | **None for MVP** — routes are mounted under their router name only (`/auth`, `/profile`, `/jobs`, `/saved`, `/alerts`, `/health`). No `/v1` prefix. *(An `/ai` router is included but is intentionally empty — see the removed-endpoints note in §4.)* |
| Authentication | `Authorization: Bearer <access_token>` on all protected routes (everything except `/auth/*` and `/health`) |
| Content-Type | `application/json` for all request and response bodies |
| Datetime format | ISO 8601 UTC with `Z`, e.g. `2026-06-15T08:30:00Z` |
| UUID format | lowercase hyphenated, e.g. `a1b2c3d4-e5f6-7890-abcd-ef1234567890` |

---

## 2. Standard Response Envelope

All HTTP endpoints return one of these three shapes. No exceptions (WebSocket frames excluded — see §5).

**Success — single object**
```json
{
  "success": true,
  "data": { },
  "message": "Human readable success message"
}
```

**Success — list with pagination**
```json
{
  "success": true,
  "data": [ ],
  "message": "Human readable success message",
  "meta": { "total": 142, "page": 1, "page_size": 20, "total_pages": 8 }
}
```

**Error**
```json
{
  "success": false,
  "error": { "code": "SCREAMING_SNAKE_CASE_CODE", "message": "Human readable message", "field": "field_name or null" }
}
```

### Three concrete examples per envelope type

**Single-object success (1) — login**
```json
{
  "success": true,
  "data": {
    "access_token": "eyJhbGciOiJIUzI1Ni, ...",
    "refresh_token": "eyJhbGciOiJIUzI1Ni, ...",
    "token_type": "bearer",
    "user": { "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890", "email": "ravi@example.com", "name": "Ravi Kumar", "avatar_url": null, "alert_threshold": 80, "email_alerts": true, "is_active": true, "created_at": "2026-06-01T09:00:00Z" }
  },
  "message": "Login successful."
}
```

**Single-object success (2) — save job**
```json
{
  "success": true,
  "data": { "saved_job_id": "f3a1c2d4-1111-2222-3333-444455556666", "status": "saved" },
  "message": "Job saved"
}
```

**Single-object success (3) — health**
```json
{ "success": true, "data": { "status": "ok", "environment": "development" }, "message": "Service healthy" }
```

**List success (1) — job feed**
```json
{
  "success": true,
  "data": [
    { "id": "11111111-1111-1111-1111-111111111111", "title": "Senior Backend Engineer", "company": "Stripe", "source": "remoteok" }
  ],
  "message": "Job feed retrieved",
  "meta": { "total": 142, "page": 1, "page_size": 20, "total_pages": 8 }
}
```

**List success (2) — alerts (note `unread_count` in meta)**
```json
{
  "success": true,
  "data": [
    { "id": "aaaa1111-2222-3333-4444-555566667777", "score": 88, "sent_via": "both", "is_read": false }
  ],
  "message": "Alerts retrieved",
  "meta": { "total": 37, "page": 1, "page_size": 20, "total_pages": 2, "unread_count": 3 }
}
```

**List success (3) — empty feed**
```json
{
  "success": true,
  "data": [],
  "message": "No jobs match your filters yet",
  "meta": { "total": 0, "page": 1, "page_size": 20, "total_pages": 0 }
}
```

**Error (1) — duplicate email**
```json
{ "success": false, "error": { "code": "EMAIL_ALREADY_EXISTS", "message": "An account with this email already exists", "field": "email" } }
```

**Error (2) — invalid/missing token (401)**
```json
{ "success": false, "error": { "code": "UNAUTHORIZED", "message": "Invalid or missing credentials", "field": null } }
```

**Error (3) — validation**
```json
{ "success": false, "error": { "code": "VALIDATION_ERROR", "message": "alert_threshold must be between 50 and 100", "field": "alert_threshold" } }
```

---

## 3. Standard Error Codes

| Code | HTTP Status | When Used |
|---|---|---|
| `UNAUTHORIZED` | 401 | Missing/invalid credentials, bad password/unknown email, invalid or expired bearer/refresh token, or inactive account |
| `NOT_FOUND` | 404 | Target resource does not exist (job, saved job) |
| `VALIDATION_ERROR` | 422 | Request body/query fails validation; `field` names the offending field |
| `EMAIL_ALREADY_EXISTS` | 409 | Registration with an email already in `users` |
| `JOB_ALREADY_SAVED` | 409 | `POST /jobs/{job_id}/save` when a `SavedJob` already exists for `(user, job)` |
| `INTERNAL_ERROR` | 500 | Any unhandled server error (global exception handler) |

**Note:** the current API raises exactly the codes above. There is no separate `TOKEN_EXPIRED` code — expired/invalid access and refresh tokens both return **401 `UNAUTHORIZED`**. `FORBIDDEN`, `PROFILE_INCOMPLETE`, `ALERT_ALREADY_EXISTS`, `RATE_LIMIT_EXCEEDED`, and `SCRAPE_UNAVAILABLE` are **not implemented** in the current version and have been removed (there is no rate limiting / slowapi, and AI scoring was removed). `INTERNAL_ERROR` (500) is an implicit possible response on every endpoint and is not repeated in each table.

---

## 4. Endpoint Contracts

> Reminder: every `data` block preserves §6 / DATA-MODEL field names exactly; only the envelope is added.

---

### POST /auth/register
**Auth required:** No
**Description:** Register a new user with email and password and return JWT tokens.

**Request**
- Body:

| Field | Type | Required | Validation |
|---|---|---|---|
| `email` | str | Yes | Valid email format; unique |
| `name` | str | Yes | Non-empty |
| `password` | str | Yes | Min length per policy (e.g. ≥ 8) |

```json
{ "email": "ravi@example.com", "name": "Ravi Kumar", "password": "securepass123" }
```

**Response — 201**
```json
{
  "success": true,
  "data": {
    "access_token": "eyJhbGciOiJIUzI1Ni...",
    "refresh_token": "eyJhbGciOiJIUzI1Ni...",
    "token_type": "bearer",
    "user": { "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890", "email": "ravi@example.com", "name": "Ravi Kumar", "avatar_url": null, "alert_threshold": 80, "email_alerts": true, "is_active": true, "created_at": "2026-06-01T09:00:00Z" }
  },
  "message": "Account created successfully."
}
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 409 | `EMAIL_ALREADY_EXISTS` | Email already registered |
| 422 | `VALIDATION_ERROR` | Missing/invalid field |

---

### POST /auth/login
**Auth required:** No
**Description:** Authenticate with email and password and return JWT tokens.

**Request**
- Body:

| Field | Type | Required | Validation |
|---|---|---|---|
| `email` | str | Yes | Valid email format |
| `password` | str | Yes | Non-empty |

```json
{ "email": "ravi@example.com", "password": "securepass123" }
```

**Response — 200**
```json
{
  "success": true,
  "data": {
    "access_token": "eyJhbGciOiJIUzI1Ni...",
    "refresh_token": "eyJhbGciOiJIUzI1Ni...",
    "token_type": "bearer",
    "user": { "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890", "email": "ravi@example.com", "name": "Ravi Kumar", "avatar_url": null, "alert_threshold": 80, "email_alerts": true, "is_active": true, "created_at": "2026-06-01T09:00:00Z" }
  },
  "message": "Login successful."
}
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | Wrong password or unknown email |
| 422 | `VALIDATION_ERROR` | Missing/invalid field |

---

### GET /auth/google
**Auth required:** No
**Description:** Redirect the browser to the Google OAuth consent screen.

**Request**
- No query params, path params, or body.

**Response — 302**
Redirect to Google's consent URL. No JSON body (browser redirect). On success Google redirects back to `GET /auth/google/callback`.

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 500 | `INTERNAL_ERROR` | OAuth client misconfiguration |

---

### GET /auth/google/callback
**Auth required:** No
**Description:** Handle the Google OAuth callback, create or fetch the user, and redirect to the frontend with tokens.

**Request**
- Query params:

| Name | Type | Required | Default | Description |
|---|---|---|---|---|
| `code` | str | Yes | — | Authorization code from Google |
| `state` | str | No | — | OAuth state (if used) |

**Response — 302**
Redirect to `{FRONTEND_URL}/auth/callback?token=<access>&refresh=<refresh>`. No JSON body. (The token payload corresponds to the same `data` shape as register/login once the frontend stores it.)

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | Invalid/expired authorization code |

---

### POST /auth/refresh
**Auth required:** No (uses the refresh token in the body, not the access bearer)
**Description:** Exchange a valid refresh token for a new access token.

**Request**
- Body:

| Field | Type | Required | Validation |
|---|---|---|---|
| `refresh_token` | str | Yes | Valid, unexpired refresh JWT |

```json
{ "refresh_token": "eyJhbGciOiJIUzI1Ni..." }
```

**Response — 200**
```json
{
  "success": true,
  "data": { "access_token": "eyJhbGciOiJIUzI1Ni...", "token_type": "bearer" },
  "message": "Token refreshed"
}
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | Refresh token invalid, malformed, or expired (or user not found) |
| 422 | `VALIDATION_ERROR` | Missing `refresh_token` |

---

### GET /profile
**Auth required:** Yes
**Description:** Return the current user's account settings and profile (profile fields `null` if no profile exists).

**Request**
- No params or body.

**Response — 200**
```json
{
  "success": true,
  "data": {
    "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "email": "ravi@example.com",
    "name": "Ravi Kumar",
    "avatar_url": null,
    "alert_threshold": 80,
    "email_alerts": true,
    "is_active": true,
    "created_at": "2026-06-01T09:00:00Z",
    "profile": {
      "id": "c1d2e3f4-a5b6-7890-abcd-ef1234567890",
      "user_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "skills": ["Python", "FastAPI", "React"],
      "target_roles": ["Backend Engineer"],
      "salary_min": 60000,
      "salary_max": 120000,
      "location": "Pune, India",
      "remote_ok": true,
      "experience_years": 3,
      "bio": "Backend dev building async APIs.",
      "is_complete": true,
      "updated_at": "2026-06-12T09:15:00Z"
    }
  },
  "message": "Profile retrieved successfully."
}
```
When no profile exists, `"profile"` is `null`.

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | No/invalid/expired token |

---

### PUT /profile
**Auth required:** Yes
**Description:** Create or update the profile and account settings; sets `is_complete=true` when `skills` and `target_roles` are both non-empty. *(No background rescore is triggered — AI match scoring was removed in the current version.)*

**Request**
- Body (all fields optional on update):

| Field | Type | Required | Validation |
|---|---|---|---|
| `name` | str | No | Non-empty if present |
| `alert_threshold` | int | No | 50–100 |
| `email_alerts` | bool | No | — |
| `profile.skills` | list[str] | No | — |
| `profile.target_roles` | list[str] | No | — |
| `profile.salary_min` | int \| null | No | — |
| `profile.salary_max` | int \| null | No | — |
| `profile.location` | str \| null | No | — |
| `profile.remote_ok` | bool | No | — |
| `profile.experience_years` | int \| null | No | — |
| `profile.bio` | str \| null | No | — |

```json
{
  "name": "Ravi Kumar",
  "alert_threshold": 75,
  "email_alerts": true,
  "profile": {
    "skills": ["Python", "FastAPI", "React", "PostgreSQL"],
    "target_roles": ["Backend Engineer", "Full Stack Developer"],
    "salary_min": 80000, "salary_max": 140000,
    "location": "Pune, India", "remote_ok": true,
    "experience_years": 4, "bio": "Backend dev with 4 years in Python."
  }
}
```

**Response — 200** (same `data` shape as `GET /profile`)
```json
{
  "success": true,
  "data": {
    "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "email": "ravi@example.com",
    "name": "Ravi Kumar",
    "avatar_url": null,
    "alert_threshold": 75,
    "email_alerts": true,
    "is_active": true,
    "created_at": "2026-06-01T09:00:00Z",
    "profile": {
      "id": "c1d2e3f4-a5b6-7890-abcd-ef1234567890",
      "user_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "skills": ["Python", "FastAPI", "React", "PostgreSQL"],
      "target_roles": ["Backend Engineer", "Full Stack Developer"],
      "salary_min": 80000, "salary_max": 140000,
      "location": "Pune, India", "remote_ok": true,
      "experience_years": 4, "bio": "Backend dev with 4 years in Python.",
      "is_complete": true,
      "updated_at": "2026-06-13T11:30:00Z"
    }
  },
  "message": "Profile updated successfully."
}
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | No/invalid/expired token |
| 422 | `VALIDATION_ERROR` | e.g. `alert_threshold` outside 50–100 (`field: "alert_threshold"`) |

---

### GET /jobs
**Auth required:** Yes
**Description:** Return a paginated feed of active jobs. Only `is_active` jobs whose `posted_at` falls within a hard 60-day recency window (or has an unknown `posted_at`) are returned. *(There is no per-user match scoring in the current version, so responses carry no `match` object.)*

**Request**
- Query params:

| Name | Type | Required | Default | Description |
|---|---|---|---|---|
| `q` | str | No | — | Keyword search over title, company, location, description |
| `company` | str | No | — | Filter by company name (substring) |
| `location` | str | No | — | Filter by location / city (substring) |
| `remote_only` | bool | No | false | **Deprecated** — use `work_mode=remote`. Only `is_remote=true` jobs |
| `work_mode` | str | No | `any` | `any` \| `remote` \| `onsite` |
| `exp_min` | int | No | — | Min years of experience the job requires (≥ 0) |
| `exp_max` | int | No | — | Max years of experience the job requires (≥ 0) |
| `sources` | str (comma-sep) | No | all | Comma-separated source filter |
| `posted_within_days` | int | No | 0 | 0 = no extra recency filter; a 60-day cap always applies |
| `sort_by` | str | No | `posted_at` | `posted_at` or `scraped_at` (descending) |
| `page` | int | No | 1 | Page number (≥ 1) |
| `page_size` | int | No | 20 | Page size (1–50) |

**Response — 200**
```json
{
  "success": true,
  "data": [
    {
      "id": "11111111-1111-1111-1111-111111111111",
      "title": "Senior Backend Engineer",
      "company": "Stripe",
      "location": "Remote",
      "url": "https://remoteok.com/jobs/stripe-senior-backend",
      "source": "remoteok",
      "is_remote": true,
      "min_experience_years": 5,
      "salary_range": "$130k–$180k",
      "tags": ["python", "fastapi", "postgresql"],
      "posted_at": "2026-06-11T10:00:00Z",
      "scraped_at": "2026-06-11T12:00:00Z",
      "is_saved": false
    }
  ],
  "message": "Job feed retrieved",
  "meta": { "total": 142, "page": 1, "page_size": 20, "total_pages": 8 }
}
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | No/invalid/expired token |
| 422 | `VALIDATION_ERROR` | Bad query param (e.g. `page_size` above 50, negative `exp_min`) |

---

### GET /jobs/sources
**Auth required:** Yes
**Description:** Return the distinct sources of active jobs with a count for each — drives the source filter UI.

**Request**
- No params or body.

**Response — 200**
```json
{
  "success": true,
  "data": [
    { "source": "remoteok", "count": 84 },
    { "source": "himalayas", "count": 41 }
  ],
  "message": "Sources retrieved"
}
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | No/invalid/expired token |

---

### GET /jobs/{job_id}
**Auth required:** Yes
**Description:** Return one job with its full description. *(No per-user match object is included — scoring was removed.)*

**Request**
- Path params:

| Name | Type | Description |
|---|---|---|
| `job_id` | UUID | Job id |

**Response — 200**
```json
{
  "success": true,
  "data": {
    "id": "11111111-1111-1111-1111-111111111111",
    "title": "Senior Backend Engineer",
    "company": "Stripe",
    "location": "Remote",
    "description": "We're hiring a senior backend engineer to build async Python services with FastAPI and PostgreSQL...",
    "url": "https://remoteok.com/jobs/stripe-senior-backend",
    "source": "remoteok",
    "is_remote": true,
    "min_experience_years": 5,
    "salary_range": "$130k–$180k",
    "tags": ["python", "fastapi", "postgresql"],
    "posted_at": "2026-06-11T10:00:00Z",
    "scraped_at": "2026-06-11T12:00:00Z",
    "is_saved": false
  },
  "message": "Job retrieved"
}
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | No/invalid/expired token |
| 404 | `NOT_FOUND` | No job with this `job_id` |

---

### POST /jobs/{job_id}/save
**Auth required:** Yes
**Description:** Save a job for the current user, creating a `SavedJob` with `status="saved"`.

**Request**
- Path params:

| Name | Type | Description |
|---|---|---|
| `job_id` | UUID | Job id to save |
- No body.

**Response — 201**
```json
{
  "success": true,
  "data": { "saved_job_id": "f3a1c2d4-1111-2222-3333-444455556666", "job_id": "11111111-1111-1111-1111-111111111111", "status": "saved" },
  "message": "Job saved successfully."
}
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | No/invalid/expired token |
| 404 | `NOT_FOUND` | No job with this `job_id` |
| 409 | `JOB_ALREADY_SAVED` | A `SavedJob` already exists for `(user, job)` |

---

### GET /saved
**Auth required:** Yes
**Description:** Return all of the current user's saved jobs grouped into the five kanban statuses.

> **Pagination note (flagged divergence):** §6 returns a *grouped* object, and the kanban board needs every card at once, so this endpoint is **not flat-paginated** even though §6-pagination listed it. The envelope's `data` is therefore the grouped object (a single object, not a flat array) and **no `meta` block is returned**. If pagination is ever required, it should be applied per-column (e.g. `?status=applied&page=2`), which is a future change, not the current contract.

**Request**
- No params or body.

**Response — 200**
```json
{
  "success": true,
  "data": {
    "saved": [
      {
        "id": "f3a1c2d4-1111-2222-3333-444455556666",
        "job_id": "11111111-1111-1111-1111-111111111111",
        "status": "saved",
        "notes": null,
        "saved_at": "2026-06-12T09:15:00Z",
        "updated_at": "2026-06-12T09:15:00Z",
        "job": {
          "id": "11111111-1111-1111-1111-111111111111",
          "title": "Senior Backend Engineer",
          "company": "Stripe",
          "location": "Remote",
          "url": "https://remoteok.com/jobs/stripe-senior-backend",
          "source": "remoteok",
          "is_remote": true,
          "salary_range": "$130k–$180k",
          "tags": ["python", "fastapi"],
          "posted_at": "2026-06-11T10:00:00Z",
          "scraped_at": "2026-06-11T12:00:00Z",
          "is_saved": true
        }
      }
    ],
    "applied": [
      {
        "id": "a7b8c9d0-2222-3333-4444-555566667777",
        "job_id": "22222222-2222-2222-2222-222222222222",
        "status": "applied",
        "notes": "Applied via LinkedIn Easy Apply",
        "saved_at": "2026-06-10T14:00:00Z",
        "updated_at": "2026-06-13T11:30:00Z",
        "job": {
          "id": "22222222-2222-2222-2222-222222222222",
          "title": "Full Stack Developer",
          "company": "Linear",
          "location": "Remote",
          "url": "https://wellfound.com/jobs/linear-fullstack",
          "source": "wellfound",
          "is_remote": true,
          "salary_range": null,
          "tags": [],
          "posted_at": "2026-06-09T08:00:00Z",
          "scraped_at": "2026-06-09T10:00:00Z",
          "is_saved": true
        }
      }
    ],
    "interview": [],
    "offer": [],
    "rejected": []
  },
  "message": "Saved jobs retrieved."
}
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | No/invalid/expired token |

---

### PUT /saved/{saved_job_id}/status
**Auth required:** Yes
**Description:** Update the kanban status (and optionally the notes) of a saved job.

**Request**
- Path params:

| Name | Type | Description |
|---|---|---|
| `saved_job_id` | UUID | Saved-job id |
- Body:

| Field | Type | Required | Validation |
|---|---|---|---|
| `status` | str | Yes | One of `saved`, `applied`, `interview`, `offer`, `rejected` |
| `notes` | str \| null | No | Free text |

```json
{ "status": "applied", "notes": "Applied via LinkedIn Easy Apply" }
```

**Response — 200** (the full updated saved-job object, same shape as items in `GET /saved`)
```json
{
  "success": true,
  "data": {
    "id": "a7b8c9d0-2222-3333-4444-555566667777",
    "job_id": "22222222-2222-2222-2222-222222222222",
    "status": "applied",
    "notes": "Applied via LinkedIn Easy Apply",
    "saved_at": "2026-06-10T14:00:00Z",
    "updated_at": "2026-06-13T11:30:00Z",
    "job": {
      "id": "22222222-2222-2222-2222-222222222222",
      "title": "Full Stack Developer",
      "company": "Linear",
      "location": "Remote",
      "url": "https://wellfound.com/jobs/linear-fullstack",
      "source": "wellfound",
      "is_remote": true,
      "salary_range": null,
      "tags": [],
      "posted_at": "2026-06-09T08:00:00Z",
      "scraped_at": "2026-06-09T10:00:00Z",
      "is_saved": true
    }
  },
  "message": "Status updated"
}
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | No/invalid/expired token |
| 404 | `NOT_FOUND` | No saved job with this id for this user |
| 422 | `VALIDATION_ERROR` | `status` not in the allowed set (`field: "status"`) |

---

### DELETE /saved/{saved_job_id}
**Auth required:** Yes
**Description:** Remove a job from the current user's saved list.

**Request**
- Path params:

| Name | Type | Description |
|---|---|---|
| `saved_job_id` | UUID | Saved-job id |
- No body.

**Response — 200**
```json
{ "success": true, "data": null, "message": "Job removed from saved list." }
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | No/invalid/expired token |
| 404 | `NOT_FOUND` | No saved job with this id for this user |

---

### GET /alerts
**Auth required:** Yes
**Description:** Return the current user's alerts, newest first, with the unread count. *(In the current version nothing generates match alerts — scoring was removed — so this list is typically empty.)*

> **`unread_count` note:** it is not a pagination field, so it is surfaced inside `meta` alongside the pagination fields. §6 describes "last 50, newest first"; with pagination, the client pages through the user's alerts (newest first).

**Request**
- Query params:

| Name | Type | Required | Default | Description |
|---|---|---|---|---|
| `page` | int | No | 1 | Page number (≥ 1) |
| `page_size` | int | No | 20 | Page size (max 50) |

**Response — 200**
```json
{
  "success": true,
  "data": [
    {
      "id": "aaaa1111-2222-3333-4444-555566667777",
      "job": { "id": "11111111-1111-1111-1111-111111111111", "title": "Senior Backend Engineer", "company": "Stripe", "url": "https://remoteok.com/jobs/stripe-senior-backend", "location": "Remote" },
      "score": 88,
      "sent_via": "both",
      "is_read": false,
      "sent_at": "2026-06-14T07:45:00Z"
    }
  ],
  "message": "Alerts retrieved",
  "meta": { "total": 37, "page": 1, "page_size": 20, "total_pages": 2, "unread_count": 3 }
}
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | No/invalid/expired token |

---

### POST /alerts/mark-read
**Auth required:** Yes
**Description:** Mark a set of alerts (or all of the user's alerts) as read.

**Request**
- Body (exactly one of the two forms):

| Field | Type | Required | Validation |
|---|---|---|---|
| `alert_ids` | list[UUID] | Conditional | Provide this **or** `all` |
| `all` | bool | Conditional | `true` to mark all read |

```json
{ "alert_ids": ["aaaa1111-2222-3333-4444-555566667777", "bbbb2222-3333-4444-5555-666677778888"] }
```
or
```json
{ "all": true }
```

**Response — 200**
```json
{ "success": true, "data": null, "message": "Alerts marked as read." }
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | No/invalid/expired token |
| 422 | `VALIDATION_ERROR` | Neither `alert_ids` nor `all` provided |

---

### WebSocket /ws/alerts/{user_id}
**Auth required:** Yes (validated by `user_id`; see §5)
**Description:** Persistent channel over which the server pushes `new_match` alert frames. **Frames are NOT enveloped** — they use the §11 shape verbatim. Full protocol in §5 of this doc. **NOTE:** in the current version nothing generates `new_match` frames (match scoring was removed), so this channel is effectively idle — it connects, holds the socket open, and closes with **4001** for an unknown `user_id`.

**Request**
- Path params:

| Name | Type | Description |
|---|---|---|
| `user_id` | UUID | The connecting user's id |

**Server frame (example)**
```json
{
  "type": "new_match",
  "alert_id": "aaaa1111-2222-3333-4444-555566667777",
  "job": {
    "id": "11111111-1111-1111-1111-111111111111",
    "title": "Senior Backend Engineer",
    "company": "Stripe",
    "location": "Remote",
    "url": "https://remoteok.com/jobs/stripe-senior-backend",
    "source": "remoteok"
  },
  "score": 91,
  "reasons": ["Matches Python + FastAPI", "Remote role", "Salary in range"]
}
```

**Close codes**
| Code | When |
|---|---|
| 4001 | No user exists for `user_id` (connection refused) |

---

### GET /ai/weekly-insights — Removed (not available in the current version)

> **Removed.** The AI weekly-insights endpoint (and all other `/ai/*` endpoints) no longer exists. The `/ai` router is intentionally empty: there is **no Anthropic/Claude integration** and **no rate limiting (no slowapi)** in the current version. Calling any `/ai/*` path returns **404**. This section is retained only as a record of what was removed.

---

### GET /health
**Auth required:** No
**Description:** Liveness/health probe.

**Request**
- No params or body.

**Response — 200**
```json
{ "success": true, "data": { "status": "ok", "environment": "development" }, "message": "Service healthy" }
```

**Error Responses**
| Status | Error Code | When |
|---|---|---|
| 500 | `INTERNAL_ERROR` | Service unhealthy |

---

## 5. WebSocket Protocol

**Connection URL.** `${VITE_WS_BASE_URL}/ws/alerts/{user_id}` — `ws://localhost:8000/ws/alerts/{user_id}` in dev, `wss://…` in prod (Ref: §11).

**Auth mechanism.** The endpoint validates the connection by resolving `user_id` against `users` (`db.get(User, user_id)`). If no such user exists, the server closes the socket with code **4001**. (Browsers cannot set an `Authorization` header on a WebSocket handshake, so the user id in the path is the connection key; the id originates from the authenticated session that opened the socket.) (Ref: §11 endpoint.)

**Server → client messages.** One message type is defined:

> **NOTE — inactive in the current version.** Match scoring was removed, so no code path currently generates `new_match` frames; the shape below is retained for reference and forward compatibility only.

`new_match` (would be sent when a created match meets the user's `alert_threshold`):
```json
{
  "type": "new_match",
  "alert_id": "<uuid>",
  "job": { "id": "<uuid>", "title": "<str>", "company": "<str>", "location": "<str|null>", "url": "<str>", "source": "<indeed|remoteok|hn_hiring|wellfound>" },
  "score": "<int 0–100>",
  "reasons": ["<str>", "..."]
}
```
Field-by-field: `type` is the discriminator (`"new_match"`); `alert_id` = `alerts.id`; `job` is a subset of `jobs` columns (`id, title, company, location, url, source`); `score` = the match score; `reasons` = `job_matches.reasons` (Ref: §11 payload).

**Client → server messages.** The client sends keep-alive text frames (ping). The server's loop `await websocket.receive_text()` consumes them purely to hold the connection open; their content is ignored (Ref: §11 endpoint). No other client message types exist.

**Reconnection behavior.** On `onclose`, the client's `useWebSocket` hook reconnects after ~5 seconds (Ref: §11 frontend hook). Transient network drops therefore self-heal without user action.

**On server restart.** The `ConnectionManager` holds connections in an in-memory dict (single instance), so a restart drops all sockets. Clients detect the close and reconnect on the 5-second timer. No alerts are lost permanently: every alert is also persisted as an `Alert` row, and `GET /alerts` backfills unread alerts on reconnect (Ref: §11; ARCH.md §7).

---

## 6. Pagination Contract

**Standard query params** (applied to flat-list endpoints):

| Name | Type | Default | Max | Description |
|---|---|---|---|---|
| `page` | int | 1 | — | 1-based page number |
| `page_size` | int | 20 | 50 | Items per page; requests above 50 are capped at 50 |

**Standard `meta` shape:**
```json
{ "total": 142, "page": 1, "page_size": 20, "total_pages": 8 }
```
`total_pages = ceil(total / page_size)` (computed; `0` when `total` is `0`).

**Applied to:**
- **`GET /jobs`** — fully paginated; `data` is the job array, `meta` as above.
- **`GET /alerts`** — fully paginated; `meta` carries the standard fields **plus** `unread_count` (a computed extra, not part of pagination math).
- **`GET /saved`** — **not flat-paginated.** §6 defines it as a grouped object and the kanban needs all cards; `data` is the grouped object and no `meta` is returned. (Flagged in §4 and the divergence notice.) If pagination is required later, it applies per status column via a `status` + `page` query, which is a future contract change.

---

## 7. Field Name Consistency Audit

Cross-reference of every field that appears in a response **`data`** payload against DATA-MODEL.md column names. Envelope/protocol fields and computed/derived values are categorized separately (they are intentionally not columns).

### 7.1 Response data fields that map to DATA-MODEL columns — all consistent

| Response field (path) | Maps to DATA-MODEL column | Status |
|---|---|---|
| `user.id` / `data.id` (profile) | `users.id` | ✅ |
| `user.email` / `data.email` | `users.email` | ✅ |
| `user.name` / `data.name` | `users.name` | ✅ |
| `user.avatar_url` / `data.avatar_url` | `users.avatar_url` | ✅ |
| `data.alert_threshold` | `users.alert_threshold` | ✅ |
| `data.email_alerts` | `users.email_alerts` | ✅ |
| `user.is_active` / `data.is_active` | `users.is_active` | ✅ |
| `user.created_at` / `data.created_at` | `users.created_at` | ✅ |
| `profile.id` | `user_profiles.id` | ✅ |
| `profile.user_id` | `user_profiles.user_id` | ✅ |
| `profile.skills` | `user_profiles.skills` | ✅ |
| `profile.target_roles` | `user_profiles.target_roles` | ✅ |
| `profile.salary_min` | `user_profiles.salary_min` | ✅ |
| `profile.salary_max` | `user_profiles.salary_max` | ✅ |
| `profile.location` | `user_profiles.location` | ✅ |
| `profile.remote_ok` | `user_profiles.remote_ok` | ✅ |
| `profile.experience_years` | `user_profiles.experience_years` | ✅ |
| `profile.bio` | `user_profiles.bio` | ✅ |
| `profile.is_complete` | `user_profiles.is_complete` | ✅ |
| `profile.updated_at` | `user_profiles.updated_at` | ✅ |
| job `id` | `jobs.id` | ✅ |
| job `title` | `jobs.title` | ✅ |
| job `company` | `jobs.company` | ✅ |
| job `location` | `jobs.location` | ✅ |
| job `description` (detail) | `jobs.description` | ✅ |
| job `url` | `jobs.url` | ✅ |
| job `source` | `jobs.source` | ✅ |
| job `is_remote` | `jobs.is_remote` | ✅ |
| job `min_experience_years` | `jobs.min_experience_years` | ✅ |
| job `salary_range` | `jobs.salary_range` | ✅ |
| job `tags` | `jobs.tags` | ✅ |
| job `posted_at` | `jobs.posted_at` | ✅ |
| job `scraped_at` | `jobs.scraped_at` | ✅ |
| saved `id` (`saved_job_id`) | `saved_jobs.id` | ✅ |
| saved `job_id` | `saved_jobs.job_id` | ✅ |
| saved `status` | `saved_jobs.status` | ✅ |
| saved `notes` | `saved_jobs.notes` | ✅ |
| saved `saved_at` | `saved_jobs.saved_at` | ✅ |
| saved `updated_at` | `saved_jobs.updated_at` | ✅ |
| alert `id` | `alerts.id` | ✅ |
| alert `score` | `alerts.score` | ✅ |
| alert `sent_via` | `alerts.sent_via` | ✅ |
| alert `is_read` | `alerts.is_read` | ✅ |
| alert `sent_at` | `alerts.sent_at` | ✅ |
| WS `alert_id` | `alerts.id` | ✅ (frame type inactive — see §5) |
| WS `score` / `reasons` | `job_matches.score` / `.reasons` | ✅ (frame type inactive — see §5) |

### 7.2 Documented aliases (response name ≠ column name, intentional — not mismatches)

| Response field | Underlying column | Note |
|---|---|---|
| `saved_job_id` (save response + `{saved_job_id}` path param) | `saved_jobs.id` | Renamed to `saved_job_id` only in the `POST /jobs/{job_id}/save` response and in path params; `GET /saved` and `PUT /saved/.../status` return the raw `id` field |
| `job_id` (save response) | `jobs.id` (FK on `saved_jobs.job_id`) | The saved job's referenced job id |

### 7.3 Envelope / protocol / computed fields (intentionally NOT columns — not mismatches)

| Field | Category | Why not a column |
|---|---|---|
| `success`, `message` | Envelope | Wrapper metadata |
| `data`, `meta`, `error` | Envelope | Wrapper containers |
| `error.code`, `error.message`, `error.field` | Envelope | Error descriptor |
| `meta.total`, `meta.page`, `meta.page_size`, `meta.total_pages` | Pagination | Computed at query time |
| `meta.unread_count` (alerts) | Computed | `COUNT(alerts WHERE is_read=false)` |
| `access_token`, `refresh_token`, `token_type`, `user` | Auth runtime | JWTs minted at runtime, never stored; `user` is the serialized `users` row |
| `is_saved` | Derived | Existence of a `SavedJob` for `(user, job)` |
| `profile` (nested object) | Serialized relation | The `user_profiles` row nested under the user |
| `job` (full object in saved; subset in alerts/WS) | Serialized relation/subset | The serialized `jobs` row (full `JobReadSchema` under saved; a `{id,title,company,url,location}` projection under alerts, `{id,title,company,location,url,source}` under WS) |
| `count` (`/jobs/sources`) | Aggregate | `COUNT(jobs)` grouped by `source` |
| `status`, `environment` (health) | Operational | Liveness info, not a column |
| WS `type` | Protocol | Message discriminator (frame type inactive — see §5) |

### 7.4 Result

**Zero mismatches.** Every response `data` field that is meant to map to a stored column maps cleanly to a DATA-MODEL.md column (§7.1), every rename is a documented alias (§7.2), and every remaining field is an envelope, protocol, auth-runtime, derived, or computed value that is intentionally not a column (§7.3). No response references a field absent from the data model. **Proceed.**

---

*Ref: JOBRADAR_PROJECT_DOCS.md §6/§11/§16/§4, docs/DATA-MODEL.md, docs/PRD.md, docs/ARCH.md — single sources of truth. The response envelope and `SCREAMING_SNAKE_CASE` error codes are an additive API-contract-layer decision (see the divergence notice) that supersedes the raw §6 shapes and the §16 `{detail}` error format; all inner field names remain faithful to §6 and the data model.*

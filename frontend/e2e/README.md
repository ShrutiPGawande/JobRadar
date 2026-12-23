# JobRadar E2E tests (Playwright)

Browser end-to-end tests that automate the manual flows in `docs/QUALITY.md` §4 and
`JobRadar_E2E_TestCases.xlsx`. Built on `@playwright/test` (the test runner), replacing
the old ad-hoc `sweep.mjs` console-error script.

## Prerequisites

E2E tests drive the real app, so both tiers must be reachable:

1. **Backend API** running with a database:
   ```bash
   cd backend
   uvicorn app.main:app --reload --port 8000
   ```
2. **Frontend** — Playwright starts `npm run dev` automatically (see `webServer` in
   `playwright.config.js`), or reuses an already-running dev server on :5173.

First-time only, install the browser binaries:
```bash
cd frontend
npm install
npx playwright install --with-deps chromium
```

## Run

```bash
cd frontend
npm run test:e2e          # headless, all specs
npm run test:e2e:ui       # interactive UI mode (great for debugging)
npm run test:e2e:report   # open the last HTML report
```

Point at a deployed environment instead of local dev:
```bash
E2E_BASE_URL=https://your-app.vercel.app npm run test:e2e
```

## What's covered

| Spec | QUALITY.md epic | Cases |
|------|-----------------|-------|
| `auth.spec.js`  | EPIC-AUTH  | register success, duplicate-email error, wrong-password error, auth redirect |
| `feed.spec.js`  | EPIC-FEED  | feed renders, keyword search, remote-only filter, save action, pagination |
| `saved.spec.js` | EPIC-SAVED | kanban columns render, saved job appears on the board |

Data-dependent assertions (filtering, saving) `test.skip()` when the feed is empty so a
freshly-seeded DB doesn't cause false failures. Seed the DB (run the scraper once) for
full coverage.

## Notes

- `helpers.js` registers a unique user per test via the UI, so tests are self-contained
  and isolated — no shared login state.
- Kanban drag-and-drop uses dnd-kit; prefer the keyboard sensor over mouse drags in
  headless runs for reliability.
- Traces/screenshots/video are captured on failure — see `playwright-report/`.

import { test, expect } from '@playwright/test'
import { registerNewUser } from './helpers'

// EPIC-DASHBOARD (UI) — Excel sheet "Dashboard_Insights".
// Note on scope vs. the spec: the current Dashboard shows job-source STATS (stat cards +
// a Recharts bar chart), not a saved-status application tracker, and match scoring/ScoreBadge
// were removed from this version. Tests assert what the app actually renders.
test.describe('Dashboard UI', () => {
  test('TC-DASH-01 dashboard loads for a logged-in user', async ({ page }) => {
    await registerNewUser(page)
    await page.goto('/dashboard')
    await expect(page.getByRole('heading', { name: 'Dashboard', exact: true })).toBeVisible()
    await expect(page.getByText('Total jobs')).toBeVisible()
    await expect(page.getByText('Sources active')).toBeVisible()
  })

  test('TC-DASH-03 Recharts chart renders without crashing', async ({ page }) => {
    await registerNewUser(page)
    await page.goto('/dashboard')
    await expect(page.getByText('Open jobs by source')).toBeVisible()
    // Recharts renders an <svg class="recharts-surface"> once data loads.
    await expect(page.locator('svg.recharts-surface')).toBeVisible({ timeout: 15_000 })
  })

  test('TC-DASH-04 no ScoreBadge is shown (scoring disabled) and no crash', async ({ page }) => {
    await registerNewUser(page)
    await page.goto('/feed')
    // Scoring is removed in this version, so the "% match" badge must not appear.
    await expect(page.getByText(/% match/)).toHaveCount(0)
  })

  test('TC-DASH-05 dashboard requires auth (redirect to /auth)', async ({ page }) => {
    await page.goto('/dashboard')
    await expect(page).toHaveURL(/\/auth/)
  })
})

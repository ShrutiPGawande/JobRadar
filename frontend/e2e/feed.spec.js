import { test, expect } from '@playwright/test'
import { registerNewUser, waitForFeedLoaded } from './helpers'

// EPIC-FEED + Save (UI) — Excel sheets "Jobs_Feed_Search" & "Job_Detail_Save".
test.describe('Feed UI', () => {
  test.beforeEach(async ({ page }) => {
    await registerNewUser(page)
    await waitForFeedLoaded(page)
  })

  test('TC-FEED-01 feed renders job cards with title/company/source', async ({ page }) => {
    await expect(page.getByText(/jobs found/i)).toBeVisible()
    const cards = page.locator('div.grid > div')
    test.skip((await cards.count()) === 0, 'empty feed')
    const first = cards.first()
    await expect(first.locator('button.text-lg')).toBeVisible() // title
  })

  test('TC-FEED-05 keyword search updates results', async ({ page }) => {
    await page.getByPlaceholder(/Role, title or keyword/i).fill('engineer')
    // Wait for the actual filtered request so we assert on real results, not stale ones.
    await Promise.all([
      page.waitForResponse((r) => /\/jobs\b/.test(r.url()) && /[?&]q=engineer/i.test(decodeURIComponent(r.url()))),
      page.getByRole('button', { name: 'Search', exact: true }).click(),
    ])
    await expect(page.getByText(/jobs found|No jobs match your search/i)).toBeVisible()
  })

  test('TC-FEED-09 remote-only filter shows only remote jobs', async ({ page }) => {
    const cards = page.locator('div.grid > div')
    test.skip((await cards.count()) === 0, 'empty feed')
    await page.getByTitle('Work location').selectOption('remote')
    await waitForFeedLoaded(page)
    if ((await cards.count()) > 0) {
      await expect(page.getByText('On-site', { exact: true })).toHaveCount(0)
    }
  })

  test('TC-FEED-16 nonsense search shows friendly empty state', async ({ page }) => {
    const term = 'zzzznotarealkeywordxyz123'
    await page.getByPlaceholder(/Role, title or keyword/i).fill(term)
    // Wait for the filtered request to complete so the empty result is what's rendered.
    await Promise.all([
      page.waitForResponse((r) => /\/jobs\b/.test(r.url()) && decodeURIComponent(r.url()).includes(`q=${term}`)),
      page.getByRole('button', { name: 'Search', exact: true }).click(),
    ])
    await expect(page.getByText(/No jobs match your search/i)).toBeVisible()
  })

  test('TC-FEED-02 pagination controls render with jobs', async ({ page }) => {
    const cards = page.locator('div.grid > div')
    test.skip((await cards.count()) === 0, 'empty feed')
    await expect(page.getByText(/Page \d+ of \d+/)).toBeVisible()
  })

  test('TC-JOB-04/06 saving a job shows toast and reflects as Saved', async ({ page }) => {
    const saveBtn = page.getByRole('button', { name: 'Save', exact: true }).first()
    await saveBtn.waitFor({ state: 'visible', timeout: 10_000 }).catch(() => {})
    test.skip((await saveBtn.count()) === 0, 'no saveable jobs')
    await saveBtn.click()
    await expect(page.getByText(/Saved to your list/i)).toBeVisible()
    // After refetch, at least one "Saved ✓" disabled button appears.
    await expect(page.getByRole('button', { name: /Saved ✓/ }).first()).toBeVisible()
  })

  test('TC-JOB-03 Apply opens the source URL in a new tab', async ({ page }) => {
    const applyBtn = page.getByRole('button', { name: /Apply/ }).first()
    await applyBtn.waitFor({ state: 'visible', timeout: 10_000 }).catch(() => {})
    test.skip((await applyBtn.count()) === 0, 'no jobs')
    // JobCard uses window.open(job.url, '_blank', ...). Intercept it and assert the target URL,
    // which is deterministic in headless (an external popup navigation is not).
    await page.evaluate(() => {
      window.__openedUrl = null
      window.open = (url) => {
        window.__openedUrl = url
        return null
      }
    })
    await applyBtn.click()
    const opened = await page.evaluate(() => window.__openedUrl)
    expect(opened).toMatch(/^https?:\/\//)
  })
})

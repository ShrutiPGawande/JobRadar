import { expect } from '@playwright/test'

// Unique email per test run so registration never collides with prior runs.
// (No Math.random needed — worker index + timestamp from the test title is enough,
//  but a simple counter+timestamp keeps it readable and collision-free in parallel.)
let seq = 0
export function uniqueEmail(prefix = 'e2e') {
  seq += 1
  return `${prefix}_${Date.now()}_${seq}@test.com`
}

// Registers a brand-new account through the UI and asserts we land on the feed.
// Returns the credentials so a test can log out / back in with them.
export async function registerNewUser(page, { name = 'E2E User' } = {}) {
  const email = uniqueEmail()
  const password = 'password123'

  await page.goto('/')
  await page.waitForURL('**/auth')
  await page.getByRole('button', { name: 'Create account' }).click()

  await page.locator('input[type="text"]').fill(name)
  await page.locator('input[type="email"]').fill(email)
  await page.locator('input[type="password"]').fill(password)
  await page.locator('button[type="submit"]').click()

  await page.waitForURL('**/feed', { timeout: 15_000 })
  return { email, password, name }
}

// Waits for the feed to finish its initial load (skeletons gone, count or empty-state shown).
export async function waitForFeedLoaded(page) {
  await expect(
    page.getByText(/jobs found|No jobs match your search/i)
  ).toBeVisible({ timeout: 15_000 })
}

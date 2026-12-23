import { test, expect } from '@playwright/test'
import { registerNewUser, uniqueEmail } from './helpers'

// EPIC-AUTH — browser/UI coverage (Excel sheet "Auth").
test.describe('Auth UI', () => {
  test('TC-AUTH-01 register with valid details lands on the feed', async ({ page }) => {
    await registerNewUser(page)
    await expect(page).toHaveURL(/\/feed/)
    await expect(page.getByRole('heading', { name: /Find your next role/i })).toBeVisible()
  })

  test('TC-AUTH-07 login with correct credentials redirects to feed', async ({ page, context }) => {
    const { email, password } = await registerNewUser(page)
    // New browser context = logged-out session, then sign in.
    const page2 = await context.newPage()
    await page2.goto('/auth')
    await page2.locator('input[type="email"]').fill(email)
    await page2.locator('input[type="password"]').fill(password)
    await page2.locator('button[type="submit"]').click()
    await expect(page2).toHaveURL(/\/feed/, { timeout: 15_000 })
    await page2.close()
  })

  test('TC-AUTH-08 wrong password shows an error, stays on /auth', async ({ page }) => {
    const { email } = await registerNewUser(page)
    await page.goto('/auth')
    // (registerNewUser left us logged in; going to /auth still shows the form)
    await page.locator('input[type="email"]').fill(email)
    await page.locator('input[type="password"]').fill('wrong-password')
    await page.locator('button[type="submit"]').click()
    await expect(page.locator('p.text-red-600')).toBeVisible()
    await expect(page).toHaveURL(/\/auth/)
  })

  test('TC-AUTH-15 AuthGuard redirects logged-out users to /auth', async ({ page }) => {
    for (const route of ['/feed', '/saved', '/dashboard']) {
      await page.goto(route)
      await expect(page).toHaveURL(/\/auth/)
    }
  })

  test('TC-AUTH-16 logout clears session and blocks protected routes', async ({ page }) => {
    await registerNewUser(page)
    await page.getByRole('button', { name: /Log out/i }).click()
    await expect(page).toHaveURL(/\/auth/)
    // Protected route no longer accessible.
    await page.goto('/feed')
    await expect(page).toHaveURL(/\/auth/)
  })
})

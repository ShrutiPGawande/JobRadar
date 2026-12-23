import { test, expect } from '@playwright/test'
import { registerNewUser, waitForFeedLoaded } from './helpers'

// Frontend UI/UX + a couple of cross-cutting client behaviours (Excel sheet "Frontend_UI_UX").
test.describe('Frontend UI/UX', () => {
  test('TC-UI-01 client-side routing + deep-link refresh work', async ({ page }) => {
    await registerNewUser(page)
    for (const route of ['/feed', '/saved', '/dashboard']) {
      await page.goto(route)
      await expect(page).toHaveURL(new RegExp(route))
      await page.reload() // deep-link refresh must not 404 (SPA rewrite)
      await expect(page).toHaveURL(new RegExp(route))
    }
  })

  test('TC-UI-02 root path redirects to /feed (when authed)', async ({ page }) => {
    await registerNewUser(page)
    await page.goto('/')
    await expect(page).toHaveURL(/\/feed/)
  })

  test('TC-UI-03 navbar shows app links + logout when authenticated', async ({ page }) => {
    await registerNewUser(page)
    await expect(page.getByRole('link', { name: 'Find Jobs' })).toBeVisible()
    await expect(page.getByRole('link', { name: 'Saved' })).toBeVisible()
    await expect(page.getByRole('link', { name: 'Dashboard' })).toBeVisible()
    await expect(page.getByRole('button', { name: /Log out/i })).toBeVisible()
  })

  test('TC-UI-04 layout has no horizontal overflow at mobile/tablet/desktop', async ({ page }) => {
    await registerNewUser(page)
    for (const size of [{ width: 375, height: 800 }, { width: 768, height: 1024 }, { width: 1440, height: 900 }]) {
      await page.setViewportSize(size)
      await page.goto('/feed')
      await waitForFeedLoaded(page)
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1
      )
      expect(overflow, `no horizontal overflow at ${size.width}px`).toBe(false)
    }
  })

  test('TC-UI-05 frontend calls the backend on the configured port (8001)', async ({ page }) => {
    const apiCalls = []
    page.on('request', (r) => {
      const u = r.url()
      if (u.includes('/jobs') || u.includes('/auth') || u.includes('/profile')) apiCalls.push(u)
    })
    await registerNewUser(page)
    await waitForFeedLoaded(page)
    expect(apiCalls.some((u) => u.includes(':8001'))).toBe(true)
    expect(apiCalls.some((u) => u.includes(':8000'))).toBe(false)
  })

  test('TC-UI-08 session survives a page refresh (stays logged in)', async ({ page }) => {
    await registerNewUser(page)
    await page.goto('/feed')
    await page.reload()
    await expect(page).toHaveURL(/\/feed/) // not bounced to /auth
    await expect(page.getByRole('button', { name: /Log out/i })).toBeVisible()
  })
})

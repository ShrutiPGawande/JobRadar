import { test, expect } from '@playwright/test'
import { registerNewUser } from './helpers'

const WS_BASE = process.env.E2E_WS_BASE || 'ws://localhost:8001'

// EPIC-ALERTS WebSocket auth (Excel sheet "Alerts_Notifications", TC-ALRT-05).
test.describe('Alerts WebSocket', () => {
  test('TC-ALRT-05 WS with an unknown user_id is closed with code 4001', async ({ page }) => {
    await registerNewUser(page) // just to have a loaded page/origin
    const closeCode = await page.evaluate((wsBase) => {
      return new Promise((resolve) => {
        const bad = '00000000-0000-0000-0000-000000000000'
        const ws = new WebSocket(`${wsBase}/ws/alerts/${bad}`)
        ws.onclose = (e) => resolve(e.code)
        ws.onerror = () => resolve('error')
        setTimeout(() => resolve('timeout'), 8000)
      })
    }, WS_BASE)
    expect(closeCode).toBe(4001)
  })
})

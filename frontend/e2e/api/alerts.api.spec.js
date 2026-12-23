import { test, expect } from '@playwright/test'
import { API, apiRegister, expectSuccessEnvelope } from './apiHelpers'

// EPIC-ALERTS — API-level coverage (Excel sheet "Alerts_Notifications").
// Score-triggered alerts (TC-ALRT-04/06/07) are NOT covered here: AI match scoring was
// removed from the current version, so nothing populates alerts. The list/mark-read
// endpoints and WS auth are still live and tested.
test.describe('Alerts API', () => {
  test('TC-ALRT-01 GET /alerts returns list + meta.unread_count', async ({ request }) => {
    const u = await apiRegister(request)
    const res = await request.get(`${API}/alerts`, { headers: u.authHeader })
    expect(res.status()).toBe(200)
    const body = await res.json()
    expectSuccessEnvelope(body)
    expect(Array.isArray(body.data)).toBe(true)
    expect(body.meta).toHaveProperty('unread_count')
    expect(body.meta.unread_count).toBe(0) // fresh user
  })

  test('TC-ALRT-03 POST /alerts/mark-read (all) succeeds', async ({ request }) => {
    const u = await apiRegister(request)
    const res = await request.post(`${API}/alerts/mark-read`, {
      headers: u.authHeader,
      data: { all: true },
    })
    expect(res.status()).toBe(200)
    const after = await (await request.get(`${API}/alerts`, { headers: u.authHeader })).json()
    expect(after.meta.unread_count).toBe(0)
  })

  test('TC-ALRT-03b mark-read with neither all nor ids rejected (422)', async ({ request }) => {
    const u = await apiRegister(request)
    const res = await request.post(`${API}/alerts/mark-read`, { headers: u.authHeader, data: {} })
    expect(res.status()).toBe(422)
  })
})

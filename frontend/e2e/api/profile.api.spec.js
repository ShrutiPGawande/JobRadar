import { test, expect } from '@playwright/test'
import { API, apiRegister, expectSuccessEnvelope, expectErrorEnvelope } from './apiHelpers'

// EPIC-PROFILE — API-level coverage (Excel sheet "Profile").
test.describe('Profile API', () => {
  test('TC-PROF-01 GET /profile returns profile fields', async ({ request }) => {
    const u = await apiRegister(request)
    const res = await request.get(`${API}/profile`, { headers: u.authHeader })
    expect(res.status()).toBe(200)
    const body = await res.json()
    expectSuccessEnvelope(body)
    expect(body.data).toHaveProperty('email', u.email)
    expect(body.data).toHaveProperty('alert_threshold')
    expect(body.data).toHaveProperty('email_alerts')
    expect(body.data).toHaveProperty('profile')
  })

  test('TC-PROF-02 PUT /profile persists new values', async ({ request }) => {
    const u = await apiRegister(request)
    const res = await request.put(`${API}/profile`, {
      headers: u.authHeader,
      data: { profile: { skills: ['python', 'sql'], experience_years: 3 } },
    })
    expect(res.status()).toBe(200)
    const body = await res.json()
    expect(body.data.profile.skills).toEqual(['python', 'sql'])
    expect(body.data.profile.experience_years).toBe(3)
  })

  test('TC-PROF-03 update name and email_alerts toggle', async ({ request }) => {
    const u = await apiRegister(request)
    const res = await request.put(`${API}/profile`, {
      headers: u.authHeader,
      data: { name: 'Renamed User', email_alerts: false },
    })
    expect(res.status()).toBe(200)
    const body = await res.json()
    expect(body.data.name).toBe('Renamed User')
    expect(body.data.email_alerts).toBe(false)
  })

  test('TC-PROF-04 alert_threshold accepts 50-100', async ({ request }) => {
    const u = await apiRegister(request)
    const res = await request.put(`${API}/profile`, {
      headers: u.authHeader,
      data: { alert_threshold: 80 },
    })
    expect(res.status()).toBe(200)
    expect((await res.json()).data.alert_threshold).toBe(80)
  })

  test('TC-PROF-05 out-of-range threshold rejected (422)', async ({ request }) => {
    const u = await apiRegister(request)
    const low = await request.put(`${API}/profile`, { headers: u.authHeader, data: { alert_threshold: 10 } })
    expect(low.status()).toBe(422)
    expectErrorEnvelope(await low.json())
    const high = await request.put(`${API}/profile`, { headers: u.authHeader, data: { alert_threshold: 150 } })
    expect(high.status()).toBe(422)
  })

  test('TC-PROF-06 is_complete becomes true when skills + target_roles set', async ({ request }) => {
    const u = await apiRegister(request)
    const res = await request.put(`${API}/profile`, {
      headers: u.authHeader,
      data: { profile: { skills: ['python'], target_roles: ['backend engineer'] } },
    })
    expect(res.status()).toBe(200)
    expect((await res.json()).data.profile.is_complete).toBe(true)
  })

  test('TC-PROF-07 profile persists across sessions (re-login)', async ({ request }) => {
    const u = await apiRegister(request)
    await request.put(`${API}/profile`, {
      headers: u.authHeader,
      data: { profile: { location: 'Pune' } },
    })
    // "New session": log in again to get a fresh token, then read the profile.
    const login = await request.post(`${API}/auth/login`, { data: { email: u.email, password: u.password } })
    const token2 = (await login.json()).data.access_token
    const res = await request.get(`${API}/profile`, { headers: { Authorization: `Bearer ${token2}` } })
    expect((await res.json()).data.profile.location).toBe('Pune')
  })

  test('TC-PROF-08 profile endpoints require auth (401)', async ({ request }) => {
    expect((await request.get(`${API}/profile`)).status()).toBe(401)
    expect((await request.put(`${API}/profile`, { data: { name: 'x' } })).status()).toBe(401)
  })
})

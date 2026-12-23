import { test, expect } from '@playwright/test'
import { API, apiRegister, uniqueEmail, expectErrorEnvelope } from './apiHelpers'

// EPIC-AUTH — API-level coverage (see Excel sheet "Auth").
test.describe('Auth API', () => {
  test('TC-AUTH-02 duplicate email is rejected (409 EMAIL_ALREADY_EXISTS)', async ({ request }) => {
    const u = await apiRegister(request)
    const res = await request.post(`${API}/auth/register`, {
      data: { email: u.email, name: 'Dupe', password: 'password123' },
    })
    expect(res.status()).toBe(409)
    const body = await res.json()
    expectErrorEnvelope(body)
    expect(body.error.code).toBe('EMAIL_ALREADY_EXISTS')
  })

  test('TC-AUTH-03 malformed email is rejected (422 VALIDATION_ERROR)', async ({ request }) => {
    const res = await request.post(`${API}/auth/register`, {
      data: { email: 'not-an-email', name: 'X', password: 'password123' },
    })
    expect(res.status()).toBe(422)
    const body = await res.json()
    expectErrorEnvelope(body)
    expect(body.error.code).toBe('VALIDATION_ERROR')
  })

  test('TC-AUTH-04 missing required fields rejected (422)', async ({ request }) => {
    const res = await request.post(`${API}/auth/register`, {
      data: { email: uniqueEmail(), password: 'password123' }, // no name
    })
    expect(res.status()).toBe(422)
    expectErrorEnvelope(await res.json())
  })

  test('TC-AUTH-06 password >72 bytes does not 500', async ({ request }) => {
    const longPwd = 'a'.repeat(200)
    const res = await request.post(`${API}/auth/register`, {
      data: { email: uniqueEmail(), name: 'Long Pwd', password: longPwd },
    })
    // Must be handled gracefully — created (bcrypt truncates) or a validation error, never a 500.
    expect(res.status()).toBeLessThan(500)
  })

  test('TC-AUTH-07 login with correct credentials returns tokens', async ({ request }) => {
    const u = await apiRegister(request)
    const res = await request.post(`${API}/auth/login`, {
      data: { email: u.email, password: u.password },
    })
    expect(res.status()).toBe(200)
    const body = await res.json()
    expect(body.data.access_token).toBeTruthy()
    expect(body.data.refresh_token).toBeTruthy()
  })

  test('TC-AUTH-08 wrong password rejected (401)', async ({ request }) => {
    const u = await apiRegister(request)
    const res = await request.post(`${API}/auth/login`, {
      data: { email: u.email, password: 'wrong-password' },
    })
    expect(res.status()).toBe(401)
    const body = await res.json()
    expectErrorEnvelope(body)
    expect(body.error.code).toBe('UNAUTHORIZED')
  })

  test('TC-AUTH-09 unknown email rejected (401, no enumeration)', async ({ request }) => {
    const res = await request.post(`${API}/auth/login`, {
      data: { email: uniqueEmail('ghost'), password: 'password123' },
    })
    expect(res.status()).toBe(401)
    // Same generic message as wrong-password → no user-enumeration leak.
    expect((await res.json()).error.message).toMatch(/invalid email or password/i)
  })

  test('TC-AUTH-10 refresh returns a new access token', async ({ request }) => {
    const u = await apiRegister(request)
    const res = await request.post(`${API}/auth/refresh`, {
      data: { refresh_token: u.refresh },
    })
    expect(res.status()).toBe(200)
    expect((await res.json()).data.access_token).toBeTruthy()
  })

  test('TC-AUTH-11 invalid/garbage refresh token rejected (401)', async ({ request }) => {
    const res = await request.post(`${API}/auth/refresh`, {
      data: { refresh_token: 'garbage.token.value' },
    })
    expect(res.status()).toBe(401)
    expectErrorEnvelope(await res.json())
  })

  test('TC-AUTH-12 Google sign-in redirects to Google consent', async ({ request }) => {
    const res = await request.get(`${API}/auth/google`, { maxRedirects: 0 })
    expect([302, 307]).toContain(res.status())
    const loc = res.headers()['location'] || ''
    expect(loc).toContain('accounts.google.com')
    expect(loc).toContain('client_id=')
    expect(loc).toContain('redirect_uri=')
  })

  test('TC-AUTH-14 protected route without token is blocked (401)', async ({ request }) => {
    const res = await request.get(`${API}/jobs`)
    expect(res.status()).toBe(401)
    expectErrorEnvelope(await res.json())
  })
})

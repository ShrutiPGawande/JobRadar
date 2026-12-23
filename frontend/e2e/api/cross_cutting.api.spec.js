import { test, expect } from '@playwright/test'
import { API, apiRegister, expectSuccessEnvelope, expectErrorEnvelope } from './apiHelpers'

// Cross-cutting concerns (Excel sheet "Cross_Cutting").
test.describe('Cross-cutting API', () => {
  test('TC-CC-01 responses use the standard success envelope', async ({ request }) => {
    const health = await (await request.get(`${API}/health`)).json()
    expectSuccessEnvelope(health)
  })

  test('TC-CC-02 unhandled/invalid id path yields enveloped error, no traceback', async ({ request }) => {
    const u = await apiRegister(request)
    // A 404 error path exercises the error envelope; body must never contain a Python traceback.
    const res = await request.get(`${API}/jobs/00000000-0000-0000-0000-000000000000`, {
      headers: u.authHeader,
    })
    const text = await res.text()
    expect(text).not.toMatch(/Traceback|File \".*\", line/)
    expectErrorEnvelope(JSON.parse(text))
  })

  test('TC-CC-03 422 errors return VALIDATION_ERROR with field', async ({ request }) => {
    const res = await request.post(`${API}/auth/register`, {
      data: { email: 'bad', name: 'x', password: 'password123' },
    })
    expect(res.status()).toBe(422)
    const body = await res.json()
    expect(body.error.code).toBe('VALIDATION_ERROR')
    expect(body.error).toHaveProperty('field')
  })

  test('TC-CC-04 CORS allows the localhost:5173 origin in dev', async ({ request }) => {
    const res = await request.get(`${API}/health`, { headers: { Origin: 'http://localhost:5173' } })
    const acao = res.headers()['access-control-allow-origin']
    expect(acao).toBeTruthy()
  })

  test('TC-CC-05 docs endpoints reachable (/docs, /redoc, /openapi.json)', async ({ request }) => {
    expect((await request.get(`${API}/openapi.json`)).status()).toBe(200)
    expect((await request.get(`${API}/docs`)).status()).toBe(200)
    expect((await request.get(`${API}/redoc`)).status()).toBe(200)
  })

  test('TC-CC-06 expired/invalid access token rejected (401)', async ({ request }) => {
    // A structurally-invalid/tampered token must be rejected.
    const res = await request.get(`${API}/jobs`, {
      headers: { Authorization: 'Bearer eyJhbGciOiJIUzI1NiJ9.invalid.signature' },
    })
    expect(res.status()).toBe(401)
    expectErrorEnvelope(await res.json())
  })

  test('TC-CC-07 GET /health reports status + environment', async ({ request }) => {
    const body = await (await request.get(`${API}/health`)).json()
    expect(body.data.status).toBe('ok')
    expect(body.data).toHaveProperty('environment')
  })
})

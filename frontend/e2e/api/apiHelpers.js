// Helpers for Playwright API-level tests (no browser). They hit the FastAPI backend directly.
import { expect } from '@playwright/test'

export const API = process.env.E2E_API_BASE || 'http://localhost:8001'

let seq = 0
export function uniqueEmail(prefix = 'api') {
  seq += 1
  return `${prefix}_${Date.now()}_${seq}@test.com`
}

// Register a fresh user via the API and return tokens + identity.
export async function apiRegister(request, { name = 'API User', password = 'password123' } = {}) {
  const email = uniqueEmail()
  const res = await request.post(`${API}/auth/register`, {
    data: { email, name, password },
  })
  expect(res.status(), 'register should return 201').toBe(201)
  const body = await res.json()
  const d = body.data
  return {
    email,
    password,
    name,
    token: d.access_token,
    refresh: d.refresh_token,
    userId: d.user.id,
    authHeader: { Authorization: `Bearer ${d.access_token}` },
  }
}

// Assert the standard success envelope: { success:true, data, message }.
export function expectSuccessEnvelope(body) {
  expect(body).toHaveProperty('success', true)
  expect(body).toHaveProperty('data')
  expect(body).toHaveProperty('message')
}

// Assert the standard error envelope: { success:false, error:{code,message,field} }.
export function expectErrorEnvelope(body) {
  expect(body).toHaveProperty('success', false)
  expect(body).toHaveProperty('error')
  expect(body.error).toHaveProperty('code')
  expect(body.error).toHaveProperty('message')
  expect(body.error).toHaveProperty('field')
}

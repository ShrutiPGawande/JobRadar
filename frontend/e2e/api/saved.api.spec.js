import { test, expect } from '@playwright/test'
import { API, apiRegister, expectSuccessEnvelope, expectErrorEnvelope } from './apiHelpers'

// EPIC-SAVED — API-level coverage (Excel sheet "Saved_Tracker").
test.describe('Saved / Tracker API', () => {
  // Save the first feed job for `auth`, return the saved_job_id.
  async function saveFirstJob(request, auth) {
    const feed = await request.get(`${API}/jobs?page_size=5`, { headers: auth.authHeader })
    const jobs = (await feed.json()).data
    if (!jobs.length) return null
    for (const j of jobs) {
      const res = await request.post(`${API}/jobs/${j.id}/save`, { headers: auth.authHeader })
      if (res.status() === 201) return (await res.json()).data.saved_job_id
    }
    return null
  }

  test('TC-SAV-01 GET /saved returns grouped buckets with nested job', async ({ request }) => {
    const u = await apiRegister(request)
    await saveFirstJob(request, u)
    const res = await request.get(`${API}/saved`, { headers: u.authHeader })
    expect(res.status()).toBe(200)
    const body = await res.json()
    expectSuccessEnvelope(body)
    for (const k of ['saved', 'applied', 'interview', 'offer', 'rejected']) {
      expect(body.data).toHaveProperty(k)
    }
    if (body.data.saved.length) expect(body.data.saved[0]).toHaveProperty('job')
  })

  test('TC-SAV-03 PUT status updates to applied', async ({ request }) => {
    const u = await apiRegister(request)
    const savedId = await saveFirstJob(request, u)
    test.skip(!savedId, 'no job to save')
    const res = await request.put(`${API}/saved/${savedId}/status`, {
      headers: u.authHeader,
      data: { status: 'applied', notes: 'Applied via referral' },
    })
    expect(res.status()).toBe(200)
    const body = await res.json()
    expect(body.data.status).toBe('applied')
    expect(body.data.notes).toBe('Applied via referral')
  })

  test('TC-SAV-05 invalid status value rejected (422)', async ({ request }) => {
    const u = await apiRegister(request)
    const savedId = await saveFirstJob(request, u)
    test.skip(!savedId, 'no job to save')
    const res = await request.put(`${API}/saved/${savedId}/status`, {
      headers: u.authHeader,
      data: { status: 'not-a-status' },
    })
    expect(res.status()).toBe(422)
    expectErrorEnvelope(await res.json())
  })

  test('TC-SAV-06 DELETE removes a saved job', async ({ request }) => {
    const u = await apiRegister(request)
    const savedId = await saveFirstJob(request, u)
    test.skip(!savedId, 'no job to save')
    const del = await request.delete(`${API}/saved/${savedId}`, { headers: u.authHeader })
    expect(del.status()).toBe(200)
    const after = await (await request.get(`${API}/saved`, { headers: u.authHeader })).json()
    const allIds = Object.values(after.data).flat().map((s) => s.id)
    expect(allIds).not.toContain(savedId)
  })

  test('TC-SAV-07 cannot modify another user\'s saved job (404/403)', async ({ request }) => {
    const userA = await apiRegister(request)
    const savedId = await saveFirstJob(request, userA)
    test.skip(!savedId, 'no job to save')
    const userB = await apiRegister(request)
    const put = await request.put(`${API}/saved/${savedId}/status`, {
      headers: userB.authHeader,
      data: { status: 'applied' },
    })
    expect([403, 404]).toContain(put.status())
    const del = await request.delete(`${API}/saved/${savedId}`, { headers: userB.authHeader })
    expect([403, 404]).toContain(del.status())
  })

  test('TC-SAV-08 saved endpoints require auth (401)', async ({ request }) => {
    expect((await request.get(`${API}/saved`)).status()).toBe(401)
  })
})

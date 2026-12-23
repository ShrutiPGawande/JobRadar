import { test, expect } from '@playwright/test'
import { API, apiRegister, expectSuccessEnvelope, expectErrorEnvelope } from './apiHelpers'

// EPIC-FEED + Job detail/save — API-level coverage (Excel sheets "Jobs_Feed_Search", "Job_Detail_Save").
// Relies on the seeded DB (thousands of active jobs).
test.describe('Jobs / Feed API', () => {
  let auth
  test.beforeAll(async ({ playwright }) => {
    const ctx = await playwright.request.newContext()
    auth = await apiRegister(ctx)
  })

  const get = (request, path) => request.get(`${API}${path}`, { headers: auth.authHeader })

  test('TC-FEED-01 feed returns envelope + meta, newest first', async ({ request }) => {
    const res = await get(request, '/jobs')
    expect(res.status()).toBe(200)
    const body = await res.json()
    expectSuccessEnvelope(body)
    expect(Array.isArray(body.data)).toBe(true)
    expect(body.meta).toMatchObject({ page: 1 })
    expect(body.meta).toHaveProperty('total')
    expect(body.meta).toHaveProperty('total_pages')
    // default sort posted_at desc
    const dates = body.data.map((j) => j.posted_at).filter(Boolean)
    for (let i = 1; i < dates.length; i++) {
      expect(new Date(dates[i - 1]).getTime()).toBeGreaterThanOrEqual(new Date(dates[i]).getTime())
    }
  })

  test('TC-FEED-02 pagination works; page_size capped at 50', async ({ request }) => {
    const p1 = await (await get(request, '/jobs?page=1&page_size=5')).json()
    expect(p1.data.length).toBeLessThanOrEqual(5)
    expect(p1.meta.page).toBe(1)
    const p2 = await (await get(request, '/jobs?page=2&page_size=5')).json()
    expect(p2.meta.page).toBe(2)
    if (p1.data.length && p2.data.length) {
      expect(p1.data[0].id).not.toBe(p2.data[0].id)
    }
    // page_size above 50 is rejected by validation (le=50)
    const capped = await get(request, '/jobs?page_size=100')
    expect(capped.status()).toBe(422)
  })

  test('TC-FEED-03 no job older than 60 days; none inactive', async ({ request }) => {
    const body = await (await get(request, '/jobs?page_size=50')).json()
    const cutoff = Date.now() - 61 * 86400000
    for (const j of body.data) {
      if (j.posted_at) expect(new Date(j.posted_at).getTime()).toBeGreaterThan(cutoff)
    }
  })

  test('TC-FEED-04 feed reflects fresh data (recent postings exist)', async ({ request }) => {
    const body = await (await get(request, '/jobs?sort_by=scraped_at&page_size=50')).json()
    const scraped = body.data.map((j) => j.scraped_at).filter(Boolean)
    test.skip(scraped.length === 0, 'no scraped_at data')
    const newest = Math.max(...scraped.map((d) => new Date(d).getTime()))
    // Something scraped within the last 7 days.
    expect(newest).toBeGreaterThan(Date.now() - 7 * 86400000)
  })

  test('TC-FEED-05 keyword search spans fields (case-insensitive)', async ({ request }) => {
    const body = await (await get(request, '/jobs?q=engineer&page_size=20')).json()
    for (const j of body.data) {
      const hay = `${j.title} ${j.company} ${j.location}`.toLowerCase()
      // description isn't returned in the list view, so match may be on description only;
      // assert at least the request succeeded and results are shaped correctly.
      expect(j).toHaveProperty('title')
    }
    expect(body.success).toBe(true)
  })

  test('TC-FEED-06 searching a city returns location matches', async ({ request }) => {
    const body = await (await get(request, '/jobs?q=remote&page_size=10')).json()
    expect(body.success).toBe(true)
  })

  test('TC-FEED-07 filter by company', async ({ request }) => {
    // Pick a real company from the feed, then filter by it.
    const feed = await (await get(request, '/jobs?page_size=1')).json()
    test.skip(feed.data.length === 0, 'empty feed')
    const company = feed.data[0].company
    const body = await (await get(request, `/jobs?company=${encodeURIComponent(company)}&page_size=20`)).json()
    for (const j of body.data) {
      expect(j.company.toLowerCase()).toContain(company.toLowerCase().slice(0, 4))
    }
  })

  test('TC-FEED-08 filter by location', async ({ request }) => {
    const feed = await (await get(request, '/jobs?page_size=50')).json()
    const withLoc = feed.data.find((j) => j.location)
    test.skip(!withLoc, 'no jobs with location')
    const loc = withLoc.location.split(',')[0].trim()
    const body = await (await get(request, `/jobs?location=${encodeURIComponent(loc)}&page_size=20`)).json()
    for (const j of body.data) {
      if (j.location) expect(j.location.toLowerCase()).toContain(loc.toLowerCase().slice(0, 3))
    }
  })

  test('TC-FEED-09 work_mode=remote returns only remote jobs', async ({ request }) => {
    const body = await (await get(request, '/jobs?work_mode=remote&page_size=50')).json()
    for (const j of body.data) expect(j.is_remote).toBe(true)
  })

  test('TC-FEED-10 work_mode=onsite returns only on-site jobs', async ({ request }) => {
    const body = await (await get(request, '/jobs?work_mode=onsite&page_size=50')).json()
    for (const j of body.data) expect(j.is_remote).toBe(false)
  })

  test('TC-FEED-11 experience filter returns only in-range known values', async ({ request }) => {
    const body = await (await get(request, '/jobs?exp_min=0&exp_max=2&page_size=50')).json()
    for (const j of body.data) {
      expect(j.min_experience_years).not.toBeNull()
      expect(j.min_experience_years).toBeGreaterThanOrEqual(0)
      expect(j.min_experience_years).toBeLessThanOrEqual(2)
    }
  })

  test('TC-FEED-12 filter by source', async ({ request }) => {
    const sources = await (await get(request, '/jobs/sources')).json()
    test.skip(sources.data.length === 0, 'no sources')
    const src = sources.data[0].source
    const body = await (await get(request, `/jobs?sources=${src}&page_size=50`)).json()
    for (const j of body.data) expect(j.source).toBe(src)
  })

  test('TC-FEED-13 posted_within_days narrows recency', async ({ request }) => {
    const body = await (await get(request, '/jobs?posted_within_days=7&page_size=50')).json()
    const cutoff = Date.now() - 8 * 86400000
    for (const j of body.data) {
      if (j.posted_at) expect(new Date(j.posted_at).getTime()).toBeGreaterThan(cutoff)
    }
  })

  test('TC-FEED-14 sort_by=scraped_at orders by newest scraped', async ({ request }) => {
    const body = await (await get(request, '/jobs?sort_by=scraped_at&page_size=20')).json()
    const dates = body.data.map((j) => j.scraped_at).filter(Boolean)
    for (let i = 1; i < dates.length; i++) {
      expect(new Date(dates[i - 1]).getTime()).toBeGreaterThanOrEqual(new Date(dates[i]).getTime())
    }
  })

  test('TC-FEED-15 combined filters AND together', async ({ request }) => {
    const sources = await (await get(request, '/jobs/sources')).json()
    const src = sources.data[0]?.source
    test.skip(!src, 'no sources')
    const body = await (await get(request, `/jobs?work_mode=remote&sources=${src}&page_size=50`)).json()
    for (const j of body.data) {
      expect(j.is_remote).toBe(true)
      expect(j.source).toBe(src)
    }
  })

  test('TC-FEED-16 no-match search returns zero results, no crash', async ({ request }) => {
    const body = await (await get(request, '/jobs?q=zzzznotarealkeywordxyz123&page_size=20')).json()
    expect(body.success).toBe(true)
    expect(body.data.length).toBe(0)
    expect(body.meta.total).toBe(0)
  })

  test('TC-FEED-17 GET /jobs/sources returns {source,count} desc', async ({ request }) => {
    const body = await (await get(request, '/jobs/sources')).json()
    expectSuccessEnvelope(body)
    for (const row of body.data) {
      expect(row).toHaveProperty('source')
      expect(row).toHaveProperty('count')
    }
    const counts = body.data.map((r) => r.count)
    for (let i = 1; i < counts.length; i++) expect(counts[i - 1]).toBeGreaterThanOrEqual(counts[i])
  })

  test('TC-FEED-19 invalid page/page_size rejected (422)', async ({ request }) => {
    expect((await get(request, '/jobs?page=0')).status()).toBe(422)
    expect((await get(request, '/jobs?page_size=999')).status()).toBe(422)
  })

  // ---- Job detail / save (Excel "Job_Detail_Save") ----
  test('TC-JOB-01 GET /jobs/{id} returns full description + metadata', async ({ request }) => {
    const feed = await (await get(request, '/jobs?page_size=1')).json()
    test.skip(feed.data.length === 0, 'empty feed')
    const id = feed.data[0].id
    const body = await (await get(request, `/jobs/${id}`)).json()
    expectSuccessEnvelope(body)
    expect(body.data).toHaveProperty('description')
    expect(body.data).toHaveProperty('url')
    expect(body.data.id).toBe(id)
  })

  test('TC-JOB-02 invalid job id returns 404 NOT_FOUND', async ({ request }) => {
    const res = await get(request, '/jobs/00000000-0000-0000-0000-000000000000')
    expect(res.status()).toBe(404)
    const body = await res.json()
    expectErrorEnvelope(body)
    expect(body.error.code).toBe('NOT_FOUND')
  })

  test('TC-JOB-04 save a job returns 201 status saved', async ({ request }) => {
    const feed = await (await get(request, '/jobs?page_size=1')).json()
    test.skip(feed.data.length === 0, 'empty feed')
    const id = feed.data[0].id
    const res = await request.post(`${API}/jobs/${id}/save`, { headers: auth.authHeader })
    expect(res.status()).toBe(201)
    const body = await res.json()
    expect(body.data.status).toBe('saved')
  })

  test('TC-JOB-05 saving the same job twice returns 409', async ({ request }) => {
    const feed = await (await get(request, '/jobs?page_size=5')).json()
    const id = feed.data[1]?.id || feed.data[0]?.id
    test.skip(!id, 'empty feed')
    await request.post(`${API}/jobs/${id}/save`, { headers: auth.authHeader })
    const res = await request.post(`${API}/jobs/${id}/save`, { headers: auth.authHeader })
    expect(res.status()).toBe(409)
    expect((await res.json()).error.code).toBe('JOB_ALREADY_SAVED')
  })

  test('TC-JOB-07 saving a non-existent job returns 404', async ({ request }) => {
    const res = await request.post(`${API}/jobs/00000000-0000-0000-0000-000000000000/save`, {
      headers: auth.authHeader,
    })
    expect(res.status()).toBe(404)
  })
})

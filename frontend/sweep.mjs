import { chromium } from 'playwright'
const BASE = 'http://localhost:5173'
const browser = await chromium.launch()
const page = await browser.newPage()
const issues = []
page.on('console', (m) => { if (m.type() === 'error') issues.push('CONSOLE: ' + m.text()) })
page.on('pageerror', (e) => issues.push('PAGEERROR: ' + String(e)))
page.on('requestfailed', (r) => issues.push(`REQFAIL: ${r.method()} ${r.url()} — ${r.failure()?.errorText}`))
page.on('response', (r) => { if (r.status() >= 400 && !r.url().includes('favicon')) issues.push(`HTTP ${r.status()}: ${r.request().method()} ${r.url().split('localhost')[1] || r.url()}`) })

const email = `sweep_${Date.now()}@test.com`
const tabs = ['/feed', '/saved', '/dashboard', '/profile']
try {
  await page.goto(BASE, { waitUntil: 'networkidle' })
  await page.waitForURL('**/auth')
  await page.getByRole('button', { name: 'Create account' }).first().click()
  await page.locator('input[type="text"]').fill('Sweep')
  await page.locator('input[type="email"]').fill(email)
  await page.locator('input[type="password"]').fill('password123')
  await page.locator('button[type="submit"]').click()
  await page.waitForURL('**/feed', { timeout: 15000 })

  for (const tab of tabs) {
    issues.push(`\n--- visiting ${tab} ---`)
    await page.goto(BASE + tab, { waitUntil: 'networkidle' })
    await page.waitForTimeout(2000)
  }
} catch (err) {
  issues.push('THREW: ' + String(err))
} finally {
  await browser.close()
}
console.log('===== ERROR SWEEP =====')
console.log(issues.length ? issues.join('\n') : 'NO ERRORS FOUND')

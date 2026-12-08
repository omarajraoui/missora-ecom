// Uses an already-installed playwright-core and system Chromium; no extra browser download.
const { chromium } = require(process.env.PLAYWRIGHT_CORE_PATH || 'playwright-core')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const root = path.resolve(__dirname, '../dashboard/dist')

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || '/usr/bin/chromium', headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage'] })
  try {
    for (const width of [390, 1440]) for (const colorScheme of ['light', 'dark']) {
      const page = await browser.newPage({ viewport: { width, height: 900 }, colorScheme })
      const errors = []
      page.on('pageerror', error => errors.push(error.message))
      await page.route('**/*', async route => {
        const url = new URL(route.request().url())
        if (url.pathname.startsWith('/api/')) {
          const data = url.pathname === '/api/auth/session' ? { enabled: false } :
            url.pathname === '/api/profile' ? { is_admin: true, onboarding_complete: true, has_real_cv: true } :
            url.pathname === '/api/profiles' ? { profiles: [] } :
            url.pathname === '/api/applications' ? { applications: [] } :
            url.pathname === '/api/offers' ? { scan_date: '2026-11-09T12:00:00', offers: [
              { title: 'Java', company: 'Client', url: 'https://example.test/job', source: 'freework', carried_over: true, verdict: 'go', score: 80, fit_status: 'priority', fit_tier: 'strong' },
            ], source_status: { 'Free-Work': { status: 'error', fetched: 0, last_success_at: '2026-11-08T12:00:00' },
              'Sites entreprises': { status: 'partial', fetched: 12 }, Remotive: { status: 'ok', fetched: 9 } } } : {}
          return route.fulfill({ json: data })
        }
        const relative = url.pathname === '/' ? 'index.html' : url.pathname.slice(1)
        const file = path.resolve(root, relative)
        if (!file.startsWith(root + path.sep) || !fs.existsSync(file)) return route.fulfill({ status: 404, body: '' })
        const contentType = file.endsWith('.js') ? 'text/javascript' : file.endsWith('.css') ? 'text/css' : file.endsWith('.html') ? 'text/html' : 'application/octet-stream'
        return route.fulfill({ body: fs.readFileSync(file), contentType })
      })
      await page.goto('http://missora.test/#offres')
      // Navigate via the real UI so the test does not depend on the hash translation.
      await page.getByRole('button', { name: /^Offres/ }).first().click()
      const panel = page.locator('.source-health')
      await panel.waitFor()
      for (const text of ['En erreur', 'Partielle', 'OK', '1 offres conservées', '12 offres lues', '08/11/2026', 'Non connue']) {
        assert.ok((await panel.innerText()).includes(text), text)
      }
      const dimensions = await page.evaluate(() => ({ viewport: innerWidth, width: document.documentElement.scrollWidth,
        panel: document.querySelector('.source-health').getBoundingClientRect().right }))
      assert.ok(dimensions.width <= dimensions.viewport, JSON.stringify(dimensions))
      assert.ok(dimensions.panel <= dimensions.viewport, JSON.stringify(dimensions))
      assert.deepEqual(errors, [])
      await page.screenshot({ path: `/tmp/missora-audit-${width}-${colorScheme}.png`, fullPage: true })
      await page.close()
      console.log(`${width}px / ${colorScheme}: sources lisibles, aucun débordement horizontal`)
    }
  } finally { await browser.close() }
}
main().catch(error => { console.error(error.message); process.exitCode = 1 })

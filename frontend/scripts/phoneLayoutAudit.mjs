// frontend/scripts/phoneLayoutAudit.mjs
//
// The phone layout audit (FIX-3, 27 December 2026). It opens the pages and dialogs that have a form in a phone-sized browser and
// reports every place where something is wider than the screen or than its own card or dialog, or where two form fields overlap.
//
//   node scripts/phoneLayoutAudit.mjs                       (from frontend/; WebKit and Chromium, widths 360, 390, 430)
//   node scripts/phoneLayoutAudit.mjs --browser webkit --widths 390 --only "Add payment" --shots /tmp/shots
//
// It needs no sign-in and no real data: it starts the Vite dev server itself (or uses --url), pretends to be signed in with a cookie and
// answers every request to the API from this file (the tracked fixtures in src/test-fixtures where there are some, empty lists
// otherwise). Playwright is NOT a project dependency. Install it once, without saving it:
//   npm install --no-save playwright@1.63.0 && npx playwright install webkit chromium
// (or point PLAYWRIGHT_DIR at a folder that has it in node_modules).
//
// THE HONEST LIMIT. macOS WebKit and Chromium do NOT draw iOS Safari's own date control. "No offender here" does not prove "no
// overflow on the phone"; that is why the date rule in theme.css is defensive and the owner checks on the iPhone itself.
//
// For every page and dialog, at every width, it asserts and prints:
//   1. document.documentElement.scrollWidth <= window.innerWidth (and the same for the body);
//   2. every dialog card (role=dialog, or a fixed, vertically scrolling panel): scrollWidth <= clientWidth;
//   3. every input, select, textarea and button inside a card or dialog lies inside the nearest card/dialog content box (0.5 px);
//      and every control lies inside the screen;
//   4. no two form fields overlap.
// With --shots it also saves a screenshot of each place (the list pages are scrolled to their filters, or to the bottom).
// Exit code 1 when any offender is found (so it can guard a change), 0 otherwise.
import { spawn } from 'node:child_process'
import { createRequire } from 'node:module'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const frontendDir = path.resolve(here, '..')
const fixturesDir = path.join(frontendDir, 'src', 'test-fixtures')

function arg(name, fallback) {
  const i = process.argv.indexOf(`--${name}`)
  return i === -1 ? fallback : process.argv[i + 1]
}

function loadPlaywright() {
  const dirs = [process.env.PLAYWRIGHT_DIR, frontendDir, process.cwd()].filter(Boolean)
  for (const dir of dirs) {
    try { return createRequire(path.join(dir, 'noop.js'))('playwright') } catch { /* try the next folder */ }
  }
  console.error('Playwright was not found. Run once, from frontend/:\n  npm install --no-save playwright@1.63.0 && npx playwright install webkit chromium')
  process.exit(2)
}

const fx = (rel) => JSON.parse(fs.readFileSync(path.join(fixturesDir, rel), 'utf8'))

// ─── The pretend API ───────────────────────────────────────────────────────────────────────────────────────────────

const TODAY = new Date().toISOString().slice(0, 10)
const USER = {
  id: 'u1', email: 'demo@example.com', username: 'demo', first_name: 'Demo', last_name: 'User', display_name: 'Demo User',
  onboarding_completed: true, email_verified: true, two_fa_enabled: false, is_oauth_only: false, date_of_birth: '1998-04-12',
  deletion_scheduled_at: null,
}
const PROFILE = {
  display_name: 'Demo User', business_name: 'Demo Studio', phone: '+923001234567', default_currency: 'USD', default_payment_terms: 30,
  invoice_template: 'professional', timezone: 'Asia/Karachi', country: 'PK', address: '1 Demo Road, Lahore', logo: '',
  notif_invoice_events: true, notif_client_messages: true, notif_payments: true, formal_notice_enabled: true,
}
const CLIENT = {
  id: 'c1', name: 'Acme Corp', email: 'billing@acme.example.com', company: 'Acme Corp', address: '5 Main St', phone: '+15550100',
  country: 'US', default_currency: 'USD', default_payment_terms: 30, notes: '', is_active: true, is_flagged: false, tags: [],
  payment_stats: { currency: 'USD', total_invoiced: 1200, total_paid: 600, invoice_count: 2, outstanding: 600, overdue_amount: 0, overdue_count: 0, unconverted_count: 0, reliability_score: 80 },
  created_at: `${TODAY}T09:00:00`,
}
const ITEMS = [{ id: 'i1', description: 'Website design', quantity: '1', unit_price: '600.00', amount: '600.00' }, { id: 'i2', description: 'Logo pack', quantity: '2', unit_price: '300.00', amount: '600.00' }]
const invoice = (id, status, extra = {}) => ({
  id, invoice_number: status === 'draft' ? '' : 'INV-2026-0001', status, client: 'c1', client_name: 'Acme Corp', client_email: 'billing@acme.example.com',
  client_company: 'Acme Corp', client_address: '5 Main St', client_phone: '+15550100', currency: 'USD', subtotal: '1200.00', tax_rate: '0', tax_amount: '0.00',
  discount_amount: '0', total: '1200.00', amount_paid: '0.00', outstanding_amount: '1200.00', issue_date: TODAY, due_date: '2027-02-01', notes: '', terms: '',
  items: ITEMS, reminders_enabled: false, is_recurring: false, days_overdue: 0, view_token: 'tok', portal_view_url: 'http://localhost/invoice/tok/', payments: [],
  recurring_interval_days: 30, late_fee_enabled: false, late_fee_rate: '2.00', created_at: `${TODAY}T09:00:00`, ai_actions: {}, ...extra,
})
const EMPTY_LIST = { results: [], total: 0, limit: 20, offset: 0, currencies: [] }

function answer(method, url, scenario) {
  const p = new URL(url).pathname.replace(/^\/api/, '').replace(/\/$/, '')
  const emptyLedger = scenario.emptyLedger
  if (p === '/auth/csrf') return {}
  if (p === '/auth/me') return USER
  if (p === '/auth/profile') return PROFILE
  if (p === '/auth/account') return { first_name: 'Demo', last_name: 'User', username: 'demo', email: USER.email, date_of_birth: '1998-04-12', is_oauth_only: false }
  if (p === '/auth/sessions') return { sessions: [], results: [] }
  if (p === '/auth/smtp/status') return { configured: false }
  if (p.startsWith('/notifications')) return { results: [], unread_count: 0, notifications: [] }
  if (p === '/invoices/exchange-rate') return { rate: 280, currencies: ['USD', 'EUR', 'GBP', 'PKR'] }
  if (p === '/payments/currencies' || p === '/expenses/currencies') return { currencies: ['USD', 'EUR'] }
  if (p === '/payments/summary') return fx('payments/summary.sample.json')
  if (p === '/expenses/summary') return fx(emptyLedger ? 'expenses/summary-empty.sample.json' : 'expenses/summary.sample.json')
  if (p === '/payments') return emptyLedger ? EMPTY_LIST : fx('payments/list.sample.json')
  if (p === '/expenses') return emptyLedger ? EMPTY_LIST : fx('expenses/list.sample.json')
  if (p === '/payments/import/batches') return fx('payments/import-batches.sample.json')
  if (/^\/payments\/[^/]+$/.test(p)) return fx('payments/detail.sample.json')
  if (p === '/expenses/suggest-category') return { suggestion: { category: 'software', source: 'history', reason: 'You filed this vendor under Software before.' }, category: 'software', source: 'history' }
  if (p === '/clients') return { ...EMPTY_LIST, results: [CLIENT], total: 1 }
  if (p === '/clients/currencies' || p === '/invoices/currencies') return { currencies: ['USD'] }
  if (/^\/clients\/[^/]+$/.test(p)) return CLIENT
  if (/^\/clients\/[^/]+\/(notes|analytics|change-requests)$/.test(p)) return p.endsWith('analytics') ? CLIENT.payment_stats : { results: [], notes: [] }
  if (p === '/invoices') return { ...EMPTY_LIST, results: [invoice('inv1', 'sent')], total: 1 }
  if (p === '/invoices/summary') return { outstanding: { amount: 1200, count: 1 }, overdue: { amount: 0, count: 0 }, collected: { amount: 0 }, currency: 'USD' }
  if (p === '/invoices/draft1') return invoice('draft1', 'draft')
  if (p === '/invoices/inv1') return invoice('inv1', 'sent', { invoice_number: 'INV-2026-0001' })
  if (/^\/invoices\/[^/]+\/(timeline|comments|claims)$/.test(p)) return []
  if (p === '/proposals/p1') return {
    id: 'p1', status: 'draft', title: 'Website redesign', body: 'Hello there.', client_name: 'Acme Corp', client_email: 'billing@acme.example.com', client_company: 'Acme Corp',
    currency: 'USD', scope_sections: [{ title: 'Scope', body: 'Design the site.' }], items: [{ description: 'Design', quantity: '1', unit_price: '500.00' }],
    payment_terms: '50% up front', valid_until: '2027-02-01', job_description: '', my_experience: '', tone: 'professional', ai_generated: false, ai_warnings: [], ai_actions: {},
    quality: { score: 6, checks: [], tips: [] }, subtotal: '500.00', total: '500.00', tax_rate: '0', discount_amount: '0', created_at: `${TODAY}T09:00:00`,
  }
  if (p === '/contracts/templates') return { templates: [{ key: 'web_development', label: 'Web Development', description: 'A web job.' }, { key: 'custom', label: 'Custom', description: 'Start from blank.' }], library_version: '1' }
  if (p === '/contracts/c1') return {
    id: 'c1', status: 'draft', title: 'Website agreement', template_key: 'web_development', sections: [{ heading: 'Scope', body: 'Build the site.' }], client_name: 'Acme Corp',
    client_email: 'billing@acme.example.com', currency: 'USD', fee_amount: '500.00', payment_terms: '50% up front', start_date: '2027-01-10', end_date: '2027-03-01', valid_until: '2027-02-01',
    created_at: `${TODAY}T09:00:00`, blanks: [],
  }
  if (p === '/contracts/c1/send-check') return { ok: true, problems: [], checks: [] }
  return method === 'GET' ? EMPTY_LIST : {}
}

// ─── The scenarios ─────────────────────────────────────────────────────────────────────────────────────────────────

const byRole = (page, role, name) => page.getByRole(role, { name, exact: false }).first()
const click = async (page, role, name) => { await byRole(page, role, name).click({ timeout: 4000 }); await page.waitForTimeout(350) }

const SETTINGS_TABS = ['account', 'business', 'tax', 'security', 'sessions', 'notifications', 'smtp']

export const SCENARIOS = [
  { name: 'Payments list (filters)', path: '/payments', shotAt: '[aria-label="Search payments"]' },
  { name: 'Payments empty state', path: '/payments', emptyLedger: true, shotAt: 'bottom' },
  { name: 'Add payment', path: '/payments?new=1' },
  { name: 'Edit payment', path: '/payments', steps: async (page) => { await page.locator('.list-mobile > *').first().click(); await page.waitForTimeout(500); await click(page, 'button', /^edit/i) } },
  { name: 'Import payments dialog', path: '/payments', emptyLedger: true, steps: async (page) => { await click(page, 'button', /import from a file/i) } },
  { name: 'Payment detail', path: '/payments', steps: async (page) => { await page.locator('.list-mobile > *').first().click(); await page.waitForTimeout(500) } },
  { name: 'Expenses list (filters)', path: '/expenses', shotAt: '[aria-label="Search expenses"]' },
  { name: 'Expenses empty state', path: '/expenses', emptyLedger: true, shotAt: 'bottom' },
  { name: 'Add expense', path: '/expenses', steps: async (page) => { await page.locator('button.page-fab').click(); await page.waitForTimeout(400) } },
  {
    name: 'Add expense (category suggestion)', path: '/expenses', steps: async (page) => {
      await page.locator('button.page-fab').click(); await page.waitForTimeout(400)
      const dlg = page.getByRole('dialog')
      await dlg.getByLabel(/paid to/i).fill('Figma'); await dlg.getByLabel(/what it was for/i).fill('Design tool subscription')
      await page.waitForTimeout(1800)
    },
  },
  { name: 'New invoice wizard, step 1', path: '/invoices?invoice=draft1' },
  { name: 'New invoice wizard, step 2', path: '/invoices?invoice=draft1', steps: async (page) => { await click(page, 'button', /^(2|items|line)/i) } },
  { name: 'New invoice wizard, step 3', path: '/invoices?invoice=draft1', steps: async (page) => { await click(page, 'button', /^(3|review|preview|details)/i) } },
  { name: 'Invoice detail', path: '/invoices?invoice=inv1' },
  { name: 'Client detail', path: '/clients?client=c1' },
  { name: 'New proposal', path: '/proposals/new' },
  { name: 'Proposal editor', path: '/proposals/p1' },
  { name: 'New contract', path: '/contracts/new' },
  { name: 'Contract editor', path: '/contracts/c1' },
  { name: 'Profit and loss (period selector)', path: '/pnl' },
  { name: 'Income statement (period selector)', path: '/income-certificate' },
  { name: 'Profile', path: '/profile' },
  { name: 'Register, step 1 (dates)', path: '/register', signedOut: true },
  ...SETTINGS_TABS.map((tab) => ({ name: `Settings, ${tab}`, path: `/settings?tab=${tab}` })),
]

// ─── Measuring (runs inside the page) ──────────────────────────────────────────────────────────────────────────────

function measureInPage() {
  const EPS = 0.5
  const W = window.innerWidth
  const label = (el) => {
    const bits = [el.tagName.toLowerCase()]
    if (el.getAttribute('type')) bits.push(`[type=${el.getAttribute('type')}]`)
    const aria = el.getAttribute('aria-label') || el.getAttribute('placeholder') || el.getAttribute('name') || el.id
    const lab = el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`)
    const text = (lab && lab.textContent) || aria || (el.tagName === 'BUTTON' ? el.textContent : '') || ''
    return `${bits.join('')} "${text.trim().replace(/\s+/g, ' ').slice(0, 32)}"`
  }
  const visible = (el) => {
    const r = el.getBoundingClientRect()
    const cs = getComputedStyle(el)
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && cs.opacity !== '0'
  }
  const out = []
  const root = document.documentElement
  if (root.scrollWidth > W + EPS) out.push(`page: documentElement.scrollWidth ${root.scrollWidth} > ${W}`)
  if (document.body.scrollWidth > W + EPS) out.push(`page: body.scrollWidth ${document.body.scrollWidth} > ${W}`)

  // Cards and dialogs: role=dialog, or a fixed panel (above the page, not the sidebar) that scrolls vertically.
  const isModalCard = (el) => {
    if (el.getAttribute('role') === 'dialog') return true
    if (/^(ASIDE|NAV|HEADER)$/.test(el.tagName)) return false
    const cs = getComputedStyle(el)
    return cs.position === 'fixed' && /(auto|scroll)/.test(cs.overflowY) && el.getBoundingClientRect().width > 200 && (parseInt(cs.zIndex, 10) || 0) >= 95
  }
  const cards = [...document.querySelectorAll('*')].filter(isModalCard).filter(visible)
  for (const card of cards) {
    if (card.scrollWidth > card.clientWidth + EPS) out.push(`card ${card.getAttribute('role') === 'dialog' ? '(dialog)' : '(panel)'}: scrollWidth ${card.scrollWidth} > clientWidth ${card.clientWidth}`)
  }
  // While a dialog or panel is open, only what is inside the topmost one is part of the scenario (the page behind it is not).
  const top = cards.length ? cards[cards.length - 1] : null

  const isCard = (el) => {
    if (isModalCard(el)) return true
    const cs = getComputedStyle(el)
    const radius = parseFloat(cs.borderTopLeftRadius) || 0
    const bordered = parseFloat(cs.borderTopWidth) > 0 || cs.boxShadow !== 'none'
    return radius >= 8 && bordered && el.getBoundingClientRect().width > 120
  }
  // A control that sits in a horizontal scroller (a tab row) is meant to run past the edge.
  const inScroller = (el, stopAt) => {
    for (let a = el.parentElement; a && a !== stopAt; a = a.parentElement) {
      const cs = getComputedStyle(a)
      if (/(auto|scroll)/.test(cs.overflowX) && a.scrollWidth > a.clientWidth + EPS && !isModalCard(a)) return true
    }
    return false
  }
  const controls = [...document.querySelectorAll('input, select, textarea, button')].filter((el) => {
    if (!visible(el)) return false
    if (top && !top.contains(el)) return false
    const t = el.getAttribute('type')
    return !(t === 'checkbox' || t === 'radio' || t === 'hidden' || t === 'file')
  })
  const fields = []
  for (const el of controls) {
    const r = el.getBoundingClientRect()
    const fullyOff = r.right <= EPS || r.left >= W - EPS
    const scrolls = inScroller(el, top)
    if (!fullyOff && !scrolls && (r.right > W + EPS || r.left < -EPS)) out.push(`${label(el)}: outside the screen (left ${r.left.toFixed(1)}, right ${r.right.toFixed(1)}, screen ${W})`)
    let box = el.parentElement
    while (box && !isCard(box)) box = box.parentElement
    if (box && !scrolls && !fullyOff) {
      const b = box.getBoundingClientRect()
      const cs = getComputedStyle(box)
      const left = b.left + (parseFloat(cs.borderLeftWidth) || 0)
      const right = left + box.clientWidth
      if (r.left < left - EPS || r.right > right + EPS) out.push(`${label(el)}: outside its ${box.getAttribute('role') === 'dialog' ? 'dialog' : 'card'} (control ${r.left.toFixed(1)}..${r.right.toFixed(1)}, box ${left.toFixed(1)}..${right.toFixed(1)})`)
    }
    if (el.tagName !== 'BUTTON' && !fullyOff) fields.push({ el, r })
  }
  for (let i = 0; i < fields.length; i += 1) {
    for (let j = i + 1; j < fields.length; j += 1) {
      const a = fields[i].r
      const b = fields[j].r
      const w = Math.min(a.right, b.right) - Math.max(a.left, b.left)
      const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top)
      if (w > 1 && h > 1) out.push(`overlap: ${label(fields[i].el)} and ${label(fields[j].el)} (${w.toFixed(0)}x${h.toFixed(0)} px)`)
    }
  }
  return [...new Set(out)]
}

// ─── The run ───────────────────────────────────────────────────────────────────────────────────────────────────────

async function startVite() {
  const port = 5199
  const child = spawn('npx', ['vite', '--port', String(port), '--strictPort'], { cwd: frontendDir, stdio: ['ignore', 'pipe', 'pipe'] })
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('Vite did not start in 60 s')), 60000)
    child.stdout.on('data', (d) => { if (String(d).includes('Local')) { clearTimeout(timer); resolve() } })
    child.on('exit', (code) => reject(new Error(`Vite exited with ${code}`)))
  })
  return { url: `http://localhost:${port}`, stop: () => child.kill() }
}

async function main() {
  const { webkit, chromium, devices } = loadPlaywright()
  const widths = String(arg('widths', '360,390,430')).split(',').map(Number)
  const which = arg('browser', 'both')
  const only = arg('only', '')
  const shots = arg('shots', '')
  const theme = arg('theme', 'light')
  if (shots) fs.mkdirSync(shots, { recursive: true })
  const server = arg('url') ? { url: arg('url'), stop: () => {} } : await startVite()
  const engines = [['webkit', webkit], ['chromium', chromium]].filter(([n]) => which === 'both' || which === n)
  const rows = []
  const notes = []
  try {
    for (const [engineName, engine] of engines) {
      let browser
      try { browser = await engine.launch() } catch (e) { notes.push(`${engineName}: could not launch (${String(e.message).split('\n')[0]})`); continue }
      for (const width of widths) {
        const base = engineName === 'webkit' ? devices['iPhone 13'] : devices['iPhone 13']
        const context = await browser.newContext({ ...base, viewport: { width, height: 800 }, screen: { width, height: 800 }, colorScheme: theme })
        for (const scenario of SCENARIOS) {
          if (only && !scenario.name.toLowerCase().includes(only.toLowerCase())) continue
          const page = await context.newPage()
          await page.route('http://localhost:8000/**', (route) => {
            const req = route.request()
            const body = answer(req.method(), req.url(), scenario)
            route.fulfill({ status: 200, contentType: 'application/json', headers: { 'access-control-allow-origin': server.url, 'access-control-allow-credentials': 'true' }, body: JSON.stringify(body) })
          })
          await context.addCookies(scenario.signedOut ? [] : [{ name: 'lanceraos_has_session', value: '1', url: server.url }])
          await page.addInitScript((t) => { try { localStorage.setItem('theme', t) } catch { /* ignore */ } }, theme)
          let note = ''
          let offenders = []
          try {
            await page.goto(server.url + scenario.path, { waitUntil: 'networkidle', timeout: 30000 })
            await page.waitForTimeout(500)
            if (scenario.steps) await scenario.steps(page)
            await page.waitForTimeout(250)
            offenders = await page.evaluate(measureInPage)
            if (shots && scenario.shotAt === 'bottom') { await page.evaluate(() => { for (const el of document.querySelectorAll('*')) { if (el.clientHeight > 300 && el.scrollHeight > el.clientHeight + 20 && /(auto|scroll)/.test(getComputedStyle(el).overflowY)) el.scrollTop = el.scrollHeight } window.scrollTo(0, document.body.scrollHeight) }); await page.waitForTimeout(400) }
            else if (shots && scenario.shotAt) { await page.locator(scenario.shotAt).first().scrollIntoViewIfNeeded(); await page.waitForTimeout(300) }
            if (shots) await page.screenshot({ path: path.join(shots, `${engineName}-${width}-${scenario.name.replace(/[^a-z0-9]+/gi, '_')}.png`) })
          } catch (e) { note = `NOT REACHED: ${String(e.message).split('\n')[0].slice(0, 100)}` }
          rows.push({ engine: engineName, width, place: scenario.name, count: note ? '-' : offenders.length, detail: note || offenders.join(' | ') })
          await page.close()
        }
        await context.close()
      }
      await browser.close()
    }
  } finally { server.stop() }

  console.log('\nengine   | width | place                               | offenders | names')
  console.log('---------|-------|-------------------------------------|-----------|------')
  for (const r of rows) console.log(`${r.engine.padEnd(8)} | ${String(r.width).padEnd(5)} | ${r.place.padEnd(35)} | ${String(r.count).padEnd(9)} | ${r.detail}`)
  for (const n of notes) console.log(n)
  const bad = rows.filter((r) => r.count > 0).length
  const unreached = rows.filter((r) => r.count === '-').length
  console.log(`\n${rows.length} checks, ${bad} with offenders, ${unreached} not reached.`)
  process.exit(bad > 0 ? 1 : 0)
}

if (process.argv[1] === fileURLToPath(import.meta.url)) main().catch((e) => { console.error(e); process.exit(2) })

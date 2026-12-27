// frontend/scripts/themeContrast.mjs
// WCAG 2 contrast of the five status text tokens against the real surfaces in src/styles/theme.css.
// Usage: node scripts/themeContrast.mjs        (prints the table; exit code 1 if a LIGHT value fails 4.5)
// The same functions are imported by src/styles/__tests__/statusContrast.test.js.
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, resolve } from 'node:path'

const HERE = dirname(fileURLToPath(import.meta.url))
export const THEME_CSS = resolve(HERE, '../src/styles/theme.css')
export const MIN_RATIO = 4.5
export const STATUSES = ['green', 'amber', 'red', 'blue', 'gray']
export const SURFACES = ['--bg-page', '--bg-surface', '--bg-surface-2', '--bg-surface-3', '--surface']

// The body of the first rule whose selector line contains `selector` (braces are never nested in theme.css).
export function blockFor(css, selector) {
  const at = css.indexOf(selector)
  if (at < 0) throw new Error(`selector not found: ${selector}`)
  const open = css.indexOf('{', at)
  const close = css.indexOf('}', open)
  return css.slice(open + 1, close)
}

export function tokensIn(body) {
  const out = {}
  const text = body.replace(/\/\*[\s\S]*?\*\//g, '')
  for (const m of text.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) out[m[1]] = m[2].trim()
  return out
}

export function parseColor(value) {
  const v = value.trim()
  let m = v.match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/i)
  if (m) {
    let h = m[1]
    if (h.length === 3) h = h.split('').map((c) => c + c).join('')
    return { r: parseInt(h.slice(0, 2), 16), g: parseInt(h.slice(2, 4), 16), b: parseInt(h.slice(4, 6), 16), a: 1 }
  }
  m = v.match(/^rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)$/i)
  if (m) return { r: +m[1], g: +m[2], b: +m[3], a: m[4] === undefined ? 1 : +m[4] }
  throw new Error(`cannot parse colour: ${value}`)
}

export function over(fg, bg) {
  const a = fg.a
  return { r: fg.r * a + bg.r * (1 - a), g: fg.g * a + bg.g * (1 - a), b: fg.b * a + bg.b * (1 - a), a: 1 }
}

function lin(c) {
  const s = c / 255
  return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
}
export function luminance({ r, g, b }) {
  return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
}
export function ratio(c1, c2) {
  const [a, b] = [luminance(c1), luminance(c2)].sort((x, y) => y - x)
  return (a + 0.05) / (b + 0.05)
}

// Everything a theme defines that this check needs: { tokens, surfaces }.
export function themeTokens(css, theme) {
  const light = tokensIn(blockFor(css, ':root,\n[data-theme="light"]'))
  const dark = tokensIn(blockFor(css, '[data-theme="dark"] {'))
  return theme === 'light' ? light : { ...light, ...dark }
}

// Rows: { theme, token, surface, kind: 'plain'|'tint', ratio, pass }
export function contrastRows(css, theme, overrides = {}) {
  const t = { ...themeTokens(css, theme), ...overrides }
  const rows = []
  for (const s of STATUSES) {
    const text = parseColor(t[`--status-${s}-text`])
    const tint = parseColor(t[`--status-${s}-bg`])
    for (const surf of SURFACES) {
      const base = parseColor(t[surf])
      const plain = ratio(text, base)
      rows.push({ theme, token: `--status-${s}-text`, surface: surf, kind: 'plain', ratio: plain, pass: plain >= MIN_RATIO })
      const tinted = ratio(text, over(tint, base))
      rows.push({ theme, token: `--status-${s}-text`, surface: `${surf} + ${s} tint`, kind: 'tint', ratio: tinted, pass: tinted >= MIN_RATIO })
    }
  }
  return rows
}

export function worstPerToken(rows) {
  const worst = {}
  for (const r of rows) if (!worst[r.token] || r.ratio < worst[r.token].ratio) worst[r.token] = r
  return worst
}

function table(rows) {
  return rows.map((r) => `${r.theme.padEnd(5)} ${r.token.padEnd(20)} ${r.surface.padEnd(30)} ${r.ratio.toFixed(2).padStart(6)}  ${r.pass ? 'pass' : 'FAIL'}`).join('\n')
}

const isMain = process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)
if (isMain) {
  const css = readFileSync(THEME_CSS, 'utf8')
  let failedLight = false
  for (const theme of ['light', 'dark']) {
    const rows = contrastRows(css, theme)
    console.log(`\n== ${theme} (worst surface per token) ==`)
    console.log(table(Object.values(worstPerToken(rows))))
    if (process.argv.includes('--all')) console.log('\n' + table(rows))
    if (theme === 'light' && rows.some((r) => !r.pass)) failedLight = true
  }
  process.exit(failedLight ? 1 : 0)
}

// src/pages/Dashboard.jsx
//
// /dashboard — the landing page (redesigned in DASH-1, laid out in two stacked columns in FIX-1).
//
//   header        greeting, date, ONE headline sentence computed by code (dashboardHelpers.headlineSentence), and three quick actions
//   key figures   ONE surface across the full width, four cells (Outstanding, Overdue, Paid this month, Active clients)
//   main column   Needs your attention (the hero), the compact income chart, Recent activity
//   side column   Financial health, Insights, Upcoming recurring invoices
//   rates         a closed <details> row at the very bottom ("Exchange rates")
//
// WHY TWO COLUMNS AND NOT ONE GRID OF ROWS (owner, 26 December 2026: "too many blank spaces"). In a grid of rows every row is as
// tall as its tallest card, so a six-row Needs-your-attention list beside Financial health leaves a blank block under the health
// card, and the same happens under a single Upcoming row. Any grid of rows does this whenever neighbouring cards hold unequal
// content, and real accounts always do. Two independent stacked columns put every card directly under the previous one in its own
// column (a 16px gap and nothing else); only the foot of the shorter column can end earlier. No card is stretched to match another.
//
// ONE request (GET /api/dashboard/summary/) feeds the figures, attention, chart, upcoming, recent and rates, so the page has one
// loading state and shows one consistent moment. Each section arrives with its own `available` flag: if the server could not build
// one section, only that section says so (with a Reload) and the rest render normally.
//
// Two surfaces own their OWN requests and are the exception: Insights (GET /api/dashboard/insights/, a model can take several
// seconds) and Financial health (GET /api/health/mini/). Both are always rendered in their column slot, so they stay MOUNTED while
// the summary loads, succeeds or fails, and never delay or hide the rest of the page.
//
// One column (<= 1199px): the two column wrappers become `display: contents` and every card gets an `order`, so what needs action
// comes before history: header and actions, figures (2 x 2 on a phone), Needs your attention, Financial health, Insights, Income
// chart, Upcoming recurring invoices, Recent activity, Exchange rates. The visual order therefore differs from the DOM order, as
// it already did before FIX-1 (DESIGN.md, "Dashboard layout").
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { RefreshCw } from 'lucide-react'

import api from '@/lib/api'
import useTitle from '@/hooks/useTitle'
import useAuthStore from '@/store/authStore'
import FosAlert from '@/components/FosAlert'
import DashboardAttentionCard from '@/components/DashboardAttentionCard'
import DashboardHealthCard from '@/components/DashboardHealthCard'
import DashboardIncomeChart from '@/components/DashboardIncomeChart'
import DashboardInsightsCard from '@/components/DashboardInsightsCard'
import DashboardKpiStrip from '@/components/DashboardKpiStrip'
import DashboardRatesRow from '@/components/DashboardRatesRow'
import DashboardRecentCard from '@/components/DashboardRecentCard'
import DashboardUpcomingCard from '@/components/DashboardUpcomingCard'
import { greetingLine, headlineSentence, longDate, QUICK_ACTIONS } from '@/pages/dashboardHelpers'

const LAYOUT_CSS = `
  .dash-page { transition: opacity var(--transition-fast); }
  .dash-layout { display: grid; gap: 16px; grid-template-columns: minmax(0, 2fr) minmax(0, 1fr); grid-template-areas: "figures figures" "main side" "rates rates"; }
  .dash-area-figures { grid-area: figures; } .dash-area-rates { grid-area: rates; }
  .dash-col { display: flex; flex-direction: column; gap: 16px; align-self: start; min-width: 0; }
  .dash-col-main { grid-area: main; } .dash-col-side { grid-area: side; }
  .dash-actions { display: flex; flex-wrap: wrap; gap: 8px; }
  .dash-action { min-height: 44px; }
  .dash-figs { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .dash-fig + .dash-fig { border-left: 1px solid var(--border-subtle); }
  .dash-fig:first-child { border-radius: var(--radius-lg) 0 0 var(--radius-lg); }
  .dash-fig:last-child { border-radius: 0 var(--radius-lg) var(--radius-lg) 0; }
  .dash-link:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .dash-rates-summary::-webkit-details-marker { display: none; }
  .dash-rates-chevron { transition: transform var(--transition-fast); }
  .dash-rates[open] .dash-rates-chevron { transform: rotate(90deg); }
  @media (hover: hover) {
    .dash-fig:hover, .dash-row:hover, .dash-rates-summary:hover { background: var(--bg-surface-2); }
  }
  /* Below 1200px the content area (the sidebar takes about 220px of it) is too narrow for two columns or for four figures in a
     row: measured at 1100 and 1024px the side column fell to about 250px (Insights text ran ten lines tall) and a figure broke
     mid-number ("412,50 / 0"). One column, figures 2 x 2. */
  @media (max-width: 1199px) {
    .dash-layout { display: flex; flex-direction: column; }
    .dash-col { display: contents; }
    .dash-area-figures { order: 1; } .dash-area-attention { order: 2; } .dash-area-health { order: 3; } .dash-area-insights { order: 4; }
    .dash-area-chart { order: 5; } .dash-area-upcoming { order: 6; } .dash-area-recent { order: 7; } .dash-area-rates { order: 8; }
    .dash-figs { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .dash-fig:nth-child(odd) { border-left: 0; }
    .dash-fig:nth-child(n+3) { border-top: 1px solid var(--border-subtle); }
    .dash-fig:first-child { border-radius: var(--radius-lg) 0 0 0; } .dash-fig:nth-child(2) { border-radius: 0 var(--radius-lg) 0 0; }
    .dash-fig:nth-child(3) { border-radius: 0 0 0 var(--radius-lg); } .dash-fig:last-child { border-radius: 0 0 var(--radius-lg) 0; }
  }
  /* Two cells side by side leave ~140px for a figure at phone width: the icon moves above the text and the figure shrinks so
     "PKR 1,442,372" stays on one line. */
  @media (max-width: 480px) {
    .dash-fig { flex-direction: column; gap: 8px !important; padding: 14px 12px !important; }
    .dash-fig-value { font-size: 1.1rem !important; }
    .dash-action { flex: 1 1 auto; justify-content: center; }
    /* A phone row has no room for the client name beside the amount: let it wrap rather than cut it off. */
    .dash-row-primary { white-space: normal !important; overflow-wrap: anywhere; }
  }
  @media (prefers-reduced-motion: reduce) {
    .dash-page, .dash-page * { transition: none !important; animation: none !important; }
  }
`

export default function Dashboard() {
  useTitle('LanceraOS | Dashboard')
  const user = useAuthStore((s) => s.user)
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const latestRequestId = useRef(0)

  // A late response never lands after the page is gone or after a newer request (Retry) was started.
  useEffect(() => {
    load()
    return () => { latestRequestId.current += 1 }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function load() {
    const requestId = ++latestRequestId.current
    setLoading(true)
    setError(null)
    try {
      const response = await api.get('/dashboard/summary/')
      if (requestId !== latestRequestId.current) return
      setData(response.data)
    } catch {
      if (requestId !== latestRequestId.current) return
      setError('Failed to load your dashboard. Please try again.')
    } finally {
      if (requestId === latestRequestId.current) setLoading(false)
    }
  }

  const now = new Date()
  const showSkeleton = loading && !data
  const refetching = loading && !!data
  const headline = data ? headlineSentence(data.kpis, data.currency) : null

  return (
    <div className="dash-page" style={{ opacity: refetching ? 0.6 : 1 }} aria-busy={loading}>
      <style>{LAYOUT_CSS}</style>

      <header style={{ marginBottom: 20, display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 16, flexWrap: 'wrap' }}>
        <div style={{ minWidth: 0 }}>
          <h1 style={{ margin: 0, fontSize: '1.5rem', fontWeight: 700, color: 'var(--text-primary)' }}>{greetingLine(now, user)}</h1>
          <p style={{ margin: '2px 0 0', fontSize: '0.84rem', color: 'var(--text-tertiary)' }}>{longDate(now)}</p>
          {headline && <p style={{ margin: '10px 0 0', fontSize: '1rem', fontWeight: 600, color: 'var(--text-primary)', overflowWrap: 'anywhere' }}>{headline}</p>}
        </div>
        <nav aria-label="Quick actions" className="dash-actions">
          {QUICK_ACTIONS.map(({ key, label, to, Icon, primary }) => (
            <Link key={key} to={to} className={`fos-btn dash-link dash-action ${primary ? 'fos-btn-accent' : 'fos-btn-ghost'}`}>
              <Icon size={15} aria-hidden="true" /> {label}
            </Link>
          ))}
        </nav>
      </header>

      {error && (
        <FosAlert type="error" style={{ marginBottom: 16 }}>
          <span style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
            <span>{error}</span>
            <button type="button" className="fos-btn fos-btn-ghost" style={{ fontSize: '0.78rem', padding: '5px 10px', minHeight: 44 }} onClick={load} disabled={loading}>
              <RefreshCw size={13} aria-hidden="true" /> Retry
            </button>
          </span>
        </FosAlert>
      )}

      {/* One grid for every state, so the Insights and Financial health cards (which own their own requests) keep their slots,
          and stay MOUNTED, while the summary loads, succeeds or fails. */}
      <div className="dash-layout">
        {data ? <div className="dash-area-figures" style={{ minWidth: 0 }}><DashboardKpiStrip kpis={data.kpis} currency={data.currency} onReload={load} /></div>
          : showSkeleton ? <KpiSkeleton /> : null}
        <div className="dash-col dash-col-main">
          {data ? <DashboardAttentionCard className="dash-area-attention" attention={data.needs_attention} onReload={load} />
            : showSkeleton ? <SkeletonCard className="dash-area-attention" rows={3} height={44} /> : null}
          {data ? <DashboardIncomeChart className="dash-area-chart" trend={data.income_trend} currency={data.currency} onReload={load} />
            : showSkeleton ? <SkeletonCard className="dash-area-chart" rows={1} height={100} /> : null}
          {data ? <DashboardRecentCard className="dash-area-recent" activity={data.recent_activity} onReload={load} />
            : showSkeleton ? <SkeletonCard className="dash-area-recent" rows={3} /> : null}
        </div>
        <div className="dash-col dash-col-side">
          <DashboardHealthCard className="dash-area-health" />
          <DashboardInsightsCard className="dash-area-insights" />
          {data ? <DashboardUpcomingCard className="dash-area-upcoming" upcoming={data.upcoming_recurring} onReload={load} />
            : showSkeleton ? <SkeletonCard className="dash-area-upcoming" rows={2} /> : null}
        </div>
        {data ? <DashboardRatesRow className="dash-area-rates" rates={data.exchange_rates} onReload={load} />
          : showSkeleton ? <SkeletonCard className="dash-area-rates" rows={0} /> : null}
      </div>
    </div>
  )
}

function Bone({ height, width = '100%', style }) {
  return <div style={{ height, width, background: 'var(--bg-surface-3)', borderRadius: 'var(--radius-sm)', animation: 'skeleton-pulse 1.4s ease-in-out infinite', ...style }} />
}

function SkeletonCard({ className, rows = 3, height = 34 }) {
  return (
    <div className={className} style={{ background: 'var(--bg-surface)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-lg)', padding: '14px 18px', minWidth: 0 }}>
      <Bone height={14} width="40%" style={{ marginBottom: rows ? 14 : 0 }} />
      <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        {Array.from({ length: rows }, (_, i) => <Bone key={i} height={height} />)}
      </div>
    </div>
  )
}

// The key-figures surface drawn in grey (the cards below it have their own SkeletonCard in the same column slots), so nothing jumps.
function KpiSkeleton() {
  return (
    <div role="status" aria-label="Loading your dashboard" className="dash-area-figures dash-figs" style={{ background: 'var(--bg-surface)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-lg)' }}>
      {[0, 1, 2, 3].map((i) => (
        <div key={i} className="dash-fig" style={{ display: 'flex', gap: 12, padding: '16px 18px' }}>
          <Bone height={36} width={36} style={{ borderRadius: 'var(--radius-full)', flexShrink: 0 }} />
          <div style={{ flex: 1 }}>
            <Bone height={10} width="50%" style={{ marginBottom: 12 }} />
            <Bone height={26} width="70%" style={{ marginBottom: 8 }} />
            <Bone height={10} width="35%" />
          </div>
        </div>
      ))}
    </div>
  )
}

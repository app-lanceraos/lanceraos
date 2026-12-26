// src/pages/Dashboard.jsx
//
// /dashboard — the landing page (redesigned in Prompt DASH-1: six surfaces instead of eleven, what to do next first).
//
//   header        greeting, date, ONE headline sentence computed by code (dashboardHelpers.headlineSentence), and three quick actions
//   key figures   ONE surface, four cells (Outstanding, Overdue, Paid this month, Active clients)
//   attention     the hero: what needs action (2/3), beside Financial health (1/3)
//   chart         the compact six-month income chart (2/3); Insights (1/3) sits beside it and spans down beside the next card
//   recent        ONE card (2/3), two sections: Upcoming recurring invoices and Recent activity
//   rates         a closed <details> row at the very bottom ("Exchange rates")
//
// ONE request (GET /api/dashboard/summary/) feeds the figures, attention, chart, coming-up and rates, so the page has one loading
// state and shows one consistent moment. Each section arrives with its own `available` flag: if the server could not build one
// section, only that section says so (with a Reload) and the rest render normally.
//
// Two surfaces own their OWN requests and are the exception: Insights (GET /api/dashboard/insights/, a model can take several
// seconds) and Financial health (GET /api/health/mini/). Both are always rendered in their grid slot, so they stay MOUNTED while the
// summary loads, succeeds or fails, and never delay or hide the rest of the page.
//
// Phone order (<= 768px): header and actions, figures (2 x 2), Needs your attention, Financial health, Insights, chart, Coming up and
// recent, Exchange rates — what needs action comes before history.
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { RefreshCw } from 'lucide-react'

import api from '@/lib/api'
import useTitle from '@/hooks/useTitle'
import useAuthStore from '@/store/authStore'
import FosAlert from '@/components/FosAlert'
import DashboardAttentionCard from '@/components/DashboardAttentionCard'
import DashboardComingUpCard from '@/components/DashboardComingUpCard'
import DashboardHealthCard from '@/components/DashboardHealthCard'
import DashboardIncomeChart from '@/components/DashboardIncomeChart'
import DashboardInsightsCard from '@/components/DashboardInsightsCard'
import DashboardKpiStrip from '@/components/DashboardKpiStrip'
import DashboardRatesRow from '@/components/DashboardRatesRow'
import { greetingLine, headlineSentence, longDate, QUICK_ACTIONS } from '@/pages/dashboardHelpers'

const LAYOUT_CSS = `
  .dash-page { transition: opacity var(--transition-fast); }
  .dash-layout { display: grid; gap: 16px; grid-template-columns: repeat(3, minmax(0, 1fr));
    grid-template-areas: "figures figures figures" "attention attention health" "chart chart insights" "recent recent insights" "rates rates rates"; }
  /* Insights is a tall, narrow list: it spans the chart row and the coming-up row so the left column (about 200px of chart plus the
     card) balances it. The chart keeps its compact height instead of stretching, and Financial health, shorter than a full list of
     attention rows, sits at the top of its cell instead of drawing an empty box. */
  .dash-area-chart, .dash-area-health { align-self: start; }
  .dash-area-figures { grid-area: figures; } .dash-area-attention { grid-area: attention; } .dash-area-health { grid-area: health; }
  .dash-area-chart { grid-area: chart; } .dash-area-insights { grid-area: insights; } .dash-area-recent { grid-area: recent; } .dash-area-rates { grid-area: rates; }
  .dash-actions { display: flex; flex-wrap: wrap; gap: 8px; }
  .dash-action { min-height: 44px; }
  .dash-figs { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .dash-fig + .dash-fig { border-left: 1px solid var(--border-subtle); }
  .dash-fig:first-child { border-radius: var(--radius-lg) 0 0 var(--radius-lg); }
  .dash-fig:last-child { border-radius: 0 var(--radius-lg) var(--radius-lg) 0; }
  .dash-two { display: grid; gap: 24px; grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .dash-link:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .dash-rates-summary::-webkit-details-marker { display: none; }
  .dash-rates-chevron { transition: transform var(--transition-fast); }
  .dash-rates[open] .dash-rates-chevron { transform: rotate(90deg); }
  @media (hover: hover) {
    .dash-fig:hover, .dash-row:hover, .dash-rates-summary:hover { background: var(--bg-surface-2); }
  }
  @media (max-width: 768px) {
    .dash-layout { grid-template-columns: minmax(0, 1fr); grid-template-areas: none; }
    .dash-layout > * { grid-area: auto !important; }
    .dash-area-figures { order: 1; } .dash-area-attention { order: 2; } .dash-area-health { order: 3; } .dash-area-insights { order: 4; }
    .dash-area-chart { order: 5; } .dash-area-recent { order: 6; } .dash-area-rates { order: 7; }
    .dash-figs { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .dash-fig:nth-child(odd) { border-left: 0; }
    .dash-fig:nth-child(n+3) { border-top: 1px solid var(--border-subtle); }
    .dash-fig:first-child { border-radius: var(--radius-lg) 0 0 0; } .dash-fig:nth-child(2) { border-radius: 0 var(--radius-lg) 0 0; }
    .dash-fig:nth-child(3) { border-radius: 0 0 0 var(--radius-lg); } .dash-fig:last-child { border-radius: 0 0 var(--radius-lg) 0; }
    .dash-two { grid-template-columns: minmax(0, 1fr); gap: 20px; }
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
        {data ? <DashboardAttentionCard className="dash-area-attention" attention={data.needs_attention} onReload={load} />
          : showSkeleton ? <SkeletonCard className="dash-area-attention" rows={3} height={44} /> : null}
        <DashboardHealthCard className="dash-area-health" />
        {data ? <DashboardIncomeChart className="dash-area-chart" trend={data.income_trend} currency={data.currency} onReload={load} />
          : showSkeleton ? <SkeletonCard className="dash-area-chart" rows={1} height={100} /> : null}
        <DashboardInsightsCard className="dash-area-insights" />
        {data ? <DashboardComingUpCard className="dash-area-recent" upcoming={data.upcoming_recurring} activity={data.recent_activity} onReload={load} />
          : showSkeleton ? <SkeletonCard className="dash-area-recent" rows={3} /> : null}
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

// The key-figures surface drawn in grey (the cards below it have their own SkeletonCard in the same grid slots), so nothing jumps.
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

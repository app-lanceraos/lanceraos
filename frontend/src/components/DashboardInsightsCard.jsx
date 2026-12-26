// src/components/DashboardInsightsCard.jsx
//
// Up to three short insights about the freelancer's own numbers. CODE picked and calculated every fact and checked the
// model's wording on the server (apps/dashboard/insights.py); this card only shows the result. It owns its request, started
// on mount independently of the summary, so a slow model never delays the rest of the page and a failed summary never hides
// this card. The card is always rendered (loading, ready, empty and error all keep the card in its grid slot), so the layout
// never jumps.
//
// Every text is a plain React text node (escaped), whatever the model wrote. The "Written by AI" footer appears only when
// the server says some of the text was model-written (source ai or mixed).
import { useEffect, useRef, useState } from 'react'
import { BarChart3, Lightbulb, Sparkles } from 'lucide-react'

import api from '@/lib/api'
import {
  INSIGHTS_EMPTY_FALLBACK, INSIGHTS_FOOTER, INSIGHTS_SKELETON_ROWS, INSIGHTS_TIMEOUT_MS, showAiFooter,
} from '@/pages/dashboardHelpers'
import DashboardCard from './DashboardCard'
import DashboardUnavailable from './DashboardUnavailable'

export default function DashboardInsightsCard({ className }) {
  const [data, setData] = useState(null)
  const [state, setState] = useState('loading') // loading | ready | error
  const latestRequestId = useRef(0)

  // A late response never lands after unmount or after a newer request (Reload) was started.
  useEffect(() => {
    load()
    return () => { latestRequestId.current += 1 }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function load() {
    const requestId = ++latestRequestId.current
    setState('loading')
    try {
      const response = await api.get('/dashboard/insights/', { timeout: INSIGHTS_TIMEOUT_MS })
      if (requestId !== latestRequestId.current) return
      setData(response.data)
      setState('ready')
    } catch {
      if (requestId !== latestRequestId.current) return
      setState('error')
    }
  }

  return (
    <DashboardCard id="insights" title="Insights" subtitle="From your own numbers" className={className}>
      {state === 'loading' ? (
        <InsightsSkeleton />
      ) : state === 'error' || !data ? (
        <DashboardUnavailable onReload={load} />
      ) : data.status === 'empty' || data.insights.length === 0 ? (
        <div style={{ textAlign: 'center', padding: '12px 8px', color: 'var(--text-tertiary)' }}>
          <BarChart3 size={22} aria-hidden="true" style={{ marginBottom: 8, opacity: 0.5 }} />
          <p style={{ margin: 0, fontSize: '0.84rem', lineHeight: 1.5 }}>{data.empty_hint || INSIGHTS_EMPTY_FALLBACK}</p>
        </div>
      ) : (
        <>
          <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column' }}>
            {data.insights.map((item, index) => (
              <li key={item.fact} style={{ display: 'flex', gap: 10, minWidth: 0, padding: '10px 0', borderTop: index === 0 ? 'none' : '1px solid var(--border-subtle)' }}>
                <span aria-hidden="true" style={{ width: 26, height: 26, borderRadius: 'var(--radius-full)', background: 'var(--accent-glow)', color: 'var(--accent)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                  <Lightbulb size={14} />
                </span>
                <span style={{ minWidth: 0 }}>
                  <span style={{ display: 'block', fontSize: '0.84rem', lineHeight: 1.45, fontWeight: 600, color: 'var(--text-primary)', overflowWrap: 'anywhere' }}>{item.observation}</span>
                  <span style={{ display: 'block', margin: '3px 0 0', fontSize: '0.78rem', lineHeight: 1.45, color: 'var(--text-secondary)', overflowWrap: 'anywhere' }}>{item.suggestion}</span>
                </span>
              </li>
            ))}
          </ul>
          {showAiFooter(data.source) && (
            <p style={{ margin: '6px 0 0', display: 'flex', alignItems: 'flex-start', gap: 6, fontSize: '0.72rem', color: 'var(--text-tertiary)' }}>
              <Sparkles size={12} aria-hidden="true" style={{ flexShrink: 0, marginTop: 2 }} />
              <span>{INSIGHTS_FOOTER}</span>
            </p>
          )}
        </>
      )}
    </DashboardCard>
  )
}

// Same footprint as the ready state (the same vertical list, rows of about the same height) so nothing jumps when the text arrives.
function InsightsSkeleton() {
  const bone = (style) => ({ background: 'var(--bg-surface-3)', borderRadius: 'var(--radius-sm)', animation: 'skeleton-pulse 1.4s ease-in-out infinite', ...style })
  return (
    <div role="status" aria-label="Loading insights" style={{ display: 'flex', flexDirection: 'column' }}>
      {Array.from({ length: INSIGHTS_SKELETON_ROWS }, (_, i) => (
        <div key={i} style={{ display: 'flex', gap: 10, padding: '10px 0', borderTop: i === 0 ? 'none' : '1px solid var(--border-subtle)' }}>
          <div style={bone({ height: 26, width: 26, borderRadius: 'var(--radius-full)', flexShrink: 0 })} />
          <div style={{ flex: 1 }}>
            <div style={bone({ height: 12, width: '95%', marginBottom: 6 })} />
            <div style={bone({ height: 12, width: '70%', marginBottom: 8 })} />
            <div style={bone({ height: 10, width: '85%' })} />
          </div>
        </div>
      ))}
    </div>
  )
}

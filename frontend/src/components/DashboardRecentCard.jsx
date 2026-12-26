// src/components/DashboardRecentCard.jsx
//
// "Recent activity" (FIX-1: its own card, split out of the old "Coming up and recent"): at most five rows, the last 14 days,
// newest first. It sits in the main column, under the income chart. Activity sentences are built in the frontend from structured
// fields (dashboardHelpers.activitySentence) and rendered as React text, so a client name can never inject markup. Times are the
// server's naive Pakistan time, shown as written with the PKT label (no relative times). The empty state is ONE short line.
import { Link } from 'react-router-dom'

import { formatTimestampPkt } from '@/pages/proposalHelpers'
import { ACTIVITY_ROWS, activityLink, activityMeta, activitySentence, visuallyHidden } from '@/pages/dashboardHelpers'
import DashboardCard from './DashboardCard'
import DashboardUnavailable from './DashboardUnavailable'

export default function DashboardRecentCard({ activity, onReload, className }) {
  const shown = activity?.available ? activity.items.slice(0, ACTIVITY_ROWS) : []
  return (
    <DashboardCard id="recent" title="Recent activity" subtitle="Last 14 days" className={className}>
      {!activity?.available ? (
        <DashboardUnavailable onReload={onReload} />
      ) : shown.length === 0 ? (
        <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--text-tertiary)' }}>No activity in the last 14 days.</p>
      ) : (
        <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>
          {shown.map((item) => {
            const { Icon, label } = activityMeta(item.kind)
            return (
              <li key={`${item.kind}-${item.invoice_id || item.proposal_id}-${item.at}`}>
                <Link to={activityLink(item)} className="dash-link dash-row" style={{ display: 'flex', alignItems: 'flex-start', gap: 10, minHeight: 44, padding: '7px 6px', borderRadius: 'var(--radius-md)', textDecoration: 'none', color: 'inherit' }}>
                  <span aria-hidden="true" style={{ width: 28, height: 28, borderRadius: 'var(--radius-full)', background: 'var(--bg-surface-3)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0, color: 'var(--text-secondary)' }}>
                    <Icon size={14} />
                  </span>
                  <span style={{ minWidth: 0 }}>
                    <span style={visuallyHidden}>{label}: </span>
                    <span style={{ display: 'block', fontSize: '0.82rem', color: 'var(--text-primary)', overflowWrap: 'anywhere' }}>{activitySentence(item)}</span>
                    <span style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-tertiary)' }}>{formatTimestampPkt(item.at)}</span>
                  </span>
                </Link>
              </li>
            )
          })}
        </ul>
      )}
    </DashboardCard>
  )
}

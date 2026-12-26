// src/components/DashboardComingUpCard.jsx
//
// ONE card, two sections, no tabs (DASH-1): "Upcoming recurring invoices" (at most three rows, the next seven days, with a plain
// statement of what will happen on that day) and "Recent activity" (at most five rows, the last 14 days, newest first). Side by
// side on a desktop, stacked on a phone (.dash-two). Each section has its own "Couldn't load this section." with Reload, so one
// failing never hides the other. Activity sentences are built in the frontend from structured fields
// (dashboardHelpers.activitySentence) and rendered as React text, so a client name can never inject markup. Times are the
// server's naive Pakistan time, shown as written with the PKT label (no relative times).
import { Link } from 'react-router-dom'
import { Activity, CalendarClock } from 'lucide-react'

import { formatMoney } from '@/pages/invoiceHelpers'
import { formatTimestampPkt } from '@/pages/proposalHelpers'
import {
  ACTIVITY_ROWS, UPCOMING_ROWS, activityLink, activityMeta, activitySentence, autoSendText, formatIsoDayMonth, moreCount, upcomingLink, visuallyHidden,
} from '@/pages/dashboardHelpers'
import DashboardCard from './DashboardCard'
import DashboardUnavailable from './DashboardUnavailable'

const subHeading = { margin: '0 0 6px', fontSize: '0.74rem', fontWeight: 700, color: 'var(--text-tertiary)', textTransform: 'uppercase', letterSpacing: '0.05em' }
const emptyBox = { display: 'flex', alignItems: 'center', gap: 10, padding: '10px 0', color: 'var(--text-tertiary)' }

export default function DashboardComingUpCard({ upcoming, activity, onReload, className }) {
  return (
    <DashboardCard id="recent" title="Coming up and recent" className={className}>
      <div className="dash-two">
        <Upcoming upcoming={upcoming} onReload={onReload} />
        <Recent activity={activity} onReload={onReload} />
      </div>
    </DashboardCard>
  )
}

function Upcoming({ upcoming, onReload }) {
  const shown = upcoming?.available ? upcoming.items.slice(0, UPCOMING_ROWS) : []
  const more = upcoming?.available ? moreCount(upcoming.total_count, shown.length) : 0
  return (
    <div style={{ minWidth: 0 }}>
      <h3 style={subHeading}>Upcoming recurring invoices <span style={{ textTransform: 'none', letterSpacing: 0, fontWeight: 500 }}>· next 7 days</span></h3>
      {!upcoming?.available ? (
        <DashboardUnavailable onReload={onReload} />
      ) : shown.length === 0 ? (
        <div style={emptyBox}>
          <CalendarClock size={18} aria-hidden="true" style={{ opacity: 0.6, flexShrink: 0 }} />
          <p style={{ margin: 0, fontSize: '0.84rem' }}>No recurring invoices due in the next 7 days.</p>
        </div>
      ) : (
        <>
          <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>
            {shown.map((item) => (
              <li key={item.invoice_id}>
                <Link to={upcomingLink(item)} className="dash-link dash-row" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, minHeight: 44, padding: '6px 6px', borderRadius: 'var(--radius-md)', textDecoration: 'none', color: 'inherit' }}>
                  <span style={{ minWidth: 0 }}>
                    <span style={{ display: 'block', fontSize: '0.84rem', fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {formatIsoDayMonth(item.next_date)} · {item.invoice_number} · {item.client_name}
                    </span>
                    <span style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-tertiary)' }}>{autoSendText(item.auto_send)}</span>
                  </span>
                  <span style={{ flexShrink: 0, fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-primary)', fontVariantNumeric: 'tabular-nums' }}>{formatMoney(item.amount, item.currency)}</span>
                </Link>
              </li>
            ))}
          </ul>
          {more > 0 && <p style={{ margin: '4px 6px 0', fontSize: '0.76rem', color: 'var(--text-tertiary)' }}>and {more} more due in the next 7 days</p>}
        </>
      )}
    </div>
  )
}

function Recent({ activity, onReload }) {
  const shown = activity?.available ? activity.items.slice(0, ACTIVITY_ROWS) : []
  return (
    <div style={{ minWidth: 0 }}>
      <h3 style={subHeading}>Recent activity <span style={{ textTransform: 'none', letterSpacing: 0, fontWeight: 500 }}>· last 14 days</span></h3>
      {!activity?.available ? (
        <DashboardUnavailable onReload={onReload} />
      ) : shown.length === 0 ? (
        <div style={emptyBox}>
          <Activity size={18} aria-hidden="true" style={{ opacity: 0.6, flexShrink: 0 }} />
          <p style={{ margin: 0, fontSize: '0.84rem' }}>No activity in the last 14 days.</p>
        </div>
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
    </div>
  )
}

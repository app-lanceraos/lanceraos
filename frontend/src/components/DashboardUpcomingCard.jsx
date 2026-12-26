// src/components/DashboardUpcomingCard.jsx
//
// "Upcoming recurring invoices" (FIX-1: its own card, split out of the old "Coming up and recent"): at most three rows, the next
// seven days, each with a plain statement of what will happen on that day. It sits in the side column, under Insights. The empty
// state is ONE short line, not a tall box, so a quiet account leaves no blank space. A failed section says so with a Reload.
import { Link } from 'react-router-dom'

import { formatMoney } from '@/pages/invoiceHelpers'
import { UPCOMING_ROWS, autoSendText, formatIsoDayMonth, moreCount, upcomingLink } from '@/pages/dashboardHelpers'
import DashboardCard from './DashboardCard'
import DashboardUnavailable from './DashboardUnavailable'

export default function DashboardUpcomingCard({ upcoming, onReload, className }) {
  const shown = upcoming?.available ? upcoming.items.slice(0, UPCOMING_ROWS) : []
  const more = upcoming?.available ? moreCount(upcoming.total_count, shown.length) : 0
  return (
    <DashboardCard id="upcoming" title="Upcoming recurring invoices" subtitle="Next 7 days" className={className}>
      {!upcoming?.available ? (
        <DashboardUnavailable onReload={onReload} />
      ) : shown.length === 0 ? (
        <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--text-tertiary)' }}>Nothing due in the next 7 days.</p>
      ) : (
        <>
          <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>
            {shown.map((item) => (
              <li key={item.invoice_id}>
                <Link to={upcomingLink(item)} className="dash-link dash-row" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, minHeight: 44, padding: '6px 6px', borderRadius: 'var(--radius-md)', textDecoration: 'none', color: 'inherit' }}>
                  <span style={{ minWidth: 0 }}>
                    <span className="dash-row-primary" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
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
    </DashboardCard>
  )
}

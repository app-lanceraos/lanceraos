// src/components/DashboardAttentionCard.jsx
//
// The hero of the page: what needs action NOW. Overdue invoices, unread client messages and proposals still waiting for an
// answer, at most FIVE rows in all (dashboardHelpers.capAttentionRows; FIX-1: a longer card left blank space under its
// neighbours). Each row reads as an action: a severity icon, what it is, why it needs you, the amount when there is one, and a
// chevron; the whole row is a real link to the record. A group that lost rows (to the server's cap or to the five-row cap) keeps
// its TRUE count in its heading and ends with one "View all" link to the full list page. A count badge sits in the header, and the
// card carries an accent edge while the count is above zero (red when an invoice is overdue, the accent otherwise). Every group
// empty is one calm line.
import { Link } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, ChevronRight, FileText, MessageSquare } from 'lucide-react'

import { formatMoney } from '@/pages/invoiceHelpers'
import { formatTimestampPkt } from '@/pages/proposalHelpers'
import {
  attentionTotal, capAttentionRows, messageLink, moreCount, nothingNeedsAttention, overdueLink, proposalLink,
} from '@/pages/dashboardHelpers'
import DashboardCard from './DashboardCard'
import DashboardUnavailable from './DashboardUnavailable'

const SEVERITY = {
  high: { chip: 'var(--status-red-bg)', ink: 'var(--status-red-text)' },
  medium: { chip: 'var(--status-amber-bg)', ink: 'var(--status-amber-text)' },
  info: { chip: 'var(--status-blue-bg)', ink: 'var(--status-blue-text)' },
}

export default function DashboardAttentionCard({ attention, onReload, className }) {
  const usable = Boolean(attention?.available)
  const total = usable ? attentionTotal(attention) : 0
  const rows = usable ? capAttentionRows(attention) : null
  const edge = usable && total > 0 ? (attention.overdue_invoices.total_count > 0 ? 'var(--status-red)' : 'var(--accent)') : undefined
  const badge = usable && total > 0 ? (
    <span
      aria-label={`${total} item${total !== 1 ? 's' : ''} need${total === 1 ? 's' : ''} action`}
      style={{ background: 'var(--status-red-bg)', color: 'var(--status-red-text)', borderRadius: 'var(--radius-full)', padding: '2px 10px', fontSize: '0.78rem', fontWeight: 700, fontVariantNumeric: 'tabular-nums' }}
    >
      {total}
    </span>
  ) : null

  return (
    <DashboardCard id="attention" title="Needs your attention" className={className} edge={edge} action={badge}>
      {!usable ? (
        <DashboardUnavailable onReload={onReload} />
      ) : nothingNeedsAttention(attention) ? (
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '10px 0', color: 'var(--text-secondary)' }}>
          <CheckCircle2 size={22} aria-hidden="true" style={{ color: 'var(--status-green-text)', flexShrink: 0 }} />
          <p style={{ margin: 0, fontSize: '0.9rem' }}>You&apos;re all caught up. Nothing needs action right now.</p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <Group title="Overdue invoices" total={attention.overdue_invoices.total_count} shown={rows.overdue.length} moreTo="/invoices" moreLabel="overdue invoices">
            {rows.overdue.map((item) => (
              <Row key={item.id} to={overdueLink(item)} Icon={AlertTriangle} severity="high"
                primary={`${item.invoice_number} · ${item.client_name}`}
                secondary={`${item.days_overdue} day${item.days_overdue !== 1 ? 's' : ''} overdue`}
                trailing={formatMoney(item.outstanding, item.currency)} danger />
            ))}
          </Group>
          <Group title="Unread messages" total={attention.unread_messages.invoice_count} shown={rows.messages.length} moreTo="/invoices" moreLabel="invoices with unread messages">
            {rows.messages.map((item) => (
              <Row key={item.invoice_id} to={messageLink(item)} Icon={MessageSquare} severity="info"
                primary={`${item.invoice_number} · ${item.client_name}`}
                secondary={`Latest ${formatTimestampPkt(item.latest_at)}`}
                trailing={`${item.unread_count} unread`} />
            ))}
          </Group>
          <Group title="Proposals awaiting an answer" total={attention.proposals_awaiting.total_count} shown={rows.proposals.length} moreTo="/proposals" moreLabel="proposals">
            {rows.proposals.map((item) => (
              <Row key={item.id} to={proposalLink(item)} Icon={FileText} severity={item.is_expired ? 'high' : 'medium'}
                primary={`${item.title}${item.client_name ? ` · ${item.client_name}` : ''}`}
                secondary={`${item.status === 'viewed' ? 'Viewed' : 'Sent'} ${formatTimestampPkt(item.sent_at)}`}
                trailing={item.is_expired ? 'Expired' : null} danger={item.is_expired} />
            ))}
          </Group>
        </div>
      )}
    </DashboardCard>
  )
}

function Group({ title, total, shown, moreTo, moreLabel, children }) {
  if (total === 0) return null
  const more = moreCount(total, shown)
  return (
    <div>
      <h3 style={{ margin: '0 0 4px', display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.72rem', fontWeight: 700, color: 'var(--text-tertiary)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
        {title}
        <span style={{ background: 'var(--bg-surface-3)', color: 'var(--text-secondary)', borderRadius: 'var(--radius-full)', padding: '1px 8px', fontSize: '0.7rem' }}>{total}</span>
      </h3>
      {shown > 0 && <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>{children}</ul>}
      {more > 0 && (
        <Link to={moreTo} aria-label={`View all ${total} ${moreLabel}`} className="dash-link" style={{ display: 'inline-flex', alignItems: 'center', minHeight: 44, padding: '0 6px', fontSize: '0.8rem', color: 'var(--accent-text, var(--accent))', textDecoration: 'none', borderRadius: 4 }}>
          View all
        </Link>
      )}
    </div>
  )
}

function Row({ to, Icon, severity, primary, secondary, trailing, danger }) {
  const tone = SEVERITY[severity]
  return (
    <li>
      <Link to={to} className="dash-link dash-row" style={{ display: 'flex', alignItems: 'center', gap: 12, minHeight: 56, padding: '8px 8px', borderRadius: 'var(--radius-md)', textDecoration: 'none', color: 'inherit' }}>
        <span aria-hidden="true" style={{ width: 32, height: 32, borderRadius: 'var(--radius-full)', background: tone.chip, color: tone.ink, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
          <Icon size={16} />
        </span>
        <span style={{ minWidth: 0, flex: 1 }}>
          <span className="dash-row-primary" style={{ display: 'block', fontSize: '0.86rem', fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{primary}</span>
          <span style={{ display: 'block', fontSize: '0.74rem', color: danger ? 'var(--status-red-text)' : 'var(--text-tertiary)' }}>{secondary}</span>
        </span>
        {trailing && <span style={{ flexShrink: 0, fontSize: '0.82rem', fontWeight: 700, color: danger ? 'var(--status-red-text)' : 'var(--text-primary)', fontVariantNumeric: 'tabular-nums' }}>{trailing}</span>}
        <ChevronRight size={16} aria-hidden="true" style={{ flexShrink: 0, color: 'var(--text-tertiary)' }} />
      </Link>
    </li>
  )
}

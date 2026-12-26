// src/components/DashboardKpiStrip.jsx
//
// The four key figures as ONE surface with thin dividers (DASH-1). Each cell is a real <Link> (never a clickable div), so it is
// keyboard-reachable and opens in a new tab like any link. The delta line shows only when the server sent a percentage (a null
// pct_change means "no previous month to compare with", so nothing is invented). Every colour is a token; the icon chip is the
// status token's own tint. The dividers and the 2 x 2 phone layout are in the page's stylesheet (.dash-figs, .dash-fig).
import { Link } from 'react-router-dom'
import { AlertTriangle, ArrowDown, ArrowUp, Clock, Info, Users, Wallet } from 'lucide-react'

import { formatMoney } from '@/pages/invoiceHelpers'
import { KPI_LINKS, deltaView, invoiceNote, paymentNote } from '@/pages/dashboardHelpers'
import DashboardUnavailable from './DashboardUnavailable'

const count = (n, word) => `${n} ${word}${n !== 1 ? 's' : ''}`

const NEUTRAL = { chip: 'var(--status-gray-bg)', ink: 'var(--text-secondary)', value: 'var(--text-primary)' }

export default function DashboardKpiStrip({ kpis, currency, onReload }) {
  return (
    <section aria-label="Key figures" style={{ background: 'var(--bg-surface)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-lg)', minWidth: 0 }}>
      {!kpis?.available ? (
        <div style={{ padding: '14px 18px' }}><DashboardUnavailable onReload={onReload} /></div>
      ) : (
        <Figures kpis={kpis} currency={currency} />
      )}
    </section>
  )
}

function Figures({ kpis, currency }) {
  const { outstanding, overdue, paid_this_month: paid, active_clients: clients } = kpis
  return (
    <div className="dash-figs">
      <Figure
        label="Outstanding" to={KPI_LINKS.outstanding} Icon={Clock}
        tone={{ chip: 'var(--status-amber-bg)', ink: 'var(--status-amber-text)', value: 'var(--text-primary)' }}
        value={formatMoney(outstanding.total, currency)} caption={count(outstanding.count, 'invoice')}
        note={outstanding.unconverted_count > 0 ? invoiceNote(outstanding.unconverted_count) : null}
      />
      <Figure
        label="Overdue" to={KPI_LINKS.overdue} Icon={AlertTriangle}
        tone={overdue.count > 0 ? { chip: 'var(--status-red-bg)', ink: 'var(--status-red-text)', value: 'var(--status-red-text)' } : NEUTRAL}
        value={formatMoney(overdue.total, currency)} caption={count(overdue.count, 'invoice')}
        note={overdue.unconverted_count > 0 ? invoiceNote(overdue.unconverted_count) : null}
      />
      <Figure
        label="Paid this month" to={KPI_LINKS.paid_this_month} Icon={Wallet}
        tone={{ chip: 'var(--status-green-bg)', ink: 'var(--status-green-text)', value: 'var(--text-primary)' }}
        value={formatMoney(paid.total, currency)} caption={count(paid.count, 'payment')}
        delta={deltaView(paid.pct_change)}
        note={paid.unconverted_count > 0 ? paymentNote(paid.unconverted_count) : null}
      />
      <Figure
        label="Active clients" to={KPI_LINKS.active_clients} Icon={Users}
        tone={{ chip: 'var(--status-blue-bg)', ink: 'var(--status-blue-text)', value: 'var(--text-primary)' }}
        value={String(clients.count)} caption={clients.count !== 1 ? 'clients' : 'client'}
      />
    </div>
  )
}

function Figure({ label, value, caption, to, tone, Icon, delta, note }) {
  return (
    <Link to={to} className="dash-link dash-fig" style={{ display: 'flex', gap: 12, alignItems: 'flex-start', textDecoration: 'none', color: 'inherit', padding: '16px 18px', minWidth: 0, minHeight: 44 }}>
      <span aria-hidden="true" style={{ width: 36, height: 36, borderRadius: 'var(--radius-full)', background: tone.chip, color: tone.ink, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
        <Icon size={17} />
      </span>
      <span style={{ minWidth: 0, flex: 1 }}>
        <span style={{ display: 'block', fontSize: '0.7rem', fontWeight: 600, color: 'var(--text-tertiary)', textTransform: 'uppercase', letterSpacing: '0.06em' }}>{label}</span>
        <span className="dash-fig-value" style={{ display: 'block', margin: '4px 0 2px', fontSize: '1.65rem', fontWeight: 800, lineHeight: 1.1, color: tone.value, fontVariantNumeric: 'tabular-nums', overflowWrap: 'anywhere' }}>{value}</span>
        <span style={{ display: 'block', fontSize: '0.74rem', color: 'var(--text-tertiary)' }}>{caption}</span>
        {delta && (
          <span style={{ display: 'flex', alignItems: 'center', gap: 3, marginTop: 4, fontSize: '0.74rem', color: delta.up ? 'var(--status-green-text)' : 'var(--status-red-text)' }}>
            {delta.up ? <ArrowUp size={11} aria-hidden="true" /> : <ArrowDown size={11} aria-hidden="true" />}
            <span>{delta.text}</span>
          </span>
        )}
        {note && (
          <span style={{ display: 'flex', gap: 5, alignItems: 'flex-start', marginTop: 6, fontSize: '0.68rem', lineHeight: 1.4, color: 'var(--text-tertiary)' }}>
            <Info size={12} aria-hidden="true" style={{ flexShrink: 0, marginTop: 1 }} />
            <span>{note}</span>
          </span>
        )}
      </span>
    </Link>
  )
}

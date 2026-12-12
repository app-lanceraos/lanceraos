// src/pages/portal/PortalOverview.jsx
//
// /portal (index route under PortalShell.jsx) — Client Portal Redesign,
// Phase 2. Pure presentational page: PortalShell.jsx has already
// resolved the Overview fetch (freelancer identity, balances,
// needs-attention, recent invoices) before this component ever mounts,
// so there's no loading/error/session state to handle here — that's the
// shell's job. Reads the real GET /api/invoices/portal/overview/
// response shape exactly as apps/invoices/serializers_portal.py defines
// it (confirmed directly against views_portal.py's portal_overview,
// not assumed from any prior summary):
//   { freelancer: {business_name, logo}, client_name,
//     balances: [{currency, outstanding, paid}],
//     needs_attention: [{id, invoice_number, portal_view_url, currency,
//                         total, outstanding_amount, due_date, reasons: [...]}],
//     recent_invoices: [...PortalInvoiceListSerializer fields] }
import { CheckCircle2, Inbox } from 'lucide-react'

import useTitle from '@/hooks/useTitle'
import usePortalOverview from '@/hooks/usePortalOverview'
import { formatMoney } from '@/pages/invoiceHelpers'
import {
  ACCENT, BODY_TEXT, CARD_BG, CARD_BORDER, DIVIDER, ERROR, ERROR_TINT, MUTED_TEXT, NAVY,
  NEEDS_ATTENTION_REASON_LABELS, STATUS_LABELS,
} from './portalShared'
import BalancesSection, { cardStyle, sectionTitleStyle } from './PortalBalances'

function EmptyNotice({ icon: Icon, iconColor = MUTED_TEXT, children }) {
  return (
    <div style={{ ...cardStyle, textAlign: 'center', padding: '28px 18px' }}>
      <Icon size={24} style={{ color: iconColor, marginBottom: 8 }} />
      <p style={{ margin: 0, fontSize: '0.85rem', color: BODY_TEXT }}>{children}</p>
    </div>
  )
}

function ReasonBadge({ reason }) {
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center', fontSize: '0.68rem', fontWeight: 600,
      padding: '3px 8px', borderRadius: 999, background: ERROR_TINT, color: ERROR,
    }}>
      {NEEDS_ATTENTION_REASON_LABELS[reason] || reason}
    </span>
  )
}

function NeedsAttentionRow({ invoice }) {
  // What is still owed, not the invoice's value. The fallback is for a
  // backend that does not send outstanding_amount yet.
  const owed = invoice.outstanding_amount ?? invoice.total
  const partPaid = Number(owed) < Number(invoice.total)
  return (
    <a
      href={invoice.portal_view_url}
      style={{
        display: 'flex', flexDirection: 'column', gap: 6, textDecoration: 'none', color: 'inherit',
        padding: '12px 14px', borderRadius: 10, border: `1px solid ${CARD_BORDER}`, background: CARD_BG,
      }}
    >
      {/* Mobile audit fix (Phase 3.5): the invoice number had no
          truncation handling at all — inconsistent with
          RecentInvoiceRow's own already-correct minWidth:0 +
          flexShrink:0 pattern just below, and a real risk of an
          uneven-height row or an awkward wrap on a long invoice number
          at a narrow width. Matches that established pattern now. */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
        <p style={{ margin: 0, fontSize: '0.88rem', fontWeight: 700, color: NAVY, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {invoice.invoice_number || '(unnumbered)'}
        </p>
        <div style={{ textAlign: 'right', whiteSpace: 'nowrap', flexShrink: 0 }}>
          <p style={{ margin: 0, fontSize: '0.88rem', fontWeight: 700, color: NAVY }}>
            {formatMoney(owed, invoice.currency)}
          </p>
          {partPaid && (
            <p style={{ margin: '2px 0 0', fontSize: '0.72rem', color: MUTED_TEXT }}>
              of {formatMoney(invoice.total, invoice.currency)}
            </p>
          )}
        </div>
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
        {invoice.reasons.map((reason) => <ReasonBadge key={reason} reason={reason} />)}
      </div>
    </a>
  )
}

function RecentInvoiceRow({ invoice }) {
  return (
    <a
      href={invoice.portal_view_url}
      style={{
        display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12,
        padding: '12px 14px', borderRadius: 10, border: `1px solid ${DIVIDER}`, textDecoration: 'none', color: 'inherit',
      }}
    >
      <div style={{ minWidth: 0 }}>
        <p style={{ margin: 0, fontSize: '0.85rem', fontWeight: 700, color: NAVY }}>
          {invoice.invoice_number || '(unnumbered)'}
        </p>
        <p style={{ margin: '2px 0 0', fontSize: '0.72rem', color: MUTED_TEXT }}>
          {STATUS_LABELS[invoice.status] || invoice.status} · Due {invoice.due_date || '—'}
        </p>
      </div>
      <p style={{ margin: 0, fontSize: '0.85rem', fontWeight: 700, color: NAVY, flexShrink: 0 }}>
        {formatMoney(invoice.total, invoice.currency)}
      </p>
    </a>
  )
}

export default function PortalOverview() {
  useTitle('Overview — LanceraOS')
  const { overview } = usePortalOverview()

  // PortalShell only renders <Outlet/> (and therefore this page) once
  // its own Overview fetch has already succeeded — this null check is
  // defensive only, never a real state this page has to design for.
  if (!overview) return null

  const { client_name, balances, needs_attention, recent_invoices } = overview
  const hasAnyInvoices = recent_invoices.length > 0 || balances.length > 0

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 28 }}>
      <div>
        <h1 style={{ margin: 0, fontSize: '1.3rem', fontWeight: 700, color: NAVY }}>
          Hello, {client_name}
        </h1>
      </div>

      {!hasAnyInvoices ? (
        <EmptyNotice icon={Inbox}>
          You don't have any invoices yet. When they send you one, it'll show up here.
        </EmptyNotice>
      ) : (
        <>
          <BalancesSection balances={balances} />

          <section>
            <h2 style={sectionTitleStyle}>Needs Your Attention</h2>
            {needs_attention.length === 0 ? (
              <div style={{ ...cardStyle, display: 'flex', alignItems: 'center', gap: 10 }}>
                <CheckCircle2 size={18} style={{ color: ACCENT, flexShrink: 0 }} />
                <p style={{ margin: 0, fontSize: '0.85rem', color: BODY_TEXT }}>
                  You're all caught up — nothing needs your attention right now.
                </p>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {needs_attention.map((invoice) => <NeedsAttentionRow key={invoice.id} invoice={invoice} />)}
              </div>
            )}
          </section>

          {recent_invoices.length > 0 && (
            <section>
              <h2 style={sectionTitleStyle}>Recent Invoices</h2>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {recent_invoices.map((invoice) => <RecentInvoiceRow key={invoice.id} invoice={invoice} />)}
              </div>
            </section>
          )}
        </>
      )}
    </div>
  )
}

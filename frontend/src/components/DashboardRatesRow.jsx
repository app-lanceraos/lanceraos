// src/components/DashboardRatesRow.jsx
//
// The daily USD / EUR / GBP -> PKR rates as a native <details> row at the very bottom of the page, CLOSED by default (DASH-1):
// they were a card, but they are reference information, not something to act on. The summary says "Exchange rates"; open, it shows
// what the card showed. The rates come from ONE snapshot fetched each morning, so this says "Daily rate" and shows the snapshot's
// date — never "live". A snapshot older than three days gets an amber note. A failed section opens the row so its "Couldn't load
// this section." and Reload are visible, never hidden behind a closed summary.
import { AlertTriangle, ChevronRight } from 'lucide-react'

import { formatIsoDate, rateRowText } from '@/pages/dashboardHelpers'
import DashboardUnavailable from './DashboardUnavailable'

export default function DashboardRatesRow({ rates, onReload, className }) {
  const hasRates = rates?.available && rates.pairs.length > 0
  const subtitle = rates?.available && rates.date ? `Daily rate · updated ${formatIsoDate(rates.date)}` : 'Daily rate'
  return (
    <details open={rates?.available ? undefined : true} className={`dash-rates ${className || ''}`} style={{ background: 'var(--bg-surface)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-lg)', minWidth: 0 }}>
      <summary className="dash-link dash-rates-summary" style={{ display: 'flex', alignItems: 'center', gap: 8, minHeight: 44, padding: '0 18px', cursor: 'pointer', listStyle: 'none', borderRadius: 'var(--radius-lg)' }}>
        <ChevronRight size={16} aria-hidden="true" className="dash-rates-chevron" style={{ flexShrink: 0, color: 'var(--text-tertiary)' }} />
        <span style={{ fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)' }}>Exchange rates</span>
      </summary>
      <div style={{ padding: '4px 18px 14px' }}>
        {!rates?.available ? (
          <DashboardUnavailable onReload={onReload} />
        ) : !hasRates ? (
          <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--text-tertiary)' }}>No exchange rates yet.</p>
        ) : (
          <>
            <p style={{ margin: '0 0 4px', fontSize: '0.74rem', color: 'var(--text-tertiary)' }}>{subtitle}</p>
            <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>
              {rates.pairs.map((pair) => (
                <li key={pair.from} style={{ display: 'flex', justifyContent: 'space-between', padding: '7px 0', borderBottom: '1px solid var(--border-subtle)', fontSize: '0.84rem', color: 'var(--text-primary)', fontVariantNumeric: 'tabular-nums' }}>
                  {rateRowText(pair)}
                </li>
              ))}
            </ul>
            {rates.stale && (
              <p style={{ margin: '10px 0 0', display: 'flex', gap: 6, alignItems: 'flex-start', fontSize: '0.74rem', color: 'var(--status-amber-text)' }}>
                <AlertTriangle size={13} aria-hidden="true" style={{ flexShrink: 0, marginTop: 1 }} />
                <span>These rates are out of date — the daily update has missed a few days.</span>
              </p>
            )}
          </>
        )}
      </div>
    </details>
  )
}

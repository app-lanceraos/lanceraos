// src/components/ClientPickerList.jsx
//
// The drop-down of the saved-clients picker (see hooks/useClientPicker.js): the rows, and one line saying what
// happened when there are none, when the search failed, when it is running, or when more clients match than are shown.
// Used by the invoice form and by the proposal/contract client field. It renders inside a `position: relative`
// wrapper that also holds the field; the wrapper's Card must allow overflow (the UI-1 rule).
//
// One polite live region per picker, always mounted (a region added together with its text is not reliably announced).
// The visible lines are aria-hidden: the live region is what a screen reader hears, once.
import { useEffect } from 'react'

import { hoverProps } from '@/lib/hoverProps'

const LINE_STYLE = { margin: 0, padding: '10px 12px', fontSize: '0.75rem', color: 'var(--text-tertiary)' }
const VISUALLY_HIDDEN = {
  position: 'absolute', width: 1, height: 1, margin: -1, padding: 0, border: 0, overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap',
}

export default function ClientPickerList({ picker }) {
  const { showing, showingRows, results, activeIndex, message, moreLine, listboxId, pick } = picker

  useEffect(() => {
    if (activeIndex < 0) return
    document.getElementById(`${listboxId}-option-${activeIndex}`)?.scrollIntoView?.({ block: 'nearest' })
  }, [activeIndex, listboxId])

  const announcement = message || moreLine

  return (
    <>
      <div role="status" aria-live="polite" style={VISUALLY_HIDDEN}>{announcement}</div>
      {showing && (
        <div
          style={{ position: 'absolute', top: '100%', left: 0, right: 0, marginTop: 4, background: 'var(--bg-surface)', border: '1.5px solid var(--accent)', borderRadius: 'var(--radius-md)', boxShadow: '0 8px 24px rgba(0,0,0,0.15)', maxHeight: 220, overflowY: 'auto', zIndex: 5 }}
        >
          {message && <p aria-hidden="true" data-picker-line="message" style={LINE_STYLE}>{message}</p>}
          {showingRows && (
            <div role="listbox" id={listboxId} aria-label="Matching clients">
              {results.map((client, index) => (
                <div
                  role="option" key={client.id} id={`${listboxId}-option-${index}`} aria-selected={index === activeIndex}
                  onMouseDown={(e) => { e.preventDefault(); pick(client) }}
                  onClick={() => pick(client)}
                  style={{ padding: '10px 12px', borderBottom: '1px solid var(--border-subtle)', cursor: 'pointer', background: index === activeIndex ? 'var(--bg-surface-2)' : 'none' }}
                  {...hoverProps(
                    (e) => { e.currentTarget.style.background = 'var(--bg-surface-2)' },
                    (e) => { e.currentTarget.style.background = index === activeIndex ? 'var(--bg-surface-2)' : 'none' },
                  )}
                >
                  <span style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-primary)' }}>{client.name}</span>
                  <span style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-tertiary)' }}>{client.email}{client.company ? ` · ${client.company}` : ''}</span>
                </div>
              ))}
            </div>
          )}
          {moreLine && <p aria-hidden="true" data-picker-line="more" style={LINE_STYLE}>{moreLine}</p>}
        </div>
      )}
    </>
  )
}

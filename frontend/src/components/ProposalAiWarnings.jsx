// src/components/ProposalAiWarnings.jsx
//
// The "Check this text" card under an AI draft's text. The list is the server's `ai_warnings`
// (apps/proposals/guard.py, recomputed from the stored body on every read and every save), shown exactly as
// returned: the sentence is the guard's own and nothing here decides what is or is not a problem. It points at
// places to read again; it never claims the text is wrong.
//
// `detail` is the snippet the guard matched (or, for the tool rule, tool names from its own list). It can contain
// words from the model or the person, so it is only ever rendered as React text, and it is cut to a short quote.
// The card changes after every autosave, so it is deliberately not a live region and not role="alert": a screen
// reader user is not interrupted while typing.
import { useId } from 'react'
import { AlertTriangle } from 'lucide-react'

const DETAIL_SHOW_MAX = 120
const DEFAULT_HEADING = 'Check this text'
const DEFAULT_INTRO = 'These checks are made by software on your last saved text. They point at places to read again; they do not prove that anything is wrong.'

function shortDetail(detail) {
  if (typeof detail !== 'string') return ''
  const text = detail.trim()
  if (!text) return ''
  // Array.from counts characters, not UTF-16 units, so a cut never splits an emoji in half.
  const characters = Array.from(text)
  return characters.length > DETAIL_SHOW_MAX ? `${characters.slice(0, DETAIL_SHOW_MAX).join('')}…` : text
}

/**
 * @param {object} props
 * @param {Array<{rule: string, message: string, detail?: string}>} [props.warnings] - the server's `ai_warnings`
 * @param {boolean} [props.pending] - edits are waiting to be saved, so the list describes the last saved text
 * @param {string} [props.heading] - the card's heading (the rewrite panel says "Check before you use this")
 * @param {string} [props.intro] - the line under the heading, for a list that is not about the last saved text
 */
export default function ProposalAiWarnings({ warnings, pending = false, heading = DEFAULT_HEADING, intro = DEFAULT_INTRO }) {
  const headingId = useId()
  const items = Array.isArray(warnings)
    ? warnings.filter((warning) => warning && typeof warning.message === 'string' && warning.message)
    : []
  if (items.length === 0) return null

  return (
    <section
      aria-labelledby={headingId}
      style={{ marginTop: 12, padding: '12px 14px', background: 'var(--status-amber-bg)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)' }}
    >
      <h3 id={headingId} style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.86rem', fontWeight: 700, color: 'var(--text-primary)' }}>
        <AlertTriangle size={15} aria-hidden="true" style={{ color: 'var(--status-amber-text)', flexShrink: 0 }} />
        {heading}
      </h3>
      <p style={{ margin: '4px 0 8px', fontSize: '0.76rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
        {intro}
      </p>
      {pending && (
        <p style={{ margin: '0 0 8px', fontSize: '0.74rem', color: 'var(--status-amber-text)' }}>Based on your last saved text</p>
      )}
      <ul style={{ margin: 0, paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 8 }}>
        {items.map((warning, index) => {
          const detail = shortDetail(warning.detail)
          return (
            <li key={`${warning.rule || 'warning'}-${index}`} style={{ fontSize: '0.82rem', color: 'var(--text-primary)', lineHeight: 1.5, overflowWrap: 'anywhere' }}>
              {warning.message}
              {detail && (
                <span style={{ display: 'block', marginTop: 2, fontSize: '0.74rem', color: 'var(--text-secondary)' }}>Found: {detail}</span>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}

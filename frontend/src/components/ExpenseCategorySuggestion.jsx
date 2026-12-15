// src/components/ExpenseCategorySuggestion.jsx
//
// "Suggest a category", under the Category select of the expense form (Prompt AI-3D). It suggests and never chooses: the
// select changes only when the person presses "Use this category" (`onUse`). The answer comes from their own earlier
// expenses or, when those say nothing, from the AI (POST /expenses/suggest-category/, through useCategorySuggestion).
//
// The role="status" region is always in the page and its text arrives in it, so that a screen reader hears it. Focus:
// back to the button after an answer and after Dismiss, to the Category select after "Use this category".
import { useEffect, useId, useRef, useState } from 'react'
import { Check, Sparkles } from 'lucide-react'

import useCategorySuggestion from '@/hooks/useCategorySuggestion'
import {
  SUGGESTION_BUSY, SUGGESTION_CHOSEN, SUGGESTION_DISMISS, SUGGESTION_FROM_AI, SUGGESTION_STALE, SUGGESTION_USE,
  SUGGEST_BUTTON, SUGGEST_HINT, categorySetLine, historyLine, suggestedLine,
} from '@/pages/expensesHelpers'

const line = { margin: '6px 0 0', fontSize: '0.78rem', color: 'var(--text-secondary)', lineHeight: 1.5, overflowWrap: 'anywhere' }

/**
 * @param {object} props
 * @param {string} props.vendor - "Paid to", as the form holds it now
 * @param {string} props.description - "What it was for", as the form holds it now
 * @param {string} props.category - the form's current choice ('' for none)
 * @param {?string} props.expenseId - the expense being edited; null for a new one or a copy
 * @param {(categoryKey: string) => void} props.onUse - the person chose the suggestion
 * @param {boolean} [props.disabled] - the form is saving
 * @param {import('react').RefObject<HTMLSelectElement>} props.selectRef - the Category select
 */
export default function ExpenseCategorySuggestion({
  vendor, description, category, expenseId, onUse, disabled = false, selectRef,
}) {
  const { phase, result, notice, error, request, dismiss } = useCategorySuggestion({ expenseId })
  const [applied, setApplied] = useState(null) // null | the category "Use this category" set
  const hintId = useId()
  const buttonRef = useRef(null)
  const askedRef = useRef(false)

  // "Category set to …" is true only while the select still says so.
  if (applied && applied !== category) setApplied(null)

  const busy = phase === 'busy'
  const nothingTyped = !vendor.trim() && !description.trim()
  const stale = result !== null && (vendor !== result.askedFor.vendor || description !== result.askedFor.description)
  const chosen = result !== null && category === result.category

  // The button was disabled while the request ran, which can drop focus to <body>: put it back. Never taken from
  // wherever else the person has gone meanwhile.
  useEffect(() => {
    if (busy || !askedRef.current) return
    askedRef.current = false
    if (document.activeElement === document.body) buttonRef.current?.focus()
  }, [busy])

  const ask = () => {
    setApplied(null)
    askedRef.current = true
    request({ vendor, description })
  }
  const use = () => {
    onUse(result.category)
    setApplied(result.category)
    dismiss()
    selectRef.current?.focus()
  }
  const close = () => {
    dismiss()
    buttonRef.current?.focus()
  }

  return (
    <div style={{ marginTop: 8 }}>
      <button
        ref={buttonRef} type="button" className="fos-btn fos-btn-ghost" aria-describedby={hintId}
        disabled={busy || disabled || nothingTyped} onClick={ask}
      >
        {busy ? <span className="fos-spinner" aria-hidden="true" /> : <Sparkles size={15} aria-hidden="true" />} {SUGGEST_BUTTON}
      </button>
      <p id={hintId} className="fos-hint">{SUGGEST_HINT}</p>

      <div role="status">
        {busy && <p style={line}>{SUGGESTION_BUSY}</p>}
        {result && (
          <>
            <p style={{ ...line, fontSize: '0.86rem', fontWeight: 700, color: 'var(--text-primary)' }}>{suggestedLine(result.category)}</p>
            <p style={line}>{result.source === 'history' ? historyLine(result.basedOn) : SUGGESTION_FROM_AI}</p>
            {stale && <p style={{ ...line, color: 'var(--status-amber-text)' }}>{SUGGESTION_STALE}</p>}
            {!stale && chosen && <p style={line}>{SUGGESTION_CHOSEN}</p>}
          </>
        )}
        {notice && <p style={line}>{notice}</p>}
        {error && <p className="fos-error">{error}</p>}
        {applied && phase === 'idle' && !error && <p style={line}>{categorySetLine(applied)}</p>}
      </div>

      {result && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
          {!chosen && (
            <button type="button" className="fos-btn fos-btn-ghost" disabled={disabled || stale} onClick={use}>
              <Check size={14} aria-hidden="true" /> {SUGGESTION_USE}
            </button>
          )}
          <button type="button" className="fos-btn fos-btn-ghost" onClick={close}>{SUGGESTION_DISMISS}</button>
        </div>
      )}
    </div>
  )
}

// src/components/ProposalRewritePanel.jsx
//
// "Improve this text": five buttons under the proposal text and, after one is pressed, a SUGGESTION the person reads
// next to their own text and either uses or keeps out. The endpoint it asks (POST /proposals/<id>/refine-ai/, through
// useRewriteSuggestion) rewrites the text in the request and stores nothing; "Use this text" only puts the suggestion in
// the text box, and the editor's autosave saves it like anything the person typed. The warnings are the server's
// (apps/proposals/polish_guard.py) and are shown as returned: they point at places to read again, never at a verdict.
//
// Nothing here is shown unless the server said the feature is on (`enabled`, from the detail's `ai_actions.refine`).
// Every piece of suggestion text is rendered as React text, never as markup.
//
// Focus never falls back to the page: it goes to a new suggestion's heading, to the error when a request fails (the
// button that asked was disabled while it ran), back to that rewrite's button when the error is dismissed, to the
// notice when the feature turns out to be switched off, and "Keep my text" hands it to the editor through `onKeep`.
import { useEffect, useId, useRef } from 'react'
import { Sparkles } from 'lucide-react'

import FosAlert from '@/components/FosAlert'
import ProposalAiWarnings from '@/components/ProposalAiWarnings'
import { LIMITS, REFINE_ACTIONS, charCount } from '@/pages/proposalHelpers'

const HINT = 'Sends the text above to the AI service. Nothing changes until you choose Use this text.'
const WARNINGS_HEADING = 'Check before you use this'
const WARNINGS_INTRO = 'These checks compare the suggestion with your text. They point at places to read again; they do not prove that anything is wrong.'
const STALE_LINE = 'Your text has changed since this suggestion was written. Choose Try again to get a new one.'
const APPLIED_LINE = 'Your text was replaced with the suggestion.'
const WRITTEN_BY_AI = 'Written by AI. Read all of it before you use it.'

const actionLabel = (value) => REFINE_ACTIONS.find((a) => a.value === value)?.label || ''
const formatCount = (n) => n.toLocaleString('en')
const wordsText = (n) => `${formatCount(n)} ${n === 1 ? 'word' : 'words'}`

// Only "changed" loses its snippet: its detail ("the same text as the original") repeats its message. "length" keeps its
// detail ("N words against M in the original") on purpose, because it compares the suggestion with the person's own text.
// Every other rule's snippet is something the guard found in the SUGGESTION, so quoting it points at where to look.
const withoutRepeatedDetail = (warnings) => (
  warnings.map((w) => (w && w.rule === 'changed' ? { ...w, detail: '' } : w))
)

const smallText = { margin: 0, fontSize: '0.78rem', color: 'var(--text-secondary)', lineHeight: 1.5 }

/**
 * @param {object} props
 * @param {boolean} props.enabled - `detail.ai_actions.refine === true`; anything else renders nothing at all
 * @param {string} props.body - the text in the box right now
 * @param {boolean} [props.disabled] - the editor is busy with something else
 * @param {object} props.rewrite - the value of useRewriteSuggestion
 * @param {(text: string) => void} props.onApply - put the suggestion in the text box
 * @param {(previous: string) => void} props.onUndo - put the replaced text back
 * @param {() => void} [props.onKeep] - the suggestion was turned down; its button is gone, so focus needs a new home
 */
export default function ProposalRewritePanel({ enabled, body, disabled = false, rewrite, onApply, onUndo, onKeep }) {
  const labelId = useId()
  const hintId = useId()
  const suggestionHeadingId = useId()
  const headingRef = useRef(null)
  const errorRef = useRef(null)
  const labelRef = useRef(null)
  const offRef = useRef(null)
  const buttonRefs = useRef({})
  // The rewrite last asked for: after a failure the hook no longer says which one it was.
  const askedRef = useRef(null)
  const { phase, action, elapsed, result, error, notice, applied } = rewrite

  // The person just asked for it and every field was disabled while it ran: land on the suggestion.
  useEffect(() => {
    if (phase === 'ready') headingRef.current?.focus()
  }, [phase, result])

  useEffect(() => {
    if (error) errorRef.current?.focus()
  }, [error])

  // Switched off: the button that was pressed is gone with the rest of the panel.
  useEffect(() => {
    if (phase === 'off') offRef.current?.focus()
  }, [phase])

  if (!enabled) return null

  const ask = (value) => {
    askedRef.current = value
    rewrite.request(value, body)
  }
  // The alert's close button goes away with the alert: go to the rewrite that failed, or the nearest thing to it.
  const dismissError = () => {
    const candidates = [askedRef.current, ...REFINE_ACTIONS.map((a) => a.value)].map((value) => buttonRefs.current[value])
    const target = candidates.find((element) => element && !element.disabled) || labelRef.current
    target?.focus()
    rewrite.dismiss()
  }

  const keep = () => {
    rewrite.dismiss()
    onKeep?.()
  }

  if (phase === 'off') {
    return (
      <div role="status" ref={offRef} tabIndex={-1} style={{ marginTop: 12 }}>
        <FosAlert type="info">{notice}</FosAlert>
      </div>
    )
  }

  const running = phase === 'busy'
  const length = charCount(body.trim())
  const tooShort = length < LIMITS.bodyMinForRewrite
  const tooLong = length > LIMITS.body
  const buttonsOff = disabled || running || tooShort || tooLong
  const stale = phase === 'ready' && body !== result.sourceText
  const canUndo = applied && body === applied.text

  return (
    <div style={{ marginTop: 14, display: 'flex', flexDirection: 'column', gap: 10 }}>
      <div role="group" aria-labelledby={labelId} aria-describedby={hintId} aria-busy={running}>
        <div id={labelId} ref={labelRef} tabIndex={-1} style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-primary)', outline: 'none' }}>Improve this text</div>
        <p id={hintId} style={{ ...smallText, margin: '2px 0 8px' }}>{HINT}</p>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
          {REFINE_ACTIONS.map(({ value, label }) => {
            const mine = running && action === value
            return (
              <button
                key={value} type="button" className="fos-btn fos-btn-ghost" disabled={buttonsOff}
                ref={(element) => { buttonRefs.current[value] = element }}
                onClick={() => ask(value)}
              >
                {mine ? <span className="fos-spinner" aria-hidden="true" /> : <Sparkles size={14} aria-hidden="true" />}
                {mine ? `Working… ${elapsed}s` : label}
              </button>
            )
          })}
        </div>
        {running && <p role="status" style={{ ...smallText, marginTop: 8 }}>This usually takes a few seconds. Please keep this page open.</p>}
        {!running && tooShort && <p className="fos-hint" style={{ margin: '8px 0 0' }}>Write at least {LIMITS.bodyMinForRewrite} characters to improve the text with AI.</p>}
        {!running && tooLong && <p className="fos-hint" style={{ margin: '8px 0 0' }}>The text is too long for the AI. Shorten it to {formatCount(LIMITS.body)} characters or fewer.</p>}
      </div>

      {error && (
        <div role="alert" ref={errorRef} tabIndex={-1}>
          <FosAlert type="error" onDismiss={dismissError}>{error}</FosAlert>
        </div>
      )}

      {phase === 'ready' && (
        <section
          aria-labelledby={suggestionHeadingId}
          style={{ padding: '12px 14px', background: 'var(--bg-surface-2)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)' }}
        >
          <h3
            id={suggestionHeadingId} ref={headingRef} tabIndex={-1}
            style={{ margin: 0, fontSize: '0.88rem', fontWeight: 700, color: 'var(--text-primary)', outline: 'none' }}
          >
            Suggested rewrite: {actionLabel(result.action)}
          </h3>
          <p style={{ ...smallText, margin: '2px 0 8px' }}>{wordsText(result.wordsBefore)} to {wordsText(result.wordsAfter)}</p>
          <div
            role="group" tabIndex={0} aria-label="Suggested text"
            style={{
              maxHeight: 360, overflowY: 'auto', padding: '10px 12px', background: 'var(--bg-surface)',
              border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)', whiteSpace: 'pre-wrap',
              overflowWrap: 'anywhere', fontSize: '0.88rem', lineHeight: 1.55, color: 'var(--text-primary)',
            }}
          >
            {result.text}
          </div>
          <p style={{ ...smallText, margin: '8px 0 0', color: 'var(--status-amber-text)' }}>{WRITTEN_BY_AI}</p>
          <ProposalAiWarnings warnings={withoutRepeatedDetail(result.warnings)} heading={WARNINGS_HEADING} intro={WARNINGS_INTRO} />
          {stale && <p style={{ ...smallText, margin: '10px 0 0', color: 'var(--status-amber-text)' }}>{STALE_LINE}</p>}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 12 }}>
            <button type="button" className="fos-btn fos-btn-accent" disabled={disabled || stale} onClick={() => onApply(result.text)}>
              Use this text
            </button>
            <button type="button" className="fos-btn fos-btn-ghost" disabled={buttonsOff} onClick={() => ask(result.action)}>
              Try again
            </button>
            <button type="button" className="fos-btn fos-btn-ghost" onClick={keep}>
              Keep my text
            </button>
          </div>
        </section>
      )}

      {canUndo && phase !== 'ready' && (
        <div role="status">
          <FosAlert type="success">
            {APPLIED_LINE}{' '}
            <button type="button" className="fos-btn fos-btn-ghost" style={{ padding: '2px 10px', marginLeft: 6 }} disabled={disabled} onClick={() => onUndo(applied.previous)}>
              Undo
            </button>
          </FosAlert>
        </div>
      )}
    </div>
  )
}

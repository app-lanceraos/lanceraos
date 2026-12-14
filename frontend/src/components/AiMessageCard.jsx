// src/components/AiMessageCard.jsx
//
// The body both "write me a message" cards share (ProposalFollowUpCard, ReminderDraftCard): the button, the message that
// comes back (read, changed and copied by the person), the questions asked before an edited message is thrown away, and
// where the focus goes at each step. Each card supplies its own words and choices, and the value of its own hook.
// Nothing is sent or stored from here, and every piece of the result is rendered as React text, never as markup.
import { useEffect, useId, useRef, useState } from 'react'
import { Check, Copy, Sparkles } from 'lucide-react'

import Card from '@/components/Card'
import FosAlert from '@/components/FosAlert'
import ProposalAiWarnings from '@/components/ProposalAiWarnings'
import { wordCount } from '@/pages/proposalHelpers'

const COPIED_RESET_MS = 2000
const BUSY_LINE = 'This usually takes a few seconds. Please keep this page open.'
const WRITTEN_BY_AI = "Written by AI. Read it and change anything that isn't right."
const WARNINGS_HEADING = 'Check before you send it'
const WARNINGS_INTRO = 'These checks were made on the message as the AI wrote it. They point at places to read again; they do not prove that anything is wrong.'
const REPLACE_LINE = 'This replaces the changes you made to the message.'
const CLOSE_LINE = 'You changed this message and have not copied the changed version. Closing it throws your changes away.'
// What each pending question says, and the button that goes ahead with it.
const QUESTIONS = {
  replace: { line: REPLACE_LINE, confirm: 'Replace it' },
  close: { line: CLOSE_LINE, confirm: 'Close anyway' },
}
const COPY_FAILED = 'Your browser would not let us copy. The text is selected: copy it yourself.'

// Two snippets are not worth quoting. "placeholders" names tokens ({CLIENT_NAME}) the person never sees, because the
// names are already in the message; "length" counts the words before the names went in, so it would disagree with the
// word count under the box. Every other rule's snippet is something to look for in the message.
const RULES_WITHOUT_DETAIL = ['placeholders', 'length']
const quotable = (warnings) => (
  warnings.map((w) => (w && RULES_WITHOUT_DETAIL.includes(w.rule) ? { ...w, detail: '' } : w))
)

export const smallText = { margin: 0, fontSize: '0.78rem', color: 'var(--text-secondary)', lineHeight: 1.5 }
const wordsText = (n) => `${n.toLocaleString('en')} ${n === 1 ? 'word' : 'words'}`

// Clipboard first; where there is none (an insecure context, a refused permission) the text is selected so it can be
// copied by hand. The outcome belongs to `source`, so a new message starts with a clean line. `copy` resolves true only
// when the text really reached the clipboard.
function useCopy(source) {
  const [state, setState] = useState({ source: null, outcome: null })
  const timer = useRef(null)
  useEffect(() => () => clearTimeout(timer.current), [])

  async function copy(text, select) {
    clearTimeout(timer.current)
    try {
      await navigator.clipboard.writeText(text)
      setState({ source, outcome: 'copied' })
      timer.current = setTimeout(() => setState({ source: null, outcome: null }), COPIED_RESET_MS)
      return true
    } catch {
      select()
      setState({ source, outcome: 'failed' })
      return false
    }
  }

  return [state.source === source ? state.outcome : null, copy]
}

// Always in the page, so that a screen reader hears the text arrive in it.
function CopyStatus({ outcome }) {
  return (
    <p role="status" className="fos-hint" style={{ margin: outcome ? '6px 0 0' : 0 }}>
      {outcome === 'copied' && 'Copied'}
      {outcome === 'failed' && COPY_FAILED}
    </p>
  )
}

/**
 * @param {object} props
 * @param {boolean} props.enabled - false renders nothing at all (the state underneath is kept)
 * @param {string} props.title - the card's title
 * @param {{phase: string, elapsed: number, result: ?object, error: ?string, notice: ?string, dismiss: Function}} props.ai
 *   the value of the card's request hook; `result` has `message`, `warnings` and, where there is one, `subject`
 * @param {() => void} props.onAsk - ask for a message with the card's current choices
 * @param {string} props.askLabel - the button that asks for the first one
 * @param {string} props.resultHeading
 * @param {?string} [props.resultLine] - one line under the heading, about the message that came back
 * @param {boolean} [props.showSubject] - show `result.subject` with its own copy button
 * @param {import('react').ReactNode} [props.notes] - shown with the message, between the AI line and the warnings
 * @param {?string} [props.staleNotice] - null for a card whose message cannot go out of date. A string keeps a status
 *   line above the message ('' while it is current, so that a screen reader hears the sentence arrive); a sentence
 *   there also turns both copy buttons off
 * @param {import('react').ReactNode} props.children - the card's introduction and choices
 */
export default function AiMessageCard({
  enabled, title, ai, onAsk, askLabel, resultHeading, resultLine = null, showSubject = false, notes = null,
  staleNotice = null, children,
}) {
  const { phase, elapsed, result, error, notice } = ai
  // The person's edit, remembered together with the message it is an edit of: a new message starts from its own text.
  const [draft, setDraft] = useState({ source: null, text: '' })
  // What "Copy message" last put on the clipboard, with the message it was copied from.
  const [copied, setCopied] = useState({ source: null, text: '' })
  const [question, setQuestion] = useState(null) // null | { result, kind: 'replace' | 'close' }
  const [subjectCopy, copySubject] = useCopy(result)
  const [messageCopy, copyMessage] = useCopy(result)
  const headingId = useId()
  const messageId = useId()
  const headingRef = useRef(null)
  const errorRef = useRef(null)
  const writeRef = useRef(null)
  const subjectRef = useRef(null)
  const messageRef = useRef(null)
  const confirmRef = useRef(null)
  const offRef = useRef(null)
  const focusWriteRef = useRef(false)

  const text = draft.source === result && result ? draft.text : (result?.message ?? '')
  const edited = result !== null && text !== result.message
  // A change would be lost only if it is not also the text the person last copied from this message.
  const unsaved = edited && !(copied.source === result && copied.text === text)
  const confirming = unsaved && question?.result === result
  const running = phase === 'busy'
  // A question whose reason has gone (copied, changed back, a new message) is over: it must not come back by itself, and
  // take the focus, when the person types again.
  if (question && !confirming) setQuestion(null)

  // The button that asked was disabled while it ran: land on what came back.
  useEffect(() => {
    if (result) headingRef.current?.focus()
  }, [result])
  useEffect(() => {
    if (error) errorRef.current?.focus()
  }, [error])
  useEffect(() => {
    if (confirming) confirmRef.current?.focus()
  }, [confirming])
  // Switched off: the answer is the notice, above the message if there is one and alone if there is not.
  useEffect(() => {
    if (phase === 'off') offRef.current?.focus()
  }, [phase])
  // After Close (or dismissing a first error) the button that asks is where the person was.
  useEffect(() => {
    if (!focusWriteRef.current || result || error) return
    focusWriteRef.current = false
    writeRef.current?.focus()
  }, [result, error])

  if (!enabled) return null

  // With a message on screen the card stays as it is and carries the notice inside it.
  if (phase === 'off' && !result) {
    return (
      <div role="status" ref={offRef} tabIndex={-1} style={{ marginBottom: 16 }}>
        <FosAlert type="info">{notice}</FosAlert>
      </div>
    )
  }

  const ask = () => {
    setQuestion(null)
    onAsk()
  }
  const askAnother = () => {
    if (unsaved) setQuestion({ result, kind: 'replace' })
    else ask()
  }
  const keepEditing = () => {
    setQuestion(null)
    messageRef.current?.focus()
  }
  const close = () => {
    focusWriteRef.current = true
    setQuestion(null)
    ai.dismiss()
  }
  const askToClose = () => {
    if (unsaved) setQuestion({ result, kind: 'close' })
    else close()
  }
  const selectSubject = () => window.getSelection()?.selectAllChildren(subjectRef.current)
  const selectMessage = () => {
    messageRef.current?.focus()
    messageRef.current?.select()
  }
  const copyWholeMessage = async () => {
    const sent = text
    if (await copyMessage(sent, selectMessage)) setCopied({ source: result, text: sent })
  }
  const pending = confirming ? QUESTIONS[question.kind] : null
  const working = (
    <>
      <span className="fos-spinner" aria-hidden="true" />
      Working… {elapsed}s
    </>
  )

  return (
    <Card title={title}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {children}

        {!result && (
          <div>
            <button ref={writeRef} type="button" className="fos-btn fos-btn-accent" disabled={running} onClick={ask}>
              {running ? working : <><Sparkles size={15} aria-hidden="true" /> {askLabel}</>}
            </button>
          </div>
        )}
        {running && <p role="status" style={smallText}>{BUSY_LINE}</p>}

        {error && (
          <div role="alert" ref={errorRef} tabIndex={-1}>
            <FosAlert type="error" onDismiss={result ? undefined : () => { focusWriteRef.current = true; ai.dismiss() }}>{error}</FosAlert>
          </div>
        )}

        {phase === 'off' && (
          <div role="status" ref={offRef} tabIndex={-1}>
            <FosAlert type="info">{notice}</FosAlert>
          </div>
        )}

        {result && (
          <section
            aria-labelledby={headingId} aria-busy={running}
            style={{ padding: '12px 14px', background: 'var(--bg-surface-2)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)' }}
          >
            <h3
              id={headingId} ref={headingRef} tabIndex={-1}
              style={{ margin: 0, fontSize: '0.88rem', fontWeight: 700, color: 'var(--text-primary)', outline: 'none' }}
            >
              {resultHeading}
            </h3>
            {resultLine && <p style={{ ...smallText, margin: '2px 0 0' }}>{resultLine}</p>}
            {staleNotice !== null && (
              <p role="status" style={{ ...smallText, margin: staleNotice ? '8px 0 0' : 0, color: 'var(--status-amber-text)' }}>
                {staleNotice}
              </p>
            )}

            {showSubject && (
              <div style={{ marginTop: 10 }}>
                <div className="fos-label">Subject</div>
                <div style={{ display: 'flex', gap: 8, alignItems: 'flex-start', flexWrap: 'wrap' }}>
                  <p ref={subjectRef} style={{ flex: '1 1 200px', minWidth: 0, margin: 0, padding: '6px 0', fontSize: '0.88rem', color: 'var(--text-primary)', overflowWrap: 'anywhere' }}>
                    {result.subject}
                  </p>
                  <button type="button" className="fos-btn fos-btn-ghost" disabled={Boolean(staleNotice)} onClick={() => copySubject(result.subject, selectSubject)}>
                    {subjectCopy === 'copied' ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />} Copy subject
                  </button>
                </div>
                <CopyStatus outcome={subjectCopy} />
              </div>
            )}

            <div style={{ marginTop: 10 }}>
              <label htmlFor={messageId} className="fos-label">Message</label>
              <textarea
                id={messageId} ref={messageRef} className="fos-input" rows={8} value={text} readOnly={running}
                onChange={(e) => setDraft({ source: result, text: e.target.value })}
                style={{ resize: 'vertical', fontFamily: 'inherit', lineHeight: 1.55 }}
              />
              <p className="fos-hint" style={{ margin: '4px 0 0' }}>{wordsText(wordCount(text))}</p>
            </div>

            <p style={{ ...smallText, margin: '8px 0 0', color: 'var(--status-amber-text)' }}>{WRITTEN_BY_AI}</p>
            {notes}
            <ProposalAiWarnings warnings={quotable(result.warnings)} heading={WARNINGS_HEADING} intro={WARNINGS_INTRO} />

            {pending && (
              <div role="group" aria-label={pending.line} style={{ marginTop: 12 }}>
                <p style={{ ...smallText, color: 'var(--status-amber-text)' }}>{pending.line}</p>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
                  <button ref={confirmRef} type="button" className="fos-btn fos-btn-accent" onClick={question.kind === 'close' ? close : ask}>
                    {pending.confirm}
                  </button>
                  <button type="button" className="fos-btn fos-btn-ghost" onClick={keepEditing}>Keep editing</button>
                </div>
              </div>
            )}

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 12 }}>
              <button type="button" className="fos-btn fos-btn-accent" disabled={Boolean(staleNotice)} onClick={copyWholeMessage}>
                {messageCopy === 'copied' ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />} Copy message
              </button>
              <button type="button" className="fos-btn fos-btn-ghost" disabled={running || confirming} onClick={askAnother}>
                {running ? working : 'Write another'}
              </button>
              <button type="button" className="fos-btn fos-btn-ghost" disabled={confirming} onClick={askToClose}>Close</button>
            </div>
            <CopyStatus outcome={messageCopy} />
          </section>
        )}
      </div>
    </Card>
  )
}

// src/components/ProposalFollowUpCard.jsx
//
// "Follow up with your client", on a proposal that was sent and has not been answered: two choices, one button, and the
// message it gets back, which the person reads, changes and copies into wherever they talk to the client. LanceraOS
// sends nothing from here and stores nothing (POST /proposals/<id>/follow-up-ai/, through useFollowUpMessage).
//
// Nothing here is shown unless the server said the feature applies to this proposal (`enabled`, from the detail's
// `ai_actions.follow_up`). The subject is built by the server, the warnings are the server's
// (apps/proposals/polish_guard.py), and every piece of it is rendered as React text, never as markup.
import { useEffect, useId, useRef, useState } from 'react'
import { Check, Copy, Sparkles } from 'lucide-react'

import Card from '@/components/Card'
import FormSelect from '@/components/FormSelect'
import FosAlert from '@/components/FosAlert'
import ProposalAiWarnings from '@/components/ProposalAiWarnings'
import { FOLLOW_UP_ANGLES, TONE_OPTIONS, wordCount } from '@/pages/proposalHelpers'

const COPIED_RESET_MS = 2000
const INTRO = 'A short message about this proposal for you to read, change and send yourself.'
const PRIVACY = "The AI is given only the proposal's title, how many days ago you sent it, and the tone and kind of message you choose. If the title contains a name or an amount, the AI sees that too. It is not given the client's name, the proposal text or the amounts inside the proposal."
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

const smallText = { margin: 0, fontSize: '0.78rem', color: 'var(--text-secondary)', lineHeight: 1.5 }
const wordsText = (n) => `${n.toLocaleString('en')} ${n === 1 ? 'word' : 'words'}`
const daysText = (n) => `Written for a proposal sent ${n} ${n === 1 ? 'day' : 'days'} ago.`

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
 * @param {boolean} props.enabled - `detail.ai_actions.follow_up === true`; anything else renders nothing at all
 * @param {string} props.defaultTone - the proposal's own tone
 * @param {object} props.followUp - the value of useFollowUpMessage
 */
export default function ProposalFollowUpCard({ enabled, defaultTone, followUp }) {
  const { phase, elapsed, result, error, notice } = followUp
  const [tone, setTone] = useState(() => (TONE_OPTIONS.some((o) => o.value === defaultTone) ? defaultTone : TONE_OPTIONS[0].value))
  const [angle, setAngle] = useState('')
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
  // After Close (or dismissing a first error) the "Write a follow-up" button is where the person was.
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
    followUp.request({ tone, angle })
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
    followUp.dismiss()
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
    <Card title="Follow up with your client">
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div>
          <p style={{ ...smallText, fontSize: '0.84rem', color: 'var(--text-primary)' }}>{INTRO}</p>
          <p style={{ ...smallText, marginTop: 4 }}>{PRIVACY}</p>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 12 }}>
          <FormSelect label="Tone" value={tone} options={TONE_OPTIONS} disabled={running} onChange={(e) => setTone(e.target.value)} />
          <FormSelect label="Kind of message" value={angle} options={FOLLOW_UP_ANGLES} disabled={running} onChange={(e) => setAngle(e.target.value)} />
        </div>

        {!result && (
          <div>
            <button ref={writeRef} type="button" className="fos-btn fos-btn-accent" disabled={running} onClick={ask}>
              {running ? working : <><Sparkles size={15} aria-hidden="true" /> Write a follow-up</>}
            </button>
          </div>
        )}
        {running && <p role="status" style={smallText}>{BUSY_LINE}</p>}

        {error && (
          <div role="alert" ref={errorRef} tabIndex={-1}>
            <FosAlert type="error" onDismiss={result ? undefined : () => { focusWriteRef.current = true; followUp.dismiss() }}>{error}</FosAlert>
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
              Your follow-up message
            </h3>
            {Number.isFinite(result.daysSinceSent) && <p style={{ ...smallText, margin: '2px 0 0' }}>{daysText(result.daysSinceSent)}</p>}

            <div style={{ marginTop: 10 }}>
              <div className="fos-label">Subject</div>
              <div style={{ display: 'flex', gap: 8, alignItems: 'flex-start', flexWrap: 'wrap' }}>
                <p ref={subjectRef} style={{ flex: '1 1 200px', minWidth: 0, margin: 0, padding: '6px 0', fontSize: '0.88rem', color: 'var(--text-primary)', overflowWrap: 'anywhere' }}>
                  {result.subject}
                </p>
                <button type="button" className="fos-btn fos-btn-ghost" onClick={() => copySubject(result.subject, selectSubject)}>
                  {subjectCopy === 'copied' ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />} Copy subject
                </button>
              </div>
              <CopyStatus outcome={subjectCopy} />
            </div>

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
              <button type="button" className="fos-btn fos-btn-accent" onClick={copyWholeMessage}>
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

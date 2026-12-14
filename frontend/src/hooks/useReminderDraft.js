// src/hooks/useReminderDraft.js
//
// The request behind the invoice panel's reminder-message card: POST /invoices/<id>/reminder-draft-ai/ and the one
// message it leaves behind. The endpoint stores nothing and sends nothing, so asking again is always safe, even after a
// lost answer.
//
//   phase   idle | busy | ready | off     (`off`: the server answered 200 with reason "ai_off"; a message that was
//                                          showing stays in `result`, and only dismiss() takes it away)
//   result  { subject, message, daysOverdue, angle, tone, channel, warnings, basedOn }; `subject` is null for WhatsApp
//           `basedOn` is { unpaid, dueDate } as the panel held them when this message was asked for. It never goes to
//           the server: the card compares it with the invoice now, to say when the message is out of date.
//
// The message is edited IN the card, so a request for another one keeps the current message until a new one has actually
// arrived: a failure, or a "switched off" answer, never takes away what the person was working on.
//
// A 409 that says the invoice is no longer overdue and unpaid is not an error of this card: the panel is out of date,
// and `onStale(serverMessage)` reloads it with that sentence. A reply that arrives after dismiss(), after the invoice
// changed or after the panel was closed is dropped (aiSuggestionRequest.js).
import { useCallback, useEffect, useRef, useState } from 'react'

import api from '@/lib/api'
import { isConnectionLost, useElapsedSeconds, useSingleFlight } from '@/hooks/aiSuggestionRequest'
import { AI_REQUEST_TIMEOUT_MS, errorMessage } from '@/pages/proposalHelpers'

export const REMINDER_DRAFT_OFF_FALLBACK = 'AI features are switched off right now.'
export const REMINDER_DRAFT_UNUSABLE = 'The AI reply could not be used. Please try again.'
export const REMINDER_DRAFT_LOST_CONNECTION = 'We lost the connection before getting an answer. Nothing was changed. Please try again.'
const GENERIC_FAILURE = "We couldn't write a reminder. Please try again."

// The 409 reasons of views_reminder_draft.py: the invoice is no longer one to remind about.
export const REMINDER_DRAFT_STALE_REASONS = ['not_sent', 'not_unpaid', 'not_overdue']

const INITIAL = { phase: 'idle', elapsed: 0, result: null, error: null, notice: null }

// After a request that produced nothing new: whatever message was there before is still there.
const settled = (state, error) => ({ ...INITIAL, phase: state.result ? 'ready' : 'idle', result: state.result, error })

// The result of a usable reply, else null. An email has a subject and a WhatsApp message has none.
function readResult(data) {
  if (typeof data?.message !== 'string' || !data.message.trim()) return null
  const subjectFits = (data.channel === 'email' && typeof data.subject === 'string')
    || (data.channel === 'whatsapp' && data.subject === null)
  if (!subjectFits) return null
  return {
    subject: data.subject,
    message: data.message,
    daysOverdue: data.days_overdue,
    angle: data.angle,
    tone: data.tone,
    channel: data.channel,
    warnings: Array.isArray(data.warnings) ? data.warnings : [],
  }
}

/**
 * @param {object} args
 * @param {string} args.invoiceId
 * @param {(message: string) => void} [args.onStale] - the invoice changed elsewhere: the panel reloads it
 */
export default function useReminderDraft({ invoiceId, onStale }) {
  const [state, setState] = useState(INITIAL)
  const onStaleRef = useRef(onStale)
  const { begin, cancel } = useSingleFlight()

  useEffect(() => { onStaleRef.current = onStale })
  // Another invoice starts clean: nothing of the previous one is shown, and its reply is no longer wanted.
  useEffect(() => () => {
    cancel()
    setState(INITIAL)
  }, [invoiceId, cancel])

  const setElapsed = useCallback((elapsed) => setState((s) => ({ ...s, elapsed })), [])
  useElapsedSeconds(state.phase === 'busy', setElapsed)

  const request = useCallback(async ({ tone, channel, angle, basedOn }) => {
    const flight = begin()
    if (!flight) return
    const { signal, isCurrent } = flight
    setState((s) => ({ ...INITIAL, phase: 'busy', result: s.result }))
    try {
      const { data } = await api.post(
        `/invoices/${invoiceId}/reminder-draft-ai/`,
        angle ? { tone, channel, angle } : { tone, channel },
        { timeout: AI_REQUEST_TIMEOUT_MS, signal },
      )
      if (!isCurrent()) return
      if (data?.reason === 'ai_off' || (data && data.message === null)) {
        const notice = typeof data.notice === 'string' && data.notice ? data.notice : REMINDER_DRAFT_OFF_FALLBACK
        setState((s) => ({ ...INITIAL, phase: 'off', notice, result: s.result }))
        return
      }
      const result = readResult(data)
      if (result) setState({ ...INITIAL, phase: 'ready', result: { ...result, basedOn } })
      else setState((s) => settled(s, REMINDER_DRAFT_UNUSABLE))
    } catch (error) {
      if (!isCurrent()) return
      const { message, status, reason } = errorMessage(error, GENERIC_FAILURE)
      if (status === 409 && REMINDER_DRAFT_STALE_REASONS.includes(reason)) {
        setState((s) => settled(s, null))
        onStaleRef.current?.(message)
        return
      }
      setState((s) => settled(s, isConnectionLost(error) ? REMINDER_DRAFT_LOST_CONNECTION : message))
    } finally {
      flight.end()
    }
  }, [invoiceId, begin])

  // Closes whatever is showing (a message, an error, a request still running whose answer is no longer wanted).
  const dismiss = useCallback(() => {
    cancel()
    setState(INITIAL)
  }, [cancel])

  return { ...state, request, dismiss }
}

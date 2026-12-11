// src/hooks/useFollowUpMessage.js
//
// The request behind the sent-proposal page's follow-up card: POST /proposals/<id>/follow-up-ai/ and the one message it
// leaves behind. The endpoint stores nothing and sends nothing, so asking again is always safe, even after a lost
// answer.
//
//   phase   idle | busy | ready | off     (`off`: the server answered 200 with reason "ai_off"; a message that was
//                                          showing stays in `result`, and only dismiss() takes it away)
//   result  { subject, message, daysSinceSent, angle, tone, warnings }
//
// Unlike the rewrite, the message is edited IN the card, so a request for another one keeps the current message until a
// new one has actually arrived: a failure, or a "switched off" answer, never takes away what the person was working on.
//
// A 409 that says the proposal was answered, withdrawn or has expired is not an error of this card: the page is out of
// date, and `onStale(serverMessage)` reloads it with that sentence. A reply that arrives after the page was left, or
// after dismiss(), is dropped (aiSuggestionRequest.js).
import { useCallback, useEffect, useRef, useState } from 'react'

import api from '@/lib/api'
import { isConnectionLost, useElapsedSeconds, useSingleFlight } from '@/hooks/aiSuggestionRequest'
import { AI_REQUEST_TIMEOUT_MS, errorMessage } from '@/pages/proposalHelpers'

export const FOLLOW_UP_OFF_FALLBACK = 'AI features are switched off right now.'
export const FOLLOW_UP_UNUSABLE = 'The AI reply could not be used. Please try again.'
export const FOLLOW_UP_LOST_CONNECTION = 'We lost the connection before getting an answer. Nothing was changed. Please try again.'
const GENERIC_FAILURE = "We couldn't write a follow-up. Please try again."

// The 409 reasons that mean this proposal is no longer one to follow up on (`too_early` is not: it is shown inline).
export const FOLLOW_UP_STALE_REASONS = ['not_sent', 'not_awaiting_response', 'expired']

const INITIAL = { phase: 'idle', elapsed: 0, result: null, error: null, notice: null }

// After a request that produced nothing new: whatever message was there before is still there.
const settled = (state, error) => ({ ...INITIAL, phase: state.result ? 'ready' : 'idle', result: state.result, error })

/**
 * @param {object} args
 * @param {string} args.proposalId
 * @param {(message: string) => void} [args.onStale] - the proposal's state changed elsewhere: the page reloads it
 */
export default function useFollowUpMessage({ proposalId, onStale }) {
  const [state, setState] = useState(INITIAL)
  const onStaleRef = useRef(onStale)
  const { begin, cancel } = useSingleFlight()

  useEffect(() => { onStaleRef.current = onStale })

  const setElapsed = useCallback((elapsed) => setState((s) => ({ ...s, elapsed })), [])
  useElapsedSeconds(state.phase === 'busy', setElapsed)

  const request = useCallback(async ({ tone, angle }) => {
    const flight = begin()
    if (!flight) return
    const { signal, isCurrent } = flight
    setState((s) => ({ ...INITIAL, phase: 'busy', result: s.result }))
    try {
      const { data } = await api.post(
        `/proposals/${proposalId}/follow-up-ai/`,
        angle ? { tone, angle } : { tone },
        { timeout: AI_REQUEST_TIMEOUT_MS, signal },
      )
      if (!isCurrent()) return
      if (data?.reason === 'ai_off' || (data && data.message === null)) {
        const notice = typeof data.notice === 'string' && data.notice ? data.notice : FOLLOW_UP_OFF_FALLBACK
        setState((s) => ({ ...INITIAL, phase: 'off', notice, result: s.result }))
      } else if (typeof data?.message === 'string' && data.message.trim() && typeof data.subject === 'string') {
        setState({
          ...INITIAL,
          phase: 'ready',
          result: {
            subject: data.subject,
            message: data.message,
            daysSinceSent: data.days_since_sent,
            angle: data.angle,
            tone: data.tone,
            warnings: Array.isArray(data.warnings) ? data.warnings : [],
          },
        })
      } else {
        setState((s) => settled(s, FOLLOW_UP_UNUSABLE))
      }
    } catch (error) {
      if (!isCurrent()) return
      const { message, status, reason } = errorMessage(error, GENERIC_FAILURE)
      if (status === 409 && FOLLOW_UP_STALE_REASONS.includes(reason)) {
        setState((s) => settled(s, null))
        onStaleRef.current?.(message)
        return
      }
      setState((s) => settled(s, isConnectionLost(error) ? FOLLOW_UP_LOST_CONNECTION : message))
    } finally {
      flight.end()
    }
  }, [proposalId, begin])

  // Closes whatever is showing (a message, an error, a request still running whose answer is no longer wanted).
  const dismiss = useCallback(() => {
    cancel()
    setState(INITIAL)
  }, [cancel])

  return { ...state, request, dismiss }
}

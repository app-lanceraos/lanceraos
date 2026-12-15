// src/hooks/useCategorySuggestion.js
//
// The request behind the expense form's category suggestion: POST /expenses/suggest-category/ and the one answer it leaves
// behind. The endpoint selects and saves nothing, so asking again is always safe, even after a lost answer.
//
//   phase   idle | busy | ready | unsure | off    (`off` and `unsure` carry the server's `notice`; a failure is `idle`
//                                                  with `error`)
//   result  { category, source: 'history' | 'ai', basedOn, askedFor: { vendor, description } }; `basedOn` is how many of
//           the person's own expenses a history answer rests on. `askedFor` is the two texts exactly as sent: the card
//           compares them with the form now, to say when the suggestion is out of date.
//
// Only the two texts are sent, and `expense_id` when an existing expense is being edited (the server leaves it out of the
// history). A reply that arrives after dismiss(), after `expenseId` changed or after the form was closed is dropped
// (aiSuggestionRequest.js).
import { useCallback, useEffect, useState } from 'react'

import api from '@/lib/api'
import { isConnectionLost, useSingleFlight } from '@/hooks/aiSuggestionRequest'
import { AI_REQUEST_TIMEOUT_MS, errorMessage } from '@/pages/proposalHelpers'
import {
  SUGGESTION_FAILED, SUGGESTION_LOST_CONNECTION, SUGGESTION_OFF_FALLBACK, SUGGESTION_UNSURE_FALLBACK, SUGGESTION_UNUSABLE,
  categorySuggestionKeys, historySuggestionKeys,
} from '@/pages/expensesHelpers'

const INITIAL = { phase: 'idle', result: null, notice: null, error: null }

// The suggestion in a usable reply, else null. An `ai` answer must name a category the model may answer (never "other"); a
// `history` answer may name any category, "other" included, and must say how many of the person's own expenses it rests on.
function readResult(data) {
  if (data?.source === 'ai' && categorySuggestionKeys().includes(data.category)) {
    return { category: data.category, source: 'ai', basedOn: null }
  }
  if (data?.source === 'history' && historySuggestionKeys().includes(data.category)
    && Number.isInteger(data.based_on) && data.based_on > 0) {
    return { category: data.category, source: 'history', basedOn: data.based_on }
  }
  return null
}

const noticeOf = (data, fallback) => (typeof data.notice === 'string' && data.notice ? data.notice : fallback)

/**
 * @param {object} args
 * @param {?string} args.expenseId - the expense being edited; null for a new one or a copy
 */
export default function useCategorySuggestion({ expenseId }) {
  const [state, setState] = useState(INITIAL)
  const { begin, cancel } = useSingleFlight()

  // Another expense starts clean: nothing of the previous one is shown, and its reply is no longer wanted.
  useEffect(() => () => {
    cancel()
    setState(INITIAL)
  }, [expenseId, cancel])

  const request = useCallback(async ({ vendor, description }) => {
    const flight = begin()
    if (!flight) return
    const { signal, isCurrent } = flight
    setState({ ...INITIAL, phase: 'busy' })
    const body = expenseId ? { vendor, description, expense_id: expenseId } : { vendor, description }
    try {
      const { data } = await api.post('/expenses/suggest-category/', body, { timeout: AI_REQUEST_TIMEOUT_MS, signal })
      if (!isCurrent()) return
      if (data?.reason === 'ai_off') {
        setState({ ...INITIAL, phase: 'off', notice: noticeOf(data, SUGGESTION_OFF_FALLBACK) })
      } else if (data?.reason === 'unsure') {
        setState({ ...INITIAL, phase: 'unsure', notice: noticeOf(data, SUGGESTION_UNSURE_FALLBACK) })
      } else {
        const result = readResult(data)
        setState(result
          ? { ...INITIAL, phase: 'ready', result: { ...result, askedFor: { vendor, description } } }
          : { ...INITIAL, error: SUGGESTION_UNUSABLE })
      }
    } catch (error) {
      if (!isCurrent()) return
      const { message } = errorMessage(error, SUGGESTION_FAILED)
      setState({ ...INITIAL, error: isConnectionLost(error) ? SUGGESTION_LOST_CONNECTION : message })
    } finally {
      flight.end()
    }
  }, [expenseId, begin])

  // Clears whatever is showing, and drops a reply that is still on its way.
  const dismiss = useCallback(() => {
    cancel()
    setState(INITIAL)
  }, [cancel])

  return { ...state, request, dismiss }
}

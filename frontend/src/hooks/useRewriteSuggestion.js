// src/hooks/useRewriteSuggestion.js
//
// The request behind the draft editor's "Improve this text" row: POST /proposals/<id>/refine-ai/ and the one result it
// leaves behind. The endpoint rewrites the text IN THE REQUEST and writes nothing, so asking again is always safe — even
// after a lost answer — and nothing here ever saves anything: choosing "Use this text" is an ordinary edit that the
// editor's autosave then saves like any other.
//
//   phase   idle | busy | ready | off     (`off`: the server answered 200 with reason "ai_off")
//   result  { text, wordsBefore, wordsAfter, warnings, action, sourceText } — `sourceText` is exactly what was sent,
//           which is what lets the panel notice that the person has typed since
//   applied { previous, text } after "Use this text", so the panel can offer Undo
//
// A reply that arrives after the page was left, or after dismiss(), is dropped (a request id plus an AbortController).
import { useCallback, useEffect, useRef, useState } from 'react'

import api from '@/lib/api'
import { AI_REQUEST_TIMEOUT_MS, errorMessage, wordCount } from '@/pages/proposalHelpers'

export const REWRITE_OFF_FALLBACK = 'AI features are switched off right now.'
export const REWRITE_UNUSABLE = 'The AI reply could not be used. Please try again.'
export const REWRITE_LOST_CONNECTION = 'We lost the connection before getting an answer. Your text was not changed. Please try again.'
const GENERIC_FAILURE = "We couldn't improve this text. Please try again."

const INITIAL = { phase: 'idle', action: null, elapsed: 0, result: null, error: null, notice: null }

const isCount = (value) => Number.isFinite(value) && value >= 0

/**
 * @param {object} args
 * @param {string} args.proposalId
 * @param {() => void} [args.onNotDraft] - the server said 403 "not a draft": the page reloads into its real state
 */
export default function useRewriteSuggestion({ proposalId, onNotDraft }) {
  const [state, setState] = useState(INITIAL)
  const [applied, setApplied] = useState(null)
  const onNotDraftRef = useRef(onNotDraft)
  const requestIdRef = useRef(0)
  const controllerRef = useRef(null)
  const busyRef = useRef(false)

  useEffect(() => { onNotDraftRef.current = onNotDraft })

  // Leaving the page: nothing may be set afterwards and the request is cancelled.
  useEffect(() => () => {
    requestIdRef.current += 1
    controllerRef.current?.abort()
  }, [])

  // The seconds counter shown on the clicked button.
  const busy = state.phase === 'busy'
  useEffect(() => {
    if (!busy) return undefined
    const startedAt = Date.now()
    const timer = setInterval(() => setState((s) => ({ ...s, elapsed: Math.floor((Date.now() - startedAt) / 1000) })), 1000)
    return () => clearInterval(timer)
  }, [busy])

  const request = useCallback(async (action, text) => {
    if (busyRef.current) return
    busyRef.current = true
    requestIdRef.current += 1
    const myId = requestIdRef.current
    const controller = new AbortController()
    controllerRef.current = controller
    setApplied(null)
    setState({ ...INITIAL, phase: 'busy', action })
    const isCurrent = () => requestIdRef.current === myId
    try {
      const { data } = await api.post(
        `/proposals/${proposalId}/refine-ai/`,
        { action, text },
        { timeout: AI_REQUEST_TIMEOUT_MS, signal: controller.signal },
      )
      if (!isCurrent()) return
      if (data?.reason === 'ai_off' || (data && data.text === null)) {
        setState({ ...INITIAL, phase: 'off', notice: typeof data.notice === 'string' && data.notice ? data.notice : REWRITE_OFF_FALLBACK })
      } else if (typeof data?.text === 'string' && data.text.trim()) {
        setState({
          ...INITIAL,
          phase: 'ready',
          action,
          result: {
            text: data.text,
            wordsBefore: isCount(data.words_before) ? data.words_before : wordCount(text),
            wordsAfter: isCount(data.words_after) ? data.words_after : wordCount(data.text),
            warnings: Array.isArray(data.warnings) ? data.warnings : [],
            action,
            sourceText: text,
          },
        })
      } else {
        setState({ ...INITIAL, error: REWRITE_UNUSABLE })
      }
    } catch (error) {
      if (!isCurrent()) return
      const { message, status, reason } = errorMessage(error, GENERIC_FAILURE)
      // 403 is "not a draft any more" — except the one that says this person may not use AI, which has its own reason.
      if (status === 403 && reason !== 'not_allowed') {
        setState(INITIAL)
        onNotDraftRef.current?.()
        return
      }
      const lost = !error.response || [408, 502, 504].includes(status)
      setState({ ...INITIAL, error: lost ? REWRITE_LOST_CONNECTION : message })
    } finally {
      if (isCurrent()) {
        busyRef.current = false
        controllerRef.current = null
      }
    }
  }, [proposalId])

  // Closes whatever is showing (a suggestion, an error, a request still running whose answer is no longer wanted).
  const dismiss = useCallback(() => {
    requestIdRef.current += 1
    controllerRef.current?.abort()
    controllerRef.current = null
    busyRef.current = false
    setState(INITIAL)
  }, [])

  // After "Use this text": the suggestion closes and the panel may offer Undo.
  const markApplied = useCallback((info) => {
    setApplied(info)
    setState(INITIAL)
  }, [])
  const clearApplied = useCallback(() => setApplied(null), [])

  return { ...state, applied, request, dismiss, markApplied, clearApplied }
}

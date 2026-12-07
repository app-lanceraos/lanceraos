// src/hooks/aiSuggestionRequest.js
//
// What useRewriteSuggestion and useFollowUpMessage share: one AI suggestion request at a time, the seconds counter
// shown while it runs, and which failures mean "no answer came back". Both endpoints store and send nothing, so asking
// again after a lost answer is always safe; that is why neither hook verifies anything after a failure.
import { useCallback, useEffect, useRef } from 'react'

/**
 * No answer from our application: a network error or a timeout (no response at all), or a proxy's 408 / 502 / 504.
 */
export function isConnectionLost(error) {
  return !error.response || [408, 502, 504].includes(error.response.status)
}

/**
 * One request in flight at a time, and no late reply.
 *
 * begin()  -> null while a request is running, else { signal, isCurrent(), end() }. A reply is used only while
 *             isCurrent() is true; end() frees the slot (and does nothing for a request that was cancelled).
 * cancel() -> aborts what is running and makes its reply stale. Also runs when the page is left.
 */
export function useSingleFlight() {
  const idRef = useRef(0)
  const controllerRef = useRef(null)
  const busyRef = useRef(false)

  const cancel = useCallback(() => {
    idRef.current += 1
    controllerRef.current?.abort()
    controllerRef.current = null
    busyRef.current = false
  }, [])

  useEffect(() => cancel, [cancel])

  const begin = useCallback(() => {
    if (busyRef.current) return null
    busyRef.current = true
    idRef.current += 1
    const myId = idRef.current
    const controller = new AbortController()
    controllerRef.current = controller
    const isCurrent = () => idRef.current === myId
    const end = () => {
      if (!isCurrent()) return
      busyRef.current = false
      controllerRef.current = null
    }
    return { signal: controller.signal, isCurrent, end }
  }, [])

  return { begin, cancel }
}

/**
 * Calls `onSecond(wholeSecondsSoFar)` once a second while `running`. `onSecond` must keep the same identity between
 * renders, or the count starts again.
 */
export function useElapsedSeconds(running, onSecond) {
  useEffect(() => {
    if (!running) return undefined
    const startedAt = Date.now()
    const timer = setInterval(() => onSecond(Math.floor((Date.now() - startedAt) / 1000)), 1000)
    return () => clearInterval(timer)
  }, [running, onSecond])
}

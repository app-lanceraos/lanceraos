// src/hooks/useClientPicker.js
//
// The open / search / highlighted-row / keyboard logic of the saved-clients picker, shared by the invoice form's
// ClientSearchField and by ProposalClientFields (proposals and contracts), so the two cannot behave differently.
// The caller owns the typed text and what picking does; this hook owns everything about the list.
//
//   status:  'idle' (nothing asked yet) | 'searching' | 'done' | 'error'
//   total:   how many clients match in all (the server's `total`), so a list cut at the page size can say so
//   The next keystroke retries after an error; focusing the field again with text in it reopens the list and asks
//   again only when the last answer is not for that text.
import { useCallback, useEffect, useId, useRef, useState } from 'react'

import api from '@/lib/api'

export const CLIENT_PICKER_LIMIT = 8
const SEARCH_DEBOUNCE_MS = 300

export default function useClientPicker({ text, onPick, limit = CLIENT_PICKER_LIMIT }) {
  const listboxId = useId()
  const rootRef = useRef(null)
  const timerRef = useRef(null)
  const requestIdRef = useRef(0)
  const answeredForRef = useRef(null) // the trimmed text the current results answer
  const [open, setOpen] = useState(false)
  const [status, setStatus] = useState('idle')
  const [results, setResults] = useState([])
  const [total, setTotal] = useState(0)
  const [activeIndex, setActiveIndex] = useState(-1)

  useEffect(() => () => {
    clearTimeout(timerRef.current)
    requestIdRef.current += 1
  }, [])

  useEffect(() => {
    if (!open) return undefined
    const closeOnOutside = (e) => { if (rootRef.current && !rootRef.current.contains(e.target)) setOpen(false) }
    document.addEventListener('mousedown', closeOnOutside)
    return () => document.removeEventListener('mousedown', closeOnOutside)
  }, [open])

  const search = useCallback((value) => {
    clearTimeout(timerRef.current)
    const requestId = ++requestIdRef.current
    const wanted = value.trim()
    setActiveIndex(-1)
    if (!wanted) {
      answeredForRef.current = null
      setResults([]); setTotal(0); setStatus('idle')
      return
    }
    setStatus('searching')
    timerRef.current = setTimeout(async () => {
      try {
        const { data } = await api.get('/clients/', { params: { search: wanted, limit } })
        if (requestId !== requestIdRef.current) return
        const rows = data.results || []
        answeredForRef.current = wanted
        setResults(rows)
        setTotal(Number.isFinite(Number(data.total)) ? Number(data.total) : rows.length)
        setStatus('done')
      } catch {
        if (requestId !== requestIdRef.current) return
        answeredForRef.current = null
        setResults([]); setTotal(0)
        setStatus('error')
      }
    }, SEARCH_DEBOUNCE_MS)
  }, [limit])

  // The person typed: open the list and search.
  const typed = useCallback((value) => {
    setOpen(true)
    search(value)
  }, [search])

  // The field was focused again: reopen when there is text, and ask only if the last answer is not for this text.
  const onFocus = useCallback(() => {
    const wanted = (text || '').trim()
    if (!wanted) return
    setOpen(true)
    if (status === 'searching' && answeredForRef.current === null) return
    if (status === 'done' && answeredForRef.current === wanted) return
    search(text)
  }, [text, status, search])

  // After a pick or a clear: drop the results so a stale list cannot come back.
  const reset = useCallback(() => {
    clearTimeout(timerRef.current)
    requestIdRef.current += 1
    answeredForRef.current = null
    setOpen(false); setResults([]); setTotal(0); setStatus('idle'); setActiveIndex(-1)
  }, [])

  const pick = useCallback((client) => {
    reset()
    onPick(client)
  }, [reset, onPick])

  const hasText = Boolean((text || '').trim())
  const showing = open && hasText && status !== 'idle'
  const showingRows = showing && status === 'done' && results.length > 0

  const message = !showing ? ''
    : status === 'searching' ? 'Searching…'
      : status === 'error' ? 'Could not search clients. Try again.'
        : results.length === 0 ? 'No matching clients' : ''
  const moreLine = showingRows && total > results.length ? `Showing ${results.length}. Keep typing to narrow the list.` : ''

  const onKeyDown = useCallback((e) => {
    if (e.key === 'ArrowDown') {
      if (!hasText) return
      e.preventDefault()
      if (!open) { setOpen(true); return }
      if (showingRows) setActiveIndex((i) => Math.min(i + 1, results.length - 1))
    } else if (e.key === 'ArrowUp') {
      if (!showingRows) return
      e.preventDefault()
      setActiveIndex((i) => Math.max(i - 1, 0))
    } else if (e.key === 'Enter') {
      if (showingRows && activeIndex >= 0 && results[activeIndex]) {
        e.preventDefault()
        pick(results[activeIndex])
      }
    } else if (e.key === 'Escape') {
      if (open) {
        e.preventDefault()
        e.stopPropagation() // closing the list must not also close a dialog around the field
        setOpen(false)
      }
    }
  }, [hasText, open, showingRows, results, activeIndex, pick])

  const activeId = showingRows && activeIndex >= 0 ? `${listboxId}-option-${activeIndex}` : undefined
  const inputProps = {
    role: 'combobox',
    'aria-expanded': showing,
    'aria-controls': listboxId,
    'aria-autocomplete': 'list',
    'aria-activedescendant': activeId,
    onKeyDown,
  }

  return {
    rootRef, listboxId, inputProps, onFocus, typed, reset, pick,
    showing, showingRows, results, activeIndex, setActiveIndex, message, moreLine, status,
  }
}

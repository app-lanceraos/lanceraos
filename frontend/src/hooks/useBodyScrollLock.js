// src/hooks/useBodyScrollLock.js
//
// While at least one dialog is open, the page behind it cannot scroll (FIX-3, 27 December 2026). A drag on a fixed overlay is passed
// on to the nearest scrollable ancestor, so on a phone the page moved up and down behind the dialog the person was holding.
//
// What is locked: <html>, <body>, and every element marked `data-scroll-lock-target`. Inside the signed-in app the document itself
// never scrolls (AppShell sets overflow: hidden on html and body; the content scrolls inside one inner container, which carries the
// marker), so the marked container is the one that really matters there; on a page where the document scrolls (the client portal,
// the public pages) html and body are the ones.
//
// Technique: `overflow: hidden` only, NOT `position: fixed` with a saved `top`. It needs no rewrite of the scroll position, so there is
// no jump when the lock is released, and it works for the inner container too. Where a scrollbar disappears (desktop) its width is
// added back as padding so nothing shifts sideways. Honest limit: iOS Safari before 16 ignores `overflow: hidden` on the body; the
// overlay's `overscroll-behavior: contain` (.fos-modal-overlay) is the second line of defence there.
//
// A reference counter keeps two nested dialogs from releasing the lock early. The exact previous inline styles and scroll positions
// are restored when the last dialog closes. Safe to call in a component that unmounts while open.
import { useEffect } from 'react'

export const SCROLL_LOCK_TARGET_ATTR = 'data-scroll-lock-target'

let lockCount = 0
let saved = null

function remember(el, isRoot) {
  return {
    el,
    overflow: el.style.overflow,
    overscrollBehavior: el.style.overscrollBehavior,
    paddingRight: el.style.paddingRight,
    scrollTop: el.scrollTop,
    scrollLeft: el.scrollLeft,
    isRoot,
  }
}

function applyLock() {
  const html = document.documentElement
  const body = document.body
  const targets = Array.from(document.querySelectorAll(`[${SCROLL_LOCK_TARGET_ATTR}]`))
  const entries = [remember(html, true), remember(body, false), ...targets.map((el) => remember(el, false))]
  // Measure every scrollbar BEFORE hiding any of them.
  const gaps = entries.map((entry) => {
    const { el } = entry
    if (el === html) return Math.max(0, window.innerWidth - html.clientWidth)
    if (el === body) return 0
    return Math.max(0, el.offsetWidth - el.clientWidth)
  })
  entries.forEach((entry, i) => {
    const { el } = entry
    el.style.overflow = 'hidden'
    el.style.overscrollBehavior = 'contain'
    if (gaps[i] > 0) {
      // The width of a hidden scrollbar goes back as padding. When <html> lost it, the padding goes on <body>.
      const target = el === html ? body : el
      target.style.paddingRight = `${(parseFloat(getComputedStyle(target).paddingRight) || 0) + gaps[i]}px`
    }
  })
  saved = { entries, scrollX: window.scrollX, scrollY: window.scrollY }
}

function releaseLock() {
  if (!saved) return
  const { entries, scrollX, scrollY } = saved
  saved = null
  for (const entry of entries) {
    const { el } = entry
    el.style.overflow = entry.overflow
    el.style.overscrollBehavior = entry.overscrollBehavior
    el.style.paddingRight = entry.paddingRight
    // `overflow: hidden` does not move the scroll position; this only matters if something else did.
    if (el.scrollTop !== entry.scrollTop) el.scrollTop = entry.scrollTop
    if (el.scrollLeft !== entry.scrollLeft) el.scrollLeft = entry.scrollLeft
  }
  if (window.scrollX !== scrollX || window.scrollY !== scrollY) window.scrollTo(scrollX, scrollY)
}

export function acquireScrollLock() {
  if (lockCount === 0) applyLock()
  lockCount += 1
  let released = false
  return () => {
    if (released) return
    released = true
    lockCount = Math.max(0, lockCount - 1)
    if (lockCount === 0) releaseLock()
  }
}

// For tests only: how many dialogs currently hold the lock.
export function scrollLockCount() {
  return lockCount
}

export default function useBodyScrollLock(active = true) {
  useEffect(() => {
    if (!active) return undefined
    return acquireScrollLock()
  }, [active])
}

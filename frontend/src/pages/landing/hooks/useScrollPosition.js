// frontend/src/pages/landing/hooks/useScrollPosition.js
//
// What a browser does on its own for a static page, and cannot do for one React draws later:
//  - a fresh visit to "/#faq" goes to that section (the element did not exist when the browser first looked);
//  - a reload, or Back from another site, returns to where the reader was;
//  - arriving from another page of the app starts at the top, and so does the page a link here leads to.
// Back and Forward inside the app are left to the browser, which restores the position itself.
import { useEffect, useLayoutEffect, useRef } from 'react'

import { byId, createListeners } from './dom'

// True until the landing has been shown once in this document.
let firstArrival = true

// How this document was opened, if it was opened at the address we are on: 'navigate', 'reload' or 'back_forward'.
function documentOpenedHereBy() {
  const [entry] = window.performance?.getEntriesByType?.('navigation') ?? []
  return entry && new URL(entry.name).pathname === window.location.pathname ? entry.type : null
}

// What the browser would do with a fresh document at this address, now that the elements exist.
function restorePosition(root) {
  const openedBy = documentOpenedHereBy()
  if (openedBy === 'navigate') {
    const { hash } = window.location
    // The browser's own jump to a fragment, asked for again: it scrolls there, and Tab carries on from there.
    if (hash.length > 1 && byId(root, hash.slice(1))) return () => window.location.replace(hash)
  }
  const saved = window.history.state?.lpScroll
  if ((openedBy === 'reload' || openedBy === 'back_forward') && saved) return () => window.scrollTo({ top: saved, behavior: 'instant' })
  return null
}

export default function useScrollPosition(rootRef, navigationType) {
  // The type of the navigation that brought us here; later ones (in-page Back) are not arrivals.
  const arrivedBy = useRef(navigationType)

  useEffect(() => {
    if (arrivedBy.current !== 'POP') {
      firstArrival = false
      window.scrollTo(0, 0)
      return undefined
    }
    const restore = firstArrival ? restorePosition(rootRef.current) : null
    if (!restore) {
      firstArrival = false
      return undefined
    }

    let cancelled = false
    // The web font changes where the sections sit, so wait for it. Reading a size first makes the browser ask for it.
    void rootRef.current.offsetHeight
    Promise.resolve(document.fonts?.ready).then(() => {
      if (cancelled) return
      firstArrival = false
      restore()
    })
    return () => {
      cancelled = true
    }
  }, [rootRef])

  useLayoutEffect(() => {
    const root = rootRef.current
    const listeners = createListeners()
    let leftByLink = false

    // Kept in this history entry, for a reload or for coming back from another site. Written when scrolling pauses, not on
    // the way out (Chrome ignores a history write made then), and not on every frame (Safari limits how often).
    let pause = 0
    listeners.on(window, 'scroll', () => {
      window.clearTimeout(pause)
      pause = window.setTimeout(() => {
        window.history.replaceState({ ...window.history.state, lpScroll: window.scrollY }, '')
      }, 400)
    }, { passive: true })

    // By the time a click reaches the document the router has already changed the address (and the browser has saved this
    // page's position for Back).
    listeners.on(document, 'click', (event) => {
      const link = event.target.closest('a[href^="/"]')
      if (link && root.contains(link) && event.defaultPrevented) leftByLink = true
    })

    return () => {
      listeners.removeAll()
      window.clearTimeout(pause)
      // The page the link leads to starts at the top.
      if (leftByLink) window.scrollTo(0, 0)
    }
  }, [rootRef])
}

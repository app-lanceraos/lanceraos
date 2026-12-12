// frontend/src/pages/landing/hooks/useSmoothAnchors.js
//
// Links to a section of this page ("Features", "FAQ", the logo) scroll there smoothly. Only these clicks do. A page-wide
// `scroll-behavior: smooth` would also slow the scroll that follows keyboard focus, and quick tabbing could then leave the
// focused control off screen. People who have asked for less motion get the plain jump. Everything else a link normally does
// is kept: the address, the back button, and Tab carrying on from the section. Ported from the original landing.js.
import { useEffect } from 'react'

import { byId, createListeners } from './dom'

export default function useSmoothAnchors(rootRef) {
  useEffect(() => {
    const root = rootRef.current
    const listeners = createListeners()
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)')

    listeners.on(document, 'click', (event) => {
      if (event.defaultPrevented || event.button !== 0) return
      if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return

      const link = event.target.closest('a[href^="#"]')
      // The three feature cards and their links have their own handling in useFeatureTabs.
      if (!link || !root.contains(link) || link.target || link.hash.length < 2 || link.hash.startsWith('#lp-panel-')) return

      let id
      try {
        id = decodeURIComponent(link.hash.slice(1))
      } catch {
        return
      }
      // "#top" is the whole page. Nothing on it is named "top", so the browser's own rule applies.
      const toTop = id === 'top' && !byId(root, id)
      const target = toTop ? root : byId(root, id)
      if (!target) return

      event.preventDefault()
      const behavior = reducedMotion.matches ? 'auto' : 'smooth'

      if (toTop) window.scrollTo({ top: 0, behavior })
      else target.scrollIntoView({ behavior, block: 'start' })

      // Focus goes to the target so that Tab carries on from there, as it does
      // after a normal link to a section.
      if (!target.hasAttribute('tabindex')) {
        target.setAttribute('tabindex', '-1')
        target.addEventListener('blur', () => target.removeAttribute('tabindex'), { once: true })
      }
      target.focus({ preventScroll: true })

      if (window.location.hash !== link.hash) window.history.pushState(null, '', link.hash)
    })

    return () => listeners.removeAll()
  }, [rootRef])
}

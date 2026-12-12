// frontend/src/pages/landing/hooks/useHubLight.js
//
// How it connects: a light travels along the lines and back. It starts once most of the picture is on screen, waits while the
// picture is off screen, and has its own pause button. The CSS leaves both out for reduced motion. Ported from the original
// landing.js.
import { useEffect } from 'react'

import { createListeners } from './dom'

export default function useHubLight(rootRef) {
  useEffect(() => {
    const hub = rootRef.current.querySelector('.lp-hub')
    const toggle = hub.querySelector('.lp-hub__toggle')
    const listeners = createListeners()
    // Without it there is no light and no button. An error here would take the whole page down in React.
    if (!window.IntersectionObserver) return undefined

    const observer = new IntersectionObserver(
      (entries) => {
        const latest = entries[entries.length - 1]
        // A shade under 0.6, because the reported ratio can round just below it.
        if (latest.intersectionRatio >= 0.59) hub.classList.add('is-lit')
        hub.classList.toggle('is-offscreen', !latest.isIntersecting)
      },
      { threshold: [0, 0.6] },
    )
    observer.observe(hub)

    listeners.on(toggle, 'click', () => {
      const paused = hub.classList.toggle('is-paused')
      toggle.setAttribute('aria-pressed', String(paused))
    })

    toggle.hidden = false

    return () => {
      observer.disconnect()
      listeners.removeAll()
      hub.classList.remove('is-lit', 'is-offscreen', 'is-paused')
      toggle.setAttribute('aria-pressed', 'false')
      toggle.hidden = true
    }
  }, [rootRef])
}

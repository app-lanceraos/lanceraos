// frontend/src/pages/landing/hooks/useServicesStrip.js
//
// Services strip: pause and play. Ported from the original landing.js.
import { useLayoutEffect } from 'react'

import { createListeners } from './dom'

export default function useServicesStrip(rootRef) {
  useLayoutEffect(() => {
    const strip = rootRef.current.querySelector('.lp-services')
    const toggle = strip.querySelector('.lp-services__toggle')
    const listeners = createListeners()

    listeners.on(toggle, 'click', () => {
      const paused = strip.classList.toggle('is-paused')
      toggle.setAttribute('aria-pressed', String(paused))
    })

    toggle.hidden = false

    return () => {
      listeners.removeAll()
      strip.classList.remove('is-paused')
      toggle.setAttribute('aria-pressed', 'false')
      toggle.hidden = true
    }
  }, [rootRef])
}

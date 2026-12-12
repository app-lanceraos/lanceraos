// frontend/src/pages/landing/hooks/useMobileMenu.js
//
// Mobile navigation menu, ported from the original landing.js.
import { useEffect } from 'react'

import { createListeners } from './dom'

export default function useMobileMenu(rootRef) {
  useEffect(() => {
    const root = rootRef.current
    const toggle = root.querySelector('.lp-nav__toggle')
    const menu = root.querySelector('#lp-menu')
    const listeners = createListeners()

    // Must match the navigation breakpoint in landing.css.
    const mobileQuery = window.matchMedia('(max-width: 1080px)')

    const isOpen = () => toggle.getAttribute('aria-expanded') === 'true'

    const setOpen = (open) => {
      toggle.setAttribute('aria-expanded', String(open))
      menu.classList.toggle('is-open', open)
    }

    const isPartOfMenu = (node) => menu.contains(node) || toggle.contains(node)

    listeners.on(toggle, 'click', () => setOpen(!isOpen()))

    // Following any link closes the menu, including in-page section links.
    listeners.on(menu, 'click', (event) => {
      if (event.target.closest('a')) setOpen(false)
    })

    // Escape closes and returns focus to the button that opened the menu.
    listeners.on(document, 'keydown', (event) => {
      if (event.key !== 'Escape' || !isOpen()) return
      setOpen(false)
      toggle.focus()
    })

    // A click or tap anywhere else closes the menu.
    listeners.on(document, 'click', (event) => {
      if (isOpen() && !isPartOfMenu(event.target)) setOpen(false)
    })

    // So does tabbing out of it.
    listeners.on(document, 'focusin', (event) => {
      if (isOpen() && !isPartOfMenu(event.target)) setOpen(false)
    })

    // Never carry an open menu across to the desktop layout.
    listeners.on(mobileQuery, 'change', () => setOpen(false))

    return () => {
      listeners.removeAll()
      setOpen(false)
    }
  }, [rootRef])
}

// frontend/src/pages/landing/hooks/useLandingDocument.js
//
// What the landing changes outside its own element while it is on screen, and puts back when it leaves: the tab title, and
// the lp-body class on <html> and <body> that gives the page its own background and the browser's defaults (landing.css).
import { useLayoutEffect } from 'react'

import { APP_TITLE } from '@/lib/appTitle'

const LANDING_TITLE = 'LanceraOS | Run Your Freelance Business From One Place'

export default function useLandingDocument() {
  useLayoutEffect(() => {
    const { body, documentElement: html } = document

    document.title = LANDING_TITLE
    html.classList.add('lp-body')
    body.classList.add('lp-body')
    // index.html painted this colour before the app had loaded; lp-body holds it from here.
    html.classList.remove('lp-boot')

    return () => {
      document.title = APP_TITLE
      // The app's body fades between background colours; leaving must not fade from the landing's dark.
      const transition = body.style.transition
      body.style.transition = 'none'
      html.classList.remove('lp-body')
      body.classList.remove('lp-body')
      void window.getComputedStyle(body).backgroundColor
      body.style.transition = transition
    }
  }, [])
}

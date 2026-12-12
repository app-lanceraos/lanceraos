// frontend/src/pages/landing/hooks/useFeatureTabs.js
//
// Features: turn the three cards into tabs. Without this they are plain links to their panels and every panel shows.
// Ported from the original landing.js. A layout effect, so the enhanced layout is there at the first paint.
import { useLayoutEffect } from 'react'

import { byId, createListeners } from './dom'

export default function useFeatureTabs(rootRef) {
  useLayoutEffect(() => {
    const page = rootRef.current
    const root = page.querySelector('.lp-tabs')
    const list = root.querySelector('.lp-tabs__list')
    const tabs = [...list.querySelectorAll('.lp-tab')]
    const panels = tabs.map((tab) => byId(page, tab.hash.slice(1)))
    const markedInHtml = tabs.findIndex((tab) => tab.classList.contains('is-selected'))
    const listeners = createListeners()

    const select = (index) => {
      tabs.forEach((tab, i) => {
        const selected = i === index
        tab.classList.toggle('is-selected', selected)
        tab.setAttribute('aria-selected', String(selected))
        tab.tabIndex = selected ? 0 : -1
        panels[i].hidden = !selected
      })
    }

    list.setAttribute('role', 'tablist')
    list.setAttribute('aria-label', 'LanceraOS tools, grouped by task')

    tabs.forEach((tab, i) => {
      const name = tab.id + '-title'

      tab.setAttribute('role', 'tab')
      tab.setAttribute('aria-controls', panels[i].id)
      // No aria-labelledby on the tab: its name comes from the text the card
      // shows, so what a person reads is what a voice-control or screen-reader
      // user can say or hear. The panel is named by the card's title alone.

      panels[i].setAttribute('role', 'tabpanel')
      panels[i].setAttribute('aria-labelledby', name)
      panels[i].tabIndex = 0

      listeners.on(tab, 'click', (event) => {
        event.preventDefault()
        select(i)
      })
    })

    // Arrow keys move between tabs and select as they go. Space selects,
    // which links don't do on their own.
    listeners.on(list, 'keydown', (event) => {
      const current = tabs.indexOf(event.target.closest('.lp-tab'))
      if (current === -1 || event.altKey || event.ctrlKey || event.metaKey) return

      const last = tabs.length - 1
      const target = {
        ArrowRight: current === last ? 0 : current + 1,
        ArrowLeft: current === 0 ? last : current - 1,
        Home: 0,
        End: last,
        ' ': current,
      }[event.key]
      if (target === undefined) return

      event.preventDefault()
      select(target)
      tabs[target].focus()
    })

    // Links to a panel from elsewhere on the page ("See invoice tools") open
    // that tab first, because the browser can't scroll to a hidden panel. This
    // also works a second time, when the address already ends in that panel.
    listeners.on(document, 'click', (event) => {
      const link = event.target.closest('a[href^="#lp-panel-"]')
      if (!link || !page.contains(link) || list.contains(link)) return
      // Leave "open in a new tab" and similar to the browser.
      if (event.button !== 0 || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return

      const index = panels.findIndex((panel) => '#' + panel.id === link.hash)
      if (index === -1) return

      event.preventDefault()
      select(index)
      if (window.location.hash !== link.hash) window.history.pushState(null, '', link.hash)
      // Focus follows, so the keyboard and screen readers carry on from the panel.
      panels[index].focus({ preventScroll: true })
      panels[index].scrollIntoView({ block: 'start' })
    })

    // A link straight to a panel opens that tab. Otherwise the card marked
    // in the HTML starts selected.
    const fromHash = () => panels.findIndex((panel) => '#' + panel.id === window.location.hash)
    listeners.on(window, 'hashchange', () => {
      if (fromHash() !== -1) select(fromHash())
    })

    root.classList.add('is-enhanced')
    select(fromHash() !== -1 ? fromHash() : markedInHtml)

    // Back to the markup as it was written.
    return () => {
      listeners.removeAll()
      root.classList.remove('is-enhanced')
      list.removeAttribute('role')
      list.removeAttribute('aria-label')
      tabs.forEach((tab, i) => {
        tab.classList.toggle('is-selected', i === markedInHtml)
        ;['role', 'aria-controls', 'aria-selected', 'tabindex'].forEach((name) => tab.removeAttribute(name))
        ;['role', 'aria-labelledby', 'tabindex', 'hidden'].forEach((name) => panels[i].removeAttribute(name))
      })
    }
  }, [rootRef])
}

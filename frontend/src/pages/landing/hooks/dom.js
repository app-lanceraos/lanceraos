// frontend/src/pages/landing/hooks/dom.js
//
// Two helpers the ported scripts share.

// Event listeners that are all removed by one call, so every hook can undo exactly what it added.
export function createListeners() {
  const removers = []
  return {
    on(target, type, handler, options) {
      target.addEventListener(type, handler, options)
      removers.push(() => target.removeEventListener(type, handler, options))
    },
    removeAll() {
      removers.splice(0).forEach((remove) => remove())
    },
  }
}

// getElementById, limited to the landing page's own elements.
export function byId(root, id) {
  return [...root.querySelectorAll('[id]')].find((element) => element.id === id) || null
}

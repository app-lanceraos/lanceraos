// src/test-clipping.js
//
// Test helper (not a test): walks the ancestors of a floating element and reports every one that would clip it.
// Used by the tests of the four pages that hold ProposalClientFields, whose saved-clients list hangs below its field
// with `position: absolute` and is cut off by any ancestor whose overflow is not `visible`.
const CLIPPING_VALUES = new Set(['hidden', 'auto', 'scroll', 'clip'])

export function clippingAncestors(element) {
  const clippers = []
  for (let node = element.parentElement; node; node = node.parentElement) {
    const style = window.getComputedStyle(node)
    const values = [style.overflow, style.overflowX, style.overflowY]
    if (values.some((value) => value.split(/\s+/).some((part) => CLIPPING_VALUES.has(part)))) {
      clippers.push({ tag: node.tagName.toLowerCase(), title: node.querySelector('h2')?.textContent || '', overflow: values.join('|') })
    }
  }
  return clippers
}

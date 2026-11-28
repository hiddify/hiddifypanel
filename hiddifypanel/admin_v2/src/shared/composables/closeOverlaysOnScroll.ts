/**
 * Close PrimeVue's open overlays (menus, popovers, select lists, date pickers…) when the page itself scrolls.
 *
 * PrimeVue closes an overlay when a scrollable *element* around its button scrolls (overflow auto/scroll), but it never
 * listens to the page (the document), and the panel's pages scroll the document. So an open overlay stayed open while
 * the page moved: one from the fixed top bar (appearance, notifications) slid away from its button, one in the page
 * (a select list, a row menu) scrolled off the screen with it. Now a page scroll closes it, like a phone's own menus.
 *
 * It closes them the way PrimeVue does on a tap outside (a click on the page body), so no component changes. A list
 * scrolling inside its overlay is not a page scroll; the scroll a browser makes while an overlay opens (iOS bringing a
 * field into view) is let through for a moment, and a small drag is ignored.
 */
const OVERLAYS = [
  '.p-popover',
  '.p-select-overlay',
  '.p-multiselect-overlay',
  '.p-autocomplete-overlay',
  '.p-cascadeselect-overlay',
  '.p-treeselect-overlay',
  '.p-datepicker-panel:not(.p-datepicker-panel-inline)',
  '.p-menu-overlay',
  '.p-tieredmenu-overlay',
  '.p-contextmenu',
  '.p-colorpicker-panel',
].join(',')
/** How far the page must scroll (px) after an overlay opened before it closes */
const DISTANCE = 24
/** Scrolling this soon after an overlay opened is the browser's own (bringing the field into view) */
const GRACE_MS = 400

export function closeOverlaysOnPageScroll(): void {
  let openedAt = 0
  let startY = 0
  let tracking = false // an open overlay whose start point is known
  const anyOpen = () => document.querySelector(OVERLAYS) !== null
  const track = () => {
    tracking = true
    openedAt = performance.now()
    startY = window.scrollY
  }

  // Overlays are added to <body> when they open: note when, and where the page was.
  new MutationObserver((records) => {
    const opened = records.some((r) => [...r.addedNodes].some((n) => n instanceof Element && n.matches(OVERLAYS)))
    if (opened) track()
  }).observe(document.body, { childList: true })

  window.addEventListener(
    'scroll',
    () => {
      if (!anyOpen()) {
        tracking = false
        return
      }
      if (!tracking) return track() // one not added to <body> (appendTo self): it starts here
      if (performance.now() - openedAt < GRACE_MS) {
        startY = window.scrollY
        return
      }
      if (Math.abs(window.scrollY - startY) < DISTANCE) return
      tracking = false
      // What PrimeVue's outside-tap listeners wait for (most use click, the date picker mousedown)
      for (const type of ['mousedown', 'click']) document.body.dispatchEvent(new MouseEvent(type, { bubbles: true }))
    },
    { passive: true },
  )
}

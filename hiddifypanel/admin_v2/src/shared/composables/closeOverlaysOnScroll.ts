/**
 * Close PrimeVue's open overlays (menus, popovers, select lists, date pickers, tooltips…) when the page itself scrolls.
 *
 * PrimeVue closes an overlay when a scrollable *element* around its button scrolls (overflow auto/scroll), but it never
 * listens to the page (the document), and the panel's pages scroll the document. So an open overlay stayed open while
 * the page moved: one from the fixed top bar (appearance, notifications) slid away from its button, one in the page
 * (a select list, a row menu) scrolled off the screen with it. Now a page scroll closes it, like a phone's own menus.
 *
 * On a touch screen it closes as soon as a finger drags the page (before the page has moved), so the overlay is not
 * seen riding along with the scroll; a drag inside the overlay (a long list) keeps it open. Otherwise (mouse wheel,
 * keyboard) a page scroll closes it. The scroll a browser makes while an overlay opens (iOS bringing a field into view)
 * is let through for a moment. It closes them the way PrimeVue does on a tap outside (a click on the page body), so no
 * component changes.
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
  '.p-tooltip',
].join(',')
/** How far the page must scroll (px) after an overlay opened before it closes */
const DISTANCE = 8
/** How far a finger must drag the page (px) to be a scroll, not a tap */
const DRAG = 8
/** Scrolling this soon after an overlay opened is the browser's own (bringing the field into view) */
const GRACE_MS = 400

export function closeOverlaysOnPageScroll(): void {
  let openedAt = 0
  let startY = 0
  let tracking = false // an open overlay whose start point is known
  const anyOpen = () => document.querySelector(OVERLAYS) !== null
  const close = () => {
    tracking = false
    // Gone at once: PrimeVue's fade-out (~150 ms) would otherwise ride along with the moving page. It removes the
    // element after the fade, inline style and all.
    for (const el of document.querySelectorAll<HTMLElement>(OVERLAYS)) el.style.visibility = 'hidden'
    // A tooltip opened by a tap (the dashboard tiles: shown on focus, hidden on blur) closes with its element's blur;
    // iOS kept it over the scrolled page, so it also goes from the page here (PrimeVue's own hide finds it gone).
    const tips = document.querySelectorAll('.p-tooltip')
    if (tips.length) {
      ;(document.activeElement as HTMLElement | null)?.blur?.()
      tips.forEach((t) => t.remove())
    }
    // What PrimeVue's outside-tap listeners wait for (most use click, the date picker mousedown)
    for (const type of ['mousedown', 'click']) document.body.dispatchEvent(new MouseEvent(type, { bubbles: true }))
  }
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
      if (Math.abs(window.scrollY - startY) >= DISTANCE) close()
    },
    { passive: true },
  )

  // A finger dragging the page: close at once, before the page scrolls (not for a drag inside an overlay). Pointer
  // events, not touchmove: Chrome holds touchmove back until the finger has moved about 15 px. pointercancel is the
  // browser taking the touch over to scroll or zoom.
  let touch: { id: number; x: number; y: number; inside: boolean } | null = null
  document.addEventListener(
    'pointerdown',
    (e) => {
      if (e.pointerType === 'mouse') return
      const inside = e.target instanceof Element && e.target.closest(OVERLAYS) !== null
      touch = { id: e.pointerId, x: e.clientX, y: e.clientY, inside }
    },
    { passive: true, capture: true },
  )
  const dragged = (e: PointerEvent, far: boolean) => {
    if (!touch || e.pointerId !== touch.id) return
    const outside = !touch.inside
    if (!far && !(Math.hypot(e.clientX - touch.x, e.clientY - touch.y) >= DRAG)) return
    touch = null
    if (outside && anyOpen()) close()
  }
  document.addEventListener('pointermove', (e) => dragged(e, false), { passive: true, capture: true })
  document.addEventListener('pointercancel', (e) => dragged(e, true), { passive: true, capture: true })
  document.addEventListener('pointerup', () => (touch = null), { passive: true, capture: true })
}

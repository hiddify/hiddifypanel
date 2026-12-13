/**
 * Keep the page where it is for a moment around a download: Safari on a Mac may move the page a little while it takes a
 * download, some time after the link's click. Only there (other browsers never moved it, and the hold must not fight
 * anyone for nothing).
 *
 * - A scroll the page did not ask for is put back.
 * - Anything of the user's ends the hold at once: wheel, touch, a press (also on the page's scrollbar, which sends a
 *   mousedown but no pointerdown in some browsers) or a key. Their own scrolling is never fought.
 * - A glide of the page (glideToTop) ends it too: the two would undo each other frame by frame.
 * - A second hold while one runs only extends it, so the position kept is the one from the press of the button, not
 *   from when the file arrived.
 */

/** Safari on a Mac (not Chrome, Edge, Firefox or any other browser that says "Safari" in its user agent; not an
 *  iPad, whose Safari also says "Macintosh" but has a touch screen). */
const macSafari =
  typeof navigator !== 'undefined' &&
  /Macintosh/.test(navigator.userAgent) &&
  !(navigator.maxTouchPoints > 1) &&
  /Safari\//.test(navigator.userAgent) &&
  !/Chrome|Chromium|CriOS|FxiOS|Edg|OPR|Firefox/.test(navigator.userAgent)

const USER = ['wheel', 'touchstart', 'pointerdown', 'mousedown', 'keydown'] as const

let hold: { x: number; y: number; until: number; timer: number } | null = null

function onScroll() {
  if (hold && (window.scrollX !== hold.x || window.scrollY !== hold.y)) window.scrollTo(hold.x, hold.y)
}

/** End the hold now (the user acted, the page glides, or its time is up). */
export function releaseScrollHold(): void {
  if (!hold) return
  window.clearTimeout(hold.timer)
  window.removeEventListener('scroll', onScroll)
  for (const type of USER) window.removeEventListener(type, releaseScrollHold, true)
  hold = null
}

export function holdScroll(ms = 2000): void {
  if (!macSafari) return
  if (hold) {
    // only ever longer
    hold.until = Math.max(hold.until, Date.now() + ms)
    window.clearTimeout(hold.timer)
    hold.timer = window.setTimeout(releaseScrollHold, hold.until - Date.now())
    return
  }
  hold = { x: window.scrollX, y: window.scrollY, until: Date.now() + ms, timer: window.setTimeout(releaseScrollHold, ms) }
  window.addEventListener('scroll', onScroll, { passive: true })
  for (const type of USER) window.addEventListener(type, releaseScrollHold, { capture: true, passive: true })
}

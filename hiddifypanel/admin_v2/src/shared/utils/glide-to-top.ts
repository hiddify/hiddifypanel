/**
 * A soft glide of the page up to its top (or to `to`, a place higher on the page), frame by frame (the browser's smooth
 * scroll is quick, and stops short when the page changes height under it).
 *
 * - Each frame sets where the page should be, so it always ends where it should.
 * - Where it starts and where it goes are read in the first frame, once what was just changed is laid out.
 * - The glide keeps its own clock, and a frame moves it at most `maxStepMs` on (100 ms by default): one very long
 *   frame (a card being built) pauses it for a moment instead of making it leap, while a page that only draws slowly
 *   (Safari on a long list) still glides in real time. And whatever happens, it lands: after twice its time it is put in place.
 * - Chrome's scroll anchoring is off while it runs (it would add the growth of a card above to the position the glide
 *   then overwrites: a jump).
 * - Live glyphs do not wake while it runs (`pageGliding` in page-glide.ts, read by useLiveTile): the page moving under a still mouse
 *   would bring every tile and glyph it passes alive and back, and those frames would make the glide stutter. (Not
 *   pointer-events on the page: that restyles every element at the start and the end, a long frame of its own.)
 * - A download's scroll hold ends when it starts (the two would undo each other).
 * - A touch, a click or a key takes over at once. A wheel does not: a Mac trackpad keeps scrolling the page by itself
 *   for a second or two after a flick (momentum, sent as wheel events). Pressed right after scrolling down, that
 *   momentum fought the glide (the page went a little up, then back down, and ended away from the top). So with
 *   `holdWheel` (a glide the user asked for) the wheel is held while it glides, and after it lands while the stream
 *   of momentum goes on (events less than 300 ms apart, 2 s at most). Only the momentum already running when it
 *   started is held: a wheel begun after the press (a mouse wheel, a new swipe) is the user's own and takes over.
 *   Only a stream that scrolls the page is held. Whether it does is decided once, where the stream began (a browser
 *   keeps a momentum on the scroller it started on, whatever comes under the pointer as the page moves): a stream
 *   begun over something that scrolls by itself (the side menu, a dialog, a list), a ctrl+wheel (zoom) and a sideways
 *   wheel (back gesture, a row that scrolls sideways) are left alone.
 * - With Reduce Motion it jumps.
 *
 * The returned promise settles when the page is in place, or when the glide was taken over or replaced.
 */
import { setPageGliding } from '@/shared/utils/page-glide'
import { releaseScrollHold } from '@/shared/utils/scroll-hold'

let cancelRunning: (() => void) | null = null

/** The page's scroller: the window, or a layout ancestor of `anchor` that scrolls itself. */
function scrollerOf(anchor?: Element | null): HTMLElement | null {
  let box: HTMLElement | null = null
  for (let el = anchor?.parentElement; el; el = el.parentElement) {
    const oy = getComputedStyle(el).overflowY
    if ((oy === 'auto' || oy === 'scroll') && el.scrollTop) box = el
  }
  return box
}

/** A wheel stream: a gesture and its momentum, events less than this apart. */
const STREAM_GAP = 300

/** Something under the wheel scrolls by itself in that direction (or it is a zoom, or sideways): not the page's. */
function notThePages(e: WheelEvent): boolean {
  if (e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return true
  for (let el = e.target instanceof Element ? e.target : null; el && el !== document.body && el !== document.documentElement; el = el.parentElement) {
    if (el.scrollHeight <= el.clientHeight + 1 || !/(auto|scroll|overlay)/.test(getComputedStyle(el).overflowY)) continue
    if (e.deltaY < 0 ? el.scrollTop > 0 : el.scrollTop + el.clientHeight < el.scrollHeight - 1) return true
  }
  return false
}

/** The current wheel stream, followed all the time (a trackpad's momentum may have begun before a glide): when it
 *  began and its first event. Whether it scrolls the page is judged only when a glide needs to know, once per stream
 *  (the layout is read then, not on every wheel of every page). */
let lastWheel = 0
let streamStart = 0
let streamFirst: WheelEvent | null = null
let streamVerdict: boolean | null = null
if (typeof window !== 'undefined') {
  window.addEventListener(
    'wheel',
    (e) => {
      const now = performance.now()
      if (now - lastWheel > STREAM_GAP) {
        streamStart = now
        streamFirst = e
        streamVerdict = null
      }
      lastWheel = now
    },
    { capture: true, passive: true },
  )
}
function streamNotPages(): boolean {
  if (streamVerdict === null) streamVerdict = streamFirst ? notThePages(streamFirst) : false
  return streamVerdict
}

export interface GlideOptions {
  maxMs?: number
  minMs?: number
  msPerPx?: number
  /** Where to land: this element's top, `gap` px below the scroller's top (read in the first frame); the very top
   *  when not given (or null). Never lower than where the page is. */
  to?: () => { el: Element; gap: number } | null
  /** Hold the wheel (the trackpad's momentum) while it glides and just after: for a glide the user asked for. */
  holdWheel?: boolean
  /** How far one frame may move the glide's clock (ms): a slower frame pauses it instead of making it leap. */
  maxStepMs?: number
}

export function glideToTop(anchor?: Element | null, opts: GlideOptions = {}): Promise<void> {
  cancelRunning?.()
  releaseScrollHold()
  const box = scrollerOf(anchor)
  const read = () => (box ? box.scrollTop : window.scrollY)
  // (the two-number form: no `behavior` an older Safari would refuse; nothing in the panel sets a smooth scroll-behavior)
  const write = (y: number) => (box ? (box.scrollTop = y) : window.scrollTo(0, y))
  /** Where it lands, in the scroller's own coordinates. */
  const target = () => {
    const at = opts.to?.()
    if (!at) return 0
    const top = box ? box.getBoundingClientRect().top : 0
    return Math.max(0, Math.min(read(), Math.round(read() + at.el.getBoundingClientRect().top - top - at.gap)))
  }
  if (read() <= 0) return Promise.resolve()
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    write(target())
    return Promise.resolve()
  }
  const { maxMs = 1500, minMs = 450, msPerPx = 0.3, holdWheel = false, maxStepMs = 100 } = opts
  const startedAt = performance.now()
  // a throw: quick at first, landing softly
  const ease = (x: number) => 1 - Math.pow(1 - x, 3)
  const root = document.documentElement
  const anchoring = root.style.overflowAnchor
  root.style.overflowAnchor = 'none'

  return new Promise<void>((resolve) => {
    let frame = 0
    let from = 0
    let to = 0
    let duration = 0
    let clock = 0
    let last = 0
    let began = 0
    const takeOver = ['pointerdown', 'touchstart', 'keydown'] as const
    // the wheel held: during the glide, then while the momentum stream goes on
    const wheelOpts = { capture: true, passive: false } as const
    let landed = false
    let quiet = 0
    let cap = 0
    const freeWheel = () => {
      window.clearTimeout(quiet)
      window.clearTimeout(cap)
      window.removeEventListener('wheel', stopWheel, wheelOpts)
    }
    function stopWheel(e: WheelEvent) {
      // A stream begun since the press is the user's own wheel (a mouse, a new swipe), never held: it takes the page
      // back at once (during the glide it ends it). Only the momentum that was already running is held.
      // (the listener above runs first, so streamStart is this event's stream)
      if (streamStart >= startedAt) {
        if (landed) freeWheel()
        else end(false)
        return
      }
      if (streamNotPages() || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return
      e.preventDefault()
      if (landed) {
        window.clearTimeout(quiet)
        quiet = window.setTimeout(freeWheel, 300)
      }
    }
    /** `atTop`: it landed (the momentum still held a moment); else it was taken over or replaced (the wheel is free). */
    const end = (atTop = false) => {
      cancelAnimationFrame(frame)
      for (const type of takeOver) window.removeEventListener(type, takeOverNow, true)
      root.style.overflowAnchor = anchoring
      if (cancelRunning === takeOverNow) {
        cancelRunning = null
        setPageGliding(false)
      }
      if (atTop && holdWheel) {
        landed = true
        quiet = window.setTimeout(freeWheel, 300)
        cap = window.setTimeout(freeWheel, 2000)
      } else freeWheel()
      resolve()
    }
    const takeOverNow = () => end(false)
    const step = (now: number) => {
      if (!last) {
        from = read()
        to = target()
        // already there (or below it): nothing to glide
        if (from <= to) return end(false)
        duration = Math.min(maxMs, minMs + (from - to) * msPerPx)
        began = now
      } else clock += Math.min(now - last, maxStepMs)
      last = now
      const p = duration && now - began < duration * 2 ? Math.min(1, clock / duration) : 1
      write(Math.round(from - (from - to) * ease(p)))
      if (p < 1) frame = requestAnimationFrame(step)
      else end(true)
    }
    // the press that started it is over (its pointerdown came before): only a later touch, click or key takes over
    for (const type of takeOver) window.addEventListener(type, takeOverNow, { capture: true, passive: true })
    if (holdWheel) window.addEventListener('wheel', stopWheel, wheelOpts)
    cancelRunning = takeOverNow
    setPageGliding(true)
    frame = requestAnimationFrame(step)
  })
}

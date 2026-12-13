import { onBeforeUnmount, ref } from 'vue'
import { pageGliding } from '@/shared/utils/page-glide'

/** A tap plays it for about two cycles. */
const TAP_MS = 1900

/** After a touch, Safari sends a made-up mouse hover (often onto a neighbouring tile): ignore mouse hovers this long. */
const TOUCH_GHOST_MS = 1000
let lastTouch = 0
if (typeof document !== 'undefined') {
  document.addEventListener(
    'pointerdown',
    (e) => {
      if (e.pointerType !== 'mouse') lastTouch = Date.now()
    },
    { capture: true, passive: true },
  )
}
/** Phones have no real hover at all (their "mouse" events are all made up): there only a tap brings a tile alive. */
const anyHover = typeof matchMedia === 'function' ? matchMedia('(any-hover: hover)') : null
const ghostHover = (e: PointerEvent) =>
  e.pointerType === 'mouse' && (anyHover?.matches === false || Date.now() - lastTouch < TOUCH_GHOST_MS)

/**
 * A glyph tile that comes alive: while a mouse is over it, or for a moment after a tap (touch, pen).
 * When it stops, every running CSS animation inside ends its current cycle first, so it always comes to rest smoothly.
 * Bind `root` as the tile's ref, `live` to its "alive" class, and the four handlers to its pointer events.
 * `hold`: while it is true (a refresh, a download under way) neither a hover leaving nor a tap's timer stops it; call
 * `start` when it turns on and `release` when it turns off (it stays alive if the mouse is still over it).
 */
export function useLiveTile(hold?: () => boolean) {
  const root = ref<HTMLElement | null>(null)
  const live = ref(false)
  let tapTimer = 0
  let stopping = false
  /** Counts the stops: a cycle-end wait from an earlier stop (since resumed) must not end a later one early. */
  let stopRun = 0
  /** A real mouse is over it (it was brought alive by the hover). */
  let hovered = false
  /** The animations told to end their cycle (kept: one that already ended is no longer listed by getAnimations). */
  let ending: Animation[] = []

  /** The glyph's CSS animations only: the tile's own transitions (lift, glow) must never be made to loop. */
  function animations(): Animation[] {
    const el = root.value
    if (!el || typeof el.getAnimations !== 'function') return []
    return el.getAnimations({ subtree: true }).filter((a) => 'animationName' in a)
  }

  function start() {
    window.clearTimeout(tapTimer)
    if (live.value && stopping) {
      // Coming back while it was finishing its cycle: keep going instead of stopping (and restart the ones that ended)
      stopping = false
      for (const a of ending) {
        a.effect?.updateTiming({ iterations: Infinity })
        if (a.playState === 'finished') a.play()
      }
      ending = []
      return
    }
    stopping = false
    live.value = true
  }

  function stop() {
    if (!live.value || stopping) return
    const anims = animations()
    if (!anims.length) {
      live.value = false
      return
    }
    stopping = true
    const run = ++stopRun
    ending = anims
    for (const a of anims) {
      const it = a.effect?.getComputedTiming().currentIteration
      a.effect?.updateTiming({
        iterations: (typeof it === 'number' && Number.isFinite(it) ? it : 0) + 1,
      })
    }
    Promise.all(anims.map((a) => a.finished.catch(() => undefined))).then(() => {
      if (stopping && run === stopRun) {
        stopping = false
        ending = []
        live.value = false
      }
    })
  }

  // A mouse brings it alive while over it; touch and pen use the tap
  function onEnter(e: PointerEvent) {
    // the page gliding under a still mouse is not a hover
    if (e.pointerType === 'mouse' && !ghostHover(e) && !pageGliding()) {
      hovered = true
      start()
    }
  }
  function onLeave(e: PointerEvent) {
    if (e.pointerType !== 'mouse') return
    hovered = false
    if (!hold?.()) stop()
  }
  /** The hold is over: it comes to rest, unless the mouse is still over it (checked with :hover as well, since a
   * disabled button may swallow the pointerleave). */
  function release() {
    if (!(hovered && root.value?.matches(':hover'))) stop()
  }
  // A tap: told by the pointerdown's own type (iOS Safari's click does not say it was a finger), on pointerup (Safari
  // sends no click for a plain span); a mouse click does nothing more than its hover
  let downType = ''
  function onDown(e: PointerEvent) {
    downType = e.pointerType
  }
  function onUp(e: PointerEvent) {
    if ((downType || e.pointerType) === 'mouse' || hold?.()) return
    start()
    window.clearTimeout(tapTimer)
    tapTimer = window.setTimeout(stop, TAP_MS)
  }

  onBeforeUnmount(() => window.clearTimeout(tapTimer))

  // start / release: for a tile that is also alive while something runs (see `hold`), driven from outside
  return { root, live, onEnter, onLeave, onDown, onUp, start, release }
}

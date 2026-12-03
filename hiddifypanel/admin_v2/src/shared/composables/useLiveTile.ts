import { onBeforeUnmount, ref } from 'vue'

/** A tap plays it for about two cycles. */
const TAP_MS = 1900

/**
 * A glyph tile that comes alive: while a mouse is over it, or for a moment after a tap (touch, pen).
 * When it stops, every running CSS animation inside ends its current cycle first, so it always comes to rest smoothly.
 * Bind `root` as the tile's ref, `live` to its "alive" class, and the four handlers to its pointer events.
 */
export function useLiveTile() {
  const root = ref<HTMLElement | null>(null)
  const live = ref(false)
  let tapTimer = 0
  let stopping = false

  function animations(): Animation[] {
    const el = root.value
    if (!el || typeof el.getAnimations !== 'function') return []
    return el.getAnimations({ subtree: true })
  }

  function start() {
    window.clearTimeout(tapTimer)
    if (live.value && stopping) {
      // Coming back while it was finishing its cycle: keep going instead of stopping
      stopping = false
      for (const a of animations()) a.effect?.updateTiming({ iterations: Infinity })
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
    for (const a of anims) {
      const it = a.effect?.getComputedTiming().currentIteration
      a.effect?.updateTiming({
        iterations: (typeof it === 'number' && Number.isFinite(it) ? it : 0) + 1,
      })
    }
    Promise.all(anims.map((a) => a.finished.catch(() => undefined))).then(() => {
      if (stopping) {
        stopping = false
        live.value = false
      }
    })
  }

  // A mouse brings it alive while over it; touch and pen use the tap
  function onEnter(e: PointerEvent) {
    if (e.pointerType === 'mouse') start()
  }
  function onLeave(e: PointerEvent) {
    if (e.pointerType === 'mouse') stop()
  }
  // A tap: told by the pointerdown's own type (iOS Safari's click does not say it was a finger), on pointerup (Safari
  // sends no click for a plain span); a mouse click does nothing more than its hover
  let downType = ''
  function onDown(e: PointerEvent) {
    downType = e.pointerType
  }
  function onUp(e: PointerEvent) {
    if ((downType || e.pointerType) === 'mouse') return
    start()
    window.clearTimeout(tapTimer)
    tapTimer = window.setTimeout(stop, TAP_MS)
  }

  onBeforeUnmount(() => window.clearTimeout(tapTimer))

  return { root, live, onEnter, onLeave, onDown, onUp }
}

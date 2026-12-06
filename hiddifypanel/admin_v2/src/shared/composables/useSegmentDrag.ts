import { computed, onBeforeUnmount, ref, watch } from 'vue'

/** One query for every control (the setting rarely changes; `.matches` is read live). */
const REDUCED_MOTION = window.matchMedia('(prefers-reduced-motion: reduce)')

/**
 * An iOS segmented control's thumb that a finger can slide, moved by a spring like iOS.
 *
 * The control is a row of equal slots (its `role="radio"` buttons) with one thumb element (marked `data-seg-thumb`)
 * laid out on the first slot; the thumb's own width is one slot, and it is moved by whole slots (an inline
 * `translateX(<slots × 100>%)`, mirrored when the control is RTL, followed by `scale(var(--s, 1))` so the control's CSS
 * can lift it while held). Where the finger is comes from the buttons' own boxes (transforms, zoom and subpixels
 * included). Give the control `touch-action: pan-y` and `data-no-menu-swipe` (on phones, a sideways swipe on the page
 * would also drag the side menu open).
 *
 * - A tap, the keyboard, or a choice made elsewhere glide the thumb on a soft spring (a slight overshoot).
 * - A press becomes a drag past a few pixels sideways (its pointer captured on the control); the thumb follows the finger
 *   through a stiff spring, stretching a little past the ends (rubber band), `shown` is the slot under it, and letting
 *   go picks that slot with the speed the thumb had. Vertical moves stay a scroll (give the control `touch-action: pan-y`).
 * - The transform is written on the thumb only, each frame (nothing else restyles); the loop stops once settled.
 * - Reduced motion: the thumb jumps.
 *
 * The control binds `ref` to `el`, the `handlers` on itself, `dragging` for its lifted class, and calls `tapped()` in its
 * buttons' click before picking (false for the click that ends a drag, or a second finger's tap during one).
 */
export function useSegmentDrag(options: {
  /** How many slots. */
  count: () => number
  /** The chosen slot. */
  selected: () => number
  /** A drag let go on a slot. */
  pick: (index: number) => void
}) {
  const DRAG_START_PX = 6
  /** The spring's integration step (s): a stiff spring stepped a whole (slow) frame at once would blow up. */
  const STEP = 1 / 240

  const el = ref<HTMLElement | null>(null)
  const dragging = ref(false)
  /** The slot under the finger while dragging (only re-renders when it changes). */
  const hover = ref<number | null>(null)
  /** The slot to highlight: the one under the finger while dragging, else the chosen one. */
  const shown = computed(() => hover.value ?? options.selected())

  let press: { id: number; x: number } | null = null
  let dragEnded = false
  /** The first slot's centre, the distance between slots and the direction, read once when a drag starts. */
  let box: { start: number; slot: number; rtl: boolean } | null = null
  /** The thumb's place (in slots), its speed, where the spring pulls it, and the finger's place while dragging. */
  let pos = options.selected()
  let vel = 0
  let target = pos
  let finger: number | null = null
  let frame = 0
  let last = 0

  /** The control's thumb, and whether the control is RTL: read when it mounts and when the page's direction changes. */
  let thumbEl: HTMLElement | null = null
  let rtl = false
  function readLayout() {
    thumbEl = el.value?.querySelector<HTMLElement>('[data-seg-thumb]') ?? null
    rtl = !!el.value && getComputedStyle(el.value).direction === 'rtl'
  }

  function paint() {
    if (!thumbEl) return
    thumbEl.style.transform = `translateX(${(pos * (rtl ? -1 : 1) * 100).toFixed(3)}%) scale(var(--s, 1))`
  }
  function tick(now: number) {
    const dt = Math.min(0.032, (now - last) / 1000 || 0.016)
    last = now
    // dragging: stiff and well damped (follows the finger closely, never jittery); released: softer with a small overshoot
    const stiffness = finger !== null ? 1100 : 380
    const damping = 2 * Math.sqrt(stiffness) * (finger !== null ? 1 : 0.78)
    const goal = finger ?? target
    for (let left = dt; left > 1e-6; left -= STEP) {
      const h = Math.min(STEP, left)
      vel += (stiffness * (goal - pos) - damping * vel) * h
      pos += vel * h
    }
    // settled: on the choice, or on a finger that holds still (a move starts it again)
    if (Math.abs(goal - pos) < 0.0005 && Math.abs(vel) < 0.005) {
      pos = goal
      vel = 0
      paint()
      frame = 0
      return
    }
    paint()
    frame = requestAnimationFrame(tick)
  }
  function run() {
    if (REDUCED_MOTION.matches) {
      pos = finger ?? target
      vel = 0
      paint()
      return
    }
    if (!frame) {
      last = performance.now()
      frame = requestAnimationFrame(tick)
    }
  }
  watch(options.selected, (i) => {
    target = i
    run()
  })
  watch(el, (node) => {
    if (!node) return
    readLayout()
    paint()
  })
  // The page's direction can change after the control mounted (the language set late): the thumb moves the other way
  const dirWatch = new MutationObserver(() => {
    readLayout()
    paint()
  })
  dirWatch.observe(document.documentElement, { attributes: true, attributeFilter: ['dir'] })

  /** The first slot's centre and the distance between slots, from the buttons' boxes (as the finger sees them). */
  function measure(group: HTMLElement) {
    readLayout()
    const items = group.querySelectorAll<HTMLElement>('[role="radio"]')
    if (!items.length) return
    const first = items[0]!.getBoundingClientRect()
    const lastBox = items[items.length - 1]!.getBoundingClientRect()
    const centre = (r: DOMRect) => r.left + r.width / 2
    const pitch = items.length > 1 ? Math.abs(centre(lastBox) - centre(first)) / (items.length - 1) : first.width
    box = { start: centre(first), slot: pitch || 1, rtl }
  }
  /** The finger's place in slots (0 = first), mirrored in RTL; past the ends it stretches with resistance. */
  function place(e: PointerEvent): number {
    if (!box) measure(e.currentTarget as HTMLElement)
    if (!box) return options.selected()
    const n = options.count()
    const at = (box.rtl ? box.start - e.clientX : e.clientX - box.start) / box.slot
    if (at < 0) return -Math.min(0.35, -at * 0.25)
    if (at > n - 1) return n - 1 + Math.min(0.35, (at - (n - 1)) * 0.25)
    return at
  }
  const slotOf = (at: number) => Math.min(options.count() - 1, Math.max(0, Math.round(at)))

  /** After any pointerup (the control's own handler has run by then): a press that did not become a drag is over. */
  function pressOver() {
    window.removeEventListener('pointerup', pressOver)
    window.removeEventListener('pointercancel', pressOver)
    if (!dragging.value) press = null
  }
  function onPointerdown(e: PointerEvent) {
    // a drag in progress keeps its finger (a second one does not take over); otherwise a new press replaces an old one
    if (e.button !== 0 || dragging.value) return
    press = { id: e.pointerId, x: e.clientX }
    // released anywhere else before it became a drag (no capture yet, so its pointerup does not come here): over
    window.addEventListener('pointerup', pressOver, { once: true })
    window.addEventListener('pointercancel', pressOver, { once: true })
  }
  function onPointermove(e: PointerEvent) {
    if (!press || e.pointerId !== press.id) return
    // no button held any more (a mouse or a pen released outside before the drag captured it): that press is over
    if (e.pointerType !== 'touch' && e.buttons === 0) return cancel()
    if (!dragging.value) {
      if (Math.abs(e.clientX - press.x) < DRAG_START_PX) return
      const group = e.currentTarget as HTMLElement
      group.setPointerCapture(e.pointerId)
      measure(group)
      dragging.value = true
    }
    finger = place(e)
    const over = slotOf(finger)
    if (hover.value !== over) hover.value = over
    run()
  }
  function onPointerup(e: PointerEvent) {
    if (!press || e.pointerId !== press.id) return
    press = null
    if (!dragging.value) return // a tap: its click picks
    const picked = slotOf(place(e))
    box = null
    dragging.value = false
    finger = null
    hover.value = null
    target = picked
    options.pick(picked)
    run() // the same choice again (no watch): still settle on it
    // the click that follows this pointerup is the drag's end, not a tap
    dragEnded = true
    window.setTimeout(() => (dragEnded = false), 0)
  }
  /**
   * A press or drag ends without a pick (cancelled, capture lost, the control closed): the thumb glides back to the choice.
   * For lost capture, only the control's own counts: on touch, Chrome first captures the pointer to the button under the
   * finger, and that button's lostpointercapture, when the control takes the capture over, bubbles up to it.
   */
  function cancel() {
    press = null
    box = null
    dragging.value = false
    finger = null
    hover.value = null
    run()
  }
  function onLostpointercapture(e: PointerEvent) {
    if (e.target === e.currentTarget) cancel()
  }
  /** For the buttons' click: false for the click that ends a drag, or a second finger's tap while one drags. */
  function tapped(): boolean {
    return !dragEnded && !dragging.value
  }
  /** Put the thumb on the choice at once, a drag ended without a pick and nothing left animating (a closed dialog). */
  function reset() {
    cancel()
    cancelAnimationFrame(frame)
    frame = 0
    pos = target = options.selected()
    vel = 0
    paint()
  }
  onBeforeUnmount(() => {
    dirWatch.disconnect()
    cancelAnimationFrame(frame)
    frame = 0
    window.removeEventListener('pointerup', pressOver)
    window.removeEventListener('pointercancel', pressOver)
  })

  return {
    el,
    dragging,
    shown,
    tapped,
    reset,
    /** For `v-on` on the control. */
    handlers: { pointerdown: onPointerdown, pointermove: onPointermove, pointerup: onPointerup, pointercancel: cancel, lostpointercapture: onLostpointercapture },
  }
}

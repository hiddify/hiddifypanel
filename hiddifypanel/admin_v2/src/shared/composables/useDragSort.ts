import { nextTick, onBeforeUnmount, ref } from 'vue'
import { dragFeedback } from '@/shared/utils/drag-feedback'

/** How close (px) to the screen's top or bottom edge the page starts scrolling under a dragged item. */
const EDGE = 72
/** Until the landing is over: the glide starts two frames after the drop and lasts as the views' CSS transition of
 *  translate (0.2 s to 0.22 s), plus a margin. */
const LANDING_MS = 320

type Key = string | number

interface Drag {
  handle: HTMLElement
  pointerId: number
  pointerType: string
  keys: Key[]
  /** The items' elements: moved straight on them while the item is dragged (nothing renders). */
  els: HTMLElement[]
  tops: number[]
  heights: number[]
  gap: number
  from: number
  /** The place the moved item would take (the one set on the elements). */
  to: number
  /** How many locked items lead the list (they keep their places); fixed for the drag. */
  lockedCount: number
  startY: number
  clientY: number
  raf: number
  /** A scroller inside the page that holds the items (a virtual table): its wheel is held while the item moves. */
  scroller: HTMLElement | null
}

/** The nearest scrolling box around `el` inside the page (not the page itself), if any. */
function innerScroller(el: HTMLElement): HTMLElement | null {
  for (let box = el.parentElement; box && box !== document.body && box !== document.documentElement; box = box.parentElement) {
    const oy = getComputedStyle(box).overflowY
    if ((oy === 'auto' || oy === 'scroll') && box.scrollHeight > box.clientHeight + 1) return box
  }
  return null
}

/**
 * A list reordered by dragging an item's handle, live: the item follows the pointer (mouse, finger or pen alike),
 * the items it passes slide aside to make room, near the screen's top or bottom edge the page scrolls, and on
 * release it glides into its new place. Escape (or a cancelled touch) puts it back, gliding too.
 *
 * While the item moves nothing renders: the moved item and the ones that make room are moved straight on their
 * elements (`translate`), the moved one each frame, the others when the place changes (a list re-rendered each frame
 * lags; a TransitionGroup measures every item on each render). The state takes the result once, at the drop. So the
 * elements must stay the same during a drag: a windowed list holds its window still meanwhile, and the wheel of a
 * scroller inside the page that holds the items is held too (its rows would come and go).
 *
 * `item(key)` finds an item's element. `onDrop(keys, from, to)` gets the items' order before the move and returns
 * whether the move was taken (false: the item glides back). `locked(key)`: items pinned to the top of the list (they
 * come first in it): they never make room, another item stops right under them, and the one it pushes against is
 * `bumped` (for a small shake: it is locked). `onPlace(from, to, els)`: the place changed (`from` again when it is
 * over), for what the view shows on the elements meanwhile (a number, an arrow). Bind `styleOf(key)` and the
 * `lifted` / `held` / `moving` flags: the items need `transition: translate` (0.2 s or so) while `moving` is
 * set, none on the `held` one and none at all while `settling`.
 *
 * Feedback comes with it (shared/utils/drag-feedback): a buzz or a click on the pick-up, a lighter one per item
 * passed, one on the drop, a knock against a locked item.
 */
export function useDragSort(opts: {
  item: (key: Key) => HTMLElement | null | undefined
  onDrop: (keys: Key[], from: number, to: number) => boolean
  locked?: (key: Key) => boolean
  onPlace?: (from: number, to: number, els: HTMLElement[]) => void
}) {
  /** The key of the item being moved (and while it lands). */
  const lifted = ref<Key | null>(null)
  /** The key of the item under the pointer: it follows the pointer exactly (no transition), until released. */
  const held = ref<Key | null>(null)
  /** While an item is moved or lands: the items slide. */
  const moving = ref(false)
  /** Right after a drop: the items jump to their new places in one frame, without sliding. */
  const settling = ref(false)
  /** The locked item a moved one is pushed against (it stays; it can shake) */
  const bumped = ref<Key | null>(null)
  /** The moved item's landing offset after a taken drop (the only offset kept in the state). */
  const landed = ref<{ key: Key; y: number } | null>(null)
  let drag: Drag | null = null
  let landing = 0

  function start(e: PointerEvent, key: Key, keys: Key[]) {
    if (drag || e.button !== 0) return
    // not while the last one lands (the items are still gliding, their places can't be measured): the press stays a
    // handle's press (no text selection, no page scroll), only nothing moves
    if (lifted.value !== null) {
      e.preventDefault()
      return
    }
    const found = keys.map((k) => opts.item(k))
    if (found.some((el) => !el)) return
    const els = found as HTMLElement[]
    e.preventDefault()
    const handle = e.currentTarget as HTMLElement
    handle.setPointerCapture(e.pointerId)
    const rects = els.map((el) => el.getBoundingClientRect())
    const from = keys.indexOf(key)
    drag = {
      handle,
      pointerId: e.pointerId,
      pointerType: e.pointerType,
      keys,
      els,
      tops: rects.map((r) => r.top + window.scrollY),
      heights: rects.map((r) => r.height),
      gap: rects.length > 1 ? rects[1]!.top - rects[0]!.bottom : 0,
      from,
      to: from,
      lockedCount: opts.locked ? keys.filter((k) => opts.locked!(k)).length : 0,
      startY: e.clientY + window.scrollY,
      clientY: e.clientY,
      raf: 0,
      scroller: innerScroller(els[from]!),
    }
    handle.addEventListener('pointermove', move)
    handle.addEventListener('pointerup', drop)
    handle.addEventListener('pointercancel', cancel)
    // the handle lost the pointer (the browser took it back): the drag is over, put back. A row removed by a live
    // refresh is caught in frame() (isConnected)
    handle.addEventListener('lostpointercapture', onLost)
    window.addEventListener('keydown', onKey, true)
    // only when the items sit in a scroller inside the page (a non-passive wheel listener slows every page scroll)
    if (drag.scroller) window.addEventListener('wheel', holdWheel, { capture: true, passive: false })
    settling.value = false
    lifted.value = key
    held.value = key
    moving.value = true
    dragFeedback('grab', e.pointerType)
    drag.raf = requestAnimationFrame(frame)
  }

  function move(e: PointerEvent) {
    if (drag) drag.clientY = e.clientY
  }
  function onKey(e: KeyboardEvent) {
    if (e.key !== 'Escape' || !drag) return
    e.preventDefault()
    e.stopPropagation()
    cancel()
  }
  /** The handle lost this drag's pointer: the drag is over, put back. */
  function onLost(e: PointerEvent) {
    if (drag && e.pointerId === drag.pointerId) cancel()
  }
  /** The inner scroller's own wheel is held while an item moves (its rows would come and go); the page's is not. */
  function holdWheel(e: WheelEvent) {
    if (drag?.scroller && e.target instanceof Node && drag.scroller.contains(e.target)) e.preventDefault()
  }

  /** The moved item's offset from where it started. */
  const dyOf = (d: Drag) => d.clientY + window.scrollY - d.startY

  /** Each frame: scroll near an edge, then place the moved item under the pointer and the others around it. */
  function frame() {
    if (!drag) return
    // an item left the page under the drag (a live refresh): its places are gone, the drag ends
    if (drag.els.some((el) => !el.isConnected)) return cancel()
    const y = drag.clientY
    const speed = y < EDGE ? -(EDGE - y) / 4 : y > window.innerHeight - EDGE ? (y - (window.innerHeight - EDGE)) / 4 : 0
    if (speed) window.scrollBy(0, speed)
    place(drag, true)
    drag.raf = requestAnimationFrame(frame)
  }

  /**
   * Where the moved item is under the pointer now, and the others around it: each frame, and once more at the drop (a
   * pointer let go in the frame of its last move still lands where it was; `felt` false: the drop gives its own
   * feedback, not a pass or a knock on top of it).
   */
  function place(d: Drag, felt: boolean) {
    const { from, tops, heights, keys, lockedCount } = d
    const dy = dyOf(d)
    const center = tops[from]! + heights[from]! / 2 + dy
    let to = 0
    keys.forEach((_, i) => {
      if (i !== from && tops[i]! + heights[i]! / 2 < center) to++
    })
    // Locked items (the first ones) keep their places: a free item stops right under the last of them
    let bump: Key | null = null
    if (lockedCount && !opts.locked!(keys[from]!) && to < lockedCount) {
      bump = keys[lockedCount - 1]!
      to = lockedCount
    } else if (lockedCount && opts.locked!(keys[from]!) && to > lockedCount - 1) {
      to = lockedCount - 1
    }
    let knocked = false
    if (bump !== bumped.value) {
      if (bump !== null && felt) {
        dragFeedback('bump', d.pointerType)
        knocked = true
      }
      bumped.value = bump
    }
    // the moved one each frame; the others only when the place changes (their transition slides them)
    d.els[from]!.style.translate = `0 ${dy}px`
    if (to === d.to) return
    // each item passed: a lighter buzz, or a quiet tick (not over the knock of the same moment)
    if (felt && !knocked) dragFeedback('pass', d.pointerType)
    d.to = to
    const room = heights[from]! + d.gap
    d.els.forEach((el, i) => {
      if (i === from) return
      const shift = from < to && i > from && i <= to ? -room : from > to && i >= to && i < from ? room : 0
      if (shift) el.style.translate = `0 ${shift}px`
      else el.style.removeProperty('translate')
    })
    opts.onPlace?.(from, to, d.els)
  }

  function end(commit: boolean) {
    const d = drag
    if (!d) return
    cancelAnimationFrame(d.raf)
    // the last move may not have had its frame yet
    if (commit) place(d, false)
    drag = null
    d.handle.removeEventListener('pointermove', move)
    d.handle.removeEventListener('pointerup', drop)
    d.handle.removeEventListener('pointercancel', cancel)
    d.handle.removeEventListener('lostpointercapture', onLost)
    window.removeEventListener('keydown', onKey, true)
    if (d.scroller) window.removeEventListener('wheel', holdWheel, true)
    if (d.handle.hasPointerCapture(d.pointerId)) d.handle.releasePointerCapture(d.pointerId)
    const key = d.keys[d.from]!
    const dy = dyOf(d)
    const moved = d.els[d.from]!
    held.value = null
    bumped.value = null
    const taken = commit && d.from !== d.to && opts.onDrop(d.keys, d.from, d.to)
    if (taken) dragFeedback('drop', d.pointerType)
    // what was set on the elements goes (the view's own marks too)
    for (const el of d.els) if (el !== moved) el.style.removeProperty('translate')
    opts.onPlace?.(d.from, d.from, d.els)
    if (taken) {
      // The list is in its new order now: every item jumps to its place at once (the others are there already),
      // the moved one stays where it was let go (its offset from the state replaces the one on the element in the
      // same render), then glides into its slot.
      moved.style.removeProperty('translate')
      const { tops, heights, from, to } = d
      const slot = to > from ? tops[to]! + heights[to]! - heights[from]! : tops[to]!
      settling.value = true
      landed.value = { key, y: tops[from]! + dy - slot }
      // Two frames: the browser has to draw it at the drop point once, or there is nothing to glide from.
      void nextTick(() =>
        requestAnimationFrame(() =>
          requestAnimationFrame(() => {
            settling.value = false
            landed.value = null
          }),
        ),
      )
    } else {
      // Back to where it was, gliding: the others slide back now; the moved one once it is no longer `held` on screen
      // (held has no transition: let go in the same frame, it would jump).
      void nextTick(() => moved.style.removeProperty('translate'))
    }
    window.clearTimeout(landing)
    landing = window.setTimeout(() => {
      lifted.value = null
      moving.value = false
    }, LANDING_MS)
  }
  const drop = () => end(true)
  const cancel = () => end(false)
  onBeforeUnmount(() => {
    cancel()
    window.clearTimeout(landing)
  })

  /** The moved item's landing offset after a drop: `translate`, so an entry animation that holds `transform` can't
   *  undo it. */
  function styleOf(key: Key): Record<string, string> | undefined {
    const l = landed.value
    return l && l.key === key && l.y ? { translate: `0 ${l.y}px` } : undefined
  }

  return { lifted, held, moving, settling, bumped, start, styleOf }
}

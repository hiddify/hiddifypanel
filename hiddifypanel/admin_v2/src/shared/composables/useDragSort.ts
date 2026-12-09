import { nextTick, onBeforeUnmount, ref } from 'vue'
import { dragFeedback } from '@/shared/utils/drag-feedback'

/** How close (px) to the screen's top or bottom edge the page starts scrolling under a dragged item. */
const EDGE = 72
/** The landing glide after a drop (ms); the CSS transition of the items is the same length. */
export const DRAG_SETTLE_MS = 200

type Key = string | number

interface Drag {
  handle: HTMLElement
  pointerId: number
  pointerType: string
  keys: Key[]
  tops: number[]
  heights: number[]
  gap: number
  from: number
  to: number
  startY: number
  clientY: number
  raf: number
  /** direct: the items' elements, and the place last set on them */
  els: HTMLElement[]
  placed: number
}

/**
 * A list reordered by dragging an item's handle, live: the item follows the pointer (mouse, finger or pen alike),
 * the items it passes slide aside to make room, near the screen's top or bottom edge the page scrolls, and on
 * release it glides into its new place. Escape (or a cancelled touch) puts it back.
 *
 * `item(key)` finds an item's element. `onDrop(keys, from, to)` gets the items' order before the move and returns
 * whether the move was taken (false: the item glides back). `locked(key)`: items pinned to the top of the list (they
 * come first in it): they never make room, another item stops right under them, and the one it pushes against is
 * `bumped` (for a small shake: it is locked). Bind `styleOf(key)` and the `lifted` / `held` /
 * `moving` flags: the items need `transition: translate DRAG_SETTLE_MS` while `moving` is set, none on the `held`
 * one and none at all while `settling`.
 */
export function useDragSort(opts: {
  item: (key: Key) => HTMLElement | null | undefined
  onDrop: (keys: Key[], from: number, to: number) => boolean
  locked?: (key: Key) => boolean
  /**
   * Move the items straight on their elements while one is dragged (no render per frame); the state takes the result
   * once, at the drop. For a list that is costly to render (a TransitionGroup measures every item on each render).
   * A virtual list only if it holds its items still while one moves (the elements must stay the same).
   */
  direct?: boolean
  /** direct: the place changed (`to`; `from` again when it is over), for what the view shows on the elements while the
   *  state does not follow (a number, an arrow). */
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
  const offsets = ref<Map<Key, number>>(new Map())
  let drag: Drag | null = null
  let landing = 0

  function start(e: PointerEvent, key: Key, keys: Key[]) {
    if (drag || e.button !== 0) return
    const els = keys.map((k) => opts.item(k))
    if (els.some((el) => !el)) return
    e.preventDefault()
    window.clearTimeout(landing)
    const handle = e.currentTarget as HTMLElement
    handle.setPointerCapture(e.pointerId)
    const rects = els.map((el) => el!.getBoundingClientRect())
    const from = keys.indexOf(key)
    drag = {
      handle,
      pointerId: e.pointerId,
      pointerType: e.pointerType,
      keys,
      tops: rects.map((r) => r.top + window.scrollY),
      heights: rects.map((r) => r.height),
      gap: rects.length > 1 ? rects[1]!.top - rects[0]!.bottom : 0,
      from,
      to: from,
      startY: e.clientY + window.scrollY,
      clientY: e.clientY,
      raf: 0,
      els: els as HTMLElement[],
      placed: from,
    }
    handle.addEventListener('pointermove', move)
    handle.addEventListener('pointerup', drop)
    handle.addEventListener('pointercancel', cancel)
    window.addEventListener('keydown', onKey, true)
    settling.value = false
    lifted.value = key
    held.value = key
    moving.value = true
    // felt: a buzz on a phone, a soft click with a mouse (shared/utils/drag-feedback)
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

  /** The moved item's offset from where it started. */
  const dyOf = (d: Drag) => d.clientY + window.scrollY - d.startY

  /** Each frame: scroll near an edge, then place the moved item under the pointer and the others around it. */
  function frame() {
    if (!drag) return
    const y = drag.clientY
    const speed = y < EDGE ? -(EDGE - y) / 4 : y > window.innerHeight - EDGE ? (y - (window.innerHeight - EDGE)) / 4 : 0
    if (speed) window.scrollBy(0, speed)
    place(drag)
    drag.raf = requestAnimationFrame(frame)
  }

  /** Where the moved item is under the pointer now, and the others around it (each frame, and once more at the drop:
   *  a pointer let go in the frame of its last move still lands where it was). */
  function place(drag: Drag) {
    const { from, tops, heights, keys } = drag
    const dy = dyOf(drag)
    const center = tops[from]! + heights[from]! / 2 + dy
    let to = 0
    keys.forEach((_, i) => {
      if (i !== from && tops[i]! + heights[i]! / 2 < center) to++
    })
    // Locked items (the first ones) keep their places: a free item stops right under the last of them
    const lockedCount = opts.locked ? keys.filter((k) => opts.locked!(k)).length : 0
    let bump: Key | null = null
    if (lockedCount && !opts.locked!(keys[from]!) && to < lockedCount) {
      bump = keys[lockedCount - 1]!
      to = lockedCount
    } else if (lockedCount && opts.locked!(keys[from]!) && to > lockedCount - 1) {
      to = lockedCount - 1
    }
    let knocked = false
    if (bump !== bumped.value) {
      if (bump !== null) {
        dragFeedback('bump', drag.pointerType)
        knocked = true
      }
      bumped.value = bump
    }
    // each row passed: a lighter buzz, or a quiet tick (not over the locked knock of the same moment)
    if (to !== drag.to && !knocked) dragFeedback('pass', drag.pointerType)
    const room = heights[from]! + drag.gap
    if (opts.direct) {
      // straight on the elements: the moved one each frame, the others only when the place changes (they slide)
      drag.els[from]!.style.translate = `0 ${dy}px`
      if (to !== drag.placed) {
        drag.placed = to
        drag.els.forEach((el, i) => {
          if (i === from) return
          const shift = from < to && i > from && i <= to ? -room : from > to && i >= to && i < from ? room : 0
          if (shift) el.style.translate = `0 ${shift}px`
          else el.style.removeProperty('translate')
        })
        opts.onPlace?.(from, to, drag.els)
      }
      drag.to = to
      return
    }
    const next = new Map<Key, number>([[keys[from]!, dy]])
    keys.forEach((k, i) => {
      if (from < to && i > from && i <= to) next.set(k, -room)
      else if (from > to && i >= to && i < from) next.set(k, room)
    })
    offsets.value = next
    drag.to = to
  }

  function end(commit: boolean) {
    const d = drag
    if (!d) return
    cancelAnimationFrame(d.raf)
    // the last move may not have had its frame yet
    if (commit) place(d)
    drag = null
    d.handle.removeEventListener('pointermove', move)
    d.handle.removeEventListener('pointerup', drop)
    d.handle.removeEventListener('pointercancel', cancel)
    window.removeEventListener('keydown', onKey, true)
    if (d.handle.hasPointerCapture(d.pointerId)) d.handle.releasePointerCapture(d.pointerId)
    const key = d.keys[d.from]!
    const dy = dyOf(d)
    held.value = null
    bumped.value = null
    const taken = commit && d.from !== d.to && opts.onDrop(d.keys, d.from, d.to)
    if (taken) dragFeedback('drop', d.pointerType)
    // direct: what was set on the elements goes. Taken: in the same frame as the new order (no slide: settling); the
    // moved one gets its landing offset from the state below. Not taken: the others slide back, the moved one glides.
    if (opts.direct) {
      for (const el of d.els) el.style.removeProperty('translate')
      opts.onPlace?.(d.from, d.from, d.els)
    }
    if (taken) {
      // The list is in its new order now: every item jumps to its place at once (the others are there already),
      // the moved one stays where it was let go, then glides into its slot.
      const { tops, heights, from, to } = d
      const slot = to > from ? tops[to]! + heights[to]! - heights[from]! : tops[to]!
      settling.value = true
      offsets.value = new Map([[key, tops[from]! + dy - slot]])
      // Two frames: the browser has to draw it at the drop point once, or there is nothing to glide from.
      void nextTick(() =>
        requestAnimationFrame(() =>
          requestAnimationFrame(() => {
            settling.value = false
            offsets.value = new Map()
          }),
        ),
      )
    } else {
      // Back to where it was: the others slide back too.
      offsets.value = new Map()
    }
    landing = window.setTimeout(() => {
      lifted.value = null
      moving.value = false
    }, DRAG_SETTLE_MS + 40)
  }
  const drop = () => end(true)
  const cancel = () => end(false)
  onBeforeUnmount(() => {
    cancel()
    window.clearTimeout(landing)
  })

  /** The item's shift while an item is moved: `translate`, so an entry animation that holds `transform` can't undo it. */
  function styleOf(key: Key): Record<string, string> | undefined {
    const y = offsets.value.get(key)
    return y ? { translate: `0 ${y}px` } : undefined
  }

  return { lifted, held, moving, settling, bumped, start, styleOf }
}

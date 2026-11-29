import { ref } from 'vue'

/**
 * The picked column / cell of a small chart, for a mouse and a finger alike.
 *
 * A tap on a phone sends a mouseenter and a click together: with "pick on mouseenter, toggle on click" the click undid
 * the pick the mouseenter had just made, so a tapped column was not picked (or only for a moment). Here a mouse picks
 * on hover and lets go when it leaves the chart; a click or a tap picks and keeps it, and another one on it lets go.
 */
export function usePick() {
  const picked = ref<number | null>(null)
  let by: 'hover' | 'tap' | null = null

  function hover(i: number, event: PointerEvent) {
    if (event.pointerType !== 'mouse' || by === 'tap') return
    picked.value = i
    by = 'hover'
  }
  function tap(i: number) {
    if (picked.value === i && by === 'tap') {
      picked.value = null
      by = null
    } else {
      picked.value = i
      by = 'tap'
    }
  }
  function leave() {
    if (by !== 'hover') return
    picked.value = null
    by = null
  }

  return { picked, hover, tap, leave }
}

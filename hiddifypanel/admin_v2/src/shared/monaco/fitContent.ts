import type { Monaco } from '@/shared/monaco/monaco'

/** Touch events Monaco listens for on the whole document, cancelling the browser's own handling of them */
const TOUCH_EVENTS = ['touchstart', 'touchmove', 'touchend', 'touchcancel'] as const

/**
 * Grows the editor's container to its content, so the whole text shows and the page
 * scrolls instead of the editor. The container's CSS `min-height` stays the minimum.
 *
 * A finger dragged on such an editor scrolls the page too: Monaco handles touches on the document and cancels them
 * (preventDefault) when they start on an editor, so the page did not move under a finger on the code. Here touches
 * stop at the container: the browser scrolls the page, and a tap still places the cursor through the mouse events
 * the browser makes of it. (These editors wrap their lines, so they never need a sideways touch scroll.)
 * Returns a disposer.
 */
export function fitEditorToContent(editor: Monaco.editor.IStandaloneCodeEditor, container: HTMLElement): () => void {
  const apply = () => {
    container.style.height = `${Math.ceil(editor.getContentHeight())}px`
  }
  const sub = editor.onDidContentSizeChange((event) => {
    if (event.contentHeightChanged) apply()
  })
  apply()
  const keepTouchForPage = (event: Event) => event.stopPropagation()
  for (const type of TOUCH_EVENTS) container.addEventListener(type, keepTouchForPage, { passive: true })

  /*
   * A finger's pointer events too: Monaco's pointer handler focuses its hidden textarea and starts a selection for
   * every finger that lands on the code, also one that only scrolls the page (iOS then moves the page to the focused
   * textarea, and the scroll stutters). They stop at the container; a real tap (no move) places the cursor there and
   * focuses the editor itself. A mouse or a pen is left to Monaco.
   */
  const TAP_SLOP = 10
  const TAP_MS = 600
  let tap: { id: number; x: number; y: number; at: number } | null = null
  const onDown = (event: PointerEvent) => {
    if (event.pointerType !== 'touch') return
    event.stopPropagation()
    tap = { id: event.pointerId, x: event.clientX, y: event.clientY, at: performance.now() }
  }
  const onMove = (event: PointerEvent) => {
    if (event.pointerType !== 'touch') return
    event.stopPropagation()
    if (tap && Math.hypot(event.clientX - tap.x, event.clientY - tap.y) > TAP_SLOP) tap = null
  }
  const onUp = (event: PointerEvent) => {
    if (event.pointerType !== 'touch') return
    event.stopPropagation()
    const was = tap
    tap = null
    if (!was || was.id !== event.pointerId || performance.now() - was.at > TAP_MS) return
    const target = editor.getTargetAtClientPoint(event.clientX, event.clientY)
    if (target?.position) editor.setPosition(target.position)
    editor.focus()
  }
  const onCancel = (event: PointerEvent) => {
    if (event.pointerType !== 'touch') return
    event.stopPropagation()
    tap = null
  }
  container.addEventListener('pointerdown', onDown, { capture: true })
  container.addEventListener('pointermove', onMove, { capture: true })
  container.addEventListener('pointerup', onUp, { capture: true })
  container.addEventListener('pointercancel', onCancel, { capture: true })

  return () => {
    sub.dispose()
    for (const type of TOUCH_EVENTS) container.removeEventListener(type, keepTouchForPage)
    container.removeEventListener('pointerdown', onDown, { capture: true })
    container.removeEventListener('pointermove', onMove, { capture: true })
    container.removeEventListener('pointerup', onUp, { capture: true })
    container.removeEventListener('pointercancel', onCancel, { capture: true })
  }
}

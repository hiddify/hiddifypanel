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
  return () => {
    sub.dispose()
    for (const type of TOUCH_EVENTS) container.removeEventListener(type, keepTouchForPage)
  }
}

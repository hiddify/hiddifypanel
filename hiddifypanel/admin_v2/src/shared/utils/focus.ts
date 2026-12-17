/** The focus left the whole control (not a move to its own unit switch or buttons, and not the window going to the
 *  background: a half-typed value must not count as left there). */
export function leftControl(event: FocusEvent): boolean {
  if (!document.hasFocus()) return false
  const box = event.currentTarget as HTMLElement | null
  return !(box && event.relatedTarget instanceof Node && box.contains(event.relatedTarget))
}

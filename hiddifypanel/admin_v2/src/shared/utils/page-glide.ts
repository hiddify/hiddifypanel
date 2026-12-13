/** A glide of the page is under way (glideToTop): a hover then is the page passing under the mouse, not the mouse
 *  coming (useLiveTile reads it). Its own small module, so reading it loads nothing else. */
let gliding = false

export function pageGliding(): boolean {
  return gliding
}

export function setPageGliding(on: boolean): void {
  gliding = on
}

/**
 * One ResizeObserver for every cell of the list (not one per cell): each cell gives the function that measures it.
 */
const measures = new WeakMap<Element, () => void>()
let observer: ResizeObserver | undefined

export function observeRowSize(el: Element, measure: () => void) {
  observer ??= new ResizeObserver((entries) => {
    for (const entry of entries) measures.get(entry.target)?.()
  })
  measures.set(el, measure)
  observer.observe(el)
}

export function unobserveRowSize(el: Element) {
  observer?.unobserve(el)
  measures.delete(el)
}

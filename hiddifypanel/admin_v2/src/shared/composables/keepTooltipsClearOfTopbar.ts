/**
 * Tooltips that open above their element move below it when the fixed top bar is in the way.
 *
 * PrimeVue's tooltip opens on the side asked for (`v-tooltip.top`, most of the panel) and only moves to the other
 * side when it would leave the screen. It does not know the fixed top bar, so an element just under the bar (a
 * dashboard tile, a button after the page has scrolled) got its card under the bar: blurred by the bar's glass, cut
 * off. When such a card is added to the page it is moved below its element at once, before it is drawn, the way
 * PrimeVue does at the screen's edge (with its arrow).
 */
type TooltipHost = HTMLElement & { $_ptooltipId?: string; $_ptooltipModifiers?: object }

export function keepTooltipsClearOfTopbar(): void {
  // The element whose tooltip is opening: the last one hovered or focused that carries the tooltip directive
  let host: TooltipHost | null = null
  const note = (event: Event) => {
    let el = event.target instanceof Element ? (event.target as TooltipHost) : null
    while (el && !el.$_ptooltipModifiers) el = el.parentElement as TooltipHost | null
    if (el) host = el
  }
  document.addEventListener('mouseover', note, { capture: true, passive: true })
  document.addEventListener('focusin', note, { capture: true })

  new MutationObserver((records) => {
    for (const record of records) {
      for (const card of record.addedNodes) {
        if (!(card instanceof HTMLElement) || !card.classList.contains('p-tooltip-top')) continue
        if (!host || host.$_ptooltipId !== card.id) continue
        const barBottom = document.querySelector('.layout-topbar')?.getBoundingClientRect().bottom ?? 0
        if (card.getBoundingClientRect().top >= barBottom) continue
        card.classList.replace('p-tooltip-top', 'p-tooltip-bottom')
        card.setAttribute('data-p-position', 'bottom')
        ;(card as HTMLElement & { $_ptooltipPosition?: string }).$_ptooltipPosition = 'bottom'
        card.style.top = `${host.getBoundingClientRect().bottom + window.scrollY}px`
      }
    }
  }).observe(document.body, { childList: true })
}

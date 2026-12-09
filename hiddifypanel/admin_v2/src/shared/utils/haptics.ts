import { isIos as isIosDevice } from '@/shared/composables/usePwaInstall'

/**
 * A light tap felt on a phone, like the one iOS gives when a switch is flipped: for the on/off switches and the Apply
 * button only (a buzz on every button would be tiring).
 *
 * - Android (and any browser with `navigator.vibrate`): a very short buzz, from the user's own tap.
 * - iPhone: Safari has no vibrate. iOS gives its system tap when an `<input type="checkbox" switch>` is flipped by a real
 *   tap (since iOS 26.5 only a real tap, never a script). So the panel's switches are such inputs (PrimeVue's hidden
 *   input gets `switch`, main.ts), and the Apply button carries a see-through label over it wired to a hidden one: the
 *   finger's tap flips it, and still reaches the button.
 * - Nothing on a desktop, and nothing when a switch changes by itself (only a change made by the user is felt).
 */

/** A very short buzz (ms): about what an iOS switch gives. */
const TAP_MS = 8

/** A phone or tablet that buzzes: `navigator.vibrate` on a mobile browser (desktop Chrome has it too, doing nothing:
 *  a touchscreen laptop gets the clicks instead). */
export const canBuzz =
  typeof navigator !== 'undefined' &&
  typeof navigator.vibrate === 'function' &&
  ((navigator as Navigator & { userAgentData?: { mobile?: boolean } }).userAgentData?.mobile === true || /Android|Mobi/i.test(navigator.userAgent))

/** iPhone or iPad (the same check as the install guide's). */
export const isIos = isIosDevice()

/** A button's tap (Apply): a little more than a switch's. */
const BUTTON_MS = 12

/** A light buzz (ms, or a pattern) where the browser can (Android); nothing elsewhere. */
export function buzz(ms: number | number[] = TAP_MS): void {
  if (!canBuzz) return
  try {
    navigator.vibrate(ms)
  } catch {
    /* not allowed here */
  }
}

/**
 * The panel's on/off switches (PrimeVue ToggleSwitch): a buzz on Android when the user flips one (its input's `change`
 * comes only from the user). On iPhone the input itself is a system switch (`switch`, see main.ts): iOS taps by itself.
 */
export function installSwitchHaptics(): void {
  if (!canBuzz || typeof document === 'undefined') return
  document.addEventListener(
    'change',
    (e) => {
      const el = e.target
      if (el instanceof HTMLInputElement && el.classList.contains('p-toggleswitch-input')) buzz()
    },
    { capture: true, passive: true },
  )
}

/** Once: a disabled or loading button's label takes no tap (the tap falls on the disabled button: nothing happens,
 *  nothing is felt), whatever the browser does with clicks inside a disabled control. */
let tapStyled = false
function installTapStyle() {
  if (tapStyled) return
  tapStyled = true
  const style = document.createElement('style')
  style.textContent =
    ':disabled > label.haptic-tap, [aria-disabled="true"] > label.haptic-tap, .p-disabled > label.haptic-tap { pointer-events: none !important; }'
  document.head.append(style)
}

/**
 * A button felt when tapped (v-haptic): on iPhone a see-through label over it, wired to a hidden switch (the finger's
 * tap flips the switch: iOS's tap; the click goes on to the button), on Android a buzz on its click. Returns the undo.
 */
export function attachTapHaptic(el: HTMLElement): () => void {
  // a desktop: nothing to feel
  if (!canBuzz && !isIos) return () => undefined
  const onClick = () => {
    if (!(el as HTMLButtonElement).disabled) buzz(BUTTON_MS)
  }
  el.addEventListener('click', onClick)
  // a label over a submit button would take its activation (the form would not be sent): no iOS tap there
  if (!isIos || (el instanceof HTMLButtonElement && el.type === 'submit')) return () => el.removeEventListener('click', onClick)

  installTapStyle()
  const label = document.createElement('label')
  label.className = 'haptic-tap'
  label.setAttribute('aria-hidden', 'true')
  const input = document.createElement('input')
  input.type = 'checkbox'
  input.setAttribute('switch', '')
  input.tabIndex = -1
  // the label's own click on its switch stays in the label (the button gets the finger's click once)
  input.addEventListener('click', (e) => e.stopPropagation())
  // see-through, over the whole button (on top of its icon and text); the switch unseen. A disabled button gets no
  // click in Safari, its label none either: no tap felt.
  Object.assign(label.style, { position: 'absolute', inset: '0', zIndex: '1', touchAction: 'manipulation', cursor: 'inherit', borderRadius: 'inherit' })
  label.style.setProperty('-webkit-tap-highlight-color', 'transparent')
  Object.assign(input.style, { position: 'absolute', width: '1px', height: '1px', margin: '0', visibility: 'hidden', pointerEvents: 'none' })
  label.append(input)
  const wasStatic = getComputedStyle(el).position === 'static'
  if (wasStatic) el.style.position = 'relative'
  el.append(label)
  return () => {
    el.removeEventListener('click', onClick)
    label.remove()
    if (wasStatic) el.style.removeProperty('position')
  }
}

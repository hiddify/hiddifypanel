/**
 * What a reorder handle gives back as an item is moved, so the move is felt: on a phone a buzz when the item is picked
 * up and a lighter one each time it passes another; with a mouse, soft clicks made in the browser (no sound file).
 *
 * - Touch or pen: `navigator.vibrate` (Android). Safari on iPhone has no vibrate; iOS 18 gives the system's light tap
 *   when a switch (`<input type="checkbox" switch>`) is toggled, also through its label, so a hidden one is toggled.
 *   Older iPhones simply stay still.
 * - Mouse: a short synthesized click (Web Audio), started on the press that picks the item up (a user gesture, so the
 *   browser lets the sound play). The pass tick is very quiet.
 * - Only on a pick-up, a change of place and the drop: never per frame, so the drag stays as smooth as before.
 */

type Kind = 'grab' | 'pass' | 'drop' | 'bump'

const isIos =
  typeof navigator !== 'undefined' &&
  (/iP(hone|ad|od)/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1))

/* ---------- touch: haptics ---------- */

const BUZZ: Record<Kind, number | number[]> = { grab: 14, pass: 6, drop: 8, bump: [10, 40, 10] }

let iosSwitch: HTMLLabelElement | null = null
/** The iOS 18 system tap: a hidden switch toggled through its label (focus put back where it was). */
function iosTap() {
  if (!iosSwitch) {
    const input = document.createElement('input')
    input.type = 'checkbox'
    input.setAttribute('switch', '')
    input.id = 'hfx-haptic-switch'
    input.tabIndex = -1
    input.setAttribute('aria-hidden', 'true')
    const label = document.createElement('label')
    label.htmlFor = input.id
    label.setAttribute('aria-hidden', 'true')
    for (const el of [input, label]) el.style.cssText = 'position:fixed;top:0;left:-9999px;width:1px;height:1px;opacity:0;pointer-events:none'
    document.body.append(input, label)
    iosSwitch = label
  }
  const focused = document.activeElement as HTMLElement | null
  iosSwitch.click()
  if (focused && focused !== document.activeElement) focused.focus({ preventScroll: true })
}

function haptic(kind: Kind) {
  if (typeof navigator.vibrate === 'function') navigator.vibrate(BUZZ[kind])
  else if (isIos && kind !== 'drop') iosTap()
}

/* ---------- mouse: clicks ---------- */

let audio: AudioContext | null = null
function context(): AudioContext | null {
  try {
    audio ??= new AudioContext()
    if (audio.state === 'suspended') void audio.resume()
    return audio
  } catch {
    return null
  }
}

/** One click: a short tone that falls in pitch, a fast attack and an exponential fade (`gain` 0..1). */
function tone(c: AudioContext, at: number, freq: number, length: number, gain: number, type: OscillatorType = 'sine') {
  const osc = c.createOscillator()
  const amp = c.createGain()
  osc.type = type
  osc.frequency.setValueAtTime(freq, at)
  osc.frequency.exponentialRampToValueAtTime(freq * 0.55, at + length)
  amp.gain.setValueAtTime(0.0001, at)
  amp.gain.exponentialRampToValueAtTime(gain, at + 0.002)
  amp.gain.exponentialRampToValueAtTime(0.0001, at + length)
  osc.connect(amp).connect(c.destination)
  osc.start(at)
  osc.stop(at + length + 0.02)
}

function click(kind: Kind) {
  const c = context()
  if (!c || c.state !== 'running') return
  const t = c.currentTime + 0.005
  if (kind === 'grab') {
    // picked up: a crisp click over a soft low knock
    tone(c, t, 2100, 0.04, 0.09)
    tone(c, t, 160, 0.07, 0.16)
  } else if (kind === 'pass') {
    // a row passed: a tiny, quiet tick
    tone(c, t, 3400, 0.016, 0.03)
  } else if (kind === 'drop') {
    // put down: a lower, rounder click
    tone(c, t, 1300, 0.05, 0.07)
    tone(c, t, 120, 0.08, 0.14)
  } else {
    // pushed against a pinned item: a dull double knock
    tone(c, t, 220, 0.05, 0.12, 'triangle')
    tone(c, t + 0.06, 200, 0.05, 0.09, 'triangle')
  }
}

/**
 * Give the feedback for a moment of a drag. `pointerType` is the press's (`mouse`, `touch` or `pen`). Never throws: a
 * browser without sound or haptics just stays quiet.
 */
export function dragFeedback(kind: Kind, pointerType: string) {
  try {
    if (pointerType === 'mouse') click(kind)
    else haptic(kind)
  } catch {
    /* no feedback here */
  }
}

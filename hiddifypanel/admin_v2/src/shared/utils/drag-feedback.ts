/**
 * What a reorder handle gives back as an item is moved, so the move is felt: on a phone that can buzz, a buzz when the
 * item is picked up and a lighter one each time it passes another; with a mouse, and on an iPhone (no buzz for a drag
 * from a web page), soft clicks made in the browser (Web Audio, no sound file).
 *
 * - Only on a pick-up, a change of place, the drop and a knock against a pinned item: never per frame, so the drag stays
 *   as smooth as before.
 * - Sound starts only from a full user activation in Safari (a click, a key, a press let go), not from the press that
 *   picks an item up: the sound is opened on the first such one in the panel, and only where it is played (a mouse, or
 *   a phone that cannot buzz). A click asked for while the sound is not running is dropped (at most a pick-up or a drop
 *   is played if it starts at once): late clicks never pile up and play together.
 */
import { buzz, canBuzz } from '@/shared/utils/haptics'

type Kind = 'grab' | 'pass' | 'drop' | 'bump'

/* ---------- touch: a buzz (Android) ---------- */

const BUZZ: Record<Kind, number | number[]> = { grab: 14, pass: 6, drop: 8, bump: [10, 40, 10] }

/* ---------- a mouse, or an iPhone: clicks ---------- */

/** Where the clicks are played: a precise pointer (a mouse or a trackpad), or a phone that cannot buzz (iPhone). */
const playsSound = typeof window !== 'undefined' && typeof AudioContext !== 'undefined' && (!canBuzz || window.matchMedia('(any-pointer: fine)').matches)

let audio: AudioContext | null = null
function context(): AudioContext | null {
  try {
    audio ??= new AudioContext()
    if (audio.state === 'suspended') audio.resume().catch(() => undefined)
    return audio
  } catch {
    return null
  }
}

/* Safari lets sound start only from a full user activation: opened on the first one anywhere in the panel, so it is
   running before a drag (only where the clicks are played). */
const UNLOCK = ['pointerup', 'click', 'keydown', 'touchend'] as const
function unlock() {
  const c = context()
  if (c && c.state === 'running') for (const type of UNLOCK) window.removeEventListener(type, unlock, true)
}
if (playsSound) for (const type of UNLOCK) window.addEventListener(type, unlock, { capture: true, passive: true })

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

/** A click only counts now: one that would come later than this (ms) is dropped. */
const LATE_MS = 250

/* With a mouse the sound is closed after a while without a drag (an open AudioContext keeps the audio device awake):
   the next pick-up, a press, opens a new one. (Not on a phone: there a context made in a touch press may not play.) */
const IDLE_MS = 4000
let idle = 0
function closeLater() {
  window.clearTimeout(idle)
  idle = window.setTimeout(() => {
    const c = audio
    audio = null
    c?.close().catch(() => undefined)
  }, IDLE_MS)
}
let waking = false

function click(kind: Kind, touch: boolean) {
  window.clearTimeout(idle)
  let c = context()
  if (!c) return
  if (c.state === 'running') return play(c, kind)
  // Safari can leave a context stopped for good (another tab, the Mac asleep) and resume it only from a gesture. With
  // a mouse the pick-up and the drop are presses: a stopped context is replaced there by a new one, made in the gesture.
  // (On a phone a context made in a touch press may not play there: resumed only.)
  if (!touch && (kind === 'grab' || kind === 'drop')) {
    c.close().catch(() => undefined)
    audio = null
    c = context()
    if (!c) return
    if (c.state === 'running') return play(c, kind)
  }
  // not running: only a pick-up or a drop, and only if it starts at once; never a queue of clicks
  if (waking || (kind !== 'grab' && kind !== 'drop')) return
  waking = true
  const asked = performance.now()
  const ctx = c
  ctx
    .resume()
    .then(() => {
      if (ctx.state === 'running' && performance.now() - asked < LATE_MS) play(ctx, kind)
    })
    .catch(() => undefined)
    .finally(() => (waking = false))
}

function play(c: AudioContext, kind: Kind) {
  const t = c.currentTime + 0.005
  if (kind === 'grab') {
    // picked up: a crisp click over a soft low knock
    tone(c, t, 2100, 0.04, 0.09)
    tone(c, t, 160, 0.07, 0.16)
  } else if (kind === 'pass') {
    // a row passed: a small, quiet tick (a light click with a little body, heard on laptop speakers too)
    tone(c, t, 1900, 0.022, 0.06)
    tone(c, t, 420, 0.03, 0.05)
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
 * browser without sound or a buzz just stays quiet.
 */
export function dragFeedback(kind: Kind, pointerType: string) {
  try {
    if (pointerType === 'mouse') {
      click(kind, false)
      closeLater()
    }
    else if (canBuzz) {
      const pattern = BUZZ[kind]
      if (Array.isArray(pattern)) navigator.vibrate(pattern)
      else buzz(pattern)
    } else click(kind, true)
  } catch {
    /* no feedback here */
  }
}

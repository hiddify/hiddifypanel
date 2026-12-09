/**
 * What a reorder handle gives back as an item is moved, so the move is felt: on a phone that can buzz, a buzz when the
 * item is picked up and a lighter one each time it passes another; with a mouse, and on an iPhone (no buzz for a drag
 * from a web page), soft clicks made in the browser (Web Audio, no sound file).
 *
 * - Only on a pick-up, a change of place, the drop and a knock against a pinned item: never per frame, so the drag stays
 *   as smooth as before.
 * - The sound, once opened, stays open (an open AudioContext with nothing playing costs little; closing it after a while
 *   made a long drag silent, Safari reopening it only from a gesture).
 * - Sound starts only from a full user activation in Safari (a click, a key, a press let go), not from the press that
 *   picks an item up, and Safari stops it when the page is left: every such activation in the panel opens or wakes it,
 *   only where it is played (a mouse, or a phone that cannot buzz). A click asked for while it wakes up waits for it
 *   (only the last one, and only briefly): clicks never pile up and play together.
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

/* Safari lets sound start only from a full user activation, and stops it again when the page is left (another tab or
   app, the Mac asleep): every click, key or press let go anywhere in the panel opens or wakes it, so it is running when
   a drag comes (only where the clicks are played). Cheap: nothing is done while it runs. */
const UNLOCK = ['pointerup', 'click', 'keydown', 'touchend'] as const
function unlock() {
  if (audio?.state !== 'running') context()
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

/** A click asked for while the sound wakes up is played once it runs, if that is soon enough (ms); else dropped. */
const LATE_MS = 600
/** The click waiting for the sound to wake up: only the last one (they never pile up and play together). */
let pending: { kind: Kind; at: number } | null = null

function click(kind: Kind, touch: boolean) {
  let c = context()
  if (!c) return
  if (c.state === 'running') return play(c, kind)
  // Safari can leave a context stopped for good and resume it only from a gesture. With a mouse the pick-up and the
  // drop are presses: a stopped context is replaced there by a new one, made in the gesture. (On a phone a context made
  // in a touch press may not play there: resumed only.)
  if (!touch && (kind === 'grab' || kind === 'drop')) {
    c.close().catch(() => undefined)
    audio = null
    c = context()
    if (!c) return
    if (c.state === 'running') return play(c, kind)
  }
  // not running yet: this click waits for it (the last one only), then plays if it is still timely
  const waiting = pending !== null
  pending = { kind, at: performance.now() }
  if (waiting) return
  const ctx = c
  ctx
    .resume()
    .catch(() => undefined)
    .finally(() => {
      const p = pending
      pending = null
      if (p && ctx.state === 'running' && performance.now() - p.at < LATE_MS) play(ctx, p.kind)
    })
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
    if (pointerType === 'mouse') click(kind, false)
    else if (canBuzz) {
      const pattern = BUZZ[kind]
      if (Array.isArray(pattern)) navigator.vibrate(pattern)
      else buzz(pattern)
    } else click(kind, true)
  } catch {
    /* no feedback here */
  }
}

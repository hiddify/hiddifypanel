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

/*
 * The sound (one AudioContext). Safari's rules, which the code must keep to (a headless browser does not enforce them,
 * so its tests passed while Safari stayed silent, twice; .cache/ob-rtl/fx-safari-rules.mjs plays them):
 * - a context starts (or resumes) only from a full user activation: a click, a key, a press let go; not from the press
 *   that picks an item up (pointerdown). And it turns "running" a moment later, not at once (async).
 * - leaving the page (another tab or app, the Mac asleep) leaves it "suspended" or "interrupted".
 * So: it is opened, woken or made anew only in such an activation (unlock), never closed during a drag, and a click
 * asked for while it is not running waits for it (the last one only) and plays when it runs.
 */
let audio: AudioContext | null = null

/** The sound, made if there is none; asked to resume if it is not running (it may wait for the next activation). */
function context(): AudioContext | null {
  try {
    if (!audio || audio.state === 'closed') {
      audio = new AudioContext()
      audio.addEventListener('statechange', onState)
    }
    if (audio.state !== 'running') audio.resume().catch(() => undefined)
    return audio
  } catch {
    return null
  }
}

/* Every click, key or press let go anywhere in the panel opens or wakes the sound (only where it is played), so it
   runs when a drag comes. A context left "interrupted" that will not resume is made anew there, in the activation.
   Cheap: nothing is done while it runs. */
const UNLOCK = ['pointerup', 'click', 'keydown', 'touchend'] as const
function unlock() {
  if (audio?.state === 'running') return
  if (audio && audio.state !== 'suspended' && audio.state !== 'closed') {
    // "interrupted" (Safari): a fresh one, made here where Safari lets it start
    const old = audio
    audio = null
    old.removeEventListener('statechange', onState)
    old.close().catch(() => undefined)
  }
  context()
}
let unlocking = false
/**
 * From the panel's start (main.ts), not when a list page loads: the click that opens the page (the menu) then readies
 * the sound already. Otherwise Safari wakes it only at the pick-up, and the first click of a drag came a quarter of a
 * second late (measured in Safari 18 on a Mac).
 */
export function installDragSound(): void {
  if (!playsSound || unlocking) return
  unlocking = true
  for (const type of UNLOCK) window.addEventListener(type, unlock, { capture: true, passive: true })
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

/** A click asked for while the sound is not running waits for it this long at most (ms): one asked long before is
 *  not played on some later click. */
const WAIT_MS = 3000
/** The click waiting for the sound to run: only the last one (they never pile up and play together). */
let pending: { kind: Kind; at: number } | null = null

/** The sound runs now: the click waiting for it plays (if it is still timely). */
function onState() {
  const c = audio
  if (!c || c.state !== 'running' || !pending) return
  const p = pending
  pending = null
  if (performance.now() - p.at < WAIT_MS) play(c, p.kind)
}

function click(kind: Kind) {
  const c = context()
  if (!c) return
  if (c.state === 'running') {
    pending = null
    return play(c, kind)
  }
  // not running yet (it may only start at the next activation: the drop): this click waits for it, the last one only
  pending = { kind, at: performance.now() }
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
    if (pointerType === 'mouse') click(kind)
    else if (canBuzz) {
      const pattern = BUZZ[kind]
      if (Array.isArray(pattern)) navigator.vibrate(pattern)
      else buzz(pattern)
    } else click(kind)
  } catch {
    /* no feedback here */
  }
}

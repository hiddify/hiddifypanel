/**
 * What a reorder handle gives back as an item is moved, so the move is felt: on a phone that can buzz, a buzz when the
 * item is picked up and a lighter one each time it passes another; with a mouse, and on an iPhone (no buzz for a drag
 * from a web page), soft clicks made in the browser (Web Audio, no sound file).
 *
 * - Only on a pick-up, a change of place, the drop and a knock against a pinned item: never per frame, so the drag stays
 *   as smooth as before.
 * - The sound is opened once and never closed in a drag; after 30 s without a press, a key or a drag click it is
 *   suspended (an open context keeps the audio hardware awake), and the next press wakes it.
 * - Sound starts only from a user activation (a press, a click, a key), and Safari stops it when the page is left: every
 *   such activation in the panel opens, wakes or remakes it, only where it is played (a mouse, or a phone that cannot
 *   buzz). A click asked for while it wakes up waits for it (only the last one, and only briefly).
 */
import { buzz, canBuzz } from '@/shared/utils/haptics'

type Kind = 'grab' | 'pass' | 'drop' | 'bump'

/* ---------- touch: a buzz (Android) ---------- */

const BUZZ: Record<Kind, number | number[]> = { grab: 14, pass: 6, drop: 8, bump: [10, 40, 10] }

/* ---------- a mouse, or an iPhone: clicks ---------- */

/** The browser's AudioContext (Safari before 14.1: the webkit one). */
const AC: typeof AudioContext | undefined =
  typeof window === 'undefined'
    ? undefined
    : (window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext)

/** Where the clicks are played: a precise pointer (a mouse or a trackpad), or a phone that cannot buzz (iPhone). */
const playsSound = !!AC && (!canBuzz || window.matchMedia('(any-pointer: fine)').matches)

/*
 * The sound (one AudioContext). What the code keeps to (measured in real Safari 18 and Chrome on a Mac, 2026-12-10;
 * .cache/mac-sound): a context starts or resumes only in a user activation (pointerdown counts) and runs a moment later
 * (about 0.25 s in Safari); leaving the page leaves it "suspended" or "interrupted"; after the Mac sleeps or the output
 * changes (headphones) it can say "running" while its clock stands still (nothing comes out). So in every activation it
 * is checked, and remade there if it is stuck; it is never closed during a drag.
 *
 * The clicks are short sounds made once per context (AudioBuffers) and started "now": a click scheduled on the clock
 * (oscillators and gain ramps) lost its start, or all of it, when the clock lagged the output (Bluetooth, just
 * resumed). Their body is in the middle range: laptop speakers hardly play below 200 Hz.
 */
let audio: AudioContext | null = null
let clips: Record<Kind, AudioBuffer> | null = null
/** When an activation asked the sound to run and it does not yet (0: it runs, or nobody asked). */
let wokeAt = 0
/** The clock as last seen (it ran, or in an activation), to tell a stopped one. */
let seen = { time: -1, at: 0 }

/** A resume asked in an activation that has not taken after this long (ms): the context is stuck, it is remade. */
const STUCK_MS = 800

/** After this long without a press, a key or a drag click (ms) the sound is suspended (not closed: the next press
 *  wakes it): an open context keeps the audio hardware awake, and costs battery. */
const IDLE_MS = 30_000
let idle = 0

/** Not used for a while: suspend it, until the next activation. */
function rest() {
  window.clearTimeout(idle)
  idle = window.setTimeout(() => {
    if (audio?.state !== 'running' || pending) return
    wokeAt = 0
    audio.suspend().catch(() => undefined)
  }, IDLE_MS)
}

function make(): AudioContext | null {
  if (!AC) return null
  // iPhone: an ambient sound, mixed with the music playing (never pausing it) and silent with the phone on silent
  const session = (navigator as Navigator & { audioSession?: { type: string } }).audioSession
  if (session && session.type === 'auto') session.type = 'ambient'
  if (audio) {
    const old = audio
    old.removeEventListener('statechange', onState)
    old.close().catch(() => undefined)
  }
  try {
    audio = new AC()
  } catch {
    audio = null
    return null
  }
  audio.addEventListener('statechange', onState)
  clips = null
  wokeAt = 0
  seen = { time: -1, at: 0 }
  return audio
}

/** Is the sound stuck (it will not play), seen in an activation? */
function stuck(c: AudioContext, now: number): boolean {
  if (c.state === 'closed') return true
  if (c.state === 'running') {
    // its clock stands still, or nearly (the Mac slept, the output changed): "running", silent
    const wall = (now - seen.at) / 1000
    const still = seen.at > 0 && wall > 0.3 && c.currentTime - seen.time < wall / 2
    seen = { time: c.currentTime, at: now }
    return still
  }
  if (c.state === 'suspended') return wokeAt > 0 && now - wokeAt > STUCK_MS
  // "interrupted" (Safari): it does not come back by itself
  return true
}

/* Every press, click or key anywhere in the panel opens, wakes or remakes the sound (only where it is played), so it
   runs when a drag comes. Cheap: a few property reads while it runs. */
const UNLOCK = ['pointerdown', 'pointerup', 'click', 'keydown', 'touchend'] as const
function unlock() {
  const now = performance.now()
  const c = !audio || stuck(audio, now) ? make() : audio
  if (!c) return
  rest()
  if (c.state === 'running') return
  if (!wokeAt) wokeAt = now
  c.resume().catch(() => undefined)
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

/* One click's parts: a tone (Hz) that falls a little in pitch, its peak (0..1), how fast it fades (ms to 1/e) and
   when it starts (ms). */
type Part = { freq: number; peak: number; fade: number; at?: number }
const SHAPES: Record<Kind, Part[]> = {
  // picked up: a crisp click with a little body
  grab: [
    { freq: 2300, peak: 0.16, fade: 6 },
    { freq: 900, peak: 0.26, fade: 12 },
  ],
  // a row passed: a small, light tick
  pass: [
    { freq: 2000, peak: 0.12, fade: 4 },
    { freq: 1100, peak: 0.14, fade: 7 },
  ],
  // put down: a lower, rounder click
  drop: [
    { freq: 1500, peak: 0.13, fade: 7 },
    { freq: 600, peak: 0.28, fade: 16 },
  ],
  // pushed against a pinned item: a dull double knock
  bump: [
    { freq: 420, peak: 0.28, fade: 14 },
    { freq: 380, peak: 0.22, fade: 14, at: 60 },
  ],
}

/** The clicks as sounds, made once per context (a few ms of samples each). */
function clipsOf(c: AudioContext): Record<Kind, AudioBuffer> {
  if (clips) return clips
  const rate = c.sampleRate
  const made = {} as Record<Kind, AudioBuffer>
  for (const kind of Object.keys(SHAPES) as Kind[]) {
    const parts = SHAPES[kind]
    const ms = Math.max(...parts.map((p) => (p.at ?? 0) + p.fade * 7))
    const buf = c.createBuffer(1, Math.ceil((rate * ms) / 1000), rate)
    const out = buf.getChannelData(0)
    for (const p of parts) {
      const start = Math.round(((p.at ?? 0) * rate) / 1000)
      const fade = (p.fade * rate) / 1000
      const attack = Math.max(1, Math.round(rate * 0.0008))
      let phase = 0
      for (let i = 0; start + i < out.length; i++) {
        const env = (i < attack ? i / attack : 1) * Math.exp(-i / fade)
        phase += (2 * Math.PI * p.freq * (1 - 0.3 * Math.min(1, i / (fade * 4)))) / rate
        out[start + i]! += p.peak * env * Math.sin(phase)
      }
    }
    made[kind] = buf
  }
  clips = made
  return made
}

/** A click asked for while the sound is not running waits for it this long at most (ms). */
const WAIT_MS = 3000
/** The click waiting for the sound to run: only the last one (they never pile up and play together). */
let pending: { kind: Kind; at: number } | null = null

/** The sound runs now: the click waiting for it plays (if it is still timely). */
function onState() {
  const c = audio
  if (!c || c.state !== 'running') return
  wokeAt = 0
  seen = { time: c.currentTime, at: performance.now() }
  if (!pending) return
  const p = pending
  pending = null
  if (performance.now() - p.at < WAIT_MS) play(c, p.kind)
}

function click(kind: Kind) {
  const c = audio ?? make()
  if (!c) return
  rest()
  if (c.state === 'running') {
    pending = null
    return play(c, kind)
  }
  // not running yet (woken by this press, or at the next activation): this click waits for it, the last one only
  pending = { kind, at: performance.now() }
  c.resume().catch(() => undefined)
}

function play(c: AudioContext, kind: Kind) {
  const src = c.createBufferSource()
  src.buffer = clipsOf(c)[kind]
  src.connect(c.destination)
  src.start()
}

/**
 * Give the feedback for a moment of a drag. `pointerType` is the press's (`mouse`, `touch` or `pen`). Never throws: a
 * browser without sound or a buzz just stays quiet.
 */
export function dragFeedback(kind: Kind, pointerType: string) {
  try {
    if (pointerType === 'mouse') click(kind)
    else if (canBuzz) buzz(BUZZ[kind])
    else click(kind)
  } catch {
    /* no feedback here */
  }
}

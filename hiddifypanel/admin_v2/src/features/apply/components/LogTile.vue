<template>
  <!-- A log's tile: an iOS Settings-like coloured square with a vector glyph that comes alive on hover (pointer) or
       on a tap (touch): the gear turns, the heart beats, the arrow drops... When it stops, the running cycle ends
       first, so it always comes to rest smoothly. -->
  <span
    ref="root"
    class="lt"
    :class="[`lt--${tone}`, { 'lt--live': live }]"
    role="img"
    :aria-label="label"
    @pointerenter="onEnter"
    @pointerleave="onLeave"
    @pointerdown="onDown"
    @pointerup="onUp"
    @click.stop
  >
    <svg class="lt__svg" viewBox="0 0 24 24" aria-hidden="true">
      <!-- Hiddify Core: a gear that turns -->
      <g v-if="glyph === 'gear'" class="lt-gear">
        <path
          class="lt-fill-soft"
          d="M19.26 10.56 L21.53 10.87 L21.53 13.13 L19.26 13.44 L18.15 16.11 L19.54 17.94 L17.94 19.54 L16.11 18.15 L13.44 19.26 L13.13 21.53 L10.87 21.53 L10.56 19.26 L7.89 18.15 L6.06 19.54 L4.46 17.94 L5.85 16.11 L4.74 13.44 L2.47 13.13 L2.47 10.87 L4.74 10.56 L5.85 7.89 L4.46 6.06 L6.06 4.46 L7.89 5.85 L10.56 4.74 L10.87 2.47 L13.13 2.47 L13.44 4.74 L16.11 5.85 L17.94 4.46 L19.54 6.06 L18.15 7.89Z"
        />
        <circle cx="12" cy="12" r="3.1" />
      </g>
      <!-- Status: a heart that beats (lub-dub) -->
      <g v-else-if="glyph === 'heart'" class="lt-heart">
        <path class="lt-fill" d="M12 20.3s-7.8-4.7-7.8-10.4A4.4 4.4 0 0 1 12 7.3a4.4 4.4 0 0 1 7.8 2.6c0 5.7-7.8 10.4-7.8 10.4z" />
      </g>
      <!-- Update: an arrow dropping out of a cloud -->
      <g v-else-if="glyph === 'cloud-down'">
        <path d="M7 17.5a4.2 4.2 0 0 1-.4-8.38A5.6 5.6 0 0 1 17.4 8.6a3.9 3.9 0 0 1 .1 7.8" />
        <g class="lt-drop">
          <path d="M12 11.2v8.3" />
          <path d="M9.2 16.9 12 19.7l2.8-2.8" />
        </g>
      </g>
      <!-- Restart: the power ring turns around its switch -->
      <g v-else-if="glyph === 'power'">
        <path class="lt-ring" d="M7.6 6.6a7.2 7.2 0 1 0 8.8 0" />
        <path class="lt-switch" d="M12 3.4v8" />
      </g>
      <!-- Install: a box that hops and lands -->
      <g v-else-if="glyph === 'box'" class="lt-hop">
        <path class="lt-fill-soft" d="M4 8.2 12 3.9l8 4.3v7.6L12 20.1l-8-4.3z" />
        <path d="M4 8.2 12 12.5l8-4.3" />
        <path d="M12 12.5v7.6" />
        <path class="lt-tape" d="m8 6.05 8 4.3" />
      </g>
      <!-- Redis: database layers lighting up one after another -->
      <g v-else-if="glyph === 'database'">
        <ellipse class="lt-layer lt-layer--1" cx="12" cy="5.6" rx="7" ry="2.6" />
        <path class="lt-layer lt-layer--2" d="M5 5.6v6.2c0 1.45 3.13 2.6 7 2.6s7-1.15 7-2.6V5.6" />
        <path class="lt-layer lt-layer--3" d="M5 11.8v6.4c0 1.45 3.13 2.6 7 2.6s7-1.15 7-2.6v-6.4" />
      </g>
      <!-- Apply Users: two people, one after the other -->
      <g v-else-if="glyph === 'users'">
        <g class="lt-person lt-person--back">
          <circle cx="16.2" cy="7.6" r="2.6" />
          <path d="M14.6 13.1c.5-.15 1.03-.22 1.6-.22 2.7 0 4.6 1.7 4.6 4.6" />
        </g>
        <g class="lt-person lt-person--front">
          <circle cx="9" cy="8.4" r="3.1" />
          <path d="M3.4 19.4c0-3.4 2.4-5.6 5.6-5.6s5.6 2.2 5.6 5.6" />
        </g>
      </g>
      <!-- Panel: a server whose lights blink -->
      <g v-else-if="glyph === 'server'">
        <rect x="3.6" y="4" width="16.8" height="6.6" rx="2" />
        <rect x="3.6" y="13.4" width="16.8" height="6.6" rx="2" />
        <circle class="lt-led lt-led--1 lt-fill" cx="7.4" cy="7.3" r="1" />
        <circle class="lt-led lt-led--2 lt-fill" cx="7.4" cy="16.7" r="1" />
        <path class="lt-led lt-led--3" d="M11.2 7.3h5.6" />
        <path class="lt-led lt-led--4" d="M11.2 16.7h5.6" />
      </g>
      <!-- WARP: a cloud gliding, with speed lines -->
      <g v-else-if="glyph === 'cloud'">
        <g class="lt-glide">
          <path class="lt-fill-soft" d="M8.6 17.6a3.9 3.9 0 0 1-.36-7.78A5.2 5.2 0 0 1 18.3 9.4a3.6 3.6 0 0 1-.1 7.2z" />
        </g>
        <path class="lt-speed lt-speed--1" d="M2.4 12.4h3" />
        <path class="lt-speed lt-speed--2" d="M3.2 15.6h2.6" />
      </g>
      <!-- Daily Actions: a calendar whose days get ticked -->
      <g v-else-if="glyph === 'calendar'">
        <rect x="3.8" y="5.2" width="16.4" height="15" rx="2.6" />
        <path d="M3.8 9.8h16.4" />
        <path class="lt-flip" d="M8.2 3.4v3.4M15.8 3.4v3.4" />
        <path class="lt-tick lt-tick--1" d="m7.4 14.6 1.4 1.4 2.4-2.6" />
        <path class="lt-tick lt-tick--2" d="m13 14.6 1.4 1.4 2.4-2.6" />
      </g>
      <!-- Backup: an arrow going into the tray -->
      <g v-else-if="glyph === 'save'">
        <path d="M4.2 14.4v3.2a2.4 2.4 0 0 0 2.4 2.4h10.8a2.4 2.4 0 0 0 2.4-2.4v-3.2" />
        <g class="lt-drop">
          <path d="M12 3.8v10.4" />
          <path d="M8.4 10.8 12 14.4l3.6-3.6" />
        </g>
      </g>
      <!-- Certificates: a shield whose check is drawn -->
      <g v-else-if="glyph === 'shield'">
        <path class="lt-fill-soft" d="M12 3.3 19 6v5.4c0 4.4-3 7.8-7 9.3-4-1.5-7-4.9-7-9.3V6z" />
        <path class="lt-draw" pathLength="1" d="m8.7 12.1 2.3 2.3 4.4-4.6" />
      </g>
      <!-- Xray / sing-box: a bolt that flashes -->
      <g v-else-if="glyph === 'bolt'" class="lt-flash">
        <path class="lt-fill" d="M13.4 2.8 5.6 13.4h5.6l-.8 7.8 7.8-10.6h-5.6z" />
      </g>
      <!-- No logs yet: an empty tray -->
      <g v-else-if="glyph === 'inbox'" class="lt-hop">
        <path d="M3.8 13.2 6.6 5.6a1.6 1.6 0 0 1 1.5-1h7.8a1.6 1.6 0 0 1 1.5 1l2.8 7.6v4.6a2.4 2.4 0 0 1-2.4 2.4H6.2a2.4 2.4 0 0 1-2.4-2.4z" />
        <path d="M3.8 13.2h4.4l1.4 2.4h4.8l1.4-2.4h4.4" />
      </g>
      <!-- Any other log: a page whose lines are written -->
      <g v-else>
        <path class="lt-fill-soft" d="M6.6 3.2h7.2l4.8 4.8v11.2a1.6 1.6 0 0 1-1.6 1.6H6.6A1.6 1.6 0 0 1 5 19.2V4.8a1.6 1.6 0 0 1 1.6-1.6z" />
        <path d="M13.8 3.2V8h4.8" />
        <path class="lt-write lt-write--1" pathLength="1" d="M8.2 12.2h7.4" />
        <path class="lt-write lt-write--2" pathLength="1" d="M8.2 15.4h7.4" />
        <path class="lt-write lt-write--3" pathLength="1" d="M8.2 18.4h4.6" />
      </g>
    </svg>
  </span>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import type { LogGlyph, LogTone } from '@/features/apply/api'

defineProps<{ glyph: LogGlyph; tone: LogTone; label?: string }>()

const root = ref<HTMLElement | null>(null)
const live = ref(false)
let tapTimer = 0
let stopping = false

/** A tap plays it for about two cycles. */
const TAP_MS = 1900

function start() {
  window.clearTimeout(tapTimer)
  if (live.value && stopping) {
    // Coming back while it was finishing its cycle: keep going instead of stopping
    stopping = false
    for (const a of animations()) a.effect?.updateTiming({ iterations: Infinity })
    return
  }
  stopping = false
  live.value = true
}

/** Stop smoothly: every running animation ends its current cycle (back at rest), then the tile goes still. */
function stop() {
  if (!live.value || stopping) return
  const anims = animations()
  if (!anims.length) {
    live.value = false
    return
  }
  stopping = true
  for (const a of anims) {
    const it = a.effect?.getComputedTiming().currentIteration
    a.effect?.updateTiming({
      iterations: (typeof it === 'number' && Number.isFinite(it) ? it : 0) + 1,
    })
  }
  Promise.all(anims.map((a) => a.finished.catch(() => undefined))).then(() => {
    if (stopping) {
      stopping = false
      live.value = false
    }
  })
}

function animations(): Animation[] {
  const el = root.value
  if (!el || typeof el.getAnimations !== 'function') return []
  return el.getAnimations({ subtree: true })
}

// A mouse brings it alive while over it; touch and pen use the tap
function onEnter(e: PointerEvent) {
  if (e.pointerType === 'mouse') start()
}
function onLeave(e: PointerEvent) {
  if (e.pointerType === 'mouse') stop()
}
// A tap: told by the pointerdown's own type (iOS Safari's click does not say it was a finger), on pointerup (Safari
// sends no click for a plain span); a mouse click does nothing more than its hover
let downType = ''
function onDown(e: PointerEvent) {
  downType = e.pointerType
}
function onUp(e: PointerEvent) {
  if ((downType || e.pointerType) === 'mouse') return
  start()
  window.clearTimeout(tapTimer)
  tapTimer = window.setTimeout(stop, TAP_MS)
}

onBeforeUnmount(() => window.clearTimeout(tapTimer))
</script>

<style scoped>
.lt {
  --tile: #8e8e93;
  position: relative;
  flex-shrink: 0;
  width: 30px;
  height: 30px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  color: #fff;
  cursor: pointer;
  touch-action: manipulation;
  -webkit-user-select: none;
  user-select: none;
  -webkit-tap-highlight-color: transparent;
  background: linear-gradient(180deg, color-mix(in srgb, var(--tile) 72%, #fff), var(--tile));
  box-shadow:
    inset 0 0 0 0.5px rgba(0, 0, 0, 0.06),
    0 1px 2px rgba(0, 0, 0, 0.08);
  transition:
    transform 0.35s cubic-bezier(0.34, 1.56, 0.64, 1),
    box-shadow 0.35s ease;
}
/* Alive: the tile lifts a little and glows in its own colour */
.lt--live {
  transform: scale(1.08);
  box-shadow:
    inset 0 0 0 0.5px rgba(0, 0, 0, 0.06),
    0 4px 12px -3px color-mix(in srgb, var(--tile) 70%, transparent);
}
.lt__svg {
  width: 18px;
  height: 18px;
  overflow: visible;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.lt__svg * {
  transform-box: fill-box;
  transform-origin: center;
}
.lt-fill {
  fill: currentColor;
  stroke: none;
}
.lt-fill-soft {
  fill: rgba(255, 255, 255, 0.18);
}

/* Tones: the iOS system colours, light and dark */
.lt--red {
  --tile: #ff3b30;
}
.lt--orange {
  --tile: #ff9500;
}
.lt--yellow {
  --tile: #ffcc00;
}
.lt--green {
  --tile: #34c759;
}
.lt--teal {
  --tile: #30b0c7;
}
.lt--blue {
  --tile: #007aff;
}
.lt--indigo {
  --tile: #5856d6;
}
.lt--purple {
  --tile: #af52de;
}
.lt--pink {
  --tile: #ff2d55;
}
.lt--gray {
  --tile: #8e8e93;
}
html.app-dark .lt--red {
  --tile: #ff453a;
}
html.app-dark .lt--orange {
  --tile: #ff9f0a;
}
html.app-dark .lt--yellow {
  --tile: #ffd60a;
}
html.app-dark .lt--green {
  --tile: #30d158;
}
html.app-dark .lt--teal {
  --tile: #40c8e0;
}
html.app-dark .lt--blue {
  --tile: #0a84ff;
}
html.app-dark .lt--indigo {
  --tile: #5e5ce6;
}
html.app-dark .lt--purple {
  --tile: #bf5af2;
}
html.app-dark .lt--pink {
  --tile: #ff375f;
}
html.app-dark .lt--gray {
  --tile: #98989d;
}

/* ---------- the motions (only while alive) ---------- */
.lt--live .lt-gear {
  animation: lt-turn 1.6s linear infinite;
}
.lt--live .lt-heart {
  animation: lt-beat 1.1s cubic-bezier(0.4, 0, 0.2, 1) infinite;
}
.lt--live .lt-drop {
  animation: lt-drop 1.2s cubic-bezier(0.45, 0, 0.25, 1) infinite;
}
.lt--live .lt-ring {
  transform-origin: 50% 64%;
  animation: lt-turn 1.4s cubic-bezier(0.55, 0.1, 0.35, 1) infinite;
}
.lt--live .lt-switch {
  animation: lt-press 1.4s ease-in-out infinite;
}
.lt--live .lt-hop {
  transform-origin: 50% 100%;
  animation: lt-hop 1.1s cubic-bezier(0.3, 0, 0.3, 1) infinite;
}
.lt--live .lt-layer {
  animation: lt-layer 1.2s ease-in-out infinite;
}
.lt--live .lt-layer--2 {
  animation-delay: 0.15s;
}
.lt--live .lt-layer--3 {
  animation-delay: 0.3s;
}
.lt--live .lt-person--front {
  animation: lt-bob 1s ease-in-out infinite;
}
.lt--live .lt-person--back {
  animation: lt-bob 1s ease-in-out 0.25s infinite;
}
.lt--live .lt-led {
  animation: lt-blink 0.9s steps(1, end) infinite;
}
.lt--live .lt-led--2,
.lt--live .lt-led--3 {
  animation-delay: 0.45s;
}
.lt--live .lt-glide {
  animation: lt-glide 1.6s ease-in-out infinite;
}
.lt--live .lt-speed {
  animation: lt-speed 0.8s ease-in infinite;
}
.lt--live .lt-speed--2 {
  animation-delay: 0.3s;
}
.lt--live .lt-flip {
  animation: lt-press 1.2s ease-in-out infinite;
}
.lt-tick {
  stroke-dasharray: 6;
}
.lt--live .lt-tick {
  animation: lt-tick 1.2s ease-out infinite;
}
.lt--live .lt-tick--2 {
  animation-delay: 0.25s;
}
.lt-draw,
.lt-write {
  stroke-dasharray: 1;
}
.lt--live .lt-draw {
  animation: lt-draw 1.3s cubic-bezier(0.65, 0, 0.35, 1) infinite;
}
.lt--live .lt-write {
  animation: lt-draw 1.5s ease-in-out infinite;
}
.lt--live .lt-write--2 {
  animation-delay: 0.18s;
}
.lt--live .lt-write--3 {
  animation-delay: 0.36s;
}
.lt--live .lt-flash {
  animation: lt-flash 1s ease-in-out infinite;
}

@keyframes lt-turn {
  to {
    transform: rotate(360deg);
  }
}
/* lub-dub, then rest */
@keyframes lt-beat {
  0%,
  45%,
  100% {
    transform: scale(1);
  }
  12% {
    transform: scale(1.2);
  }
  24% {
    transform: scale(0.96);
  }
  34% {
    transform: scale(1.12);
  }
}
@keyframes lt-drop {
  0% {
    transform: translateY(-5px);
    opacity: 0;
  }
  25% {
    opacity: 1;
  }
  60% {
    transform: translateY(0);
    opacity: 1;
  }
  100% {
    transform: translateY(0);
    opacity: 1;
  }
}
@keyframes lt-press {
  0%,
  100% {
    transform: translateY(0);
  }
  50% {
    transform: translateY(1.2px);
  }
}
/* up, squash on landing, settle */
@keyframes lt-hop {
  0%,
  100% {
    transform: translateY(0) scale(1, 1);
  }
  35% {
    transform: translateY(-3.5px) scale(0.96, 1.05);
  }
  62% {
    transform: translateY(0) scale(1.08, 0.9);
  }
  78% {
    transform: translateY(0) scale(0.98, 1.02);
  }
}
@keyframes lt-layer {
  0%,
  100% {
    opacity: 1;
    transform: translateY(0);
  }
  40% {
    opacity: 0.45;
    transform: translateY(-1.2px);
  }
}
@keyframes lt-bob {
  0%,
  100% {
    transform: translateY(0);
  }
  45% {
    transform: translateY(-2px);
  }
}
@keyframes lt-blink {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.25;
  }
}
@keyframes lt-glide {
  0%,
  100% {
    transform: translateX(0);
  }
  50% {
    transform: translateX(1.8px);
  }
}
@keyframes lt-speed {
  0% {
    transform: translateX(3px);
    opacity: 0;
  }
  40% {
    opacity: 1;
  }
  100% {
    transform: translateX(-3px);
    opacity: 0;
  }
}
@keyframes lt-tick {
  0% {
    stroke-dashoffset: 6;
  }
  50%,
  100% {
    stroke-dashoffset: 0;
  }
}
/* drawn, held, then drawn again from nothing */
@keyframes lt-draw {
  0% {
    stroke-dashoffset: 1;
  }
  55%,
  100% {
    stroke-dashoffset: 0;
  }
}
@keyframes lt-flash {
  0%,
  100% {
    opacity: 1;
    transform: scale(1);
  }
  20% {
    opacity: 0.35;
    transform: scale(0.92);
  }
  40% {
    opacity: 1;
    transform: scale(1.1);
  }
}

/* Reduce Motion: no turning, hopping or drawing; a tap still answers, with a soft fade of the glyph */
@media (prefers-reduced-motion: reduce) {
  .lt,
  .lt * {
    animation: none !important;
    transition: none !important;
  }
  .lt--live {
    transform: none;
  }
  .lt--live .lt__svg {
    animation: lt-soft 1.2s ease-in-out infinite !important;
  }
}
@keyframes lt-soft {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.55;
  }
}
</style>

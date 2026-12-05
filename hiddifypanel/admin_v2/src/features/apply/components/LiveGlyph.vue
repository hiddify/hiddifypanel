<script setup lang="ts">
/**
 * The Live Connection Test's vector glyphs. Inline (`tile` off) it is a 1.05em line glyph in the current colour;
 * as a `tile` it sits on an iOS Settings-like square in the card's `--tone`.
 *
 * Every glyph comes alive (useLiveTile): while a mouse is over it, for a moment after a tap, and for as long as
 * `active` is on (a refresh or a download under way). Only what is inside moves: the bolt flashes, the plane flies
 * off and comes back, the arrow drops, the waves go out, the bell swings, the arrows turn... the glyph and its tile
 * keep their size. When it stops, the running cycle ends first, so it always comes to rest smoothly.
 */
import { watch } from 'vue'
import { useLiveTile } from '@/shared/composables/useLiveTile'

const props = defineProps<{
  name:
    | 'bolt'
    | 'send'
    | 'download'
    | 'broadcast'
    | 'bell'
    | 'database'
    | 'nodes'
    | 'refresh'
    | 'play'
    | 'check'
    | 'warn'
    | 'trash'
    | 'chip'
    | 'down'
    | 'avg'
    | 'up'
    | 'gauge'
    | 'inbox'
    | 'clock'
    | 'wave'
    | 'threads'
    | 'pencil'
    | 'stop'
  tile?: boolean
  /** Alive for as long as this is on (a refresh, a download, connecting). */
  active?: boolean
}>()

// While `active`, a hover leaving or a tap's timer does not stop it; when it ends under the mouse it stays alive
const { root, live, onEnter, onLeave, onDown, onUp, start, release } = useLiveTile(() => !!props.active)
watch(
  () => props.active,
  (on) => (on ? start() : release()),
  { immediate: true },
)
</script>

<template>
  <span
    ref="root"
    class="lg"
    :class="[`lg--${name}`, { 'lg--tile': tile, 'lg--live': live }]"
    aria-hidden="true"
    @pointerenter="onEnter"
    @pointerleave="onLeave"
    @pointerdown="onDown"
    @pointerup="onUp"
  >
    <svg viewBox="0 0 24 24">
      <path v-if="name === 'bolt'" class="lg-fill lg-flash" d="M13.4 2.6 5.2 13.4h6l-.9 8 8.3-10.9h-6z" />
      <g v-else-if="name === 'send'" class="lg-fly">
        <path d="M21 3 3.5 10.2l6.9 2.9 2.9 6.9z" />
        <path d="m10.4 13.1 4.8-4.8" />
      </g>
      <g v-else-if="name === 'download'">
        <g class="lg-drop">
          <path d="M12 3.8v11" />
          <path d="m7.2 10.2 4.8 4.8 4.8-4.8" />
        </g>
        <path d="M5 19.8h14" />
      </g>
      <g v-else-if="name === 'broadcast'">
        <circle class="lg-fill lg-core" cx="12" cy="12" r="2.2" />
        <path class="lg-wave lg-wave--1" d="M8.5 15.5a5 5 0 0 1 0-7M15.5 8.5a5 5 0 0 1 0 7" />
        <path class="lg-wave lg-wave--2" d="M5.6 18.4a9 9 0 0 1 0-12.8M18.4 5.6a9 9 0 0 1 0 12.8" />
      </g>
      <g v-else-if="name === 'bell'">
        <g class="lg-swing">
          <path d="M6 16.5v-5.2a6 6 0 0 1 12 0v5.2l1.6 2H4.4z" />
        </g>
        <path class="lg-clapper" d="M10 21a2.2 2.2 0 0 0 4 0" />
      </g>
      <g v-else-if="name === 'database'">
        <ellipse class="lg-layer lg-layer--1" cx="12" cy="6" rx="7" ry="2.8" />
        <path class="lg-layer lg-layer--2" d="M5 12c0 1.6 3.1 2.8 7 2.8s7-1.2 7-2.8" />
        <path class="lg-layer lg-layer--3" d="M5 6v12c0 1.6 3.1 2.8 7 2.8s7-1.2 7-2.8V6" />
      </g>
      <g v-else-if="name === 'nodes'">
        <path class="lg-link" pathLength="1" d="M12 7.6v3.4M10.4 13.2 6.9 16.4M13.6 13.2l3.5 3.2" />
        <circle cx="12" cy="5.2" r="2.4" />
        <circle cx="12" cy="12.4" r="1.6" class="lg-fill lg-hub" />
        <circle cx="5.4" cy="18.2" r="2.4" />
        <circle cx="18.6" cy="18.2" r="2.4" />
      </g>
      <g v-else-if="name === 'refresh'" class="lg-turn">
        <path d="M19.4 12.6a7.4 7.4 0 1 1-2.2-5.8" />
        <path d="M19.6 3.8v4.4h-4.4" />
      </g>
      <rect v-else-if="name === 'stop'" class="lg-fill lg-throb" x="6.5" y="6.5" width="11" height="11" rx="2.4" />
      <path v-else-if="name === 'play'" class="lg-fill lg-nudge" d="M8 5.2v13.6a.8.8 0 0 0 1.2.7l10.6-6.8a.8.8 0 0 0 0-1.4L9.2 4.5A.8.8 0 0 0 8 5.2z" />
      <g v-else-if="name === 'check'">
        <circle cx="12" cy="12" r="9" />
        <path class="lg-tick" pathLength="1" d="m8 12.3 2.7 2.7L16.2 9.5" />
      </g>
      <g v-else-if="name === 'warn'">
        <path d="M10.3 4.3 2.8 17.6a2 2 0 0 0 1.7 3h15a2 2 0 0 0 1.7-3L13.7 4.3a2 2 0 0 0-3.4 0z" />
        <path class="lg-blink" d="M12 9.5v4.3M12 17.2v.1" />
      </g>
      <g v-else-if="name === 'trash'">
        <path class="lg-lid" d="M4.5 7h15M9.5 7V4.8h5V7" />
        <path d="M6.5 7l.9 12.2a1.6 1.6 0 0 0 1.6 1.5h6a1.6 1.6 0 0 0 1.6-1.5L17.5 7" />
      </g>
      <path v-else-if="name === 'down'" class="lg-sink" d="M12 4.5v14M6.5 13l5.5 5.5 5.5-5.5" />
      <path v-else-if="name === 'up'" class="lg-rise" d="M12 19.5v-14M6.5 11 12 5.5l5.5 5.5" />
      <g v-else-if="name === 'avg'">
        <path class="lg-mid" d="M4 12h16" />
        <path d="M4 6.5h6M14 17.5h6" opacity="0.55" />
      </g>
      <g v-else-if="name === 'gauge'">
        <path d="M4.2 17.5a8.5 8.5 0 1 1 15.6 0" />
        <path class="lg-needle" d="M12 15.2 16.2 9.6" />
        <circle class="lg-fill" cx="12" cy="15.2" r="1.6" />
      </g>
      <g v-else-if="name === 'inbox'">
        <path d="M4 13.5 6.5 5h11l2.5 8.5v5a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 18.5z" />
        <path d="M4 13.5h4.5l1 2h5l1-2H20" />
        <path class="lg-letter" d="M12 3.5v6M9.5 7.5 12 10l2.5-2.5" />
      </g>
      <g v-else-if="name === 'clock'">
        <circle cx="12" cy="12" r="8.5" />
        <path class="lg-hand" d="M12 12V7.2" />
        <path d="M12 12l3 1.8" />
      </g>
      <g v-else-if="name === 'pencil'" class="lg-write">
        <path d="M15.2 4.8 19.2 8.8 8.6 19.4H4.6v-4z" />
        <path d="m13 7 4 4" />
      </g>
            <g v-else-if="name === 'threads'">
        <path class="lg-thread lg-thread--1" d="M4 7h16" />
        <path class="lg-thread lg-thread--2" d="M4 12h16" />
        <path class="lg-thread lg-thread--3" d="M4 17h16" />
      </g>
            <path v-else-if="name === 'wave'" class="lg-wiggle" d="M3 12c1.5-3.5 3-3.5 4.5 0s3 3.5 4.5 0 3-3.5 4.5 0 3 3.5 4.5 0" />
      <g v-else>
        <rect x="6.5" y="6.5" width="11" height="11" rx="2.2" />
        <path class="lg-pins lg-pins--1" d="M9.5 3v3.5M14.5 3v3.5M9.5 17.5V21M14.5 17.5V21" />
        <path class="lg-pins lg-pins--2" d="M3 9.5h3.5M3 14.5h3.5M17.5 9.5H21M17.5 14.5H21" />
      </g>
    </svg>
  </span>
</template>

<style scoped>
.lg {
  display: inline-grid;
  place-items: center;
  flex-shrink: 0;
  width: 1.05em;
  height: 1.05em;
  -webkit-tap-highlight-color: transparent;
}
.lg svg {
  width: 100%;
  height: 100%;
  overflow: visible;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.lg svg * {
  transform-box: fill-box;
  transform-origin: center;
}
.lg-fill {
  fill: currentColor;
  stroke: none;
}
/* As a tile: an iOS Settings-like square in the card's tone; what moves stays inside it */
.lg--tile {
  width: 2.1rem;
  height: 2.1rem;
  border-radius: 0.6rem;
  overflow: hidden;
  color: #fff;
  cursor: pointer;
  touch-action: manipulation;
  background: linear-gradient(180deg, color-mix(in srgb, var(--tone, #8e8e93) 72%, #fff), var(--tone, #8e8e93));
  box-shadow:
    inset 0 0 0 0.5px rgba(0, 0, 0, 0.06),
    0 1px 2px rgba(0, 0, 0, 0.1);
}
.lg--tile svg {
  width: 1.25rem;
  height: 1.25rem;
}
/* At rest */
.lg-tick,
.lg-link {
  stroke-dasharray: 1;
  stroke-dashoffset: 0;
}

/* ---- Alive: each glyph's own motion, a whole cycle that ends where it started; the glyph keeps its size ---- */
.lg--live .lg-flash {
  animation: lg-flash 1.2s ease-out infinite;
}
.lg--live .lg-fly {
  animation: lg-fly 1.6s cubic-bezier(0.55, 0, 0.45, 1) infinite;
}
.lg--live .lg-drop {
  animation: lg-drop 1.1s cubic-bezier(0.45, 0, 0.25, 1) infinite;
}
.lg--live .lg-core {
  animation: lg-pulse 1.4s ease-in-out infinite;
}
.lg--live .lg-wave {
  animation: lg-wave 1.4s ease-out infinite;
}
.lg--live .lg-wave--2 {
  animation-delay: 0.25s;
}
.lg--live .lg-swing {
  transform-origin: 50% 0%;
  animation: lg-swing 1.3s ease-in-out infinite;
}
.lg--live .lg-clapper {
  animation: lg-clap 1.3s ease-in-out infinite;
}
.lg--live .lg-layer {
  animation: lg-layer 1.5s ease-in-out infinite;
}
.lg--live .lg-layer--2 {
  animation-delay: 0.2s;
}
.lg--live .lg-layer--3 {
  animation-delay: 0.4s;
}
.lg--live .lg-link {
  animation: lg-draw 1.6s cubic-bezier(0.6, 0, 0.3, 1) infinite;
}
.lg--live .lg-hub {
  animation: lg-pulse 1.6s ease-in-out infinite;
}
.lg--live .lg-turn {
  transform-box: view-box;
  transform-origin: 12px 12px;
  animation: lg-turn 1s linear infinite;
}
.lg--live .lg-throb {
  transform-box: fill-box;
  transform-origin: center;
  animation: lg-throb 1.2s ease-in-out infinite;
}
@keyframes lg-throb {
  0%,
  100% {
    transform: scale(1);
  }
  50% {
    transform: scale(0.78);
  }
}
.lg--live .lg-nudge {
  animation: lg-nudge 1.1s ease-in-out infinite;
}
.lg--live .lg-tick {
  animation: lg-draw 1.5s cubic-bezier(0.6, 0, 0.3, 1) infinite;
}
.lg--live .lg-blink {
  animation: lg-blink 1s steps(1, end) infinite;
}
.lg--live .lg-lid {
  transform-origin: 0% 100%;
  animation: lg-lid 1.4s ease-in-out infinite;
}
.lg--live .lg-sink {
  animation: lg-sink 1.1s ease-in-out infinite;
}
.lg--live .lg-rise {
  animation: lg-rise 1.1s ease-in-out infinite;
}
.lg--live .lg-mid {
  animation: lg-pulse 1.2s ease-in-out infinite;
}
.lg--live .lg-needle {
  transform-origin: 0% 100%;
  animation: lg-needle 1.4s cubic-bezier(0.45, 0, 0.3, 1) infinite;
}
.lg--live .lg-letter {
  animation: lg-letter 1.3s ease-in infinite;
}
.lg--live .lg-hand {
  transform-box: view-box;
  transform-origin: 12px 12px;
  animation: lg-turn 1.6s linear infinite;
}
.lg--live .lg-write {
  animation: lg-write 1.2s ease-in-out infinite;
}
.lg--live .lg-thread {
  transform-origin: 0% 50%;
  animation: lg-thread 1.2s ease-in-out infinite;
}
.lg--live .lg-thread--2 {
  animation-delay: 0.15s;
}
.lg--live .lg-thread--3 {
  animation-delay: 0.3s;
}
.lg--live .lg-wiggle {
  animation: lg-wiggle 1s ease-in-out infinite;
}
.lg--live .lg-pins {
  animation: lg-dim 1.2s ease-in-out infinite;
}
.lg--live .lg-pins--2 {
  animation-delay: 0.6s;
}

@keyframes lg-flash {
  0%,
  36%,
  60%,
  100% {
    opacity: 1;
  }
  18% {
    opacity: 0.35;
  }
  48% {
    opacity: 0.6;
  }
}
@keyframes lg-fly {
  0%,
  100% {
    transform: translate(0, 0);
    opacity: 1;
  }
  40% {
    transform: translate(9px, -9px);
    opacity: 0;
  }
  41% {
    transform: translate(-9px, 9px);
    opacity: 0;
  }
  80% {
    transform: translate(0.5px, -0.5px);
    opacity: 1;
  }
}
@keyframes lg-drop {
  0%,
  100% {
    transform: translateY(0);
  }
  25% {
    transform: translateY(-1.5px);
  }
  65% {
    transform: translateY(2px);
  }
}
@keyframes lg-pulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.45;
  }
}
@keyframes lg-wave {
  0%,
  100% {
    opacity: 1;
  }
  30% {
    opacity: 0.25;
  }
  65% {
    opacity: 1;
  }
}
@keyframes lg-swing {
  0%,
  60%,
  100% {
    transform: rotate(0);
  }
  15% {
    transform: rotate(14deg);
  }
  30% {
    transform: rotate(-11deg);
  }
  45% {
    transform: rotate(6deg);
  }
}
@keyframes lg-clap {
  0%,
  60%,
  100% {
    transform: translateX(0);
  }
  15% {
    transform: translateX(-1.2px);
  }
  30% {
    transform: translateX(1px);
  }
}
@keyframes lg-layer {
  0%,
  100% {
    opacity: 1;
  }
  40% {
    opacity: 0.35;
  }
}
@keyframes lg-draw {
  0%,
  10% {
    stroke-dashoffset: 1;
  }
  55%,
  100% {
    stroke-dashoffset: 0;
  }
}
@keyframes lg-turn {
  to {
    transform: rotate(360deg);
  }
}
@keyframes lg-nudge {
  0%,
  100% {
    transform: translateX(0);
    opacity: 1;
  }
  45% {
    transform: translateX(1.6px);
    opacity: 0.8;
  }
}
@keyframes lg-blink {
  0% {
    opacity: 1;
  }
  50% {
    opacity: 0.2;
  }
}
@keyframes lg-lid {
  0%,
  100% {
    transform: rotate(0) translateY(0);
  }
  40%,
  55% {
    transform: rotate(-18deg) translateY(-1px);
  }
}
@keyframes lg-sink {
  0%,
  100% {
    transform: translateY(0);
  }
  25% {
    transform: translateY(-1px);
  }
  70% {
    transform: translateY(1.5px);
  }
}
@keyframes lg-rise {
  0%,
  100% {
    transform: translateY(0);
  }
  25% {
    transform: translateY(1px);
  }
  70% {
    transform: translateY(-1.5px);
  }
}
@keyframes lg-needle {
  0%,
  100% {
    transform: rotate(0);
  }
  35% {
    transform: rotate(-55deg);
  }
  65% {
    transform: rotate(12deg);
  }
}
@keyframes lg-letter {
  0%,
  100% {
    transform: translateY(0);
    opacity: 1;
  }
  30% {
    transform: translateY(1px);
    opacity: 0;
  }
  31% {
    transform: translateY(-3px);
    opacity: 0;
  }
  60% {
    opacity: 1;
  }
}
@keyframes lg-wiggle {
  0%,
  100% {
    transform: translateX(0);
  }
  50% {
    transform: translateX(-1.5px) scaleY(0.8);
  }
}
@keyframes lg-write {
  0%,
  100% {
    transform: translate(0, 0) rotate(0);
  }
  30% {
    transform: translate(-1px, 1px) rotate(-6deg);
  }
  65% {
    transform: translate(1px, -0.5px) rotate(4deg);
  }
}
@keyframes lg-thread {
  0%,
  100% {
    transform: scaleX(1);
  }
  50% {
    transform: scaleX(0.55);
  }
}
@keyframes lg-dim {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.3;
  }
}
@media (prefers-reduced-motion: reduce) {
  .lg--live * {
    animation: none !important;
  }
}
</style>

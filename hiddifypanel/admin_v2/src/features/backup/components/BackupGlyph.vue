<script setup lang="ts">
/**
 * The Backup page's vector glyphs: line glyphs in the current colour, 1.2em, crisp at any size.
 *
 * Each comes alive (useLiveTile) while a mouse is over its host (its badge, tile, row or button: `host` is a CSS
 * selector of the closest ancestor, else the parent element), or for a moment after a tap on it. Only what is inside
 * moves: the gear turns, the arrow drops into the tray, the lid of the bin lifts, the hands of the clock turn back...
 * the glyph and its tile keep their size. When it stops, the running cycle ends first, so it comes to rest smoothly.
 * Every motion starts and ends at rest, and nothing fades out, so a glyph never blinks.
 */
import { onBeforeUnmount, onMounted } from 'vue'
import { useLiveTile } from '@/shared/composables/useLiveTile'

export type BackupGlyphName =
  | 'download'
  | 'upload'
  | 'server'
  | 'plane'
  | 'users'
  | 'admin'
  | 'globe'
  | 'proxies'
  | 'gear'
  | 'lock'
  | 'history'
  | 'replay'
  | 'trash'
  | 'file'
  | 'idcard'
  | 'sliders'
  | 'dots'
  | 'copy'
  | 'database'
  | 'close'
  | 'info'
  | 'link'
  | 'chevron'
  | 'save'

const props = defineProps<{ name: BackupGlyphName; host?: string }>()

const { root, live, onEnter, onLeave, onDown, onUp } = useLiveTile()

const handlers: [string, (e: PointerEvent) => void][] = [
  ['pointerenter', onEnter],
  ['pointerleave', onLeave],
  ['pointerdown', onDown],
  ['pointerup', onUp],
]
let hostEl: HTMLElement | null = null
onMounted(() => {
  const el = root.value
  hostEl = (props.host ? el?.closest<HTMLElement>(props.host) : null) ?? el?.parentElement ?? null
  for (const [type, fn] of handlers) hostEl?.addEventListener(type, fn as EventListener)
})
onBeforeUnmount(() => {
  for (const [type, fn] of handlers) hostEl?.removeEventListener(type, fn as EventListener)
})
</script>

<template>
  <span ref="root" class="bg" :class="{ 'bg--live': live }" aria-hidden="true">
    <svg viewBox="0 0 24 24">
      <!-- the arrow drops into the tray -->
      <g v-if="name === 'download'">
        <path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" />
        <g class="m-drop">
          <path d="M12 4v10" />
          <path d="m8 10 4 4 4-4" />
        </g>
      </g>
      <!-- the arrow rises out of the cloud -->
      <g v-else-if="name === 'upload'">
        <path d="M7.5 18.5H7a4.5 4.5 0 0 1-.9-8.9 6 6 0 0 1 11.6-1A4 4 0 0 1 17.5 18.5H17" />
        <g class="m-rise">
          <path d="M12 20.5v-8" />
          <path d="m9 15.5 3-3 3 3" />
        </g>
      </g>
      <!-- the lights of the two units blink in turn -->
      <g v-else-if="name === 'server'">
        <rect x="3.5" y="4" width="17" height="7" rx="2" />
        <rect x="3.5" y="13" width="17" height="7" rx="2" />
        <path d="M12 7.5h4.5M12 16.5h4.5" />
        <circle class="f m-led" cx="7.5" cy="7.5" r="1.1" />
        <circle class="f m-led m-led--2" cx="7.5" cy="16.5" r="1.1" />
      </g>
      <!-- the paper plane takes off and lands back -->
      <g v-else-if="name === 'plane'" class="m-fly">
        <path d="M21.2 3.6 2.9 10.7c-.7.3-.7 1.3 0 1.5l4.6 1.6 1.8 5.5c.2.7 1 .9 1.5.4l2.6-2.4 4.8 3.5c.6.4 1.4.1 1.5-.6l2.8-15.3c.2-.9-.6-1.6-1.3-1.3Z" />
        <path d="m7.5 13.8 9.6-6.4-6.9 7.4" />
      </g>
      <!-- two people, one after the other -->
      <g v-else-if="name === 'users'">
        <g class="m-bob m-bob--2">
          <circle cx="16.5" cy="8.5" r="2.5" />
          <path d="M15 14.1a5.6 5.6 0 0 1 1.5-.2c2.8 0 5 1.8 5 4.6" />
        </g>
        <g class="m-bob">
          <circle cx="9" cy="8" r="3.2" />
          <path d="M2.8 19c0-3.1 2.8-5.2 6.2-5.2s6.2 2.1 6.2 5.2" />
        </g>
      </g>
      <!-- a person, and the pencil that edits writes -->
      <g v-else-if="name === 'admin'">
        <circle cx="10" cy="8" r="3.2" />
        <path d="M3.5 19.5c0-3.4 2.9-5.6 6.5-5.6 1 0 1.9.2 2.7.5" />
        <path class="m-write" d="M18.4 12.6 L20.4 14.6 L15.2 19.8 L12.6 20.4 L13.2 17.8 Z" />
      </g>
      <!-- the globe turns: its meridian sweeps across -->
      <g v-else-if="name === 'globe'">
        <circle cx="12" cy="12" r="8.8" />
        <path d="M3.4 12h17.2" />
        <ellipse class="m-spin" cx="12" cy="12" rx="3.8" ry="8.8" />
      </g>
      <!-- the tree of proxies: its leaves light up one after another -->
      <g v-else-if="name === 'proxies'">
        <rect x="9.5" y="3" width="5" height="4.5" rx="1.2" />
        <path d="M12 7.5v9M5.5 16.5V14a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v2.5" />
        <rect class="m-hop" x="3" y="16.5" width="5" height="4.5" rx="1.2" />
        <rect class="m-hop m-hop--2" x="9.5" y="16.5" width="5" height="4.5" rx="1.2" />
        <rect class="m-hop m-hop--3" x="16" y="16.5" width="5" height="4.5" rx="1.2" />
      </g>
      <!-- the gear turns -->
      <g v-else-if="name === 'gear'" class="m-turn">
        <path
          d="M19.26 10.56 L21.53 10.87 L21.53 13.13 L19.26 13.44 L18.15 16.11 L19.54 17.94 L17.94 19.54 L16.11 18.15 L13.44 19.26 L13.13 21.53 L10.87 21.53 L10.56 19.26 L7.89 18.15 L6.06 19.54 L4.46 17.94 L5.85 16.11 L4.74 13.44 L2.47 13.13 L2.47 10.87 L4.74 10.56 L5.85 7.89 L4.46 6.06 L6.06 4.46 L7.89 5.85 L10.56 4.74 L10.87 2.47 L13.13 2.47 L13.44 4.74 L16.11 5.85 L17.94 4.46 L19.54 6.06 L18.15 7.89Z"
        />
        <circle cx="12" cy="12" r="3.1" />
      </g>
      <!-- the shackle opens and closes -->
      <g v-else-if="name === 'lock'">
        <path class="m-shackle" d="M8 10.5V8a4 4 0 0 1 8 0v2.5" />
        <rect x="5" y="10.5" width="14" height="10" rx="2.5" />
        <path d="M12 14.5v2" />
      </g>
      <!-- the hands of the clock turn back -->
      <g v-else-if="name === 'history'">
        <g class="m-rewind">
          <path d="M3.6 12A8.4 8.4 0 1 0 6 6.1" />
          <path d="M3.4 3.6v4.2h4.2" />
        </g>
        <g class="m-hands">
          <path d="M12 7.6V12l3 2" />
        </g>
      </g>
      <!-- the arrow goes round, backwards -->
      <g v-else-if="name === 'replay'" class="m-back">
        <path d="M4.6 12A7.4 7.4 0 1 0 6.8 6.8" />
        <path d="M4.6 4v4.4H9" />
      </g>
      <!-- the lid of the bin lifts -->
      <g v-else-if="name === 'trash'">
        <g class="m-lid">
          <path d="M4 6.5h16" />
          <path d="M9.5 6.5V4.9a1.1 1.1 0 0 1 1.1-1.1h2.8a1.1 1.1 0 0 1 1.1 1.1v1.6" />
        </g>
        <path d="m6 6.5 1 12.5a1.9 1.9 0 0 0 1.9 1.7h6.2A1.9 1.9 0 0 0 17 19l1-12.5" />
        <path d="M10 10.5v6M14 10.5v6" />
      </g>
      <!-- a page whose lines are written -->
      <g v-else-if="name === 'file'">
        <path d="M7 3h7l5 5v11a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z" />
        <path d="M14 3v5h5" />
        <path class="m-ink" pathLength="1" d="M8.5 13h7" />
        <path class="m-ink m-ink--2" pathLength="1" d="M8.5 16.5h4.5" />
      </g>
      <!-- an ID card whose lines are written -->
      <g v-else-if="name === 'idcard'">
        <rect x="3" y="5" width="18" height="14" rx="2.5" />
        <circle cx="8.5" cy="10.8" r="2" />
        <path d="M5.8 15.8c.5-1.2 1.5-1.9 2.7-1.9s2.2.7 2.7 1.9" />
        <path class="m-ink" pathLength="1" d="M14 10h4" />
        <path class="m-ink m-ink--2" pathLength="1" d="M14 13.6h3" />
      </g>
      <!-- the knobs of the sliders move -->
      <g v-else-if="name === 'sliders'">
        <path d="M4 7h16M4 12h16M4 17h16" />
        <circle class="m-knob" cx="9" cy="7" r="2.1" />
        <circle class="m-knob m-knob--2" cx="15" cy="12" r="2.1" />
        <circle class="m-knob m-knob--3" cx="8" cy="17" r="2.1" />
      </g>
      <!-- the three dots make a wave -->
      <g v-else-if="name === 'dots'">
        <circle class="f m-wave" cx="5.5" cy="12" r="1.7" />
        <circle class="f m-wave m-wave--2" cx="12" cy="12" r="1.7" />
        <circle class="f m-wave m-wave--3" cx="18.5" cy="12" r="1.7" />
      </g>
      <!-- the copies fan out -->
      <g v-else-if="name === 'copy'">
        <rect class="m-fan" x="8.5" y="8.5" width="12" height="12" rx="2" />
        <path d="M15.5 8.5V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v7.5a2 2 0 0 0 2 2h2.5" />
      </g>
      <!-- the layers of the disk light up one after another -->
      <g v-else-if="name === 'database'">
        <ellipse class="m-layer" cx="12" cy="5.8" rx="7" ry="2.8" />
        <path class="m-layer m-layer--2" d="M5 12c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8" />
        <path class="m-layer m-layer--3" d="M5 5.8v12.4c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8V5.8" />
      </g>
      <!-- the cross turns a quarter -->
      <g v-else-if="name === 'close'" class="m-quarter">
        <path d="M6.5 6.5l11 11M17.5 6.5l-11 11" />
      </g>
      <!-- the "i" hops -->
      <g v-else-if="name === 'info'">
        <circle cx="12" cy="12" r="8.8" />
        <g class="m-bob">
          <path d="M12 11v5.2" />
          <circle class="f" cx="12" cy="7.9" r="1.15" />
        </g>
      </g>
      <!-- the two links pull apart and join again -->
      <g v-else-if="name === 'link'">
        <path class="m-pull" d="M10 13.5a4.2 4.2 0 0 0 6.2.4l2.6-2.6a4.2 4.2 0 0 0-6-6l-1.4 1.4" />
        <path class="m-pull m-pull--2" d="M14 10.5a4.2 4.2 0 0 0-6.2-.4l-2.6 2.6a4.2 4.2 0 0 0 6 6l1.4-1.4" />
      </g>
      <!-- the floppy disk: its shutter slides open and shut -->
      <g v-else-if="name === 'save'">
        <path d="M5.5 3.5h10.2l4.8 4.8v10.2a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2v-13a2 2 0 0 1 2-2Z" />
        <path d="M7.5 20.5v-6a1 1 0 0 1 1-1h7a1 1 0 0 1 1 1v6" />
        <path class="m-shutter" d="M7.5 3.5v3.6a1 1 0 0 0 1 1h5a1 1 0 0 0 1-1V3.5" />
      </g>
      <!-- the chevron nods the way it opens -->
      <g v-else-if="name === 'chevron'" class="m-nod">
        <path d="m6.5 9.5 5.5 5.5 5.5-5.5" />
      </g>
    </svg>
  </span>
</template>

<style scoped>
.bg {
  display: inline-grid;
  place-items: center;
  flex-shrink: 0;
  width: 1.2em;
  height: 1.2em;
  line-height: 0;
}
.bg svg {
  width: 100%;
  height: 100%;
  overflow: visible;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.9;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.bg svg * {
  transform-box: fill-box;
  transform-origin: center;
}
.f {
  fill: currentColor;
  stroke: none;
}

/* ---------- the motions (only while alive; each starts and ends at rest) ---------- */
.bg--live .m-drop {
  animation: m-drop 1.2s cubic-bezier(0.45, 0, 0.3, 1) infinite;
}
.bg--live .m-rise {
  animation: m-rise 1.2s cubic-bezier(0.45, 0, 0.3, 1) infinite;
}
.bg--live .m-led {
  animation: m-blink 1s ease-in-out infinite;
}
.bg--live .m-led--2 {
  animation-delay: -0.5s;
}
.bg--live .m-fly {
  animation: m-fly 1.4s cubic-bezier(0.45, 0, 0.3, 1) infinite;
}
.bg--live .m-bob {
  animation: m-bob 1s ease-in-out infinite;
}
.bg--live .m-bob--2 {
  animation-delay: 0.2s;
}
.m-write {
  transform-origin: 0% 100%;
}
.bg--live .m-write {
  animation: m-write 1s ease-in-out infinite;
}
.bg--live .m-spin {
  animation: m-spin 1.6s ease-in-out infinite;
}
.bg--live .m-hop {
  animation: m-hop 1.2s ease-in-out infinite;
}
.bg--live .m-hop--2 {
  animation-delay: 0.15s;
}
.bg--live .m-hop--3 {
  animation-delay: 0.3s;
}
.bg--live .m-turn {
  animation: m-turn 1.8s cubic-bezier(0.45, 0.05, 0.35, 1) infinite;
}
.bg--live .m-shackle {
  animation: m-shackle 1.3s cubic-bezier(0.45, 0, 0.3, 1) infinite;
}
/* the clock's arrow and hands turn about the clock's centre, not their own */
.m-rewind,
.m-hands,
.m-back {
  transform-box: view-box;
  transform-origin: 12px 12px;
}
.bg--live .m-rewind {
  animation: m-rewind 1.6s cubic-bezier(0.45, 0, 0.3, 1) infinite;
}
.bg--live .m-hands {
  animation: m-back 1.6s cubic-bezier(0.45, 0, 0.3, 1) infinite;
}
.bg--live .m-back {
  animation: m-back 1.3s cubic-bezier(0.45, 0.05, 0.35, 1) infinite;
}
.m-lid {
  transform-box: view-box;
  transform-origin: 4px 6.5px;
}
.bg--live .m-lid {
  animation: m-lid 1.1s cubic-bezier(0.45, 0, 0.3, 1) infinite;
}
.m-ink {
  stroke-dasharray: 1;
}
.bg--live .m-ink {
  animation: m-ink 1.5s ease-in-out infinite;
}
.bg--live .m-ink--2 {
  animation-delay: 0.2s;
}
.bg--live .m-knob {
  animation: m-knob 1.4s ease-in-out infinite;
}
.bg--live .m-knob--2 {
  animation-name: m-knob-back;
}
.bg--live .m-knob--3 {
  animation-delay: 0.2s;
}
.bg--live .m-wave {
  animation: m-wave 1s ease-in-out infinite;
}
.bg--live .m-wave--2 {
  animation-delay: 0.12s;
}
.bg--live .m-wave--3 {
  animation-delay: 0.24s;
}
.bg--live .m-fan {
  animation: m-fan 1.2s ease-in-out infinite;
}
.bg--live .m-layer {
  animation: m-layer 1.2s ease-in-out infinite;
}
.bg--live .m-layer--2 {
  animation-delay: 0.15s;
}
.bg--live .m-layer--3 {
  animation-delay: 0.3s;
}
.bg--live .m-pull {
  animation: m-pull 1.2s ease-in-out infinite;
}
.bg--live .m-pull--2 {
  animation-name: m-pull-back;
}
.bg--live .m-nod {
  animation: m-nod 1s ease-in-out infinite;
}
.bg--live .m-shutter {
  animation: m-shutter 1.3s cubic-bezier(0.45, 0, 0.3, 1) infinite;
}
.bg--live .m-quarter {
  animation: m-quarter 1s cubic-bezier(0.45, 0.05, 0.35, 1) infinite;
}

@keyframes m-drop {
  0%,
  100% {
    transform: translateY(0);
  }
  45% {
    transform: translateY(2.6px);
  }
  70% {
    transform: translateY(-0.6px);
  }
}
@keyframes m-rise {
  0%,
  100% {
    transform: translateY(0);
  }
  45% {
    transform: translateY(-2.6px);
  }
  70% {
    transform: translateY(0.5px);
  }
}
@keyframes m-blink {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.25;
  }
}
@keyframes m-fly {
  0%,
  100% {
    transform: translate(0, 0) rotate(0);
  }
  40% {
    transform: translate(2.2px, -2.2px) rotate(-6deg);
  }
  70% {
    transform: translate(-0.5px, 0.5px) rotate(1deg);
  }
}
@keyframes m-bob {
  0%,
  100% {
    transform: translateY(0);
  }
  45% {
    transform: translateY(-1.8px);
  }
}
@keyframes m-write {
  0%,
  100% {
    transform: rotate(0) translate(0, 0);
  }
  30% {
    transform: rotate(-10deg) translate(-0.6px, 0.4px);
  }
  65% {
    transform: rotate(5deg) translate(0.6px, -0.4px);
  }
}
@keyframes m-spin {
  0%,
  100% {
    transform: scaleX(1);
  }
  25% {
    transform: scaleX(0.12);
  }
  50% {
    transform: scaleX(1);
  }
  75% {
    transform: scaleX(0.12);
  }
}
@keyframes m-hop {
  0%,
  60%,
  100% {
    transform: translateY(0);
  }
  30% {
    transform: translateY(-1.6px);
  }
}
@keyframes m-turn {
  to {
    transform: rotate(180deg);
  }
}
@keyframes m-shackle {
  0%,
  100% {
    transform: translateY(0);
  }
  35%,
  55% {
    transform: translateY(-2.2px);
  }
}
@keyframes m-rewind {
  0%,
  100% {
    transform: rotate(0);
  }
  45% {
    transform: rotate(-35deg);
  }
}
@keyframes m-back {
  to {
    transform: rotate(-360deg);
  }
}
@keyframes m-lid {
  0%,
  100% {
    transform: rotate(0) translateY(0);
  }
  40%,
  55% {
    transform: rotate(-16deg) translateY(-1.4px);
  }
}
/* the line is wiped back part of the way and written again (never gone) */
@keyframes m-ink {
  0% {
    stroke-dashoffset: 0;
  }
  35% {
    stroke-dashoffset: 0.7;
  }
  80%,
  100% {
    stroke-dashoffset: 0;
  }
}
@keyframes m-knob {
  0%,
  100% {
    transform: translateX(0);
  }
  50% {
    transform: translateX(5px);
  }
}
@keyframes m-knob-back {
  0%,
  100% {
    transform: translateX(0);
  }
  50% {
    transform: translateX(-5px);
  }
}
@keyframes m-wave {
  0%,
  60%,
  100% {
    transform: translateY(0);
  }
  30% {
    transform: translateY(-2.4px);
  }
}
@keyframes m-fan {
  0%,
  100% {
    transform: translate(0, 0);
  }
  50% {
    transform: translate(1.2px, 1.2px);
  }
}
@keyframes m-layer {
  0%,
  100% {
    opacity: 1;
  }
  40% {
    opacity: 0.4;
  }
}
@keyframes m-pull {
  0%,
  100% {
    transform: translate(0, 0);
  }
  45% {
    transform: translate(1.1px, -1.1px);
  }
}
@keyframes m-pull-back {
  0%,
  100% {
    transform: translate(0, 0);
  }
  45% {
    transform: translate(-1.1px, 1.1px);
  }
}
@keyframes m-nod {
  0%,
  100% {
    transform: translateY(0);
  }
  45% {
    transform: translateY(1.8px);
  }
}
@keyframes m-shutter {
  0%,
  100% {
    transform: translateX(0);
  }
  40%,
  60% {
    transform: translateX(1.5px);
  }
}
@keyframes m-quarter {
  to {
    transform: rotate(90deg);
  }
}

/* Reduce Motion: nothing moves; a hover or tap still answers, with a soft fade */
@media (prefers-reduced-motion: reduce) {
  .bg *,
  .bg {
    animation: none !important;
  }
  .bg--live svg {
    animation: m-soft 1.2s ease-in-out infinite !important;
  }
}
@keyframes m-soft {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.55;
  }
}
</style>

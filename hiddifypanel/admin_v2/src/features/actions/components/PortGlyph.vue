<template>
  <!-- A service's tile in the Public Ports lists: an iOS Settings-like coloured square with a vector glyph that comes
       alive on hover (mouse) or on a tap (touch): the globe turns, the lock opens, the waves flow... When it stops,
       the running cycle ends first, so it always comes to rest smoothly. -->
  <span
    ref="root"
    class="pg"
    :class="[`pg--${look.tone}`, { 'pg--live': live }]"
    aria-hidden="true"
    @pointerenter="onEnter"
    @pointerleave="onLeave"
    @pointerdown="onDown"
    @pointerup="onUp"
    @click.stop
  >
    <svg class="pg__svg" viewBox="0 0 24 24">
      <!-- HTTP: a globe whose meridians turn -->
      <g v-if="look.glyph === 'globe'">
        <circle class="pg-soft" cx="12" cy="12" r="8.6" />
        <path d="M3.6 12h16.8" />
        <path class="pg-thin" d="M5 7.6h14M5 16.4h14" />
        <ellipse class="pg-meridian" cx="12" cy="12" rx="3.8" ry="8.6" />
        <ellipse class="pg-meridian pg-meridian--2" cx="12" cy="12" rx="3.8" ry="8.6" />
      </g>
      <!-- TLS: a padlock whose shackle lifts and snaps shut -->
      <g v-else-if="look.glyph === 'lock'">
        <path class="pg-shackle" d="M8.2 10.6V7.9a3.8 3.8 0 0 1 7.6 0v2.7" />
        <rect class="pg-soft" x="4.8" y="10.6" width="14.4" height="10" rx="2.8" />
        <path class="pg-keyhole" d="M12 14.4v2.4" />
      </g>
      <!-- QUIC: a lightning bolt that flashes -->
      <g v-else-if="look.glyph === 'bolt'">
        <path class="pg-fill pg-bolt" d="M13.6 2.6 5.4 13.5h5.8l-.9 7.9 8.3-11h-5.9z" />
        <path class="pg-spark" d="M19.4 4.2l1.2-1.2M20.6 8h1.6M3 16.4l-1.2 1.2" />
      </g>
      <!-- SSH: a terminal, its prompt nudging and its cursor blinking -->
      <g v-else-if="look.glyph === 'terminal'">
        <rect class="pg-soft" x="3" y="4.4" width="18" height="15.2" rx="3.2" />
        <path class="pg-prompt" d="m7.2 9.4 2.8 2.6-2.8 2.6" />
        <path class="pg-cursor" d="M12.6 15h4.2" />
      </g>
      <!-- WireGuard / WARP: a shield and a tick drawn into it -->
      <g v-else-if="look.glyph === 'shield'">
        <path class="pg-soft pg-shield" d="M12 3.2 19.2 6v5.5c0 4.5-3.1 8-7.2 9.4-4.1-1.4-7.2-4.9-7.2-9.4V6z" />
        <path class="pg-tick" pathLength="1" d="m8.6 12.2 2.4 2.4 4.6-4.8" />
      </g>
      <!-- Hysteria: waves that flow -->
      <!-- (an inner svg clips the long waves to the glyph's own box) -->
      <svg v-else-if="look.glyph === 'wave'" x="0" y="0" width="24" height="24" viewBox="0 0 24 24" overflow="hidden">
        <path class="pg-wave" d="M-7.2 9c1.2-1.6 2.4-1.6 3.6 0s2.4 1.6 3.6 0 2.4-1.6 3.6 0 2.4 1.6 3.6 0 2.4-1.6 3.6 0 2.4 1.6 3.6 0 2.4-1.6 3.6 0 2.4 1.6 3.6 0 2.4-1.6 3.6 0 2.4 1.6 3.6 0" />
        <path class="pg-wave pg-wave--2" d="M-7.2 15c1.2-1.6 2.4-1.6 3.6 0s2.4 1.6 3.6 0 2.4-1.6 3.6 0 2.4 1.6 3.6 0 2.4-1.6 3.6 0 2.4 1.6 3.6 0 2.4-1.6 3.6 0 2.4 1.6 3.6 0 2.4-1.6 3.6 0 2.4 1.6 3.6 0" />
      </svg>
      <!-- TUIC: a paper plane that flies off and comes back -->
      <g v-else-if="look.glyph === 'plane'" class="pg-plane">
        <path class="pg-soft" d="M20.8 3.2 3.2 10.2l6.6 2.8 2.8 6.8z" />
        <path d="m9.8 13 5.2-5.2" />
      </g>
      <!-- Snell: layers that lift apart and settle -->
      <g v-else-if="look.glyph === 'layers'">
        <path class="pg-layer pg-layer--3" d="m3.6 16.2 8.4 4.2 8.4-4.2" />
        <path class="pg-layer pg-layer--2" d="m3.6 12 8.4 4.2 8.4-4.2" />
        <path class="pg-soft pg-layer pg-layer--1" d="m12 3.6 8.4 4.2-8.4 4.2-8.4-4.2z" />
      </g>
      <!-- Mieru: gusts of wind that run -->
      <g v-else-if="look.glyph === 'wind'">
        <path class="pg-gust" pathLength="1" d="M3.4 9.2h10.4a2.7 2.7 0 1 0-2.7-2.7" />
        <path class="pg-gust pg-gust--2" pathLength="1" d="M3.4 14.8h13.8a2.7 2.7 0 1 1-2.7 2.7" />
        <path class="pg-gust pg-gust--3" pathLength="1" d="M3.4 12h7" />
      </g>
      <!-- Shadowsocks: a key that turns -->
      <g v-else-if="look.glyph === 'key'" class="pg-key">
        <circle class="pg-soft" cx="8" cy="12" r="4.4" />
        <circle class="pg-fill" cx="8" cy="12" r="1.2" />
        <path d="M12.4 12h8.2M17.4 12v3M20.4 12v2.4" />
      </g>
      <!-- VLESS / VMess / Trojan: two chain links that part and click together -->
      <g v-else-if="look.glyph === 'link'">
        <path class="pg-link pg-link--a" d="M10.2 13.8a3.6 3.6 0 0 0 5.1 0l3.2-3.2a3.6 3.6 0 0 0-5.1-5.1l-1.1 1.1" />
        <path class="pg-link pg-link--b" d="M13.8 10.2a3.6 3.6 0 0 0-5.1 0l-3.2 3.2a3.6 3.6 0 0 0 5.1 5.1l1.1-1.1" />
      </g>
      <!-- Anything else: a plug that pushes in and sparks -->
      <g v-else>
        <g class="pg-plug">
          <path d="M9 3.4v4.4M15 3.4v4.4" />
          <path class="pg-soft" d="M6.4 7.8h11.2v3.4a5.6 5.6 0 0 1-11.2 0z" />
          <path d="M12 16.8v4" />
        </g>
        <path class="pg-spark" d="M4 4.6 2.8 3.4M20 4.6l1.2-1.2M3.2 9H1.8M20.8 9h1.4" />
      </g>
    </svg>
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useLiveTile } from '@/shared/composables/useLiveTile'

const props = defineProps<{ service: string }>()
const { root, live, onEnter, onLeave, onDown, onUp } = useLiveTile()

type Tone = 'blue' | 'green' | 'orange' | 'gray' | 'red' | 'purple' | 'teal' | 'indigo' | 'mint' | 'yellow'
type Glyph = 'globe' | 'lock' | 'bolt' | 'terminal' | 'shield' | 'wave' | 'plane' | 'layers' | 'wind' | 'key' | 'link' | 'plug'

/** What a port is for, by its service's name: the glyph and the colour of its tile. */
const LOOKS: [RegExp, Glyph, Tone][] = [
  [/^https?$/, 'globe', 'blue'],
  [/^tls$/, 'lock', 'green'],
  [/^quic$/, 'bolt', 'orange'],
  [/ssh/, 'terminal', 'gray'],
  [/wireguard|warp/, 'shield', 'red'],
  [/openvpn|sstp|ikev2|masque/, 'shield', 'indigo'],
  [/hysteria/, 'wave', 'purple'],
  [/tuic/, 'plane', 'teal'],
  [/snell/, 'layers', 'indigo'],
  [/mieru/, 'wind', 'mint'],
  [/shadowsocks|\bss\b|ssr/, 'key', 'yellow'],
  [/vless|vmess|trojan|reality|xray/, 'link', 'blue'],
  [/dns/, 'globe', 'yellow'],
]
const look = computed(() => {
  const name = props.service.toLowerCase()
  const hit = LOOKS.find(([re]) => re.test(name))
  return hit ? { glyph: hit[1], tone: hit[2] } : { glyph: 'plug' as Glyph, tone: 'gray' as Tone }
})
</script>

<style scoped>
.pg {
  --tile: #8e8e93;
  flex-shrink: 0;
  width: 30px;
  height: 30px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  overflow: hidden;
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
.pg--live {
  transform: scale(1.08);
  box-shadow:
    inset 0 0 0 0.5px rgba(0, 0, 0, 0.06),
    0 4px 12px -3px color-mix(in srgb, var(--tile) 70%, transparent);
}
.pg__svg {
  width: 18px;
  height: 18px;
  overflow: visible;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.pg__svg * {
  transform-box: fill-box;
  transform-origin: center;
}
.pg-fill {
  fill: currentColor;
  stroke: none;
}
.pg-soft {
  fill: rgba(255, 255, 255, 0.2);
}
.pg-thin {
  stroke-width: 1.4;
  opacity: 0.7;
}
/* At rest: the tick drawn, the gusts whole, the sparks hidden, the second meridian folded away */
.pg-tick,
.pg-gust {
  stroke-dasharray: 1;
  stroke-dashoffset: 0;
}
.pg-spark {
  opacity: 0;
  stroke-width: 1.6;
}
.pg-meridian--2 {
  transform: scaleX(0);
}
.pg-wave {
  transform-box: view-box;
}

/* Alive: each glyph's own motion; every animation is a whole cycle that ends where it started */
.pg--live .pg-meridian {
  animation: pg-turn-a 1.8s linear infinite;
}
.pg--live .pg-meridian--2 {
  animation: pg-turn-b 1.8s linear infinite;
}
.pg--live .pg-shackle {
  animation: pg-shackle 1.4s cubic-bezier(0.5, 0, 0.3, 1) infinite;
}
.pg--live .pg-keyhole {
  animation: pg-blink 1.4s ease-in-out infinite;
}
.pg--live .pg-bolt {
  animation: pg-flash 1.2s ease-out infinite;
}
.pg--live .pg-spark {
  animation: pg-spark 1.2s ease-out infinite;
}
.pg--live .pg-prompt {
  animation: pg-nudge 1.2s ease-in-out infinite;
}
.pg--live .pg-cursor {
  animation: pg-cursor 0.6s steps(1, end) infinite;
}
.pg--live .pg-shield {
  animation: pg-pulse 1.6s ease-in-out infinite;
}
.pg--live .pg-tick {
  animation: pg-draw 1.6s cubic-bezier(0.6, 0, 0.3, 1) infinite;
}
.pg--live .pg-wave {
  animation: pg-flow 1s linear infinite;
}
.pg--live .pg-wave--2 {
  animation-duration: 1.4s;
}
.pg--live .pg-plane {
  animation: pg-fly 1.6s cubic-bezier(0.55, 0, 0.45, 1) infinite;
}
.pg--live .pg-layer--1 {
  animation: pg-lift-1 1.4s ease-in-out infinite;
}
.pg--live .pg-layer--3 {
  animation: pg-lift-3 1.4s ease-in-out infinite;
}
.pg--live .pg-gust {
  animation: pg-gust 1.3s ease-in-out infinite;
}
.pg--live .pg-gust--2 {
  animation-delay: 0.15s;
}
.pg--live .pg-gust--3 {
  animation-delay: 0.3s;
}
.pg--live .pg-key {
  transform-origin: 33% 50%;
  animation: pg-key 1.4s cubic-bezier(0.45, 0, 0.3, 1) infinite;
}
.pg--live .pg-link--a {
  animation: pg-part-a 1.3s cubic-bezier(0.5, 0, 0.3, 1.4) infinite;
}
.pg--live .pg-link--b {
  animation: pg-part-b 1.3s cubic-bezier(0.5, 0, 0.3, 1.4) infinite;
}
.pg--live .pg-plug {
  animation: pg-plug 1.4s cubic-bezier(0.5, 0, 0.3, 1) infinite;
}
.pg--live .pg-plug + .pg-spark {
  animation: pg-plug-spark 1.4s ease-out infinite;
}

/* The two meridians turn like a globe: one narrows to a line as the other opens */
@keyframes pg-turn-a {
  0%,
  100% {
    transform: scaleX(1);
  }
  50% {
    transform: scaleX(0);
  }
}
@keyframes pg-turn-b {
  0%,
  100% {
    transform: scaleX(0);
  }
  50% {
    transform: scaleX(1);
  }
}
@keyframes pg-shackle {
  0%,
  15%,
  100% {
    transform: translateY(0);
  }
  40%,
  60% {
    transform: translateY(-2.4px) rotate(-8deg);
  }
  80% {
    transform: translateY(0.4px);
  }
}
@keyframes pg-blink {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.35;
  }
}
@keyframes pg-flash {
  0%,
  36%,
  60%,
  100% {
    transform: scale(1);
    opacity: 1;
  }
  12% {
    transform: scale(1.18) rotate(-6deg);
  }
  24% {
    opacity: 0.45;
  }
  48% {
    opacity: 0.6;
  }
}
@keyframes pg-spark {
  0%,
  10% {
    opacity: 0;
    transform: scale(0.6);
  }
  25% {
    opacity: 1;
    transform: scale(1.1);
  }
  60%,
  100% {
    opacity: 0;
    transform: scale(1.3);
  }
}
@keyframes pg-nudge {
  0%,
  100% {
    transform: translateX(0);
  }
  40% {
    transform: translateX(1.6px);
  }
}
@keyframes pg-cursor {
  0% {
    opacity: 1;
  }
  50% {
    opacity: 0;
  }
}
@keyframes pg-pulse {
  0%,
  60%,
  100% {
    transform: scale(1);
  }
  20% {
    transform: scale(1.08);
  }
  40% {
    transform: scale(0.97);
  }
}
@keyframes pg-draw {
  0%,
  10% {
    stroke-dashoffset: 1;
  }
  55%,
  100% {
    stroke-dashoffset: 0;
  }
}
/* One wavelength (7.2 units) to the left: the wave seems to run on for ever */
@keyframes pg-flow {
  0% {
    transform: translateX(0);
  }
  100% {
    transform: translateX(-7.2px);
  }
}
@keyframes pg-fly {
  0%,
  100% {
    transform: translate(0, 0);
    opacity: 1;
  }
  40% {
    transform: translate(14px, -14px) scale(0.7);
    opacity: 0;
  }
  41% {
    transform: translate(-14px, 14px) scale(0.7);
    opacity: 0;
  }
  80% {
    transform: translate(1px, -1px);
    opacity: 1;
  }
}
@keyframes pg-lift-1 {
  0%,
  100% {
    transform: translateY(0);
  }
  45%,
  55% {
    transform: translateY(-2.6px);
  }
}
@keyframes pg-lift-3 {
  0%,
  100% {
    transform: translateY(0);
  }
  45%,
  55% {
    transform: translateY(2px);
  }
}
/* A gust runs out to the right, then the next one comes in from the left */
@keyframes pg-gust {
  0%,
  100% {
    stroke-dashoffset: 0;
  }
  50% {
    stroke-dashoffset: -1;
  }
  50.1% {
    stroke-dashoffset: 1;
  }
}
@keyframes pg-key {
  0%,
  100% {
    transform: rotate(0);
  }
  30% {
    transform: rotate(-28deg);
  }
  55% {
    transform: rotate(10deg);
  }
  75% {
    transform: rotate(-4deg);
  }
}
@keyframes pg-part-a {
  0%,
  70%,
  100% {
    transform: translate(0, 0);
  }
  40% {
    transform: translate(1.8px, -1.8px);
  }
}
@keyframes pg-part-b {
  0%,
  70%,
  100% {
    transform: translate(0, 0);
  }
  40% {
    transform: translate(-1.8px, 1.8px);
  }
}
@keyframes pg-plug {
  0%,
  65%,
  100% {
    transform: translateY(0);
  }
  35% {
    transform: translateY(2.4px);
  }
  50% {
    transform: translateY(-1.4px);
  }
}
@keyframes pg-plug-spark {
  0%,
  45% {
    opacity: 0;
    transform: scale(0.6);
  }
  55% {
    opacity: 1;
    transform: scale(1.1);
  }
  85%,
  100% {
    opacity: 0;
    transform: scale(1.3);
  }
}
@keyframes pg-soft-glow {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.6;
  }
}
@media (prefers-reduced-motion: reduce) {
  .pg,
  .pg * {
    animation: none !important;
    transition: none !important;
  }
  .pg--live {
    transform: none;
  }
  .pg--live .pg__svg {
    animation: pg-soft-glow 1.2s ease-in-out infinite !important;
  }
}

/* Tones: the iOS system colours, light and dark */
.pg--blue {
  --tile: #007aff;
}
.pg--green {
  --tile: #34c759;
}
.pg--orange {
  --tile: #ff9500;
}
.pg--gray {
  --tile: #8e8e93;
}
.pg--red {
  --tile: #ff3b30;
}
.pg--purple {
  --tile: #af52de;
}
.pg--teal {
  --tile: #30b0c7;
}
.pg--indigo {
  --tile: #5856d6;
}
.pg--mint {
  --tile: #00c7be;
}
.pg--yellow {
  --tile: #ffcc00;
}
html.app-dark .pg--blue {
  --tile: #0a84ff;
}
html.app-dark .pg--green {
  --tile: #30d158;
}
html.app-dark .pg--orange {
  --tile: #ff9f0a;
}
html.app-dark .pg--gray {
  --tile: #98989d;
}
html.app-dark .pg--red {
  --tile: #ff453a;
}
html.app-dark .pg--purple {
  --tile: #bf5af2;
}
html.app-dark .pg--teal {
  --tile: #40c8e0;
}
html.app-dark .pg--indigo {
  --tile: #5e5ce6;
}
html.app-dark .pg--mint {
  --tile: #63e6e2;
}
html.app-dark .pg--yellow {
  --tile: #ffd60a;
}
</style>

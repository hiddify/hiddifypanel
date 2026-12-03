<template>
  <!-- A service's tile in the Public Ports lists: an iOS Settings-like coloured square with a vector glyph -->
  <span class="pg" :class="`pg--${look.tone}`" aria-hidden="true">
    <svg viewBox="0 0 24 24">
      <g v-if="look.glyph === 'globe'">
        <circle cx="12" cy="12" r="8.4" />
        <path d="M3.8 12h16.4" />
        <path d="M12 3.6c2.4 2.3 3.6 5.1 3.6 8.4s-1.2 6.1-3.6 8.4c-2.4-2.3-3.6-5.1-3.6-8.4s1.2-6.1 3.6-8.4z" />
      </g>
      <g v-else-if="look.glyph === 'lock'">
        <rect class="pg-soft" x="5" y="10.4" width="14" height="10" rx="2.6" />
        <path d="M8.2 10.4V8a3.8 3.8 0 0 1 7.6 0v2.4" />
        <circle class="pg-fill" cx="12" cy="15.4" r="1.3" />
      </g>
      <g v-else-if="look.glyph === 'bolt'">
        <path class="pg-fill" d="M13.4 2.8 5.6 13.4h5.6l-.8 7.8 7.8-10.6h-5.6z" />
      </g>
      <g v-else-if="look.glyph === 'terminal'">
        <rect class="pg-soft" x="3.4" y="4.6" width="17.2" height="14.8" rx="3" />
        <path d="m7.4 9.4 2.8 2.6-2.8 2.6" />
        <path d="M12.6 15h4" />
      </g>
      <g v-else-if="look.glyph === 'shield'">
        <path class="pg-soft" d="M12 3.3 19 6v5.4c0 4.4-3 7.8-7 9.3-4-1.5-7-4.9-7-9.3V6z" />
        <path d="M12 8.2v8" />
        <path d="M8.6 11.2h6.8" />
      </g>
      <g v-else-if="look.glyph === 'wave'">
        <path d="M3 9.2c1.6-1.6 3.2-1.6 4.8 0s3.2 1.6 4.8 0 3.2-1.6 4.8 0 2.4 1.2 3.6.6" />
        <path d="M3 14.8c1.6-1.6 3.2-1.6 4.8 0s3.2 1.6 4.8 0 3.2-1.6 4.8 0 2.4 1.2 3.6.6" />
      </g>
      <g v-else-if="look.glyph === 'plane'">
        <path class="pg-soft" d="M20.6 3.6 3.4 10.4l6.4 2.6 2.6 6.4z" />
        <path d="m9.8 13 4.4-4.4" />
      </g>
      <g v-else-if="look.glyph === 'layers'">
        <path class="pg-soft" d="m12 3.6 8.4 4.2-8.4 4.2-8.4-4.2z" />
        <path d="m3.6 12 8.4 4.2 8.4-4.2" />
        <path d="m3.6 16.2 8.4 4.2 8.4-4.2" />
      </g>
      <g v-else-if="look.glyph === 'wind'">
        <path d="M3.6 9.4h10.2a2.6 2.6 0 1 0-2.6-2.6" />
        <path d="M3.6 14.6h13.6a2.6 2.6 0 1 1-2.6 2.6" />
        <path d="M3.6 12h6" />
      </g>
      <g v-else-if="look.glyph === 'key'">
        <circle class="pg-soft" cx="8.4" cy="12" r="4.4" />
        <path d="M12.8 12h7.6" />
        <path d="M17.6 12v3" />
        <path d="M20.4 12v2.2" />
      </g>
      <g v-else-if="look.glyph === 'link'">
        <path d="M10.2 13.8a3.6 3.6 0 0 0 5.1 0l3.2-3.2a3.6 3.6 0 0 0-5.1-5.1l-1.1 1.1" />
        <path d="M13.8 10.2a3.6 3.6 0 0 0-5.1 0l-3.2 3.2a3.6 3.6 0 0 0 5.1 5.1l1.1-1.1" />
      </g>
      <g v-else>
        <path d="M9 3.6v4.2M15 3.6v4.2" />
        <path class="pg-soft" d="M6.6 7.8h10.8v3.4a5.4 5.4 0 0 1-10.8 0z" />
        <path d="M12 16.6v3.8" />
      </g>
    </svg>
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ service: string }>()

type Tone = 'blue' | 'green' | 'orange' | 'gray' | 'red' | 'purple' | 'teal' | 'indigo' | 'mint' | 'yellow'
type Glyph = 'globe' | 'lock' | 'bolt' | 'terminal' | 'shield' | 'wave' | 'plane' | 'layers' | 'wind' | 'key' | 'link' | 'plug'

/** What a port is for, by its service's name: the glyph and the colour of its tile. */
const LOOKS: [RegExp, Glyph, Tone][] = [
  [/^https?$/, 'globe', 'blue'],
  [/^tls$/, 'lock', 'green'],
  [/^quic$/, 'bolt', 'orange'],
  [/ssh/, 'terminal', 'gray'],
  [/wireguard|warp/, 'shield', 'red'],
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
  color: #fff;
  background: linear-gradient(180deg, color-mix(in srgb, var(--tile) 72%, #fff), var(--tile));
  box-shadow:
    inset 0 0 0 0.5px rgba(0, 0, 0, 0.06),
    0 1px 2px rgba(0, 0, 0, 0.08);
}
.pg svg {
  width: 18px;
  height: 18px;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.pg-fill {
  fill: currentColor;
  stroke: none;
}
.pg-soft {
  fill: rgba(255, 255, 255, 0.2);
}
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

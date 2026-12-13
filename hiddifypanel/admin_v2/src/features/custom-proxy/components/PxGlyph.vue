<script setup lang="ts">
import { computed } from 'vue'

/**
 * Line glyphs on a 24-unit grid (SF Symbols-like: round caps and joins, 1.8 stroke): one per proxy mode, plus the
 * few UI glyphs of the Proxies page.
 */
const props = withDefaults(defineProps<{ name: string; size?: number | string }>(), { size: 20 })

const PATHS: Record<string, string[]> = {
  // L7 gateway: a globe whose traffic is routed by its web layer (a globe with a layered band)
  mode_l7: [
    'M12 20.5a8.5 8.5 0 1 0 0-17 8.5 8.5 0 0 0 0 17z',
    'M3.5 12h17',
    'M12 3.5c2.3 2.4 3.4 5.2 3.4 8.5s-1.1 6.1-3.4 8.5',
    'M12 3.5C9.7 5.9 8.6 8.7 8.6 12s1.1 6.1 3.4 8.5',
  ],
  // SNI gateway: a padlock with a route through it
  mode_sni: [
    'M7 10.5V8a5 5 0 0 1 10 0v2.5',
    'M6.5 10.5h11a1.5 1.5 0 0 1 1.5 1.5v6.5a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 5 18.5V12a1.5 1.5 0 0 1 1.5-1.5z',
    'M9 15.25h6',
    'M13.25 13.5 15 15.25l-1.75 1.75',
  ],
  // DNS gateway: a name tag being looked up
  mode_dns: [
    'M10.5 17.5a7 7 0 1 0 0-14 7 7 0 0 0 0 14z',
    'M15.5 15.5 20.5 20.5',
    'M7.5 9h6',
    'M7.5 12h4',
  ],
  // direct IP: a server with its address port
  mode_ip: [
    'M4.5 4h15a1.5 1.5 0 0 1 1.5 1.5v4A1.5 1.5 0 0 1 19.5 11h-15A1.5 1.5 0 0 1 3 9.5v-4A1.5 1.5 0 0 1 4.5 4z',
    'M4.5 13h15a1.5 1.5 0 0 1 1.5 1.5v4a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18.5v-4A1.5 1.5 0 0 1 4.5 13z',
    'M7 7.5h.01',
    'M7 16.5h.01',
    'M11 7.5h6',
    'M11 16.5h6',
  ],
  // public ports: a plug
  mode_ports: ['M9 3.5v4', 'M15 3.5v4', 'M6.5 7.5h11V11a5.5 5.5 0 0 1-11 0z', 'M12 16.5v4'],
  // no inbound: an arrow leaving a box (a client-only proxy)
  mode_out: ['M13 4.5H6.5A1.5 1.5 0 0 0 5 6v12a1.5 1.5 0 0 0 1.5 1.5H18a1.5 1.5 0 0 0 1.5-1.5v-6.5', 'M11 13l8.5-8.5', 'M14.5 4.5h5v5'],
  all: ['M4 4h6.5v6.5H4z', 'M13.5 4H20v6.5h-6.5z', 'M4 13.5h6.5V20H4z', 'M13.5 13.5H20V20h-6.5z'],
  search: ['M10.5 17.5a7 7 0 1 0 0-14 7 7 0 0 0 0 14z', 'M15.5 15.5 20.5 20.5'],
  close: ['M7 7l10 10', 'M17 7 7 17'],
  refresh: ['M19.5 12a7.5 7.5 0 1 1-2.2-5.3', 'M19.5 4.5v4h-4'],
  plus: ['M12 5v14', 'M5 12h14'],
  more: ['M6 12h.01', 'M12 12h.01', 'M18 12h.01'],
  duplicate: ['M9 9.5A1.5 1.5 0 0 1 10.5 8h8A1.5 1.5 0 0 1 20 9.5v9a1.5 1.5 0 0 1-1.5 1.5h-8A1.5 1.5 0 0 1 9 18.5z', 'M15.5 5A1.5 1.5 0 0 0 14 3.5H5.5A1.5 1.5 0 0 0 4 5v9a1.5 1.5 0 0 0 1.5 1.5H6', 'M14.5 11.5v5', 'M12 14h5'],
  trash: ['M4.5 6.5h15', 'M9.5 6.5V5a1.5 1.5 0 0 1 1.5-1.5h2A1.5 1.5 0 0 1 14.5 5v1.5', 'M6.5 6.5l.9 12.6A1.5 1.5 0 0 0 8.9 20.5h6.2a1.5 1.5 0 0 0 1.5-1.4l.9-12.6', 'M10.25 10.5v6', 'M13.75 10.5v6'],
  chevron: ['M9.5 6l6 6-6 6'],
  lock: ['M7.5 10.5V8a4.5 4.5 0 0 1 9 0v2.5', 'M6.5 10.5h11a1.5 1.5 0 0 1 1.5 1.5v7a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 5 19v-7a1.5 1.5 0 0 1 1.5-1.5z'],
  // identity: a tag
  tag: ['M3.5 11.6V4.5a1 1 0 0 1 1-1h7.1a1 1 0 0 1 .7.3l8.2 8.2a1 1 0 0 1 0 1.4l-7.1 7.1a1 1 0 0 1-1.4 0l-8.2-8.2a1 1 0 0 1-.3-.7z', 'M8 8h.01'],
  // connection: two linked rings
  link: ['M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1 1', 'M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1-1'],
  // routing: a branching route
  route: ['M6 20.5V14a4 4 0 0 1 4-4h8', 'M15 7l3 3-3 3', 'M6 3.5v6'],
  // server
  server: ['M4.5 4h15a1.5 1.5 0 0 1 1.5 1.5v4A1.5 1.5 0 0 1 19.5 11h-15A1.5 1.5 0 0 1 3 9.5v-4A1.5 1.5 0 0 1 4.5 4z', 'M4.5 13h15a1.5 1.5 0 0 1 1.5 1.5v4a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18.5v-4A1.5 1.5 0 0 1 4.5 13z', 'M7 7.5h.01', 'M7 16.5h.01'],
  // code (a template)
  code: ['M8.5 8 4.5 12l4 4', 'M15.5 8l4 4-4 4', 'M13.5 5.5l-3 13'],
  // client: a phone
  client: ['M7.5 3h9A1.5 1.5 0 0 1 18 4.5v15a1.5 1.5 0 0 1-1.5 1.5h-9A1.5 1.5 0 0 1 6 19.5v-15A1.5 1.5 0 0 1 7.5 3z', 'M10.5 17.5h3'],
  down: ['M7 10l5 5 5-5'],
  check: ['M5 12.5l4.5 4.5L19 7.5'],
  // the shared proxy every client gets (a sparkle)
  common: ['M12 3.5v17', 'M4.6 7.75l14.8 8.5', 'M4.6 16.25l14.8-8.5'],
  // changed from the catalog (a pencil)
  edited: ['M15 5l4 4', 'M4 20l1-4.5L15.5 5a1.4 1.4 0 0 1 2 0l1.5 1.5a1.4 1.4 0 0 1 0 2L8.5 19z'],
  // generate all configs (a box with an arrow out)
  export: ['M12 14.5V3.5', 'M8 7.5l4-4 4 4', 'M5 12.5v6A1.5 1.5 0 0 0 6.5 20h11a1.5 1.5 0 0 0 1.5-1.5v-6'],
  // back to the catalog's defaults (an arrow turning back)
  reset: ['M4.5 12a7.5 7.5 0 1 0 2.2-5.3', 'M4.5 4.5v4h4'],
}

const paths = computed(() => PATHS[props.name] ?? PATHS.mode_l7)
</script>

<template>
  <svg
    class="px-glyph"
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.8"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
    focusable="false"
  >
    <path v-for="(d, i) in paths" :key="i" :d="d" />
  </svg>
</template>

<style scoped>
.px-glyph {
  display: block;
  flex: none;
}
</style>

<script setup lang="ts">
import { computed } from 'vue'

/**
 * Line glyphs on a 24-unit grid (SF Symbols-like: round caps and joins, 1.8 stroke): one per template category,
 * plus the few UI glyphs of the Templates page.
 */
const props = withDefaults(defineProps<{ name: string; size?: number | string }>(), { size: 20 })

const PATHS: Record<string, string[]> = {
  // server rack with an arrow coming in
  server_inbound: [
    'M4.5 4h15a1.5 1.5 0 0 1 1.5 1.5v3a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 8.5v-3A1.5 1.5 0 0 1 4.5 4z',
    'M4.5 14h7',
    'M3 15.5v3A1.5 1.5 0 0 0 4.5 20h7',
    'M7 7h.01',
    'M21 17h-6.5',
    'M17 14.5 14.5 17l2.5 2.5',
  ],
  // phone with an arrow going out
  client_outbound: [
    'M7.5 3h6A1.5 1.5 0 0 1 15 4.5v15a1.5 1.5 0 0 1-1.5 1.5h-6A1.5 1.5 0 0 1 6 19.5v-15A1.5 1.5 0 0 1 7.5 3z',
    'M9.5 18h2',
    'M15 11h6',
    'M18.5 8.5 21 11l-2.5 2.5',
  ],
  // stacked layers
  base_config: ['M12 3.5 3.5 8 12 12.5 20.5 8z', 'M3.5 12 12 16.5 20.5 12', 'M3.5 16 12 20.5 20.5 16'],
  doc: ['M6.5 3h7l4.5 4.5V19.5A1.5 1.5 0 0 1 16.5 21h-10A1.5 1.5 0 0 1 5 19.5v-15A1.5 1.5 0 0 1 6.5 3z', 'M13.5 3v4.5H18', 'M8.5 13h7', 'M8.5 16.5h5'],
  all: ['M4 4h6.5v6.5H4z', 'M13.5 4H20v6.5h-6.5z', 'M4 13.5h6.5V20H4z', 'M13.5 13.5H20V20h-6.5z'],
  search: ['M10.5 17.5a7 7 0 1 0 0-14 7 7 0 0 0 0 14z', 'M15.5 15.5 20.5 20.5'],
  close: ['M7 7l10 10', 'M17 7 7 17'],
  refresh: ['M19.5 12a7.5 7.5 0 1 1-2.2-5.3', 'M19.5 4.5v4h-4'],
  plus: ['M12 5v14', 'M5 12h14'],
  duplicate: ['M9 9.5A1.5 1.5 0 0 1 10.5 8h8A1.5 1.5 0 0 1 20 9.5v9a1.5 1.5 0 0 1-1.5 1.5h-8A1.5 1.5 0 0 1 9 18.5z', 'M15.5 5A1.5 1.5 0 0 0 14 3.5H5.5A1.5 1.5 0 0 0 4 5v9a1.5 1.5 0 0 0 1.5 1.5H6', 'M14.5 11.5v5', 'M12 14h5'],
  trash: ['M4.5 6.5h15', 'M9.5 6.5V5a1.5 1.5 0 0 1 1.5-1.5h2A1.5 1.5 0 0 1 14.5 5v1.5', 'M6.5 6.5l.9 12.6A1.5 1.5 0 0 0 8.9 20.5h6.2a1.5 1.5 0 0 0 1.5-1.4l.9-12.6', 'M10.25 10.5v6', 'M13.75 10.5v6'],
  chevron: ['M9.5 6l6 6-6 6'],
}

const paths = computed(() => PATHS[props.name] ?? PATHS.doc)
</script>

<template>
  <svg
    class="tpl-glyph"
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
.tpl-glyph {
  display: block;
  flex: none;
}
</style>

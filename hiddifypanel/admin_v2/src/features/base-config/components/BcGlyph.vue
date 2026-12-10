<script setup lang="ts">
import { computed } from 'vue'

/**
 * Line glyphs on a 24-unit grid (SF Symbols-like: round caps and joins, 1.8 stroke) for the Base Configs page:
 * one per side (server, client) and the page's few UI glyphs.
 */
const props = withDefaults(defineProps<{ name: string; size?: number | string }>(), { size: 20 })

const PATHS: Record<string, string[]> = {
  // a server rack: two units with their lights
  server: [
    'M4.5 3.5h15A1.5 1.5 0 0 1 21 5v4a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 9V5a1.5 1.5 0 0 1 1.5-1.5z',
    'M4.5 13.5h15A1.5 1.5 0 0 1 21 15v4a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 19v-4a1.5 1.5 0 0 1 1.5-1.5z',
    'M7 7h.01',
    'M7 17h.01',
    'M11 7h6',
    'M11 17h6',
  ],
  // a phone
  client: ['M8 2.5h8A1.5 1.5 0 0 1 17.5 4v16a1.5 1.5 0 0 1-1.5 1.5H8A1.5 1.5 0 0 1 6.5 20V4A1.5 1.5 0 0 1 8 2.5z', 'M11 18.5h2'],
  // a config file with braces
  config: [
    'M6.5 3h7l4.5 4.5V19.5A1.5 1.5 0 0 1 16.5 21h-10A1.5 1.5 0 0 1 5 19.5v-15A1.5 1.5 0 0 1 6.5 3z',
    'M13.5 3v4.5H18',
    'M10 11.5 c -0.9 0 -1.3 0.4 -1.3 1.2 v 0.6 c 0 0.5 -0.3 0.8 -0.8 0.8 c 0.5 0 0.8 0.3 0.8 0.8 v 0.6 c 0 0.8 0.4 1.2 1.3 1.2',
    'M14 11.5 c 0.9 0 1.3 0.4 1.3 1.2 v 0.6 c 0 0.5 0.3 0.8 0.8 0.8 c -0.5 0 -0.8 0.3 -0.8 0.8 v 0.6 c 0 0.8 -0.4 1.2 -1.3 1.2',
  ],
  search: ['M10.5 17.5a7 7 0 1 0 0-14 7 7 0 0 0 0 14z', 'M15.5 15.5 20.5 20.5'],
  close: ['M7 7l10 10', 'M17 7 7 17'],
  refresh: ['M19.5 12a7.5 7.5 0 1 1-2.2-5.3', 'M19.5 4.5v4h-4'],
  plus: ['M12 5v14', 'M5 12h14'],
  duplicate: [
    'M9 9.5A1.5 1.5 0 0 1 10.5 8h8A1.5 1.5 0 0 1 20 9.5v9a1.5 1.5 0 0 1-1.5 1.5h-8A1.5 1.5 0 0 1 9 18.5z',
    'M15.5 5A1.5 1.5 0 0 0 14 3.5H5.5A1.5 1.5 0 0 0 4 5v9a1.5 1.5 0 0 0 1.5 1.5H6',
    'M14.5 11.5v5',
    'M12 14h5',
  ],
  trash: [
    'M4.5 6.5h15',
    'M9.5 6.5V5a1.5 1.5 0 0 1 1.5-1.5h2A1.5 1.5 0 0 1 14.5 5v1.5',
    'M6.5 6.5l.9 12.6A1.5 1.5 0 0 0 8.9 20.5h6.2a1.5 1.5 0 0 0 1.5-1.4l.9-12.6',
    'M10.25 10.5v6',
    'M13.75 10.5v6',
  ],
  chevron: ['M9.5 6l6 6-6 6'],
}

const paths = computed(() => PATHS[props.name] ?? PATHS.config)
</script>

<template>
  <svg
    class="bc-glyph"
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
.bc-glyph {
  display: block;
  flex: none;
}
</style>

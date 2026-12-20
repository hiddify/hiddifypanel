<script setup lang="ts">
/** Text with the first match of a search query highlighted (case-insensitive), as in the users and admins lists. */
import { computed } from 'vue'

const props = withDefaults(defineProps<{ text: string; query?: string }>(), { query: '' })

const parts = computed(() => {
  const q = props.query.trim().toLowerCase()
  const at = q ? props.text.toLowerCase().indexOf(q) : -1
  if (at < 0) return null
  return [props.text.slice(0, at), props.text.slice(at, at + q.length), props.text.slice(at + q.length)]
})
</script>

<!-- on one line: whitespace around <mark> would show as a space in the name -->
<template><template v-if="parts">{{ parts[0] }}<mark class="mark-text">{{ parts[1] }}</mark>{{ parts[2] }}</template><template v-else>{{ text }}</template></template>

<style scoped>
.mark-text {
  padding: 0 0.1rem;
  border-radius: 3px;
  color: inherit;
  background: color-mix(in srgb, var(--p-amber-400, #fbbf24) 45%, transparent);
}
</style>

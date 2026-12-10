<script setup lang="ts">
/** One count of a backup's part (users, admins, domains...): a tile tinted in the part's colour, its live glyph in a
 *  badge of that colour (alive while the tile is hovered or tapped), the number, and the label in a darker shade.
 *  `off`: this part will not be brought back (its restore option is off): the tile turns a faint gray. */
import BackupGlyph from '@/features/backup/components/BackupGlyph.vue'
import { COUNT_LOOK, type CountKey } from '@/features/backup/parts'

defineProps<{ kind: CountKey; n: number; label: string; off?: boolean }>()
</script>

<template>
  <div class="ct" :class="{ 'ct--off': off }" :style="{ '--c': COUNT_LOOK[kind].color, '--ct': COUNT_LOOK[kind].text }">
    <span class="ct__icon"><BackupGlyph :name="COUNT_LOOK[kind].glyph" host=".ct" /></span>
    <b>{{ n.toLocaleString() }}</b>
    <span class="ct__label">{{ label }}</span>
  </div>
</template>

<style scoped>
.ct {
  display: grid;
  grid-template-columns: auto 1fr;
  grid-template-rows: auto auto;
  column-gap: 0.6rem;
  align-items: center;
  padding: 0.55rem 0.7rem;
  border-radius: 13px;
  border: 1px solid color-mix(in srgb, var(--c) 18%, transparent);
  background: color-mix(in srgb, var(--c) 7%, var(--p-content-background));
}
.ct__icon {
  grid-row: span 2;
  display: grid;
  place-items: center;
  width: 2.1rem;
  height: 2.1rem;
  border-radius: 10px;
  font-size: 1rem;
  background: color-mix(in srgb, var(--c) 16%, transparent);
  color: var(--c);
}
.ct b {
  font-size: 1.08rem;
  font-variant-numeric: tabular-nums;
}
.ct__label {
  font-size: 0.74rem;
  font-weight: 500;
  color: var(--ct);
}
/* Not restored: the whole tile faint and gray (its colour drained, not just dimmed) */
.ct {
  transition:
    filter 0.3s ease,
    opacity 0.3s ease;
}
.ct--off {
  filter: grayscale(1);
  opacity: 0.45;
}
/* On the dark page the darker shade is too dark: the colour mixed with the (light) text colour */
html.app-dark .ct__label {
  color: color-mix(in srgb, var(--c) 55%, var(--p-text-color));
}
</style>

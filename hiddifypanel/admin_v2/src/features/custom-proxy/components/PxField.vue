<template>
  <!-- one row of a section: its label (and the built-in "Override" switch), the control, a hint under it -->
  <div class="pxf" :class="{ 'is-stacked': stacked, 'is-inline': inline }">
    <div class="pxf__label">
      <label :for="inputId || undefined" class="pxf__title">{{ label }}</label>
      <button
        v-if="overridable"
        type="button"
        class="pxf__override"
        :class="{ 'is-on': overridden }"
        role="switch"
        :aria-checked="overridden"
        :title="overridden ? t('proxy.overrideOn') : t('proxy.overrideOff')"
        @click="emit('update:overridden', !overridden)"
      >
        <PxGlyph :name="overridden ? 'edited' : 'lock'" :size="12" />
        <span>{{ t('proxy.fieldOverride') }}</span>
      </button>
    </div>
    <div class="pxf__control">
      <slot />
      <p v-if="hint" class="pxf__hint">{{ hint }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import PxGlyph from './PxGlyph.vue'

withDefaults(
  defineProps<{
    label: string
    inputId?: string
    hint?: string
    /** A built-in proxy's field that can take the admin's own value: the Override switch beside the label */
    overridable?: boolean
    overridden?: boolean
    /** Label above the control at any width (wide controls: a code editor, chips) */
    stacked?: boolean
    /** Label and a small control (a switch) on one line at any width */
    inline?: boolean
  }>(),
  { inputId: '', hint: '', overridable: false, overridden: false, stacked: false, inline: false },
)
const emit = defineEmits<{ 'update:overridden': [value: boolean] }>()
const { t } = useI18n()
</script>

<style scoped>
.pxf {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 0.45rem;
  padding: 0.75rem 0.95rem;
}
/* the hairline under each row (the section card hides the last one) */
.pxf {
  border-bottom: 1px solid color-mix(in srgb, var(--p-content-border-color) 65%, transparent);
}
/* a wide card: the label beside the control */
@container (min-width: 560px) {
  .pxf:not(.is-stacked) {
    grid-template-columns: 11.5rem minmax(0, 1fr);
    align-items: start;
    gap: 1rem;
  }
  .pxf:not(.is-stacked) .pxf__label {
    padding-top: 0.55rem;
    flex-direction: column;
    align-items: flex-start;
  }
}
.pxf.is-inline {
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
}
.pxf.is-inline .pxf__label {
  padding-top: 0;
}
.pxf__label {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem 0.55rem;
  min-width: 0;
}
.pxf__title {
  font-size: 0.9rem;
  font-weight: 600;
  color: var(--p-text-color);
}
.pxf__control {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}
.pxf__hint {
  margin: 0;
  font-size: 0.76rem;
  line-height: 1.4;
  color: var(--p-text-muted-color);
}
/* the Override switch: grey and locked (the catalog's value), orange when the admin's own value is used */
.pxf__override {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  height: 1.45rem;
  padding-inline: 0.45rem 0.55rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
  background: color-mix(in srgb, var(--p-text-color) 7%, transparent);
  cursor: pointer;
  transition:
    background-color 0.25s ease,
    color 0.25s ease,
    transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1);
}
.pxf__override:active {
  transform: scale(0.94);
}
.pxf__override:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.pxf__override.is-on {
  color: #b25f00;
  background: color-mix(in srgb, #ff9f0a 18%, transparent);
}
.app-dark .pxf__override.is-on {
  color: #ffb340;
}
@media (prefers-reduced-motion: reduce) {
  .pxf__override {
    transition: none;
  }
}
</style>

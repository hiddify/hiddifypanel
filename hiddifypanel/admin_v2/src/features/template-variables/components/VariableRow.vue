<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import type { TemplateVariable } from '@/core/api/generated'
import { variableInsertSnippet } from '@/shared/utils/variable-insert-snippet'
import { iconizeHtml } from '@/shared/utils/emoji-icons'
import VarGlyph from './VarGlyph.vue'
import { observeRowSize, unobserveRowSize } from './row-resize'

/** One variable as an inset-list cell: label, access path, current value, description and a copy button. */
const props = defineProps<{ variable: TemplateVariable }>()

const { t } = useI18n()
const toast = useToast()

const snippet = computed(() => variableInsertSnippet(props.variable))

const valueText = computed(() => {
  const value = props.variable.value
  if (value === null || value === undefined || value === '') return ''
  if (typeof value === 'string') return value
  if (typeof value === 'boolean' || typeof value === 'number') return String(value)
  try {
    return JSON.stringify(value)
  } catch {
    return String(value)
  }
})
const valueKind = computed(() => {
  const value = props.variable.value
  if (typeof value === 'boolean') return value ? 'on' : 'off'
  if (typeof value === 'number') return 'number'
  return valueText.value ? 'text' : 'empty'
})

/*
 * Long text is clamped (the value to one line, the description to two); a tap on the cell shows it whole, and the
 * title becomes a button for the keyboard and screen readers. Whether anything is cut depends on the width, so it
 * is measured, again when the cell is resized.
 */
const rowEl = ref<HTMLElement | null>(null)
const valueEl = ref<HTMLElement | null>(null)
const descEl = ref<HTMLElement | null>(null)
const open = ref(false)
const clipped = ref(false)
function measure() {
  if (open.value) return // open text is not cut: keep the last answer, so the cell can be closed again
  const v = valueEl.value
  const d = descEl.value
  clipped.value = Boolean((v && v.scrollWidth > v.clientWidth + 1) || (d && d.scrollHeight > d.clientHeight + 1))
}
const expandable = computed(() => clipped.value || open.value)
onMounted(() => {
  measure()
  if (rowEl.value) observeRowSize(rowEl.value, measure)
})
// the values arrive after the names: measure the new text
watch(
  () => [valueText.value, props.variable.description],
  () => nextTick(measure),
)
onBeforeUnmount(() => rowEl.value && unobserveRowSize(rowEl.value))

function toggle() {
  if (!expandable.value) return
  // selecting text in this cell (to copy a part of it) does not open or close it
  const sel = window.getSelection()
  if (sel && !sel.isCollapsed && rowEl.value?.contains(sel.anchorNode)) return
  open.value = !open.value
}

const copied = ref(false)
let copiedTimer: ReturnType<typeof setTimeout> | undefined
async function copy() {
  try {
    await navigator.clipboard.writeText(snippet.value)
    copied.value = true
    clearTimeout(copiedTimer)
    copiedTimer = setTimeout(() => (copied.value = false), 1600)
    toast.add({ severity: 'success', summary: t('common.copied'), detail: snippet.value, life: 1800 })
  } catch {
    toast.add({ severity: 'warn', summary: t('templateVariables.copyFailed'), detail: snippet.value, life: 5000 })
  }
}
onBeforeUnmount(() => clearTimeout(copiedTimer))
</script>

<template>
  <li
    ref="rowEl"
    class="tv-row"
    :class="{ 'is-open': open, 'is-expandable': expandable }"
    @click="toggle"
  >
    <button v-if="expandable" type="button" class="tv-row__title tv-row__toggle" :aria-expanded="open" @click.stop="toggle">
      {{ variable.label }}
    </button>
    <div v-else class="tv-row__title">{{ variable.label }}</div>
    <code class="tv-row__access" dir="ltr">{{ variable.access }}</code>
    <div class="tv-row__value" :class="`is-${valueKind}`" dir="ltr">
      <span v-if="valueKind === 'on' || valueKind === 'off'" class="tv-row__dot" aria-hidden="true" />
      <span ref="valueEl" class="tv-row__value-text">{{ valueText || '—' }}</span>
    </div>
    <div v-if="variable.description" ref="descEl" class="tv-row__desc" v-html="iconizeHtml(variable.description)" />
    <button
      type="button"
      class="tv-row__copy"
      :class="{ 'is-done': copied }"
      :aria-label="t('templateVariables.copySnippet', { snippet })"
      :title="snippet"
      @click.stop="copy"
    >
      <Transition name="tv-swap" mode="out-in">
        <VarGlyph :key="copied ? 'check' : 'copy'" :name="copied ? 'check' : 'copy'" :size="18" />
      </Transition>
    </button>
  </li>
</template>

<style scoped>
.tv-row {
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  grid-template-areas:
    'title copy'
    'access copy'
    'value value'
    'desc desc';
  column-gap: 0.75rem;
  row-gap: 0.3rem;
  padding: 0.8rem 1rem;
  transition: background-color 0.2s ease;
}
.tv-row.is-expandable {
  cursor: pointer;
}
.tv-row__toggle {
  padding: 0;
  border: 0;
  background: none;
  font: inherit;
  text-align: start;
  cursor: pointer;
}
.tv-row__toggle:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 3px;
  border-radius: 4px;
}
/* the hairline between cells, inset like an iOS list */
.tv-row + .tv-row::before {
  content: '';
  position: absolute;
  top: 0;
  inset-inline: 1rem 0;
  height: 1px;
  background: var(--tv-separator);
  transform: scaleY(0.6);
}
@media (hover: hover) {
  .tv-row:hover {
    background: var(--tv-hover);
  }
}
.tv-row:active {
  background: var(--tv-hover);
}

.tv-row__title {
  grid-area: title;
  align-self: center;
  min-width: 0;
  font-size: 0.95rem;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--p-text-color);
  overflow-wrap: anywhere;
}

.tv-row__access {
  grid-area: access;
  justify-self: start;
  max-width: 100%;
  padding: 0.12rem 0.5rem;
  border-radius: 7px;
  font-family: ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.78rem;
  line-height: 1.45;
  color: var(--tv-accent);
  background: color-mix(in srgb, var(--tv-accent) 10%, transparent);
  overflow-wrap: anywhere;
  unicode-bidi: isolate;
  text-align: left;
}

.tv-row__value {
  grid-area: value;
  display: flex;
  align-items: center;
  gap: 0.4rem;
  min-width: 0;
  font-family: ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.78rem;
  color: var(--p-text-muted-color);
  unicode-bidi: isolate;
}
.tv-row__value-text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.is-open .tv-row__value-text {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.tv-row__value.is-empty {
  display: none;
}
.tv-row__value.is-on {
  color: #1f9d4c;
}
.tv-row__dot {
  flex: none;
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 50%;
  background: currentColor;
  box-shadow: 0 0 0 3px color-mix(in srgb, currentColor 18%, transparent);
}

.tv-row__desc {
  grid-area: desc;
  min-width: 0;
  font-size: 0.82rem;
  line-height: 1.55;
  color: var(--p-text-muted-color);
  overflow-wrap: anywhere;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.is-open .tv-row__desc {
  display: block;
}
.tv-row__desc :deep(a) {
  color: var(--p-primary-color);
}
.tv-row__desc :deep(p) {
  margin: 0;
}
.tv-row__desc :deep(code) {
  font-size: 0.92em;
  overflow-wrap: anywhere;
}

.tv-row__copy {
  grid-area: copy;
  align-self: center;
  display: grid;
  place-items: center;
  width: 2.25rem;
  height: 2.25rem;
  border: 0;
  border-radius: 50%;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
  cursor: pointer;
  transition:
    transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1),
    background-color 0.2s ease,
    color 0.2s ease;
}
.tv-row__copy:hover {
  background: color-mix(in srgb, var(--p-primary-color) 16%, transparent);
}
.tv-row__copy:active {
  transform: scale(0.88);
}
.tv-row__copy:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.tv-row__copy.is-done {
  color: #fff;
  background: #34c759;
}


.tv-swap-enter-active,
.tv-swap-leave-active {
  transition:
    opacity 0.15s ease,
    transform 0.2s cubic-bezier(0.34, 1.56, 0.64, 1);
}
.tv-swap-enter-from,
.tv-swap-leave-to {
  opacity: 0;
  transform: scale(0.5);
}

/* wide list: the value moves to its own column beside the name */
@container tv-list (min-width: 720px) {
  .tv-row {
    grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr) auto;
    grid-template-areas:
      'title value copy'
      'access value copy'
      'desc desc copy';
    column-gap: 1.25rem;
    padding: 0.85rem 1.25rem;
  }
  .tv-row + .tv-row::before {
    inset-inline-start: 1.25rem;
  }
  .tv-row__value {
    align-self: center;
    justify-content: flex-start;
  }
  .tv-row__value.is-empty {
    display: flex;
    opacity: 0.45;
  }
}

@media (prefers-reduced-motion: reduce) {
  .tv-row,
  .tv-row__copy,
  .tv-swap-enter-active,
  .tv-swap-leave-active {
    transition: none;
  }
}
</style>

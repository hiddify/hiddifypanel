<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

/**
 * An iOS segmented control: options side by side on a grey track, the chosen one on a white thumb that slides to it
 * (only when the choice changes; a first draw or a new layout puts it in place without a slide).
 */
const props = defineProps<{ options: { id: string; label: string; count?: number }[]; label: string }>()
const model = defineModel<string>({ required: true })

const trackEl = ref<HTMLElement | null>(null)
/** The option in the Tab order: the chosen one, or the first when the value is none of them. */
const focusId = computed(() => (props.options.some((o) => o.id === model.value) ? model.value : props.options[0]?.id))
const thumb = ref({ x: 0, w: 0 })
const sliding = ref(false)
function place(slide = false) {
  const el = trackEl.value?.querySelector<HTMLElement>(`[data-seg="${CSS.escape(model.value)}"]`)
  if (!el) return
  sliding.value = slide
  thumb.value = { x: el.offsetLeft, w: el.offsetWidth }
}
const thumbStyle = computed(() => ({ width: `${thumb.value.w}px`, transform: `translateX(${thumb.value.x}px)`, opacity: thumb.value.w ? 1 : 0 }))

/*
 * The track and every option are watched: an option's width can change while the track's does not (a web font
 * arriving late, e.g. Vazirmatn for Persian; new counts), and the thumb must follow it.
 */
let observer: ResizeObserver | undefined
function observeAll() {
  if (!observer || !trackEl.value) return
  observer.disconnect()
  observer.observe(trackEl.value)
  trackEl.value.querySelectorAll('.bc-seg__opt').forEach((el) => observer?.observe(el))
}
onMounted(() => {
  place()
  observer = new ResizeObserver(() => place())
  observeAll()
  void document.fonts?.ready.then(() => place())
})
onBeforeUnmount(() => observer?.disconnect())
watch(model, () => nextTick(() => place(true)))
// labels or counts changed the options' widths
watch(
  () => props.options.map((o) => `${o.id}:${o.label}:${o.count ?? ''}`).join('|'),
  () =>
    nextTick(() => {
      observeAll()
      place()
    }),
)

function choose(id: string) {
  model.value = id
}
/** Arrow keys move the choice like a native segmented control (in the reading direction). */
function onKey(event: KeyboardEvent) {
  const i = props.options.findIndex((o) => o.id === model.value)
  const rtl = getComputedStyle(trackEl.value ?? document.body).direction === 'rtl'
  const step = event.key === 'ArrowRight' ? (rtl ? -1 : 1) : event.key === 'ArrowLeft' ? (rtl ? 1 : -1) : 0
  if (!step) return
  event.preventDefault()
  const next = props.options[(i + step + props.options.length) % props.options.length]
  choose(next.id)
  void nextTick(() => trackEl.value?.querySelector<HTMLElement>(`[data-seg="${CSS.escape(next.id)}"]`)?.focus())
}
</script>

<template>
  <div class="bc-seg-scroll">
    <div ref="trackEl" class="bc-seg" role="radiogroup" :aria-label="label" @keydown="onKey">
      <span class="bc-seg__thumb" :class="{ 'is-sliding': sliding }" :style="thumbStyle" aria-hidden="true" />
      <button
        v-for="opt in options"
        :key="opt.id"
        type="button"
        role="radio"
        class="bc-seg__opt"
        :class="{ 'is-active': opt.id === model }"
        :aria-checked="opt.id === model"
        :tabindex="opt.id === focusId ? 0 : -1"
        :data-seg="opt.id"
        @click="choose(opt.id)"
      >
        <span>{{ opt.label }}</span>
        <span v-if="opt.count !== undefined" class="bc-seg__count">{{ opt.count }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.bc-seg-scroll {
  min-width: 0;
  overflow-x: auto;
  scrollbar-width: none;
}
.bc-seg-scroll::-webkit-scrollbar {
  display: none;
}
.bc-seg {
  position: relative;
  display: flex;
  min-width: max-content;
  padding: 3px;
  border-radius: 11px;
  background: color-mix(in srgb, var(--p-text-color) 8%, transparent);
}
.bc-seg__thumb {
  position: absolute;
  inset-block: 3px;
  left: 0;
  border-radius: 8px;
  background: var(--p-content-background);
  box-shadow:
    0 1px 2px rgb(0 0 0 / 10%),
    0 3px 8px -2px rgb(0 0 0 / 12%);
}
.bc-seg__thumb.is-sliding {
  transition:
    transform 0.35s cubic-bezier(0.3, 1.3, 0.5, 1),
    width 0.35s cubic-bezier(0.3, 1.3, 0.5, 1);
}
.app-dark .bc-seg__thumb {
  background: color-mix(in srgb, var(--p-text-color) 16%, var(--p-content-background));
}
.bc-seg__opt {
  position: relative;
  flex: 1 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.35rem;
  height: 2rem;
  padding-inline: 0.85rem;
  border: 0;
  border-radius: 8px;
  background: none;
  font: inherit;
  font-size: 0.84rem;
  font-weight: 500;
  white-space: nowrap;
  color: var(--p-text-color);
  cursor: pointer;
}
.bc-seg__opt.is-active {
  font-weight: 650;
}
.bc-seg__opt:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
}
.bc-seg__count {
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
  color: var(--p-text-muted-color);
}
@media (prefers-reduced-motion: reduce) {
  .bc-seg__thumb.is-sliding {
    transition: none;
  }
}
</style>

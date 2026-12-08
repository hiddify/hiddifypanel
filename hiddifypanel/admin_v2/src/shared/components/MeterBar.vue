<template>
  <div
    ref="root"
    class="mbar"
    :class="[variant ? `mbar--${variant}` : `mbar--${tone}`, `mbar--${size}`, { 'mbar--live': variant === 'count' && used > 0, 'mbar--reserve-end': reserveEnd }]"
    :style="{ '--mbar-fit': scale }"
    role="meter"
    :aria-label="label"
    :aria-valuenow="used"
    :aria-valuemin="0"
    :aria-valuemax="max ?? undefined"
    :aria-valuetext="text"
  >
    <!-- Text over the empty part -->
    <span class="mbar__text"><span ref="measure" class="mbar__text-in">{{ text }}</span></span>
    <!-- Same text, clipped to the filled part, in the fill's contrast color -->
    <span class="mbar__fill" :style="{ width: `${percent}%` }">
      <span class="mbar__text mbar__text--on-fill"><span class="mbar__text-in">{{ text }}</span></span>
    </span>
  </div>
</template>

<script lang="ts">
/** One observer for every bar that fits its text (not one each: a long list has hundreds of bars). */
const fitters = new WeakMap<Element, () => void>()
let sizes: ResizeObserver | null = null
function watchSize(el: Element, refit: () => void) {
  sizes ??= new ResizeObserver((entries) => {
    for (const entry of entries) fitters.get(entry.target)?.()
  })
  fitters.set(el, refit)
  sizes.observe(el)
}
function unwatchSize(el: Element | null) {
  if (!el) return
  fitters.delete(el)
  sizes?.unobserve(el)
}
</script>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

/**
 * Glossy progress bar with its text inside (e.g. "8 / 10"): green up to 50%, yellow above, red from 80%;
 * striped when there is no limit. Used for admin limits and user usage.
 */
const props = withDefaults(
  defineProps<{
    used: number
    max: number | null | undefined
    text: string
    label?: string
    size?: 'xs' | 'sm' | 'md' | 'lg'
    /** `given`: a share handed on (an agent's quota given to its sub-admins): its amount in a dashed outline, no fill.
     *  `count`: only a number, no limit to fill (users online): plain, a soft green while there are some. */
    variant?: 'given' | 'count'
    /** A max of 0 is a limit of nothing (all of it given on), not "no limit". */
    zeroLimit?: boolean
    /** Room kept at the end for a badge on the bar's corner (the text stays clear of it). */
    reserveEnd?: boolean
    /** Shrink the text a little when the bar is too narrow for it (opt-in: it watches the bar's size). */
    fit?: boolean
  }>(),
  { label: undefined, size: 'md', variant: undefined, zeroLimit: false, reserveEnd: false, fit: false },
)

/* The text always fits: a little smaller when the bar is too narrow for it (as iOS shrinks a label to fit), in any
   language and at any width. */
const root = ref<HTMLElement | null>(null)
const measure = ref<HTMLElement | null>(null)
const scale = ref(1)
const MIN_FIT = 0.68
function refit() {
  if (!props.fit) return
  const box = root.value
  const text = measure.value
  if (!box || !text) return
  // (its padding, read once: it changes only with the badge room)
  if (pad < 0) {
    const style = getComputedStyle(text.parentElement!)
    pad = parseFloat(style.paddingLeft) + parseFloat(style.paddingRight)
  }
  const room = box.clientWidth - pad
  // its whole width at full size (it is drawn at the current fit; scrollWidth: also what is cut off)
  const natural = text.scrollWidth / scale.value
  if (!room || !natural) return
  const next = Math.max(MIN_FIT, Math.min(1, Math.floor((room / natural) * 100) / 100))
  if (next !== scale.value) scale.value = next
}
let pad = -1
onMounted(() => {
  if (!props.fit) return
  refit()
  if (root.value) watchSize(root.value, refit)
  // (its own size changes too when the font arrives)
  if (measure.value) watchSize(measure.value, refit)
})
watch(
  () => [props.text, props.reserveEnd],
  () => {
    scale.value = 1
    pad = -1
    void nextTick(refit)
  },
)
onBeforeUnmount(() => {
  unwatchSize(root.value)
  unwatchSize(measure.value)
})

const tone = computed(() => {
  if (props.zeroLimit && props.max === 0) return 'danger'
  if (!props.max) return 'none'
  const ratio = props.used / props.max
  return ratio >= 0.8 ? 'danger' : ratio > 0.5 ? 'warn' : 'ok'
})

// A sliver stays visible once anything is used, so 1 of 1000 still shows.
const percent = computed(() => {
  if (props.zeroLimit && props.max === 0) return 100
  return props.max ? (props.used > 0 ? Math.max(4, Math.min(100, (props.used * 100) / props.max)) : 0) : 0
})
</script>

<style scoped>
.mbar {
  --fill: linear-gradient(90deg, #34d399, #10b981 55%, #059669);
  --fill-glow: rgba(16, 185, 129, 0.45);
  --on-fill: #fff;
  /* cqw below = this bar's width, so the clipped text lines up with the one under it. */
  container-type: inline-size;
  position: relative;
  height: 1.3rem;
  border-radius: 999px;
  overflow: hidden;
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.12));
  box-shadow: inset 0 1px 2px rgba(15, 23, 42, 0.12);
}
.mbar--warn {
  --fill: linear-gradient(90deg, #fde047, #facc15 50%, #f59e0b);
  --fill-glow: rgba(245, 158, 11, 0.45);
  --on-fill: #422006;
}
.mbar--danger {
  --fill: linear-gradient(90deg, #fb923c, #f43f5e 55%, #e11d48);
  --fill-glow: rgba(244, 63, 94, 0.5);
}
.mbar--none {
  background: repeating-linear-gradient(
    -45deg,
    color-mix(in srgb, var(--p-primary-color) 7%, transparent) 0 6px,
    color-mix(in srgb, var(--p-primary-color) 12%, transparent) 6px 12px
  );
}
/* a share handed on: only its amount in a dashed outline, no fill, no glow (it is not this one's own use) */
.mbar--given {
  background: transparent;
  box-shadow: none;
  border: 1.5px dashed rgba(120, 125, 140, 0.55);
}
.mbar--given .mbar__fill {
  display: none;
}
.mbar--given .mbar__text {
  color: var(--p-text-muted-color);
}
/* only a number (no limit): plain, no fill, no stripes; a soft green while there are some */
.mbar--count .mbar__fill {
  display: none;
}
.mbar--count .mbar__text {
  color: var(--p-text-muted-color);
}
.mbar--count.mbar--live {
  background: color-mix(in srgb, #10b981 16%, transparent);
}
.mbar--count.mbar--live .mbar__text {
  color: #047857;
  font-weight: 700;
}
:global(.app-dark .mbar--count.mbar--live .mbar__text) {
  color: #6ee7b7;
}
.mbar--xs {
  height: 0.95rem;
}
.mbar--xs .mbar__text {
  font-size: calc(0.64rem * var(--mbar-fit, 1));
}
.mbar--sm {
  height: 1.15rem;
}
.mbar--lg {
  height: 1.75rem;
}
.mbar__fill {
  position: absolute;
  inset-block: 0;
  /* Fills left to right in every language (RTL too), like the usage bars people know. */
  left: 0;
  overflow: hidden;
  border-radius: inherit;
  background: var(--fill);
  box-shadow: 0 0 10px -2px var(--fill-glow);
  transition: width 0.7s cubic-bezier(0.22, 1, 0.36, 1);
}
/* Glossy top highlight */
.mbar__fill::before {
  content: '';
  position: absolute;
  inset: 0 0 50% 0;
  background: linear-gradient(rgba(255, 255, 255, 0.35), rgba(255, 255, 255, 0));
}
/* Slow sheen across the fill */
.mbar__fill::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(100deg, transparent 20%, rgba(255, 255, 255, 0.35) 45%, transparent 70%);
  transform: translateX(-100%);
  animation: mbar-sheen 3.2s ease-in-out infinite;
}
.mbar__text {
  position: absolute;
  inset-block: 0;
  /* Same edge as the fill, so the clipped copy lines up; the text keeps the page direction. */
  left: 0;
  width: 100cqw;
  display: grid;
  place-items: center;
  padding-inline: 0.45rem;
  box-sizing: border-box;
  font-size: calc(0.72rem * var(--mbar-fit, 1));
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.01em;
  white-space: nowrap;
  overflow: hidden;
  color: var(--p-text-color);
}
.mbar__text-in {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
}
/* a badge on the end corner: the text keeps clear of it */
.mbar--reserve-end .mbar__text {
  padding-inline-end: 1.05rem;
}
.mbar--lg .mbar__text {
  font-size: calc(0.85rem * var(--mbar-fit, 1));
}
.mbar__text--on-fill {
  z-index: 1;
  color: var(--on-fill);
  text-shadow: 0 1px 1px rgba(0, 0, 0, 0.18);
}
.mbar--warn .mbar__text--on-fill {
  text-shadow: none;
}
@keyframes mbar-sheen {
  0%,
  35% {
    transform: translateX(-100%);
  }
  75%,
  100% {
    transform: translateX(100%);
  }
}
@media (prefers-reduced-motion: reduce) {
  .mbar__fill {
    transition: none;
  }
  .mbar__fill::after {
    animation: none;
    display: none;
  }
}
</style>

<script lang="ts">
/** Closes the tip that is open now, on whichever chart: a finger's tip stays for a moment after it lifts, so a tap on
 *  another chart would show two */
let closeOpenTip: (() => void) | null = null
</script>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    values: number[]
    color?: string
    height?: number
    filled?: boolean
    labels?: string[]
    formatter?: (value: number) => string
    /** How the points are drawn: a filled line, a bare line, columns, steps or dots */
    kind?: 'area' | 'line' | 'column' | 'step' | 'dots'
    /** What the chart shows, for screen readers */
    name?: string
  }>(),
  { color: 'var(--p-primary-color)', height: 40, filled: true, labels: () => [], formatter: (value: number) => String(value) },
)

const WIDTH = 100
const gradientId = `spark-${Math.random().toString(36).slice(2, 9)}`
/** ``ratio``: how far along the chart's width, not which point: live data moves the points under a still pointer */
const hover = ref<{ ratio: number; clientX: number; clientY: number; keyboard?: boolean } | null>(null)
const svg = ref<SVGSVGElement | null>(null)

/** Points normalized into a 100 x height viewBox, oldest sample first. */
const points = computed(() => {
  const values = props.values
  if (values.length === 0) return []
  const max = Math.max(...values, 0)
  const min = Math.min(...values, 0)
  const span = max - min || 1
  const step = values.length > 1 ? WIDTH / (values.length - 1) : 0
  const usable = props.height - 4
  return values.map((value, index) => ({
    x: values.length > 1 ? index * step : WIDTH / 2,
    y: 2 + usable - ((value - min) / span) * usable,
  }))
})

const line = computed(() => points.value.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(2)},${p.y.toFixed(2)}`).join(' '))

const stepped = computed(() => points.value.map((p, i) => (i ? `H${((points.value[i - 1]!.x + p.x) / 2).toFixed(2)} V${p.y.toFixed(2)} H${p.x.toFixed(2)}` : `M${p.x.toFixed(2)},${p.y.toFixed(2)}`)).join(' '))
/** A dot is a zero-length round-capped stroke: it stays round in the stretched viewBox */
const dots = computed(() => points.value.map((p) => `M${p.x.toFixed(2)},${p.y.toFixed(2)} l0,0`).join(' '))
const columns = computed(() => {
  const n = points.value.length
  const slot = WIDTH / Math.max(1, n)
  return points.value.map((p, i) => ({ x: i * slot + slot * 0.18, w: slot * 0.64, y: p.y, h: Math.max(1, props.height - p.y) }))
})
/** The point under the pointer (``ratio`` of the width): a line's points go from edge to edge, each column has an equal
 *  slot (see ``columns``) */
function indexAt(ratio: number): number {
  const last = props.values.length - 1
  const index = props.kind === 'column' ? Math.floor(ratio * (last + 1)) : Math.round(ratio * last)
  return Math.min(last, Math.max(0, index))
}

const area = computed(() => {
  if (points.value.length < 2) return ''
  const first = points.value[0]!
  const last = points.value[points.value.length - 1]!
  return `${line.value} L${last.x.toFixed(2)},${props.height} L${first.x.toFixed(2)},${props.height} Z`
})

/** The chosen point, whose value the tip shows */
const hoverIndex = computed(() => (hover.value && props.values.length ? indexAt(hover.value.ratio) : null))

/** The one strong column: the chosen one, else the last */
const strongColumn = computed(() => hoverIndex.value ?? columns.value.length - 1)

/** The chosen day and its value, apart: the day quiet, the value bold in the line's colour */
const hoverParts = computed(() => {
  const index = hoverIndex.value
  return index === null ? null : { label: props.labels[index] ?? '', value: props.formatter(props.values[index]!) }
})

/** Where the chosen point is on the chart (columns: the strong one shows it). An element over the chart, not in it: a
 *  circle in the stretched viewBox would be an ellipse. */
const markerStyle = computed(() => {
  const point = hoverIndex.value !== null && props.kind !== 'column' ? points.value[hoverIndex.value] : undefined
  return point ? { left: `${point.x}%`, top: `${point.y}px`, '--spark-color': props.color } : null
})

/** Every point for screen readers, which can't hover: "Usage: Dec 3 1 GB, Dec 4 2 GB" */
const description = computed(() => {
  const list = props.values.map((value, i) => `${props.labels[i] ?? ''} ${props.formatter(value)}`.trim()).join(', ')
  return props.name ? `${props.name}: ${list}` : list
})

/** Keeps the tip on screen: it flips to the pointer's left past mid-viewport. */
const tipStyle = computed(() => {
  if (!hover.value) return {}
  const { clientX, clientY } = hover.value
  // Under the pointer: above it the tip would cover the tile's big number
  const top = `${Math.min(window.innerHeight - 40, clientY + 18)}px`
  return clientX > window.innerWidth / 2 ? { right: `${window.innerWidth - clientX + 12}px`, top } : { left: `${clientX + 12}px`, top }
})

let hideTimer: ReturnType<typeof setTimeout> | undefined

function hideNow() {
  clearTimeout(hideTimer)
  hover.value = null
  document.removeEventListener('scroll', onScroll, { capture: true })
  if (closeOpenTip === hideNow) closeOpenTip = null
}

/** The tip sits fixed on the screen: a scroll would leave it behind, so a scroll closes it. Not the keyboard's: reaching
 *  the chart with Tab may itself scroll the page, so its tip comes along. */
function onScroll() {
  if (hover.value?.keyboard && hoverIndex.value !== null) showPoint(hoverIndex.value)
  else hideNow()
}

function show(next: NonNullable<typeof hover.value>) {
  clearTimeout(hideTimer)
  if (closeOpenTip !== hideNow) closeOpenTip?.()
  closeOpenTip = hideNow
  if (!hover.value) document.addEventListener('scroll', onScroll, { capture: true, passive: true })
  hover.value = next
}

function onMove(event: PointerEvent) {
  if (props.values.length === 0) return
  const rect = (event.currentTarget as SVGElement).getBoundingClientRect()
  const ratio = rect.width ? (event.clientX - rect.left) / rect.width : 0
  show({ ratio, clientX: event.clientX, clientY: event.clientY })
}

/** The keyboard: Tab to the chart, then the arrows, Home and End. Not where there is no hover (phones): a tap would
 *  focus the chart instead of its tile, whose card opens on focus. */
const focusable = window.matchMedia('(hover: hover)').matches

function showPoint(index: number) {
  const rect = svg.value?.getBoundingClientRect()
  const n = props.values.length
  if (!rect || !n) return
  const at = Math.min(n - 1, Math.max(0, index))
  const ratio = props.kind === 'column' ? (at + 0.5) / n : n > 1 ? at / (n - 1) : 0.5
  show({ ratio, clientX: rect.left + ratio * rect.width, clientY: rect.top + rect.height / 2, keyboard: true })
}

function onFocus() {
  if (svg.value?.matches(':focus-visible')) showPoint(props.values.length - 1)
}

function onKeydown(event: KeyboardEvent) {
  // the browser's own shortcuts: Alt+Left (Cmd+Left on a Mac) goes back
  if (event.altKey || event.ctrlKey || event.metaKey) return
  const last = props.values.length - 1
  const from = hoverIndex.value ?? last
  // the oldest point is on the left in every language
  const to = { ArrowLeft: from - 1, ArrowRight: from + 1, Home: 0, End: last }[event.key]
  if (to !== undefined) {
    event.preventDefault()
    showPoint(to)
  } else if (event.key === 'Escape') hideNow()
}

function onLeave(event: PointerEvent) {
  // Touch fires pointerleave on lift; keep the value readable for a moment.
  if (event.pointerType === 'mouse') {
    hideNow()
    return
  }
  hideTimer = setTimeout(hideNow, 1500)
}

/** Only with the tabindex: Chrome also focuses an SVG that merely listens for focus */
const keyboardEvents = focusable ? { focus: onFocus, blur: hideNow, keydown: onKeydown } : {}

// another shape grows in: the marker would wait over an empty chart
watch(() => props.kind, hideNow)
onBeforeUnmount(hideNow)
</script>

<template>
  <div class="sparkline-wrap">
    <svg
      ref="svg"
      class="sparkline"
      :viewBox="`0 0 ${WIDTH} ${height}`"
      :style="{ height: `${height}px`, color }"
      preserveAspectRatio="none"
      role="img"
      :aria-label="description"
      :tabindex="focusable ? 0 : undefined"
      @pointerdown="onMove"
      @pointermove="onMove"
      @pointerleave="onLeave"
      @pointercancel="hideNow"
      v-on="keyboardEvents"
    >
      <defs>
        <linearGradient :id="gradientId" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="currentColor" stop-opacity="0.35" />
          <stop offset="100%" stop-color="currentColor" stop-opacity="0" />
        </linearGradient>
      </defs>
      <Transition name="spark" mode="out-in">
        <g v-if="kind === 'column'" key="column" class="sparkline__shape">
          <rect v-for="(c, i) in columns" :key="i" :x="c.x" :y="c.y" :width="c.w" :height="c.h" rx="0.8" fill="currentColor" class="sparkline__column" :class="{ 'sparkline__column--strong': i === strongColumn }" />
        </g>
        <g v-else-if="kind === 'dots'" key="dots" class="sparkline__shape">
          <path :d="dots" fill="none" stroke="currentColor" stroke-width="4.5" stroke-linecap="round" vector-effect="non-scaling-stroke" />
        </g>
        <g v-else :key="kind ?? 'area'" class="sparkline__shape">
          <path v-if="filled && area && (kind ?? 'area') === 'area'" :d="area" :fill="`url(#${gradientId})`" stroke="none" />
          <path v-if="line" :d="kind === 'step' ? stepped : line" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" />
        </g>
      </Transition>
    </svg>
    <span v-if="markerStyle" class="sparkline__marker" :class="{ 'sparkline__marker--hollow': kind === 'dots' }" :style="markerStyle" aria-hidden="true" />
    <!-- In <body>: the tile lifts on hover (a transform), which would place a fixed tip from the tile, not the screen,
         and under the cards below it -->
    <Teleport to="body">
      <div v-if="hoverParts" class="sparkline-tip" :style="[tipStyle, { '--spark-color': color }]">
        <span v-if="hoverParts.label" class="sparkline-tip__label">{{ hoverParts.label }}</span>
        <span class="sparkline-tip__value">{{ hoverParts.value }}</span>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.sparkline-wrap {
  position: relative;
  width: 100%;
}
.sparkline {
  display: block;
  width: 100%;
}
.sparkline__shape {
  transform-box: view-box;
  transform-origin: 50% 100%;
}
.sparkline__column {
  fill-opacity: 0.55;
  transition: fill-opacity 0.15s ease;
}
.sparkline__column--strong {
  fill-opacity: 1;
}
@media (prefers-reduced-motion: reduce) {
  .sparkline__column {
    transition: none;
  }
}
.sparkline:focus:not(:focus-visible) {
  outline: none;
}
.sparkline:focus-visible {
  border-radius: 4px;
  outline: 2px solid currentColor;
  outline-offset: 4px;
}
.sparkline__marker {
  --marker-gap: var(--p-content-background);
  position: absolute;
  width: 8px;
  height: 8px;
  border: 1px solid var(--marker-gap);
  border-radius: 50%;
  background: var(--spark-color);
  transform: translate(-50%, -50%);
  pointer-events: none;
}
/* the glass themes' cards are see-through: a solid gap */
html.theme-glass .sparkline__marker {
  --marker-gap: var(--p-surface-0);
}
html.theme-glass.app-dark .sparkline__marker {
  --marker-gap: var(--p-surface-900);
}
/* among dots of its own colour and size */
.sparkline__marker--hollow {
  border: 2px solid var(--spark-color);
  background: var(--marker-gap);
}
.spark-enter-active {
  transition:
    opacity 0.3s ease,
    transform 0.45s cubic-bezier(0.32, 0.72, 0, 1);
}
.spark-leave-active {
  transition: opacity 0.12s ease;
}
.spark-enter-from {
  opacity: 0;
  transform: scaleY(0.4);
}
.spark-leave-to {
  opacity: 0;
}
.sparkline-tip {
  position: fixed;
  z-index: 40;
  pointer-events: none;
  display: flex;
  align-items: baseline;
  gap: 0.6rem;
  padding: 0.4rem 0.65rem;
  border-radius: 10px;
  border: 1px solid var(--p-content-border-color);
  border-top: 2px solid var(--spark-color);
  background: var(--p-content-background);
  color: var(--p-text-color);
  font-size: 0.75rem;
  box-shadow: 0 14px 30px -14px rgb(15 23 42 / 40%);
  white-space: nowrap;
}
.sparkline-tip__label {
  color: var(--p-text-muted-color);
}
.sparkline-tip__value {
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--spark-color);
}
</style>

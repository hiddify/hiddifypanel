<template>
  <span
    v-bind="$attrs"
    ref="anchor"
    class="mtip-anchor"
    :class="{ 'mtip-anchor--open': open }"
    tabindex="0"
    role="button"
    :aria-label="`${title}: ${value}`"
    :aria-describedby="open ? id : undefined"
    :aria-expanded="open"
    @pointerenter="onEnter"
    @pointerleave="onLeave"
    @pointerdown="onPress"
    @click.stop="onClick"
    @focus="onFocus"
    @blur="onBlur"
    @keydown.esc="hide"
    @keydown.enter.prevent="hidden ? openSheet() : show()"
  >
    <slot />
  </span>
  <Teleport to="body">
    <Transition name="mtip">
      <div
        v-if="open"
        :id="id"
        ref="card"
        role="tooltip"
        class="mtip"
        :class="[`mtip--${tone}`, `mtip--${side}`]"
        :style="{ top: `${pos.top}px`, left: `${pos.left}px`, '--mtip-arrow': `${pos.arrow}px` }"
        @pointerenter="onEnter"
        @pointerleave="onLeave"
      >
        <div class="mtip__head">
          <span class="mtip__icon" aria-hidden="true">
            <svg v-if="tone === 'gift'" viewBox="0 0 16 16">
              <rect x="2.5" y="7" width="11" height="7" rx="1.2" opacity=".55" />
              <rect x="1.5" y="4.6" width="13" height="3" rx="1" opacity=".8" />
              <rect x="7.1" y="4.6" width="1.8" height="9.4" />
              <path d="M8 4.6C6.9 2.6 4.6 2.2 4.4 3.5 4.2 4.6 6.4 4.7 8 4.6Zm0 0c1.1-2 3.4-2.4 3.6-1.1.2 1.1-2 1.2-3.6 1.1Z" />
            </svg>
            <svg v-else-if="tone === 'shared'" viewBox="0 0 16 16">
              <path d="M8 2.2 11.6 6H9.2v3.4a2.6 2.6 0 0 1-2.6 2.6H4v-1.9h2.6a.7.7 0 0 0 .7-.7V6H4.4Z" />
            </svg>
            <svg v-else-if="tone === 'online'" viewBox="0 0 16 16">
              <path d="M8 3.2c2.5 0 4.8 1 6.5 2.6l-1.1 1.2A7.6 7.6 0 0 0 8 4.8c-2 0-3.9.8-5.4 2.2L1.5 5.8A9.3 9.3 0 0 1 8 3.2Z" opacity=".55" />
              <path d="M8 6.6c1.6 0 3 .6 4.1 1.6L11 9.4A4.4 4.4 0 0 0 8 8.2c-1.1 0-2.2.4-3 1.2L3.9 8.2A6 6 0 0 1 8 6.6Z" opacity=".8" />
              <circle cx="8" cy="11.6" r="1.6" />
            </svg>
            <svg v-else-if="tone === 'active'" viewBox="0 0 16 16">
              <path d="M9.4 1.2 3.2 9.1h4l-1 5.7 6.6-8.2H8.6Z" />
            </svg>
            <svg v-else-if="tone === 'total'" viewBox="0 0 16 16">
              <circle cx="6" cy="5.2" r="2.6" />
              <path d="M1.3 13.6c0-2.6 2.1-4.4 4.7-4.4s4.7 1.8 4.7 4.4Z" />
              <circle cx="11.4" cy="5.8" r="2" opacity=".6" />
              <path d="M11.6 9.3c1.9.1 3.2 1.6 3.2 3.7h-3.1c0-1.4-.4-2.6-1.2-3.4l1.1-.3Z" opacity=".6" />
            </svg>
            <svg v-else-if="tone === 'traffic'" viewBox="0 0 16 16">
              <path d="M10.6 1.8 14.3 5l-3.7 3.2V6H3V4h7.6Z" />
              <path d="M5.4 7.8 1.7 11l3.7 3.2V12H13v-2H5.4Z" opacity=".6" />
            </svg>
            <svg v-else viewBox="0 0 16 16">
              <rect x="5.6" y="1.6" width="4.8" height="3.6" rx="1" />
              <path d="M7.4 5.2h1.2v2.2h3.6a1 1 0 0 1 1 1v1.6h-1.2V8.6H8.6v1.4H7.4V8.6H4v1.4H2.8V8.4a1 1 0 0 1 1-1h3.6Z" />
              <rect x="1.6" y="10.4" width="3.6" height="3.6" rx="1" opacity=".7" />
              <rect x="6.2" y="10.4" width="3.6" height="3.6" rx="1" opacity=".7" />
              <rect x="10.8" y="10.4" width="3.6" height="3.6" rx="1" opacity=".7" />
            </svg>
          </span>
          <span class="mtip__title">{{ title }}</span>
          <span v-if="label" class="mtip__chip" :class="labelTone && `mtip__chip--${labelTone}`">{{ label }}</span>
        </div>
        <div class="mtip__value">{{ value }}</div>
        <dl v-if="facts?.length" class="mtip__facts">
          <div v-for="fact in facts" :key="fact.label" class="mtip__fact" :class="{ 'mtip__fact--strong': fact.strong }">
            <dt>{{ fact.label }}</dt>
            <dd>{{ fact.value }}</dd>
          </div>
        </dl>
        <!-- Where it went: one line per sub-admin, the most first, with its part of the whole -->
        <ul v-if="items?.length" class="mtip__list">
          <li v-for="(item, i) in shown" :key="`${i}-${item.name}`" class="mtip__item">
            <span class="mtip__avatar" :style="{ '--mtip-hue': hue(item.name) }" aria-hidden="true">{{ initial(item.name) }}</span>
            <span class="mtip__name">
              <span class="mtip__name-text">{{ item.name }}</span>
              <span v-if="item.tag" class="mtip__tag">{{ item.tag }}</span>
            </span>
            <span class="mtip__amount">{{ item.value }}</span>
            <span class="mtip__track" aria-hidden="true"><span class="mtip__track-fill" :style="{ width: `${Math.round(item.ratio * 100)}%` }" /></span>
          </li>
          <li v-if="hidden" class="mtip__more-row">
            <!-- the whole list, in a larger sheet -->
            <button type="button" class="mtip__more" @click.stop="openSheet">
              {{ moreText?.(hidden) }}
              <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3.5 10.5 8 6 12.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" /></svg>
            </button>
          </li>
        </ul>
        <p class="mtip__note">{{ note }}</p>
      </div>
    </Transition>
    <!-- The whole list: a sheet over the page (Esc, the close button or a tap outside closes it) -->
    <Transition name="mtip-sheet">
      <div v-if="sheet" class="mtip-sheet-mask" @pointerdown.self="sheet = false" @keydown.esc="sheet = false">
        <div ref="sheetCard" class="mtip mtip-sheet" :class="`mtip--${tone}`" role="dialog" aria-modal="true" :aria-label="`${title}: ${label ?? ''}`" tabindex="-1">
          <div class="mtip__head">
            <span class="mtip__icon" aria-hidden="true">
              <svg viewBox="0 0 16 16">
                <rect x="5.6" y="1.6" width="4.8" height="3.6" rx="1" />
                <path d="M7.4 5.2h1.2v2.2h3.6a1 1 0 0 1 1 1v1.6h-1.2V8.6H8.6v1.4H7.4V8.6H4v1.4H2.8V8.4a1 1 0 0 1 1-1h3.6Z" />
                <rect x="1.6" y="10.4" width="3.6" height="3.6" rx="1" opacity=".7" />
                <rect x="6.2" y="10.4" width="3.6" height="3.6" rx="1" opacity=".7" />
                <rect x="10.8" y="10.4" width="3.6" height="3.6" rx="1" opacity=".7" />
              </svg>
            </span>
            <span class="mtip__title">{{ title }}</span>
            <span v-if="label" class="mtip__chip" :class="labelTone && `mtip__chip--${labelTone}`">{{ label }}</span>
            <button type="button" class="mtip-sheet__close" :aria-label="closeLabel" @click="sheet = false">
              <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 4.5l7 7m0-7-7 7" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" /></svg>
            </button>
          </div>
          <div class="mtip__value">{{ value }}</div>
          <ul class="mtip__list mtip-sheet__list">
            <li v-for="(item, i) in sorted" :key="`${i}-${item.name}`" class="mtip__item">
              <span class="mtip__avatar" :style="{ '--mtip-hue': hue(item.name) }" aria-hidden="true">{{ initial(item.name) }}</span>
              <span class="mtip__name">
                <span class="mtip__name-text">{{ item.name }}</span>
                <span v-if="item.tag" class="mtip__tag">{{ item.tag }}</span>
              </span>
              <span class="mtip__amount">{{ item.value }}</span>
              <span class="mtip__track" aria-hidden="true"><span class="mtip__track-fill" :style="{ width: `${Math.round(item.ratio * 100)}%` }" /></span>
            </li>
            <li v-if="extra" class="mtip__more-row mtip__more-note">{{ moreText?.(extra) }}</li>
          </ul>
          <p class="mtip__note">{{ note }}</p>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script lang="ts">
/** The tip open now (one at a time): closed when another opens. */
let closeOpen: (() => void) | null = null
/** When a tip last closed: moving on from one to the next shows the next at once (as macOS does). */
let lastClosed = 0
/** A mouse rests this long on a meter before its card opens (passing over the table opens nothing). */
const HOVER_DELAY = 900
const WARM_WINDOW = 450

export interface MeterTipItem {
  name: string
  value: string
  /** Its part of the whole, 0–1. */
  ratio: number
  /** A word beside the name (e.g. that it counts its use, having no limit). */
  tag?: string
}

export interface MeterTipFact {
  label: string
  value: string
  /** The one that matters most (what is left): in the card's colour. */
  strong?: boolean
}
</script>

<script setup lang="ts">
/**
 * A small card that explains a meter's badge or a given amount, in the style of an Apple popover (frosted, rounded,
 * a tinted glyph, the number large). Mouse: on hover. Touch: a tap opens it, a tap anywhere else (or a scroll) closes
 * it. Keyboard: on focus. One open at a time; above its anchor, below when there is no room.
 */
import { computed, nextTick, onBeforeUnmount, reactive, ref, useId, watch } from 'vue'

// (its class and style go on the anchor, which wraps what it explains: a badge, a meter)
defineOptions({ inheritAttrs: false })

const props = defineProps<{
  tone: 'gift' | 'shared' | 'given' | 'online' | 'active' | 'total' | 'traffic'
  title: string
  /** The number it explains, large. */
  value: string
  /** Which meter (Traffic, Total…). */
  label?: string
  /** Its meter, for the label's colour (pale, as the meter's own card). */
  labelTone?: 'online' | 'active' | 'total' | 'traffic'
  note: string
  /** What the number is made of (sorted here, the most first). */
  items?: MeterTipItem[]
  /** `+3 more`, for the lines left out. */
  moreText?: (n: number) => string
  /** Lines of label and value under the number (used, limit, left…). */
  facts?: MeterTipFact[]
  /** The sheet's close button, for screen readers. */
  closeLabel?: string
  /** Lines the server left out of the list (counted in "+N more"). */
  extra?: number
  /** Keep the items in the order given (else the most first). */
  keepOrder?: boolean
}>()

const MAX_ITEMS = 6
const sorted = computed(() => (props.keepOrder ? [...(props.items ?? [])] : [...(props.items ?? [])].sort((a, b) => b.ratio - a.ratio)))
const shown = computed(() => sorted.value.slice(0, sorted.value.length > MAX_ITEMS ? MAX_ITEMS - 1 : MAX_ITEMS))
const hidden = computed(() => sorted.value.length - shown.value.length + (props.extra ?? 0))

/** The whole list in a sheet (the card closes; Esc, a tap outside or the close button closes the sheet). */
const sheet = ref(false)
const sheetCard = ref<HTMLElement | null>(null)
function openSheet() {
  hide()
  sheet.value = true
  void nextTick(() => sheetCard.value?.focus())
}
function onSheetKey(e: KeyboardEvent) {
  if (e.key === 'Escape') sheet.value = false
}
watch(sheet, (on) => (on ? window.addEventListener('keydown', onSheetKey) : window.removeEventListener('keydown', onSheetKey)))

/** Apple's system colours, one per name (the same name, the same colour). */
const HUES = ['#007aff', '#34c759', '#ff9500', '#af52de', '#ff2d55', '#5ac8fa', '#5856d6', '#ffcc00']
function hue(name: string): string {
  let h = 0
  for (const ch of name) h = (h * 31 + ch.codePointAt(0)!) >>> 0
  return HUES[h % HUES.length]!
}
function initial(name: string): string {
  return ([...name.trim()][0] ?? '?').toUpperCase()
}

const id = `mtip-${useId()}`
const anchor = ref<HTMLElement | null>(null)
const card = ref<HTMLElement | null>(null)
const open = ref(false)
const side = ref<'top' | 'bottom'>('top')
const pos = reactive({ top: 0, left: 0, arrow: 0 })
let leaveTimer = 0
let enterTimer = 0
/** The focus comes from a press (the click decides), not from the keyboard. */
let byPointer = false


function place() {
  const a = anchor.value?.getBoundingClientRect()
  const c = card.value
  if (!a || !c) return
  const w = c.offsetWidth
  const h = c.offsetHeight
  const gap = 10
  const vw = document.documentElement.clientWidth
  side.value = a.top - h - gap < 8 ? 'bottom' : 'top'
  pos.top = side.value === 'top' ? a.top - h - gap : a.bottom + gap
  const center = a.left + a.width / 2
  pos.left = Math.max(8, Math.min(vw - w - 8, center - w / 2))
  pos.arrow = Math.max(16, Math.min(w - 16, center - pos.left))
}

function outside(e: Event) {
  const t = e.target as Node
  if (anchor.value?.contains(t) || card.value?.contains(t)) return
  hide()
}

function show() {
  window.clearTimeout(leaveTimer)
  if (open.value) return
  if (closeOpen !== hide) closeOpen?.()
  closeOpen = hide
  open.value = true
  document.addEventListener('pointerdown', outside, true)
  window.addEventListener('scroll', hide, { capture: true, passive: true })
  window.addEventListener('resize', hide)
  void nextTick(place)
}

function hide() {
  window.clearTimeout(leaveTimer)
  window.clearTimeout(enterTimer)
  if (!open.value) return
  open.value = false
  lastClosed = performance.now()
  if (closeOpen === hide) closeOpen = null
  document.removeEventListener('pointerdown', outside, true)
  window.removeEventListener('scroll', hide, true)
  window.removeEventListener('resize', hide)
}

function onEnter(e: PointerEvent) {
  if (e.pointerType !== 'mouse') return
  window.clearTimeout(leaveTimer)
  if (open.value) return
  // a moment of rest first; at once when another card was open just now
  window.clearTimeout(enterTimer)
  const warm = (closeOpen && closeOpen !== hide) || performance.now() - lastClosed < WARM_WINDOW
  if (warm) show()
  else enterTimer = window.setTimeout(show, HOVER_DELAY)
}
function onLeave(e: PointerEvent) {
  if (e.pointerType !== 'mouse') return
  window.clearTimeout(enterTimer)
  // a moment to move onto the card
  window.clearTimeout(leaveTimer)
  leaveTimer = window.setTimeout(hide, 120)
}
/** What pressed it last (mouse, touch, pen). */
let lastPress = ''
function onPress(e: PointerEvent) {
  byPointer = true
  lastPress = e.pointerType
}
/** Focus leaving the anchor closes the card, unless it went into the card (its "+N more" button). */
function onBlur(e: FocusEvent) {
  const to = e.relatedTarget as Node | null
  if (to && card.value?.contains(to)) return
  hide()
}
function onFocus() {
  if (!byPointer) show()
}
/** A tap (touch, pen) opens and closes it; a mouse already opened it on hover. */
function onClick(e: MouseEvent) {
  byPointer = false
  // (older Safari sends a click without pointerType: the press before it tells)
  if (((e as PointerEvent).pointerType || lastPress) === 'mouse') return show()
  if (open.value) hide()
  else show()
}

onBeforeUnmount(() => {
  hide()
  window.removeEventListener('keydown', onSheetKey)
})
</script>

<style scoped>
.mtip-anchor {
  cursor: help;
  -webkit-tap-highlight-color: transparent;
  outline: none;
}
.mtip-anchor:focus-visible {
  box-shadow: 0 0 0 2px color-mix(in srgb, #007aff 55%, transparent);
  border-radius: 999px;
}
</style>

<style>
/* (not scoped: the card is teleported to the body) */
.mtip {
  --mtip-bg: rgba(255, 255, 255, 0.86);
  --mtip-text: #1c1c1e;
  --mtip-muted: rgba(60, 60, 67, 0.68);
  --mtip-tint: #8e8e93;
  position: fixed;
  z-index: 1300;
  width: max-content;
  max-width: min(17.5rem, calc(100vw - 16px));
  padding: 0.7rem 0.85rem 0.75rem;
  border-radius: 14px;
  background: var(--mtip-bg);
  -webkit-backdrop-filter: saturate(180%) blur(22px);
  backdrop-filter: saturate(180%) blur(22px);
  border: 0.5px solid rgba(0, 0, 0, 0.08);
  box-shadow:
    0 12px 32px rgba(15, 23, 42, 0.16),
    0 2px 6px rgba(15, 23, 42, 0.08);
  color: var(--mtip-text);
  font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Text', system-ui, sans-serif;
  pointer-events: auto;
  transform-origin: var(--mtip-arrow) 100%;
}
.mtip--bottom {
  transform-origin: var(--mtip-arrow) 0;
}
.app-dark .mtip {
  --mtip-bg: rgba(44, 44, 46, 0.88);
  --mtip-text: #f2f2f7;
  --mtip-muted: rgba(235, 235, 245, 0.62);
  border-color: rgba(255, 255, 255, 0.1);
  box-shadow:
    0 12px 32px rgba(0, 0, 0, 0.45),
    0 2px 6px rgba(0, 0, 0, 0.3);
}
.mtip--gift {
  --mtip-tint: #ff3b30;
}
.mtip--shared {
  --mtip-tint: #007aff;
}
.app-dark .mtip--gift {
  --mtip-tint: #ff453a;
}
.app-dark .mtip--shared {
  --mtip-tint: #0a84ff;
}
/* the arrow: a small rotated square of the card's colour */
.mtip::after {
  content: '';
  position: absolute;
  left: calc(var(--mtip-arrow) - 6px);
  width: 12px;
  height: 12px;
  background: var(--mtip-bg);
  border: inherit;
  border-top-color: transparent;
  border-left-color: transparent;
  transform: rotate(45deg);
  -webkit-backdrop-filter: inherit;
  backdrop-filter: inherit;
}
.mtip--top::after {
  bottom: -6.5px;
}
.mtip--bottom::after {
  top: -6.5px;
  transform: rotate(225deg);
}
.mtip__head {
  display: flex;
  align-items: center;
  gap: 0.45rem;
}
.mtip__icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 1.45rem;
  height: 1.45rem;
  border-radius: 7px;
  background: color-mix(in srgb, var(--mtip-tint) 15%, transparent);
}
.mtip__icon svg {
  width: 0.9rem;
  height: 0.9rem;
  fill: var(--mtip-tint);
}
.mtip__title {
  font-size: 0.8rem;
  font-weight: 600;
  letter-spacing: -0.005em;
}
.mtip__chip {
  margin-inline-start: auto;
  padding: 0.08rem 0.45rem;
  border-radius: 999px;
  background: color-mix(in srgb, var(--mtip-muted) 14%, transparent);
  color: var(--mtip-muted);
  font-size: 0.66rem;
  font-weight: 600;
}
/* the meter's label, in a pale tint of that meter's colour */
.mtip__chip--online {
  background: color-mix(in srgb, #34c759 14%, transparent);
  color: #248a3d;
}
.mtip__chip--active {
  background: color-mix(in srgb, #ff9500 15%, transparent);
  color: #c45c00;
}
.mtip__chip--total {
  background: color-mix(in srgb, #007aff 13%, transparent);
  color: #0062cc;
}
.mtip__chip--traffic {
  background: color-mix(in srgb, #30b0c7 15%, transparent);
  color: #1d8296;
}
.app-dark .mtip__chip--online {
  background: color-mix(in srgb, #30d158 20%, transparent);
  color: #63e086;
}
.app-dark .mtip__chip--active {
  background: color-mix(in srgb, #ff9f0a 20%, transparent);
  color: #ffb340;
}
.app-dark .mtip__chip--total {
  background: color-mix(in srgb, #0a84ff 22%, transparent);
  color: #64aaff;
}
.app-dark .mtip__chip--traffic {
  background: color-mix(in srgb, #40c8e0 20%, transparent);
  color: #70d7ea;
}
.mtip__value {
  margin-top: 0.45rem;
  font-size: 1.12rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
}
.mtip__list {
  list-style: none;
  margin: 0.55rem 0 0.15rem;
  padding: 0.5rem 0 0;
  border-top: 0.5px solid color-mix(in srgb, var(--mtip-muted) 35%, transparent);
  display: grid;
  gap: 0.5rem;
  min-width: 14.5rem;
}
.mtip__item {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  column-gap: 0.5rem;
  row-gap: 0.25rem;
}
.mtip__avatar {
  grid-row: span 2;
  display: grid;
  place-items: center;
  width: 1.55rem;
  height: 1.55rem;
  border-radius: 50%;
  background: linear-gradient(160deg, color-mix(in srgb, var(--mtip-hue) 78%, #fff), var(--mtip-hue));
  color: #fff;
  font-size: 0.7rem;
  font-weight: 700;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.15);
}
.mtip__name {
  display: flex;
  align-items: center;
  gap: 0.3rem;
  min-width: 0;
  font-size: 0.76rem;
  font-weight: 600;
}
.mtip__name-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.mtip__tag {
  flex: none;
  padding: 0 0.35rem;
  border-radius: 999px;
  background: color-mix(in srgb, #007aff 13%, transparent);
  color: #007aff;
  font-size: 0.6rem;
  font-weight: 600;
  line-height: 1.4;
}
.app-dark .mtip__tag {
  color: #64d2ff;
}
.mtip__amount {
  font-size: 0.78rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.mtip__track {
  grid-column: 2 / 4;
  height: 4px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--mtip-muted) 18%, transparent);
  overflow: hidden;
}
.mtip__track-fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, color-mix(in srgb, var(--mtip-tint) 70%, #fff), var(--mtip-tint));
  /* the bars fill in as the card settles */
  animation: mtip-fill 0.75s 0.15s cubic-bezier(0.2, 0.8, 0.2, 1) both;
}
@keyframes mtip-fill {
  from {
    width: 0;
  }
}
/* the lines come in one after the other */
.mtip__item {
  animation: mtip-line 0.45s cubic-bezier(0.2, 0.8, 0.2, 1) both;
}
.mtip__item:nth-child(2) {
  animation-delay: 0.05s;
}
.mtip__item:nth-child(3) {
  animation-delay: 0.1s;
}
.mtip__item:nth-child(n + 4) {
  animation-delay: 0.15s;
}
@keyframes mtip-line {
  from {
    opacity: 0;
    transform: translateY(4px);
  }
}
@media (prefers-reduced-motion: reduce) {
  .mtip__track-fill,
  .mtip__item {
    animation: none;
  }
}
.mtip--online {
  --mtip-tint: #34c759;
}
.mtip--active {
  --mtip-tint: #ff9500;
}
.mtip--total {
  --mtip-tint: #007aff;
}
.mtip--traffic {
  --mtip-tint: #30b0c7;
}
.app-dark .mtip--online {
  --mtip-tint: #30d158;
}
.app-dark .mtip--active {
  --mtip-tint: #ff9f0a;
}
.app-dark .mtip--total {
  --mtip-tint: #0a84ff;
}
.app-dark .mtip--traffic {
  --mtip-tint: #40c8e0;
}
/* used, limit, left: an inset list of label and value, hairlines between */
.mtip__facts {
  margin: 0.55rem 0 0.1rem;
  padding: 0.15rem 0.6rem;
  border-radius: 10px;
  background: color-mix(in srgb, var(--mtip-muted) 9%, transparent);
  min-width: 13rem;
}
.mtip__fact {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.32rem 0;
  font-size: 0.75rem;
}
.mtip__fact + .mtip__fact {
  border-top: 0.5px solid color-mix(in srgb, var(--mtip-muted) 28%, transparent);
}
.mtip__fact dt {
  color: var(--mtip-muted);
}
.mtip__fact dd {
  margin: 0;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
.mtip__fact--strong dd {
  color: var(--mtip-tint);
  font-weight: 700;
}
.mtip--given {
  --mtip-tint: #5856d6;
}
.app-dark .mtip--given {
  --mtip-tint: #7d7aff;
}
.mtip__more-row {
  padding-inline-start: 2.05rem;
}
.mtip__more-note {
  font-size: 0.72rem;
  color: var(--mtip-muted);
}
/* "+3 more": a small tinted button that opens the whole list */
.mtip__more {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  padding: 0.22rem 0.55rem 0.22rem 0.65rem;
  border: 0;
  border-radius: 999px;
  background: color-mix(in srgb, var(--mtip-tint) 12%, transparent);
  color: var(--mtip-tint);
  font: inherit;
  font-size: 0.72rem;
  font-weight: 600;
  cursor: pointer;
  transition:
    background-color 0.2s ease,
    transform 0.25s cubic-bezier(0.25, 1.4, 0.4, 1);
}
.mtip__more svg {
  width: 0.7rem;
  height: 0.7rem;
}
html[dir='rtl'] .mtip__more svg {
  transform: scaleX(-1);
}
.mtip__more:hover {
  background: color-mix(in srgb, var(--mtip-tint) 20%, transparent);
}
.mtip__more:active {
  transform: scale(0.96);
}
.mtip__more:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--mtip-tint) 55%, transparent);
  outline-offset: 2px;
}
/* The sheet: the same card, larger, in the middle of a dimmed page */
.mtip-sheet-mask {
  position: fixed;
  inset: 0;
  z-index: 1310;
  display: grid;
  place-items: center;
  padding: 1rem;
  background: rgba(15, 23, 42, 0.28);
  -webkit-backdrop-filter: blur(3px);
  backdrop-filter: blur(3px);
}
.mtip.mtip-sheet {
  position: relative;
  display: flex;
  flex-direction: column;
  width: min(26rem, 100%);
  max-width: none;
  max-height: min(80vh, 40rem);
  padding: 1rem 1.1rem 1rem;
  border-radius: 20px;
  --mtip-bg: rgba(255, 255, 255, 0.94);
}
.app-dark .mtip.mtip-sheet {
  --mtip-bg: rgba(44, 44, 46, 0.95);
}
.mtip.mtip-sheet::after {
  display: none;
}
.mtip-sheet .mtip__title {
  font-size: 0.92rem;
}
.mtip-sheet .mtip__value {
  font-size: 1.5rem;
}
.mtip-sheet__list {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  margin-inline: -0.25rem;
  padding-inline: 0.25rem;
  gap: 0.6rem;
}
.mtip-sheet__close {
  display: grid;
  place-items: center;
  flex: none;
  width: 1.75rem;
  height: 1.75rem;
  margin-inline-start: 0.35rem;
  border: 0;
  border-radius: 50%;
  background: color-mix(in srgb, var(--mtip-muted) 16%, transparent);
  color: var(--mtip-muted);
  cursor: pointer;
  transition: background-color 0.2s ease;
}
.mtip-sheet__close:hover {
  background: color-mix(in srgb, var(--mtip-muted) 26%, transparent);
}
.mtip-sheet__close svg {
  width: 0.8rem;
  height: 0.8rem;
}
.mtip-sheet .mtip__chip {
  margin-inline-start: auto;
}
.mtip-sheet-enter-active {
  transition: opacity 0.3s ease;
}
.mtip-sheet-enter-active .mtip-sheet {
  transition:
    transform 0.5s cubic-bezier(0.16, 1.18, 0.3, 1),
    opacity 0.3s ease;
}
.mtip-sheet-leave-active {
  transition: opacity 0.2s ease;
}
.mtip-sheet-leave-active .mtip-sheet {
  transition:
    transform 0.2s ease-in,
    opacity 0.2s ease-in;
}
.mtip-sheet-enter-from,
.mtip-sheet-leave-to {
  opacity: 0;
}
.mtip-sheet-enter-from .mtip-sheet {
  transform: translateY(14px) scale(0.94);
  opacity: 0;
}
.mtip-sheet-leave-to .mtip-sheet {
  transform: scale(0.97);
  opacity: 0;
}
@media (prefers-reduced-motion: reduce) {
  .mtip-sheet-enter-from .mtip-sheet,
  .mtip-sheet-leave-to .mtip-sheet {
    transform: none;
  }
}
.mtip__note {
  margin: 0.2rem 0 0;
  font-size: 0.74rem;
  line-height: 1.4;
  color: var(--mtip-muted);
}
/* Opening: it grows out of its arrow and settles, a soft spring (a slight blur clearing as it comes in); closing:
   quicker and plain */
.mtip-enter-active {
  transition:
    opacity 0.32s cubic-bezier(0.2, 0.8, 0.2, 1),
    transform 0.55s cubic-bezier(0.16, 1.18, 0.3, 1),
    filter 0.4s ease-out;
}
.mtip-leave-active {
  transition:
    opacity 0.18s ease-in,
    transform 0.2s ease-in,
    filter 0.18s ease-in;
}
.mtip-enter-from {
  opacity: 0;
  transform: translateY(8px) scale(0.86);
  filter: blur(6px);
}
.mtip--bottom.mtip-enter-from {
  transform: translateY(-8px) scale(0.86);
}
.mtip-leave-to {
  opacity: 0;
  transform: scale(0.96);
  filter: blur(2px);
}
@media (prefers-reduced-motion: reduce) {
  .mtip-enter-active,
  .mtip-leave-active {
    transition: opacity 0.2s;
  }
  .mtip-enter-from,
  .mtip--bottom.mtip-enter-from,
  .mtip-leave-to {
    transform: none;
    filter: none;
  }
}
</style>

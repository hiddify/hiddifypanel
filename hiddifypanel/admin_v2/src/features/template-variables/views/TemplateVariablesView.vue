<template>
  <PageHeader :title="t('templateVariables.listTitle')" :subtitle="t('templateVariables.subtitle')" />

  <div class="tv-page">
    <!-- search and the group pills, a frosted bar that stays under the topbar -->
    <div class="tv-bar">
      <div class="tv-bar__row">
        <label class="tv-search">
          <VarGlyph name="search" :size="17" class="tv-search__icon" />
          <input
            v-model="query"
            type="search"
            class="tv-search__input"
            :placeholder="t('templateVariables.searchPlaceholder')"
            :autofocus="finePointer"
            enterkeyhint="search"
            autocomplete="off"
            spellcheck="false"
          />
          <Transition name="tv-fade">
            <button v-if="query" type="button" class="tv-search__clear" :aria-label="t('templateVariables.clear')" @click="query = ''">
              <VarGlyph name="close" :size="12" />
            </button>
          </Transition>
        </label>
        <button
          type="button"
          class="tv-round"
          :class="{ 'is-spinning': loading || loadingValues }"
          :aria-label="t('templateVariables.refresh')"
          :title="t('templateVariables.refresh')"
          @click="reload"
        >
          <VarGlyph name="refresh" :size="18" />
        </button>
      </div>

      <div ref="chipsEl" class="tv-chips" role="tablist" :aria-label="t('templateVariables.group')">
        <button
          v-for="chip in chips"
          :key="chip.id"
          type="button"
          role="tab"
          class="tv-chip"
          :class="{ 'is-active': chip.active }"
          :aria-selected="chip.active"
          :data-chip="chip.id"
          :style="{ '--tv-accent': chip.color }"
          @click="filterCategory = chip.id === ALL ? null : chip.id"
        >
          <VarGlyph :name="chip.icon" :size="15" />
          <span class="tv-chip__label">{{ chip.label }}</span>
          <span class="tv-chip__count">{{ chip.count }}</span>
        </button>
      </div>
    </div>

    <ListFilterStatus :shown="filtered.length" :total="variables.length" :active="filtersActive" @reset="resetFilters" />

    <!-- a failed request says so (names: nothing to show; values: the list stays, without its current values) -->
    <div v-if="loadFailed || valuesFailed" class="tv-notice" :class="{ 'is-error': loadFailed }" role="alert">
      <span class="tv-notice__text">{{ loadFailed ? t('templateVariables.loadFailed') : t('templateVariables.valuesFailed') }}</span>
      <button type="button" class="tv-notice__btn" :disabled="loading || loadingValues" @click="reload">{{ t('common.retry') }}</button>
    </div>

    <!-- first load: placeholder cells in the shape of the list -->
    <div v-if="loading && !variables.length" class="tv-section" aria-busy="true">
      <div class="tv-section__head">
        <span class="tv-tile tv-skel" />
        <span class="tv-skel tv-skel--title" />
      </div>
      <div class="tv-card">
        <div v-for="n in 6" :key="n" class="tv-skel-row">
          <span class="tv-skel tv-skel--label" />
          <span class="tv-skel tv-skel--code" />
        </div>
      </div>
    </div>

    <TransitionGroup v-else tag="div" ref="listEl" name="tv-list" class="tv-sections" :class="{ 'is-settling': settling }" :style="listLockH ? { height: `${listLockH}px`, overflow: 'clip', overflowClipMargin: '1.5rem' } : undefined" :css="animateSections">
      <section v-for="section in sections" :key="section.id" class="tv-section" :style="{ '--tv-accent': section.color }">
        <header class="tv-section__head">
          <span class="tv-tile"><VarGlyph :name="section.icon" :size="17" /></span>
          <div class="tv-section__titles">
            <h3 class="tv-section__title">{{ section.label }}</h3>
            <p v-if="section.hint" class="tv-section__hint">{{ section.hint }}</p>
          </div>
          <span class="tv-section__count">{{ section.total }}</span>
        </header>
        <ul class="tv-card">
          <VariableRow v-for="v in section.items" :key="v.key" :variable="v" />
        </ul>
      </section>
    </TransitionGroup>

    <!-- the Users page's pager: the bar, the page numbers, Previous / Next and the rows per page; the card shows
         only when the pager has something to show (more rows than the smallest page), like TablePager's own rule -->
    <div v-if="filtered.length > ROW_OPTIONS[0]" class="tv-pager" @pointerdown="onPagerPointerDown">
      <TablePager :first="page * rows" :rows="rows" :total-records="filtered.length" :options="ROW_OPTIONS" @page="goTo" @rows="setRows" />
    </div>

    <ListNoMatch v-if="!loading && filtersActive && !filtered.length" @reset="resetFilters" />
    <p v-else-if="!loading && !loadFailed && !variables.length" class="tv-empty">{{ t('common.none') }}</p>
  </div>
</template>

<script setup lang="ts">
import ListFilterStatus from '@/shared/components/ListFilterStatus.vue'
import ListNoMatch from '@/shared/components/ListNoMatch.vue'
import PageHeader from '@/shared/components/PageHeader.vue'
import TablePager from '@/shared/components/TablePager.vue'
import { useHashState } from '@/shared/composables/useHashState'
import { type ComponentPublicInstance, computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { TemplateVariableGroup } from '@/core/api/generated'
import type { CatalogVariable } from '@/shared/utils/template-variables'
import { useTemplateVariableCatalog } from '@/shared/composables/useTemplateVariableCatalog'
import VarGlyph from '../components/VarGlyph.vue'
import VariableRow from '../components/VariableRow.vue'

const { t, te } = useI18n()

/** The search box takes the keyboard at once, but not on a phone (it would pop the keyboard up). */
const finePointer = window.matchMedia('(pointer: fine)').matches

const ALL = '__all'
/** Glyph and tint of each group the server sends (iOS system colours); unknown groups get a tag. */
const GROUP_STYLE: Record<string, { icon: string; color: string }> = {
  hconfig: { icon: 'hconfig', color: '#8e8e93' },
  user: { icon: 'user', color: '#007aff' },
  users: { icon: 'users', color: '#5856d6' },
  domain: { icon: 'domain', color: '#30b0c7' },
  platform: { icon: 'platform', color: '#ff9500' },
  proxy: { icon: 'proxy', color: '#af52de' },
  custom_proxy: { icon: 'custom_proxy', color: '#ff2d55' },
  context: { icon: 'context', color: '#e0a100' },
  loop: { icon: 'loop', color: '#34c759' },
}
const styleOf = (id: string) => GROUP_STYLE[id] ?? { icon: 'tag', color: '#8e8e93' }
/** A key of this page in the panel language, else in English (te() alone looks at the current language only). */
const known = (key: string) => te(key) || te(key, 'en')
/** The group's name in the panel language; the server only sends English (a new group: the server's label). */
const groupLabel = (g: TemplateVariableGroup) => (known(`templateVariables.groups.${g.id}`) ? t(`templateVariables.groups.${g.id}`) : g.label)
/** Groups whose values come from a sample row, so the admin knows what "current value" means there. */
const groupHint = (id: string) => (known(`templateVariables.sample.${id}`) ? t(`templateVariables.sample.${id}`) : '')

const { groups, variables, loading, loadingValues, loadFailed, valuesFailed, load } = useTemplateVariableCatalog()
const query = ref<string | null>(null)
const filterCategory = ref<string | null>(null)
useHashState({ q: query, cat: filterCategory })

const filtersActive = computed(() => Boolean((query.value ?? '').trim() || filterCategory.value))
function resetFilters() {
  query.value = null
  filterCategory.value = null
}

function searchText(v: CatalogVariable): string {
  const value = v.value === undefined || v.value === null ? '' : typeof v.value === 'string' ? v.value : JSON.stringify(v.value)
  return [v.access, v.access_bracket, v.name, v.label, v.description, v.category_label, value].join('\n').toLowerCase()
}
const searchIndex = computed(() => new Map(variables.value.map((v) => [v, searchText(v)])))

/** Matches of the search, before the group filter (the pills count these). */
const matched = computed(() => {
  const words = (query.value ?? '').trim().toLowerCase().split(/\s+/).filter(Boolean)
  if (!words.length) return variables.value
  return variables.value.filter((v) => {
    const text = searchIndex.value.get(v) ?? ''
    return words.every((w) => text.includes(w))
  })
})
const filtered = computed(() => (filterCategory.value ? matched.value.filter((v) => v.category === filterCategory.value) : matched.value))

const chips = computed(() => {
  const counts = new Map<string, number>()
  for (const v of matched.value) counts.set(v.category ?? '', (counts.get(v.category ?? '') ?? 0) + 1)
  return [
    { id: ALL, label: t('templateVariables.all'), icon: 'all', color: 'var(--p-primary-color)', count: matched.value.length, active: !filterCategory.value },
    ...groups.value.map((g) => ({
      id: g.id,
      label: groupLabel(g),
      ...styleOf(g.id),
      count: counts.get(g.id) ?? 0,
      active: filterCategory.value === g.id,
    })),
  ]
})

/** Pages of a few cells keep the page short; a new search or group starts again at the first page. */
const ROW_OPTIONS = [10, 25, 50]
const rows = ref(ROW_OPTIONS[0])
const page = ref(0)
/*
 * Sections fade in after a search or group change, but not when the page turns: dragging the pager bar turns many
 * pages a second, and a fade restarting on every one made the list trail behind the handle.
 */
const animateSections = ref(true)
/*
 * While the pager bar is dragged, the list keeps the exact height it had when the handle was grabbed (a taller page
 * is cut off, a shorter one leaves room): nothing on the page moves under the finger, and the pager has nothing to
 * scroll back. When the finger lets go, the list opens or closes smoothly to the new page's own height. Page numbers
 * and the page field change it at once.
 */
const listEl = ref<ComponentPublicInstance | null>(null)
const listLockH = ref(0)
const settling = ref(false)
let dragging = false
let settleTimer: ReturnType<typeof setTimeout> | undefined
let endDrag: (() => void) | null = null
const listElement = () => listEl.value?.$el as HTMLElement | undefined
/** The list's own height: down to the bottom of its last child (the lock cuts or pads it). */
function ownHeight(el: HTMLElement) {
  const top = el.getBoundingClientRect().top
  const bottom = Math.max(top, ...[...el.children].map((c) => c.getBoundingClientRect().bottom))
  return Math.ceil(bottom - top + (el.offsetHeight - el.clientHeight))
}
function lockListHeight() {
  const el = listElement()
  if (!el) return
  clearTimeout(settleTimer)
  settling.value = false
  listLockH.value = el.offsetHeight
}
/** Back to the list's own height: animated from the locked height when `smooth`, at once otherwise. */
function releaseListHeight(smooth = false) {
  clearTimeout(settleTimer)
  const el = listElement()
  if (!smooth || !el || !listLockH.value) {
    settling.value = false
    listLockH.value = 0
    return
  }
  const own = ownHeight(el)
  if (Math.abs(own - listLockH.value) < 1) {
    listLockH.value = 0
    return
  }
  settling.value = true
  listLockH.value = own
  settleTimer = setTimeout(() => {
    settling.value = false
    listLockH.value = 0
  }, 360)
}
function stopDragListeners() {
  if (!endDrag) return
  window.removeEventListener('pointerup', endDrag)
  window.removeEventListener('pointercancel', endDrag)
  endDrag = null
}
function onPagerPointerDown(event: PointerEvent) {
  if (!event.isPrimary || endDrag || !(event.target as HTMLElement).closest('.pager__range')) return
  dragging = true
  lockListHeight()
  endDrag = () => {
    stopDragListeners()
    dragging = false
    releaseListHeight(true)
  }
  window.addEventListener('pointerup', endDrag)
  window.addEventListener('pointercancel', endDrag)
}
// a resize during a drag (a phone's toolbar showing or hiding) keeps the lock; any other resize drops it
const onResize = () => {
  if (!dragging) releaseListHeight()
}
onMounted(() => window.addEventListener('resize', onResize, { passive: true }))
onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
  stopDragListeners()
  clearTimeout(settleTimer)
})
watch([query, filterCategory], () => {
  animateSections.value = true
  releaseListHeight()
  page.value = 0
})
watch(filtered, (list) => {
  const last = Math.max(0, Math.ceil(list.length / rows.value) - 1)
  if (page.value > last) page.value = last
})
/** The pager itself keeps its place on screen while the cells above it change. */
function goTo(n: number) {
  animateSections.value = false
  if (!dragging) releaseListHeight()
  page.value = n
}
function setRows(n: number) {
  animateSections.value = false
  releaseListHeight()
  rows.value = n
  page.value = 0
}

const sections = computed(() => {
  const totals = new Map<string, number>()
  for (const v of filtered.value) totals.set(v.category ?? '', (totals.get(v.category ?? '') ?? 0) + 1)
  const shown = filtered.value.slice(page.value * rows.value, (page.value + 1) * rows.value)
  return groups.value
    .map((g) => ({
      id: g.id,
      label: groupLabel(g),
      hint: groupHint(g.id),
      ...styleOf(g.id),
      total: totals.get(g.id) ?? 0,
      items: shown.filter((v) => v.category === g.id),
    }))
    .filter((s) => s.items.length)
})

/* the chosen pill scrolls into view in the pill row (narrow screens) */
const chipsEl = ref<HTMLElement | null>(null)
watch(filterCategory, async (id) => {
  await nextTick()
  const chip = chipsEl.value?.querySelector<HTMLElement>(`[data-chip="${id ?? ALL}"]`)
  chip?.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' })
})

/** Always fresh on this page (settings may have changed since the editor's dialog loaded the catalog). */
function reload() {
  void load(true)
}

onMounted(reload)
</script>

<style scoped>
.tv-page {
  --tv-separator: var(--p-content-border-color);
  --tv-hover: color-mix(in srgb, var(--p-text-color) 4%, transparent);
  --tv-ease: cubic-bezier(0.2, 0.8, 0.2, 1);
  max-width: 64rem;
  margin-inline: auto;
}

/* ---------- frosted bar ---------- */
.tv-bar {
  position: sticky;
  top: calc(4.5rem + var(--safe-top, 0px));
  z-index: 4;
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
  margin-bottom: 0.75rem;
  padding: 0.65rem;
  border-radius: 22px;
  background: color-mix(in srgb, var(--p-content-background) 72%, transparent);
  -webkit-backdrop-filter: saturate(180%) blur(20px);
  backdrop-filter: saturate(180%) blur(20px);
  border: 1px solid color-mix(in srgb, var(--p-content-border-color) 70%, transparent);
  box-shadow:
    0 1px 2px rgb(0 0 0 / 4%),
    0 8px 24px -12px rgb(0 0 0 / 12%);
}
.tv-bar__row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.tv-search {
  position: relative;
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  height: 2.5rem;
  padding-inline: 0.75rem 0.4rem;
  border-radius: 12px;
  background: color-mix(in srgb, var(--p-text-color) 7%, transparent);
  color: var(--p-text-muted-color);
  cursor: text;
  transition:
    box-shadow 0.25s var(--tv-ease),
    background-color 0.25s var(--tv-ease);
}
.tv-search:focus-within {
  background: var(--p-content-background);
  box-shadow:
    0 0 0 1px var(--p-primary-color),
    0 0 0 4px color-mix(in srgb, var(--p-primary-color) 18%, transparent);
}
.tv-search__icon {
  flex: none;
}
.tv-search__input {
  flex: 1;
  min-width: 0;
  height: 100%;
  padding-inline: 0.5rem;
  border: 0;
  outline: 0;
  background: transparent;
  color: var(--p-text-color);
  font: inherit;
  font-size: 0.95rem;
}
.tv-search__input::placeholder {
  color: var(--p-text-muted-color);
  opacity: 0.85;
}
.tv-search__input::-webkit-search-cancel-button {
  display: none;
}
.tv-search__clear {
  flex: none;
  display: grid;
  place-items: center;
  width: 1.15rem;
  height: 1.15rem;
  border: 0;
  border-radius: 50%;
  color: var(--p-content-background);
  background: var(--p-text-muted-color);
  cursor: pointer;
  opacity: 0.75;
}
.tv-search__clear:hover {
  opacity: 1;
}

.tv-round {
  flex: none;
  display: grid;
  place-items: center;
  width: 2.5rem;
  height: 2.5rem;
  border: 0;
  border-radius: 50%;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
  cursor: pointer;
  transition:
    transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1),
    background-color 0.2s ease;
}
.tv-round:hover {
  background: color-mix(in srgb, var(--p-primary-color) 16%, transparent);
}
.tv-round:active {
  transform: scale(0.9);
}
.tv-round.is-spinning :deep(svg) {
  animation: tv-spin 0.9s linear infinite;
}
@keyframes tv-spin {
  to {
    transform: rotate(360deg);
  }
}

/* ---------- group pills ---------- */
.tv-chips {
  display: flex;
  gap: 0.4rem;
  margin-inline: -0.65rem;
  padding-inline: 0.65rem;
  overflow-x: auto;
  scroll-snap-type: x proximity;
  scrollbar-width: none;
  -webkit-mask-image: linear-gradient(to right, transparent, #000 0.65rem, #000 calc(100% - 0.65rem), transparent);
  mask-image: linear-gradient(to right, transparent, #000 0.65rem, #000 calc(100% - 0.65rem), transparent);
}
.tv-chips::-webkit-scrollbar {
  display: none;
}
.tv-chip {
  --tv-accent: var(--p-primary-color);
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  height: 2rem;
  padding-inline: 0.65rem 0.4rem;
  border: 0;
  border-radius: 999px;
  scroll-snap-align: center;
  font: inherit;
  font-size: 0.82rem;
  font-weight: 500;
  white-space: nowrap;
  color: var(--p-text-color);
  background: color-mix(in srgb, var(--p-text-color) 6%, transparent);
  cursor: pointer;
  transition:
    background-color 0.3s var(--tv-ease),
    color 0.3s var(--tv-ease),
    transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1),
    box-shadow 0.3s var(--tv-ease);
}
.tv-chip :deep(svg) {
  color: var(--tv-accent);
  transition: color 0.3s var(--tv-ease);
}
.tv-chip:hover {
  background: color-mix(in srgb, var(--tv-accent) 12%, transparent);
}
.tv-chip:active {
  transform: scale(0.95);
}
.tv-chip:focus-visible {
  outline: 2px solid var(--tv-accent);
  outline-offset: 2px;
}
.tv-chip__count {
  min-width: 1.35rem;
  padding: 0.05rem 0.4rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
  text-align: center;
  color: var(--p-text-muted-color);
  background: color-mix(in srgb, var(--p-text-color) 7%, transparent);
}
.tv-chip.is-active {
  color: #fff;
  background: var(--tv-accent);
  box-shadow: 0 4px 12px -4px color-mix(in srgb, var(--tv-accent) 70%, transparent);
}
.tv-chip.is-active :deep(svg) {
  color: #fff;
}
.tv-chip.is-active .tv-chip__count {
  color: #fff;
  background: rgb(255 255 255 / 22%);
}

/* ---------- sections ---------- */
.tv-sections {
  display: flex;
  flex-direction: column;
  gap: 1.4rem;
  margin-top: 0.75rem;
}
.tv-section {
  --tv-accent: var(--p-primary-color);
}
.tv-section__head {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  padding: 0 0.35rem 0.55rem;
}
.tv-tile {
  flex: none;
  display: grid;
  place-items: center;
  width: 1.9rem;
  height: 1.9rem;
  border-radius: 8px;
  color: #fff;
  background: linear-gradient(160deg, color-mix(in srgb, var(--tv-accent) 78%, #fff), var(--tv-accent) 70%);
  box-shadow:
    inset 0 0.5px 0 rgb(255 255 255 / 35%),
    0 2px 6px -2px color-mix(in srgb, var(--tv-accent) 65%, transparent);
}
.tv-section__titles {
  flex: 1;
  min-width: 0;
}
.tv-section__title {
  margin: 0;
  font-size: 1rem;
  font-weight: 650;
  letter-spacing: -0.015em;
  color: var(--p-text-color);
  overflow-wrap: anywhere;
}
.tv-section__hint {
  margin: 0.1rem 0 0;
  font-size: 0.76rem;
  color: var(--p-text-muted-color);
  overflow-wrap: anywhere;
}
.tv-section__count {
  flex: none;
  font-size: 0.8rem;
  font-variant-numeric: tabular-nums;
  color: var(--p-text-muted-color);
}
.tv-card {
  container: tv-list / inline-size;
  margin: 0;
  padding: 0;
  list-style: none;
  overflow: hidden;
  border-radius: 18px;
  background: var(--p-content-background);
  border: 1px solid color-mix(in srgb, var(--p-content-border-color) 75%, transparent);
  box-shadow:
    0 1px 2px rgb(0 0 0 / 3%),
    0 10px 30px -18px rgb(0 0 0 / 18%);
}

/* the shared pager, made compact for this card: no inner rule, smaller controls, tighter rows; no Previous / Next
   (the bar, « », the page numbers and the page field do the same), the page field right after the page numbers */
.tv-pager {
  container: tv-pager / inline-size;
  margin-top: 1.25rem;
  padding: 0.15rem 0.25rem;
  border-radius: 18px;
  background: var(--p-content-background);
  border: 1px solid color-mix(in srgb, var(--p-content-border-color) 75%, transparent);
  box-shadow:
    0 1px 2px rgb(0 0 0 / 3%),
    0 10px 30px -18px rgb(0 0 0 / 18%);
}
.tv-pager :deep(.table-pager) {
  position: relative;
  gap: 0.35rem;
  padding: 0;
}
.tv-pager :deep(.pager) {
  --pager-h: 2.15rem;
  gap: 0.55rem 0.75rem;
  padding: 0.6rem 0.75rem;
  border-top: 0;
  font-size: 0.84rem;
}
.tv-pager :deep(.pager__step) {
  display: none;
}
.tv-pager :deep(.pager__steps) {
  justify-self: center;
}
.tv-pager :deep(.table-pager__size) {
  padding: 0 0.75rem 0.55rem;
  font-size: 0.8rem;
}
/* a card wide enough: the count and the bar, then the page numbers and the page field side by side */
@container tv-pager (min-width: 560px) {
  .tv-pager :deep(.pager) {
    grid-template-columns: minmax(0, 1fr) auto auto minmax(0, 1fr);
    grid-template-areas:
      'report scrub scrub .'
      '. links steps .';
  }
  .tv-pager :deep(.pager__steps) {
    justify-self: start;
  }
  /* the page field keeps one width for 1- and 2-digit pages */
  .tv-pager :deep(.pager__jump-input) {
    width: 3rem;
  }
  /* a fixed slot for up to 7 page buttons, packed toward the page field: neither moves while the numbers change */
  .tv-pager :deep(.pager__links) {
    min-width: 21rem;
    flex-wrap: nowrap;
    justify-content: flex-end;
  }
}
/* wide card: the rows-per-page goes up beside the page numbers */
@container tv-pager (min-width: 860px) {
  .tv-pager :deep(.table-pager__size) {
    position: absolute;
    inset-inline-end: 0.75rem;
    bottom: 0.6rem;
    padding: 0;
  }
}
/* very narrow phones (320 px): a little less side padding */
@container tv-pager (max-width: 380px) {
  .tv-pager :deep(.pager) {
    padding-inline: 0.4rem;
  }
}
.tv-notice {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 0.75rem;
  margin: 0.25rem 0 0.75rem;
  padding: 0.65rem 0.75rem 0.65rem 1rem;
  border-radius: 14px;
  font-size: 0.85rem;
  color: #9a6700;
  background: color-mix(in srgb, #ff9f0a 14%, transparent);
}
.tv-notice.is-error {
  color: #d70015;
  background: color-mix(in srgb, #ff3b30 12%, transparent);
}
.app-dark .tv-notice {
  color: #ffb340;
}
.app-dark .tv-notice.is-error {
  color: #ff6961;
}
.tv-notice__text {
  min-width: 0;
  overflow-wrap: anywhere;
}
.tv-notice__btn {
  flex: none;
  height: 2rem;
  padding-inline: 0.9rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-weight: 600;
  color: inherit;
  background: color-mix(in srgb, currentColor 14%, transparent);
  cursor: pointer;
}
.tv-notice__btn:disabled {
  opacity: 0.5;
  cursor: default;
}
.tv-empty {
  padding: 2rem 0;
  text-align: center;
  color: var(--p-text-muted-color);
}

/* ---------- loading cells ---------- */
.tv-skel {
  display: block;
  border-radius: 6px;
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 25%,
    color-mix(in srgb, var(--p-text-color) 11%, transparent) 50%,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 75%
  );
  background-size: 300% 100%;
  animation: tv-shimmer 1.4s ease-in-out infinite;
}
.tv-tile.tv-skel {
  border-radius: 8px;
  box-shadow: none;
}
.tv-skel--title {
  width: 9rem;
  height: 0.9rem;
}
.tv-skel-row {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  padding: 0.95rem 1rem;
}
.tv-skel-row + .tv-skel-row {
  border-top: 1px solid var(--tv-separator);
}
.tv-skel--label {
  width: 40%;
  height: 0.85rem;
}
.tv-skel--code {
  width: 62%;
  height: 0.75rem;
}
@keyframes tv-shimmer {
  from {
    background-position: 100% 0;
  }
  to {
    background-position: 0 0;
  }
}

/* ---------- motion ---------- */
/* the list opening or closing to its own height after a drag of the pager bar */
.tv-sections.is-settling {
  transition: height 0.35s var(--tv-ease);
}
.tv-list-enter-active,
.tv-list-leave-active {
  transition:
    opacity 0.3s var(--tv-ease),
    transform 0.35s var(--tv-ease);
}
.tv-list-enter-from,
.tv-list-leave-to {
  opacity: 0;
  transform: translateY(8px) scale(0.99);
}
.tv-list-leave-active {
  display: none;
}
.tv-fade-enter-active,
.tv-fade-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.2s ease;
}
.tv-fade-enter-from,
.tv-fade-leave-to {
  opacity: 0;
  transform: scale(0.6);
}

/* wide screens: all pills fit, so they wrap instead of scrolling */
@media (min-width: 992px) {
  .tv-chips {
    flex-wrap: wrap;
    overflow: visible;
    -webkit-mask-image: none;
    mask-image: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .tv-skel,
  .tv-round.is-spinning :deep(svg) {
    animation: none;
  }
  .tv-list-enter-active,
  .tv-list-leave-active,
  .tv-chip,
  .tv-round,
  .tv-search {
    transition: none;
  }
}
</style>

<template>
  <div class="tp-head">
    <PageHeader :title="t('template.listTitle')" :subtitle="t('template.subtitle')" />
    <RouterLink v-slot="{ href }" :to="{ name: 'template-new' }" custom>
      <a :href="href" class="tp-new" @click="onLinkClick($event, 'new')">
        <TplGlyph name="plus" :size="18" />
        <span>{{ t('template.new') }}</span>
      </a>
    </RouterLink>
  </div>

  <div class="tp-page">
    <!-- search, category and core: a frosted bar that stays under the topbar -->
    <div class="tp-bar">
      <div class="tp-bar__row">
        <label class="tp-search">
          <TplGlyph name="search" :size="17" class="tp-search__icon" />
          <input
            v-model="query"
            type="search"
            class="tp-search__input"
            :placeholder="t('template.searchPlaceholder')"
            :autofocus="finePointer"
            enterkeyhint="search"
            autocomplete="off"
            spellcheck="false"
          />
          <Transition name="tp-fade">
            <button v-if="query" type="button" class="tp-search__clear" :aria-label="t('template.clearSearch')" @click="query = ''">
              <TplGlyph name="close" :size="12" />
            </button>
          </Transition>
        </label>
        <button
          type="button"
          class="tp-round"
          :class="{ 'is-spinning': loading }"
          :aria-label="t('template.refresh')"
          :title="t('template.refresh')"
          @click="load(true)"
        >
          <TplGlyph name="refresh" :size="18" />
        </button>
      </div>

      <!-- category: an iOS segmented control with a sliding thumb -->
      <div class="tp-seg-scroll">
        <div ref="segEl" class="tp-seg" role="tablist" :aria-label="t('template.category')">
          <span class="tp-seg__thumb" :style="thumbStyle" aria-hidden="true" />
          <button
            v-for="seg in segments"
            :key="seg.id"
            type="button"
            role="tab"
            class="tp-seg__opt"
            :class="{ 'is-active': seg.active }"
            :aria-selected="seg.active"
            :data-seg="seg.id"
            @click="filterCategory = seg.id === ALL ? null : seg.id"
          >
            <span class="tp-seg__label">{{ seg.label }}</span>
            <span class="tp-seg__count">{{ seg.count }}</span>
          </button>
        </div>
      </div>

      <!-- core: coloured pills -->
      <div ref="coresEl" class="tp-cores" role="tablist" :aria-label="t('template.core')">
        <button
          v-for="pill in corePills"
          :key="pill.id"
          type="button"
          role="tab"
          class="tp-core"
          :class="{ 'is-active': pill.active }"
          :aria-selected="pill.active"
          :data-core="pill.id"
          :style="{ '--tp-accent': pill.color }"
          @click="filterCore = pill.id === ALL ? null : pill.id"
        >
          <TplGlyph v-if="pill.id === ALL" name="all" :size="14" />
          <span v-else class="tp-core__dot" aria-hidden="true" />
          <span>{{ pill.label }}</span>
          <span class="tp-core__count">{{ pill.count }}</span>
        </button>
      </div>
    </div>

    <ListFilterStatus :shown="filtered.length" :total="templates.length" :active="filtersActive" @reset="resetFilters" />

    <div v-if="loadFailed" class="tp-notice" role="alert">
      <span>{{ t('common.loadFailed') }}</span>
      <button type="button" class="tp-notice__btn" :disabled="loading" @click="load(true)">{{ t('common.retry') }}</button>
    </div>

    <!-- first load: placeholder rows in the shape of the list -->
    <div v-if="loading && !templates.length" class="tp-card" aria-busy="true">
      <div v-for="n in 6" :key="n" class="tp-skel-row">
        <span class="tp-skel tp-skel--tile" />
        <span class="tp-skel-lines">
          <span class="tp-skel tp-skel--title" />
          <span class="tp-skel tp-skel--slug" />
        </span>
      </div>
    </div>

    <TransitionGroup v-else-if="shown.length" tag="ul" ref="listEl" name="tp-list" class="tp-card" :class="{ 'is-settling': settling }" :style="{ minHeight: listMinH ? `${listMinH}px` : undefined }" :css="animateRows">
      <li v-for="tpl in shown" :key="tpl.id ?? tpl.slug" class="tp-row" :style="{ '--tp-accent': coreColor(tpl.core) }">
        <RouterLink v-slot="{ href }" :to="{ name: 'template-edit', params: { id: tpl.id } }" custom>
        <a
          :href="href"
          class="tp-row__main"
          @click="onLinkClick($event, tpl.id)"
          @pointerdown="tpl.id && prefetchTemplate(tpl.id)"
          @focus="tpl.id && prefetchTemplate(tpl.id)"
        >
          <span class="tp-tile"><TplGlyph :name="categoryIcon(tpl.category)" :size="19" /></span>
          <span class="tp-row__text">
            <span class="tp-row__title">{{ tpl.description || tpl.name || tpl.slug }}</span>
            <code class="tp-row__slug" dir="ltr">{{ tpl.slug }}</code>
            <span class="tp-row__tags">
              <span class="tp-tag tp-tag--core">{{ coreName(tpl.core) }}</span>
              <span v-if="tpl.category" class="tp-tag" :style="{ '--tp-tag': templateCategoryColor(tpl.category) }">{{ categoryLabel(tpl.category) }}</span>
              <SysBadge v-if="tpl.is_builtin" :customized="tpl.builtin_override" icon-only class="tp-sys" />
            </span>
          </span>
          <TplGlyph name="chevron" :size="16" class="tp-row__chev" />
        </a>
        </RouterLink>
        <div class="tp-row__actions">
          <button
            type="button"
            class="tp-act"
            :disabled="busyId === tpl.id"
            :aria-label="`${t('common.duplicate')}: ${tpl.slug}`"
            :title="t('common.duplicate')"
            @click="duplicate(tpl)"
          >
            <TplGlyph name="duplicate" :size="17" />
          </button>
          <button
            v-if="!tpl.is_builtin"
            type="button"
            class="tp-act tp-act--danger"
            :aria-label="`${t('common.delete')}: ${tpl.slug}`"
            :title="t('common.delete')"
            @click="confirmDelete(tpl)"
          >
            <TplGlyph name="trash" :size="17" />
          </button>
        </div>
        <!-- phones: the row's chevron sits at its far end, after the buttons (the one in the link has no room there);
             a tap on it opens the template like the row -->
        <span class="tp-row__chev-end" aria-hidden="true" @click="tpl.id && openSheet(tpl.id)">
          <TplGlyph name="chevron" :size="15" />
        </span>
      </li>
    </TransitionGroup>

    <ListNoMatch v-else-if="!loading && filtersActive" @reset="resetFilters" />
    <p v-else-if="!loading && !loadFailed" class="tp-empty">{{ t('common.none') }}</p>

    <!-- the Users page's pager; the card shows only when there is more than one small page -->
    <div v-if="filtered.length > ROW_OPTIONS[0]" ref="pagerEl" class="tp-pager" @pointerdown="onPagerPointerDown">
      <TablePager :first="page * rows" :rows="rows" :total-records="filtered.length" :options="ROW_OPTIONS" @page="goTo" @rows="setRows" />
    </div>
  </div>

  <TemplateEditorSheet
    v-if="sheetShownId"
    ref="sheetRef"
    :id="sheetShownId"
    :open="sheetOpen"
    @close="closeSheet"
    @closed="onSheetClosed"
    @open="onSheetOpenOther"
    @changed="sheetChanged = true"
  />
</template>

<script setup lang="ts">
import ListFilterStatus from '@/shared/components/ListFilterStatus.vue'
import ListNoMatch from '@/shared/components/ListNoMatch.vue'
import { useHashState } from '@/shared/composables/useHashState'
import { type ComponentPublicInstance, computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { coreName, templateCategoryName } from '@/shared/utils/protocols'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useDangerConfirm } from '@/shared/composables/useDangerConfirm'
import { useToast } from 'primevue/usetoast'
import TablePager from '@/shared/components/TablePager.vue'
import { protoColor, templateCategoryColor } from '@/shared/utils/proto-color'
import PageHeader from '@/shared/components/PageHeader.vue'
import SysBadge from '@/shared/components/SysBadge.vue'
import TplGlyph from '../components/TplGlyph.vue'
import TemplateEditorSheet from '../components/TemplateEditorSheet.vue'
import { backGuardActive } from '@/core/layout/sakai/composables/useBackOpensMenu'
import { proxyTemplatesApi, type ProxyTemplate } from '@/core/api/generated'
import { prefetchTemplate, templateMeta } from '../meta-cache'

const { t, te } = useI18n()
const router = useRouter()
const route = useRoute()
const dangerConfirm = useDangerConfirm()
const toast = useToast()

/** The search box takes the keyboard at once, but not on a phone (it would pop the keyboard up). */
const finePointer = window.matchMedia('(pointer: fine)').matches

const ALL = '__all'
const CATEGORY_ICONS: Record<string, string> = { server_inbound: 'server_inbound', client_outbound: 'client_outbound', base_config: 'base_config' }
const categoryIcon = (c: string | undefined) => CATEGORY_ICONS[String(c ?? '').toLowerCase()] ?? 'doc'
/** The category in the panel language (English names for a language without them, a new category as it comes). */
function categoryLabel(c: string) {
  const key = `template.categories.${c}`
  return te(key) || te(key, 'en') ? t(key) : templateCategoryName(c)
}
const coreColor = (core: string | undefined) => protoColor(core)

const templates = ref<ProxyTemplate[]>([])
const loading = ref(false)
const loadFailed = ref(false)
const coreOptions = ref<string[]>([])
const categoryOptions = ref<string[]>([])

const query = ref('')
const filterCore = ref<string | null>(null)
const filterCategory = ref<string | null>(null)
/* links saved before the single search box: #desc=… / #slug=… open as #q=… */
{
  const hash = new URLSearchParams(window.location.hash.replace(/^#/, ''))
  const old = [hash.get('desc'), hash.get('slug')].filter(Boolean).join(' ')
  if (old && !hash.get('q')) {
    hash.delete('desc')
    hash.delete('slug')
    hash.set('q', old)
    window.history.replaceState(window.history.state, '', `${window.location.pathname}${window.location.search}#${hash}`)
  }
}
useHashState({ q: query, core: filterCore, cat: filterCategory })

const filtersActive = computed(() => Boolean(query.value.trim() || filterCore.value || filterCategory.value))
function resetFilters() {
  query.value = ''
  filterCore.value = null
  filterCategory.value = null
}

/** Every word of the search in the title, slug or name (any order). */
const searched = computed(() => {
  const words = query.value.trim().toLowerCase().split(/\s+/).filter(Boolean)
  if (!words.length) return templates.value
  return templates.value.filter((tpl) => {
    const text = [tpl.description, tpl.slug, tpl.name, coreName(tpl.core)].join('\n').toLowerCase()
    return words.every((w) => text.includes(w))
  })
})
const filtered = computed(() =>
  searched.value.filter((tpl) => (!filterCore.value || tpl.core === filterCore.value) && (!filterCategory.value || tpl.category === filterCategory.value)),
)

function countBy(list: ProxyTemplate[], key: 'core' | 'category') {
  const counts = new Map<string, number>()
  for (const tpl of list) counts.set(tpl[key], (counts.get(tpl[key]) ?? 0) + 1)
  return counts
}
/** Each control counts what the other filters leave, so a number is what a tap on it would show. */
const segments = computed(() => {
  const base = searched.value.filter((tpl) => !filterCore.value || tpl.core === filterCore.value)
  const counts = countBy(base, 'category')
  const ids = [...new Set([...categoryOptions.value, ...counts.keys()])]
  return [
    { id: ALL, label: t('template.allCategories'), count: base.length, active: !filterCategory.value },
    ...ids.map((id) => ({ id, label: categoryLabel(id), count: counts.get(id) ?? 0, active: filterCategory.value === id })),
  ]
})
const corePills = computed(() => {
  const base = searched.value.filter((tpl) => !filterCategory.value || tpl.category === filterCategory.value)
  const counts = countBy(base, 'core')
  // the cores that have templates (and the chosen one), the busiest first
  const ids = [...new Set([...coreOptions.value, ...countBy(templates.value, 'core').keys()])]
    .filter((id) => (counts.get(id) ?? 0) > 0 || id === filterCore.value)
    .sort((a, b) => (counts.get(b) ?? 0) - (counts.get(a) ?? 0) || coreName(a).localeCompare(coreName(b)))
  return [
    { id: ALL, label: t('template.allCores'), color: 'var(--p-primary-color)', count: base.length, active: !filterCore.value },
    ...ids.map((id) => ({ id, label: coreName(id), color: coreColor(id), count: counts.get(id) ?? 0, active: filterCore.value === id })),
  ]
})

/* the sliding thumb of the segmented control sits under the chosen option */
const segEl = ref<HTMLElement | null>(null)
const thumb = ref({ x: 0, w: 0 })
function placeThumb() {
  const el = segEl.value?.querySelector<HTMLElement>('.tp-seg__opt.is-active')
  if (el) thumb.value = { x: el.offsetLeft, w: el.offsetWidth }
}
const thumbStyle = computed(() => ({ width: `${thumb.value.w}px`, transform: `translateX(${thumb.value.x}px)`, opacity: thumb.value.w ? 1 : 0 }))
let segObserver: ResizeObserver | undefined
onMounted(() => {
  segObserver = new ResizeObserver(() => placeThumb())
  if (segEl.value) segObserver.observe(segEl.value)
})
onBeforeUnmount(() => segObserver?.disconnect())
// the thumb follows the chosen option and any width change of the options (labels, counts)
watch(
  () => segments.value.map((seg) => `${seg.id}:${seg.label}:${seg.count}:${seg.active}`).join('|'),
  () => nextTick(placeThumb),
)

/* the chosen option / pill scrolls into view in its row (narrow screens) */
const coresEl = ref<HTMLElement | null>(null)
watch(filterCore, async (id) => {
  await nextTick()
  coresEl.value?.querySelector<HTMLElement>(`[data-core="${id ?? ALL}"]`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' })
})
watch(filterCategory, async (id) => {
  await nextTick()
  segEl.value?.querySelector<HTMLElement>(`[data-seg="${id ?? ALL}"]`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' })
})

/** Pages of a few rows keep the page short; a new search or filter starts again at the first page. */
const ROW_OPTIONS = [10, 25, 50]
const rows = ref(ROW_OPTIONS[0])
const page = ref(0)
/*
 * Rows fade in after a search or filter, but not when the page turns: dragging the pager bar turns many pages a
 * second, and a fade restarting on every one made the list trail behind the handle.
 */
const animateRows = ref(true)
/*
 * Paging without jumps (this list's last page holds two rows, the others ten):
 * - While the pager bar is dragged, the list keeps the tallest height it had during the drag (a shorter page leaves
 *   room), so the pager under the finger is not pulled up.
 * - When a turned page is taller, the list opens to it over 0.3 s and every frame the window scrolls by however far
 *   the pager was pushed: the pager and the handle stay where they are, every row shows, nothing jumps.
 * - A page shorter than the window cannot scroll that far: room is added under the page (body padding) while needed.
 * - At rest (finger up, glide over) the held height and the room close smoothly: no empty space stays.
 * The height is set on the element directly, so it changes in the same frame as the scroll; the `:style` binding
 * stays an object so Vue never drops the whole style attribute with it.
 */
const listEl = ref<ComponentPublicInstance | null>(null)
const pagerEl = ref<HTMLElement | null>(null)
const listMinH = ref(0)
const settling = ref(false)
let dragging = false
let endDrag: (() => void) | null = null
let settleTimer: ReturnType<typeof setTimeout> | undefined
let growFrame = 0
/** Each glide gets a number: a newer glide (or a reset) stops an older one, so one scrolls at a time. */
let glideGen = 0
let gliding = false
/** Removes the current glide's wheel / touch listeners (set while a glide follows the pager). */
let unfollow: (() => void) | null = null
let room = 0
let roomFrame = 0
const ease = (k: number) => 1 - (1 - k) ** 3

const listElement = () => listEl.value?.$el as HTMLElement | undefined
/** The list's own height: down to the bottom of its last row (a set height or min-height cuts or pads it). */
function contentHeight(el: HTMLElement) {
  const top = el.getBoundingClientRect().top
  const bottom = Math.max(top, ...[...el.children].map((c) => c.getBoundingClientRect().bottom))
  // from the outer top edge (top border included) to the last row, plus the bottom border
  return bottom - top + (parseFloat(getComputedStyle(el).borderBottomWidth) || 0)
}
/** "Reduce motion" in the system settings: the same steady result, without the glides. */
const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

function holdListHeight() {
  const el = listElement()
  if (!el) return
  clearTimeout(settleTimer)
  settling.value = false
  listMinH.value = Math.max(listMinH.value, el.offsetHeight)
}
/** Back to the list's own height: animated from the held height when `smooth`, at once otherwise. */
function releaseListHeight(smooth = false) {
  clearTimeout(settleTimer)
  const el = listElement()
  if (!smooth || !el || !listMinH.value) {
    settling.value = false
    listMinH.value = 0
    return
  }
  const own = contentHeight(el)
  if (own >= listMinH.value - 1) {
    listMinH.value = 0
    return
  }
  settling.value = true
  listMinH.value = own
  settleTimer = setTimeout(() => {
    settling.value = false
    listMinH.value = 0
  }, 360)
}

/* --- room under the page --- */
function setRoom(px: number) {
  room = Math.max(0, Math.ceil(px))
  document.body.style.paddingBottom = room ? `${room}px` : ''
  if (room) window.addEventListener('scroll', shrinkRoom, { passive: true })
  else window.removeEventListener('scroll', shrinkRoom)
}
/** Room the window has scrolled back out of is not needed any more (checked once a frame, not on every event). */
let shrinkQueued = 0
function shrinkRoom() {
  if (roomFrame || shrinkQueued) return
  shrinkQueued = requestAnimationFrame(() => {
    shrinkQueued = 0
    if (roomFrame || !room) return
    const ownEnd = document.documentElement.scrollHeight - room
    setRoom(Math.min(room, window.scrollY + window.innerHeight - ownEnd))
  })
}
/** Scrolls by `dy`, first making room under the page when it is too short to scroll that far. */
function scrollAlong(dy: number) {
  cancelAnimationFrame(roomFrame)
  roomFrame = 0
  const ownEnd = document.documentElement.scrollHeight - room
  const need = window.scrollY + dy + window.innerHeight - ownEnd
  if (need > room) setRoom(need)
  window.scrollBy({ top: dy, behavior: 'instant' as ScrollBehavior })
}
/** At rest the room closes over 0.3 s (the window slides back as the page shortens), or at once. */
function closeRoom(smooth = true) {
  cancelAnimationFrame(roomFrame)
  roomFrame = 0
  if (!room) return
  if (!smooth || reducedMotion()) return setRoom(0)
  const from = room
  let start = 0
  const step = (t: number) => {
    if (!start) start = t
    const k = Math.min(1, Math.max(0, (t - start) / 300))
    setRoom(from * (1 - ease(k)))
    roomFrame = k < 1 ? requestAnimationFrame(step) : 0
  }
  roomFrame = requestAnimationFrame(step)
}
const settleIfIdle = () => !dragging && !gliding && closeRoom()

/* --- the glide --- */
/** Stops a glide in progress and drops its set height (a new search, filter, rows per page, a reload). */
function stopGlide() {
  unfollow?.()
  glideGen++
  cancelAnimationFrame(growFrame)
  gliding = false
  const el = listElement()
  if (el) el.style.height = ''
}
/**
 * Turns the page with `turn()`. The list keeps the height it has now (mid-glide too) while the new page renders, so
 * the pager does not move yet; measured once the new page is on screen, a taller page is opened smoothly.
 */
function glideTo(turn: () => void) {
  const el = listElement()
  if (!el) return turn()
  cancelAnimationFrame(growFrame)
  unfollow?.()
  const gen = ++glideGen
  const from = el.offsetHeight
  el.style.height = `${from}px`
  turn()
  // after turn(): this runs once the new page has rendered (and before the pager's own scroll-back looks)
  void nextTick(() => {
    if (gen !== glideGen) return
    const now = listElement()
    if (!now) return
    const target = Math.max(contentHeight(now), listMinH.value)
    if (target <= from + 1) {
      now.style.height = ''
      gliding = false
      settleIfIdle()
      return
    }
    gliding = true
    const anchor = pagerEl.value?.getBoundingClientRect().top ?? 0
    // the user scrolling (wheel, a finger outside the pager) takes over: the list still opens, the window is theirs
    let follow = true
    const takeOver = (e: Event) => {
      if (!pagerEl.value?.contains(e.target as Node)) follow = false
    }
    unfollow?.()
    window.addEventListener('wheel', takeOver, { passive: true })
    window.addEventListener('touchmove', takeOver, { passive: true })
    unfollow = () => {
      window.removeEventListener('wheel', takeOver)
      window.removeEventListener('touchmove', takeOver)
      unfollow = null
    }
    const done = () => {
      unfollow?.()
      now.style.height = ''
      gliding = false
      settleIfIdle()
    }
    const duration = reducedMotion() ? 0 : 300
    let start = 0
    const step = (t: number) => {
      if (gen !== glideGen) return
      if (!start) start = t
      const k = duration ? Math.min(1, Math.max(0, (t - start) / duration)) : 1
      now.style.height = `${from + (target - from) * ease(k)}px`
      const drift = pagerEl.value ? pagerEl.value.getBoundingClientRect().top - anchor : 0
      if (follow && Math.abs(drift) >= 0.5) scrollAlong(drift)
      if (k < 1) growFrame = requestAnimationFrame(step)
      else done()
    }
    growFrame = requestAnimationFrame(step)
  })
}

/* --- the drag --- */
function stopDragListeners() {
  if (!endDrag) return
  window.removeEventListener('pointerup', endDrag)
  window.removeEventListener('pointercancel', endDrag)
  window.removeEventListener('blur', endDrag)
  endDrag = null
}
function onPagerPointerDown(event: PointerEvent) {
  if (!event.isPrimary || !(event.target as HTMLElement).closest('.pager__range')) return
  // a drag whose pointerup never came (let go outside the window) ends here first
  endDrag?.()
  dragging = true
  endDrag = () => {
    stopDragListeners()
    dragging = false
    releaseListHeight(true)
    settleIfIdle()
  }
  window.addEventListener('pointerup', endDrag)
  window.addEventListener('pointercancel', endDrag)
  // the window losing focus mid-drag (Alt-Tab, let go outside it): no pointerup will come
  window.addEventListener('blur', endDrag)
}

/** A new search, filter, rows per page or list: no glide, no held height, the room closes. */
function resetPaging() {
  stopGlide()
  releaseListHeight()
  closeRoom()
}
const onResize = () => {
  // a drag, a glide, a settle or a closing room is still moving: a phone's address bar showing or hiding must not
  // cut it short (each ends by itself)
  if (dragging || gliding || roomFrame || settling.value) return
  releaseListHeight()
  closeRoom(false)
}
onMounted(() => window.addEventListener('resize', onResize, { passive: true }))
onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
  stopDragListeners()
  clearTimeout(settleTimer)
  cancelAnimationFrame(growFrame)
  cancelAnimationFrame(roomFrame)
  cancelAnimationFrame(shrinkQueued)
  unfollow?.()
  roomFrame = 0
  setRoom(0)
})

watch([query, filterCore, filterCategory], () => {
  animateRows.value = true
  resetPaging()
  page.value = 0
})
function goTo(n: number) {
  animateRows.value = false
  if (dragging) holdListHeight()
  else releaseListHeight()
  glideTo(() => (page.value = n))
}
watch(filtered, (list) => {
  const last = Math.max(0, Math.ceil(list.length / rows.value) - 1)
  if (page.value > last) page.value = last
})
function setRows(n: number) {
  animateRows.value = false
  resetPaging()
  rows.value = n
  page.value = 0
}
const shown = computed(() => filtered.value.slice(page.value * rows.value, (page.value + 1) * rows.value))

/** `fresh`: ask for the cores and categories again too (the Reload button). */
async function load(fresh = false) {
  loading.value = true
  loadFailed.value = false
  try {
    const [meta, list] = await Promise.all([templateMeta(fresh), proxyTemplatesApi.list()])
    coreOptions.value = [...new Set([...meta.server_cores, ...meta.client_cores])]
    categoryOptions.value = meta.template_categories ?? []
    // a new list (reload, after a delete): no glide or held height from the old one
    resetPaging()
    templates.value = list
  } catch {
    loadFailed.value = true
    toast.add({ severity: 'error', summary: t('common.loadFailed'), life: 5000 })
  } finally {
    loading.value = false
    await nextTick()
    placeThumb()
  }
}

/** The id being copied: its button waits, so a double tap makes one copy. */
const busyId = ref<number | null>(null)
async function duplicate(tpl: ProxyTemplate) {
  if (!tpl.id || busyId.value) return
  busyId.value = tpl.id
  try {
    const copy = await proxyTemplatesApi.duplicate(tpl.id)
    toast.add({ severity: 'success', summary: t('common.duplicate'), life: 3000 })
    void load()
    openSheet(Number(copy.id))
  } catch {
    toast.add({ severity: 'error', summary: t('template.duplicateFailed'), life: 5000 })
  } finally {
    busyId.value = null
  }
}

function confirmDelete(tpl: ProxyTemplate) {
  dangerConfirm({
    message: t('common.confirmDelete'),
    header: t('common.delete'),
    acceptLabel: t('common.delete'),
    rejectLabel: t('common.cancel'),
    accept: async () => {
      if (!tpl.id) return
      await proxyTemplatesApi.delete(tpl.id)
      toast.add({ severity: 'success', summary: t('common.deleted'), life: 3000 })
      await load()
    },
  })
}

/*
 * The editor sheet. The open template is in the URL (?edit=<id>, or "new"): a refresh or a shared link opens it, and
 * the browser's / phone's Back closes it. Opening pushes one history entry; moving to another template inside the
 * sheet (a duplicate, a first save) replaces it, so one Back always returns to the list.
 */
const sheetQueryId = computed(() => (typeof route.query.edit === 'string' && route.query.edit ? route.query.edit : null))
const sheetShownId = ref<string | null>(null)
const sheetOpen = ref(false)
const sheetChanged = ref(false)
let pushedSheet = false
watch(
  sheetQueryId,
  (id) => {
    if (id) {
      sheetShownId.value = id
      sheetOpen.value = true
    } else {
      sheetOpen.value = false
    }
  },
  { immediate: true },
)
const withEdit = (id: string | null) => {
  const query = { ...route.query }
  if (id) query.edit = id
  else delete query.edit
  // the filters live in the hash (written outside the router): keep them
  return { query, hash: window.location.hash }
}
function openSheet(id: number | 'new') {
  pushedSheet = true
  void router.push(withEdit(String(id)))
}
/** A plain click opens the sheet; Ctrl/⌘/Shift-click or a middle click keeps the link's own behaviour (a new tab). */
function onLinkClick(event: MouseEvent, id: number | 'new' | undefined) {
  if (id === undefined || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  openSheet(id)
}
function onSheetOpenOther(id: number) {
  closingConfirmed = true
  void router.replace(withEdit(String(id)))
}
const sheetRef = ref<InstanceType<typeof TemplateEditorSheet> | null>(null)
/** The sheet asked and the user agreed (or nothing was unsaved): the route change that closes it may go. */
let closingConfirmed = false
/*
 * The browser's Back (a desktop button, Android back, Safari's edge swipe) or a link elsewhere moves the URL without
 * the sheet's Close: unsaved changes are asked about there too. "Keep Editing" cancels the move (the router puts the
 * URL back), so the sheet and its edits stay.
 */
async function mayLeaveSheet(): Promise<boolean> {
  if (closingConfirmed) {
    closingConfirmed = false
    return true
  }
  if (!sheetOpen.value || !sheetRef.value?.isDirty()) return true
  return sheetRef.value.askDiscard()
}
onBeforeRouteUpdate((to, from) => (from.query.edit && to.query.edit !== from.query.edit ? mayLeaveSheet() : true))
onBeforeRouteLeave(() => mayLeaveSheet())
function closeSheet() {
  closingConfirmed = true
  // the installed app on a phone keeps a guard entry on top of the history (back opens the menu): a step back would
  // only hit the guard, so the sheet closes by replacing the URL there
  if (pushedSheet && window.history.state?.back && !backGuardActive()) {
    pushedSheet = false
    router.back()
  } else {
    void router.replace(withEdit(null))
  }
}
function onSheetClosed() {
  sheetShownId.value = null
  if (sheetChanged.value) {
    sheetChanged.value = false
    void load()
  }
}

/*
 * The editor sheet's code editor (Monaco) is large: fetch it while the list is idle, so the first template opened
 * shows its content at once instead of after a second.
 */
onMounted(() => {
  // not while a sheet is open: it loads Monaco itself, and this long task would land in the middle of scrolling it
  const warm = () => {
    if (sheetShownId.value) return
    void import('@/shared/monaco/setup').then((m) => m.ensureMonaco()).catch(() => {})
  }
  const idle = (window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number }).requestIdleCallback
  if (idle) idle(warm, { timeout: 3000 })
  else setTimeout(warm, 1500)
})

onMounted(load)
</script>

<style scoped>
.tp-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0 1rem;
}
.tp-head > :first-child {
  flex: 1 1 16rem;
  min-width: 0;
}
.tp-new {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  height: 2.5rem;
  margin-bottom: 1.25rem;
  padding-inline: 0.9rem 1.1rem;
  border-radius: 999px;
  font-weight: 600;
  font-size: 0.92rem;
  color: var(--p-primary-contrast-color);
  background: var(--p-primary-color);
  text-decoration: none;
  white-space: nowrap;
  box-shadow: 0 6px 16px -8px color-mix(in srgb, var(--p-primary-color) 80%, transparent);
  transition:
    transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1),
    filter 0.2s ease;
}
.tp-new:hover {
  filter: brightness(1.06);
}
.tp-new:active {
  transform: scale(0.95);
}
.tp-new:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 3px;
}

.tp-page {
  --tp-separator: var(--p-content-border-color);
  --tp-hover: color-mix(in srgb, var(--p-text-color) 4%, transparent);
  --tp-ease: cubic-bezier(0.2, 0.8, 0.2, 1);
  max-width: 64rem;
  margin-inline: auto;
}

/* ---------- frosted bar ---------- */
.tp-bar {
  position: sticky;
  top: calc(4.5rem + var(--safe-top, 0px));
  z-index: 4;
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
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
.tp-bar__row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}
.tp-search {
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
    box-shadow 0.25s var(--tp-ease),
    background-color 0.25s var(--tp-ease);
}
.tp-search:focus-within {
  background: var(--p-content-background);
  box-shadow:
    0 0 0 1px var(--p-primary-color),
    0 0 0 4px color-mix(in srgb, var(--p-primary-color) 18%, transparent);
}
.tp-search__input {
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
.tp-search__input::placeholder {
  color: var(--p-text-muted-color);
  opacity: 0.85;
}
.tp-search__input::-webkit-search-cancel-button {
  display: none;
}
.tp-search__clear {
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
.tp-search__clear:hover {
  opacity: 1;
}
.tp-round {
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
.tp-round:hover {
  background: color-mix(in srgb, var(--p-primary-color) 16%, transparent);
}
.tp-round:active {
  transform: scale(0.9);
}
.tp-round.is-spinning :deep(svg) {
  animation: tp-spin 0.9s linear infinite;
}
@keyframes tp-spin {
  to {
    transform: rotate(360deg);
  }
}

/* ---------- segmented control ---------- */
.tp-seg-scroll {
  overflow-x: auto;
  scrollbar-width: none;
  margin-inline: -0.15rem;
  padding-inline: 0.15rem;
}
.tp-seg-scroll::-webkit-scrollbar {
  display: none;
}
.tp-seg {
  position: relative;
  display: flex;
  min-width: max-content;
  padding: 3px;
  border-radius: 11px;
  background: color-mix(in srgb, var(--p-text-color) 8%, transparent);
}
.tp-seg__thumb {
  position: absolute;
  inset-block: 3px;
  left: 0;
  border-radius: 8px;
  background: var(--p-content-background);
  box-shadow:
    0 1px 2px rgb(0 0 0 / 10%),
    0 3px 8px -2px rgb(0 0 0 / 12%);
  transition:
    transform 0.35s cubic-bezier(0.3, 1.3, 0.5, 1),
    width 0.35s cubic-bezier(0.3, 1.3, 0.5, 1),
    opacity 0.2s ease;
}
.app-dark .tp-seg__thumb {
  background: color-mix(in srgb, var(--p-text-color) 16%, var(--p-content-background));
}
.tp-seg__opt {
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
.tp-seg__opt.is-active {
  font-weight: 650;
}
.tp-seg__opt:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
}
.tp-seg__count {
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
  color: var(--p-text-muted-color);
}

/* ---------- core pills ---------- */
.tp-cores {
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
.tp-cores::-webkit-scrollbar {
  display: none;
}
.tp-core {
  --tp-accent: var(--p-primary-color);
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  height: 1.9rem;
  padding-inline: 0.65rem 0.4rem;
  border: 0;
  border-radius: 999px;
  scroll-snap-align: center;
  font: inherit;
  font-size: 0.8rem;
  font-weight: 500;
  white-space: nowrap;
  color: var(--p-text-color);
  background: color-mix(in srgb, var(--p-text-color) 6%, transparent);
  cursor: pointer;
  transition:
    background-color 0.3s var(--tp-ease),
    color 0.3s var(--tp-ease),
    transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1),
    box-shadow 0.3s var(--tp-ease);
}
.tp-core :deep(svg) {
  color: var(--tp-accent);
}
.tp-core__dot {
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 50%;
  background: var(--tp-accent);
}
.tp-core:hover {
  background: color-mix(in srgb, var(--tp-accent) 12%, transparent);
}
.tp-core:active {
  transform: scale(0.95);
}
.tp-core:focus-visible {
  outline: 2px solid var(--tp-accent);
  outline-offset: 2px;
}
.tp-core__count {
  min-width: 1.3rem;
  padding: 0.05rem 0.4rem;
  border-radius: 999px;
  font-size: 0.7rem;
  font-variant-numeric: tabular-nums;
  text-align: center;
  color: var(--p-text-muted-color);
  background: color-mix(in srgb, var(--p-text-color) 7%, transparent);
}
.tp-core.is-active {
  color: #fff;
  background: var(--tp-accent);
  box-shadow: 0 4px 12px -4px color-mix(in srgb, var(--tp-accent) 70%, transparent);
}
.tp-core.is-active :deep(svg) {
  color: #fff;
}
.tp-core.is-active .tp-core__dot {
  background: #fff;
}
.tp-core.is-active .tp-core__count {
  color: #fff;
  background: rgb(255 255 255 / 22%);
}

/* ---------- list ---------- */
.tp-card {
  margin: 0.75rem 0 0;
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
.tp-row {
  --tp-accent: var(--p-primary-color);
  position: relative;
  display: flex;
  align-items: center;
  transition: background-color 0.2s ease;
}
/* the hairline between rows, inset after the tile like an iOS list */
.tp-row + .tp-row::before {
  content: '';
  position: absolute;
  top: 0;
  inset-inline: 4.1rem 0;
  height: 1px;
  background: var(--tp-separator);
  transform: scaleY(0.6);
}
@media (hover: hover) {
  .tp-row:hover {
    background: var(--tp-hover);
  }
}
.tp-row__main {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 0.8rem;
  padding: 0.75rem 0.25rem 0.75rem 1rem;
  color: inherit;
  text-decoration: none;
  border-radius: 14px;
}
html[dir='rtl'] .tp-row__main {
  padding: 0.75rem 1rem 0.75rem 0.25rem;
}
.tp-row__main:active {
  background: var(--tp-hover);
}
.tp-row__main:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -3px;
}
.tp-tile {
  flex: none;
  display: grid;
  place-items: center;
  width: 2.35rem;
  height: 2.35rem;
  border-radius: 10px;
  color: #fff;
  background: linear-gradient(160deg, color-mix(in srgb, var(--tp-accent) 75%, #fff), var(--tp-accent) 72%);
  box-shadow:
    inset 0 0.5px 0 rgb(255 255 255 / 35%),
    0 3px 8px -3px color-mix(in srgb, var(--tp-accent) 70%, transparent);
}
.tp-row__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}
.tp-row__title {
  font-size: 0.95rem;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--p-text-color);
  overflow-wrap: anywhere;
}
.tp-row__slug {
  align-self: flex-start;
  max-width: 100%;
  font-family: ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.76rem;
  color: var(--p-text-muted-color);
  overflow-wrap: anywhere;
  unicode-bidi: isolate;
  text-align: left;
}
.tp-row__tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.3rem;
  margin-top: 0.15rem;
}
.tp-tag {
  --tp-tag: var(--tp-accent);
  display: inline-flex;
  align-items: center;
  height: 1.3rem;
  padding-inline: 0.5rem;
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 600;
  white-space: nowrap;
  color: color-mix(in srgb, var(--tp-tag) 82%, var(--p-text-color));
  background: color-mix(in srgb, var(--tp-tag) 13%, transparent);
}
.tp-sys {
  font-size: 0.75rem;
}
.tp-row__chev {
  flex: none;
  color: var(--p-text-muted-color);
  opacity: 0.5;
  transition: transform 0.25s var(--tp-ease);
}
html[dir='rtl'] .tp-row__chev {
  transform: scaleX(-1);
}
.tp-row__main:hover .tp-row__chev {
  transform: translateX(2px);
}
html[dir='rtl'] .tp-row__main:hover .tp-row__chev {
  transform: scaleX(-1) translateX(2px);
}
.tp-row__actions {
  flex: none;
  display: flex;
  align-items: center;
  gap: 0.3rem;
  padding-inline: 0.35rem 0.85rem;
}
.tp-act {
  display: grid;
  place-items: center;
  width: 2.1rem;
  height: 2.1rem;
  border: 0;
  border-radius: 50%;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
  cursor: pointer;
  transition:
    transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1),
    background-color 0.2s ease;
}
.tp-act:hover {
  background: color-mix(in srgb, var(--p-primary-color) 16%, transparent);
}
.tp-act:active {
  transform: scale(0.88);
}
.tp-act:disabled {
  opacity: 0.5;
  cursor: progress;
}
.tp-act:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.tp-act--danger {
  color: #ff3b30;
  background: color-mix(in srgb, #ff3b30 10%, transparent);
}
.tp-act--danger:hover {
  background: color-mix(in srgb, #ff3b30 16%, transparent);
}

/* phones: the actions sit under the chevron column, smaller */
@media (max-width: 575px) {
  .tp-row {
    align-items: stretch;
  }
  .tp-row__main {
    padding-inline-end: 0.1rem;
    gap: 0.7rem;
  }
  .tp-row__actions {
    flex-direction: column;
    justify-content: center;
    padding-inline: 0.2rem 0.6rem;
  }
  .tp-act {
    width: 1.95rem;
    height: 1.95rem;
  }
  .tp-row__chev {
    display: none;
  }
}
/* the chevron at the row's far end: phones only (on wider screens the link's own chevron shows) */
.tp-row__chev-end {
  display: none;
  flex: none;
  place-items: center;
  align-self: stretch;
  padding-inline: 0.1rem 0.7rem;
  color: var(--p-text-muted-color);
  opacity: 0.5;
  cursor: pointer;
}
html[dir='rtl'] .tp-row__chev-end :deep(svg) {
  transform: scaleX(-1);
}
@media (max-width: 575px) {
  .tp-row__actions {
    padding-inline-end: 0.1rem;
  }
  .tp-row__chev-end {
    display: grid;
  }
}

/* the shared pager, made compact for this card: no inner rule, smaller controls, tighter rows; no Previous / Next
   (the bar, « », the page numbers and the page field do the same), the page field right after the page numbers */
.tp-pager {
  container: tp-pager / inline-size;
  margin-top: 1.25rem;
  padding: 0.15rem 0.25rem;
  border-radius: 18px;
  background: var(--p-content-background);
  border: 1px solid color-mix(in srgb, var(--p-content-border-color) 75%, transparent);
  box-shadow:
    0 1px 2px rgb(0 0 0 / 3%),
    0 10px 30px -18px rgb(0 0 0 / 18%);
}
.tp-pager :deep(.table-pager) {
  position: relative;
  gap: 0.35rem;
  padding: 0;
}
.tp-pager :deep(.pager) {
  --pager-h: 2.15rem;
  gap: 0.55rem 0.75rem;
  padding: 0.6rem 0.75rem;
  border-top: 0;
  font-size: 0.84rem;
}
.tp-pager :deep(.pager__step) {
  display: none;
}
.tp-pager :deep(.pager__steps) {
  justify-self: center;
}
.tp-pager :deep(.table-pager__size) {
  padding: 0 0.75rem 0.55rem;
  font-size: 0.8rem;
}
/* a card wide enough: the count and the bar, then the page numbers and the page field side by side */
@container tp-pager (min-width: 560px) {
  .tp-pager :deep(.pager) {
    grid-template-columns: minmax(0, 1fr) auto auto minmax(0, 1fr);
    grid-template-areas:
      'report scrub scrub .'
      '. links steps .';
  }
  .tp-pager :deep(.pager__steps) {
    justify-self: start;
  }
  /* the page field keeps one width for 1- and 2-digit pages */
  .tp-pager :deep(.pager__jump-input) {
    width: 3rem;
  }
  /* a fixed slot for up to 7 page buttons, packed toward the page field: neither moves while the numbers change */
  .tp-pager :deep(.pager__links) {
    min-width: 21rem;
    flex-wrap: nowrap;
    justify-content: flex-end;
  }
}
/* wide card: the rows-per-page goes up beside the page numbers */
@container tp-pager (min-width: 860px) {
  .tp-pager :deep(.table-pager__size) {
    position: absolute;
    inset-inline-end: 0.75rem;
    bottom: 0.6rem;
    padding: 0;
  }
}
/* very narrow phones (320 px): a little less side padding */
@container tp-pager (max-width: 380px) {
  .tp-pager :deep(.pager) {
    padding-inline: 0.4rem;
  }
}
.tp-empty {
  padding: 2rem 0;
  text-align: center;
  color: var(--p-text-muted-color);
}
.tp-notice {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 0.75rem;
  margin: 0.25rem 0 0.75rem;
  padding: 0.65rem 0.75rem 0.65rem 1rem;
  border-radius: 14px;
  font-size: 0.85rem;
  color: #d70015;
  background: color-mix(in srgb, #ff3b30 12%, transparent);
}
.app-dark .tp-notice {
  color: #ff6961;
}
.tp-notice__btn {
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

/* ---------- loading rows ---------- */
.tp-skel-row {
  display: flex;
  align-items: center;
  gap: 0.8rem;
  padding: 0.85rem 1rem;
}
.tp-skel-row + .tp-skel-row {
  border-top: 1px solid var(--tp-separator);
}
.tp-skel-lines {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
}
.tp-skel {
  display: block;
  border-radius: 6px;
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 25%,
    color-mix(in srgb, var(--p-text-color) 11%, transparent) 50%,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 75%
  );
  background-size: 300% 100%;
  animation: tp-shimmer 1.4s ease-in-out infinite;
}
.tp-skel--tile {
  width: 2.35rem;
  height: 2.35rem;
  border-radius: 10px;
}
.tp-skel--title {
  width: 45%;
  height: 0.85rem;
}
.tp-skel--slug {
  width: 65%;
  height: 0.7rem;
}
@keyframes tp-shimmer {
  from {
    background-position: 100% 0;
  }
  to {
    background-position: 0 0;
  }
}

/* ---------- motion ---------- */
/* the list shrinking back to its own height after a drag of the pager bar */
.tp-card.is-settling {
  transition: min-height 0.35s var(--tp-ease);
}
.tp-list-enter-active {
  transition:
    opacity 0.3s var(--tp-ease),
    transform 0.35s var(--tp-ease);
}
.tp-list-enter-from {
  opacity: 0;
  transform: translateY(6px);
}
.tp-list-leave-active {
  display: none;
}
.tp-fade-enter-active,
.tp-fade-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.2s ease;
}
.tp-fade-enter-from,
.tp-fade-leave-to {
  opacity: 0;
  transform: scale(0.6);
}

/* wide screens: the core pills all fit, so they wrap instead of scrolling */
@media (min-width: 992px) {
  .tp-cores {
    flex-wrap: wrap;
    overflow: visible;
    -webkit-mask-image: none;
    mask-image: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .tp-skel,
  .tp-round.is-spinning :deep(svg) {
    animation: none;
  }
  .tp-list-enter-active,
  .tp-card.is-settling,
  .tp-seg__thumb,
  .tp-core,
  .tp-round,
  .tp-act,
  .tp-new,
  .tp-search,
  .tp-row__chev {
    transition: none;
  }
}
</style>

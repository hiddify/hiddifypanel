<template>
  <div class="bc-head">
    <PageHeader :title="t('baseConfig.listTitle')" :subtitle="t('baseConfig.subtitle')" />
    <RouterLink v-slot="{ href }" :to="{ name: 'base-config-new' }" custom>
      <a :href="href" class="bc-new" @click="onLinkClick($event, 'new')">
        <BcGlyph name="plus" :size="18" />
        <span>{{ t('baseConfig.new') }}</span>
      </a>
    </RouterLink>
  </div>

  <div class="bc-page">
    <!-- search, side and state: a frosted bar that stays under the topbar -->
    <div class="bc-bar">
      <div class="bc-bar__row">
        <label class="bc-search">
          <BcGlyph name="search" :size="17" class="bc-search__icon" />
          <input
            ref="searchEl"
            v-model="query"
            type="search"
            class="bc-search__input"
            :placeholder="t('baseConfig.searchPlaceholder')"
            :autofocus="finePointer"
            enterkeyhint="search"
            autocomplete="off"
            spellcheck="false"
          />
          <Transition name="bc-fade">
            <button v-if="query" type="button" class="bc-search__clear" :aria-label="t('baseConfig.clearSearch')" @click="clearSearch">
              <BcGlyph name="close" :size="12" />
            </button>
          </Transition>
        </label>
        <button
          type="button"
          class="bc-round"
          :class="{ 'is-spinning': loading }"
          :aria-label="t('baseConfig.refresh')"
          :title="t('baseConfig.refresh')"
          :aria-disabled="loading"
          @click="!loading && load()"
        >
          <BcGlyph name="refresh" :size="18" />
        </button>
      </div>
      <div class="bc-bar__filters">
        <BcSegmented v-model="sideChoice" :options="sideSegments" :label="t('baseConfig.side')" class="bc-bar__side" />
        <BcSegmented v-model="stateChoice" :options="stateSegments" :label="t('baseConfig.status')" />
      </div>

      <!-- core: coloured pills (the old list's core filter) -->
      <div ref="coresEl" class="bc-cores" role="group" :aria-label="t('baseConfig.core')">
        <button
          v-for="pill in corePills"
          :key="pill.id"
          type="button"
          class="bc-core"
          :class="{ 'is-active': pill.active }"
          :aria-pressed="pill.active"
          :data-core="pill.id"
          :style="{ '--bc-pill': pill.color }"
          @click="filterCore = pill.id === ALL ? null : pill.id"
        >
          <span class="bc-core__dot" aria-hidden="true" />
          <span>{{ pill.label }}</span>
          <span class="bc-core__count">{{ pill.count }}</span>
        </button>
      </div>
    </div>

    <ListFilterStatus :shown="filtered.length" :total="configs.length" :active="filtersActive" @reset="resetFilters" />

    <div v-if="loadFailed" class="bc-notice" role="alert">
      <span>{{ t('common.loadFailed') }}</span>
      <button type="button" class="bc-notice__btn" :disabled="loading" @click="load">{{ t('common.retry') }}</button>
    </div>

    <!-- first load: placeholder rows in the shape of the list -->
    <div v-if="loading && !configs.length" class="bc-section" aria-busy="true">
      <div class="bc-card">
        <div v-for="n in 5" :key="n" class="bc-skel-row">
          <span class="bc-skel bc-skel--tile" />
          <span class="bc-skel-lines">
            <span class="bc-skel bc-skel--title" />
            <span class="bc-skel bc-skel--desc" />
          </span>
        </div>
      </div>
    </div>

    <TransitionGroup v-else tag="div" name="bc-list" class="bc-sections">
      <section v-for="section in sections" :key="section.side" class="bc-section" :style="{ '--bc-side': section.color }">
        <header class="bc-section__head">
          <span class="bc-section__tile"><BcGlyph :name="section.icon" :size="17" /></span>
          <div class="bc-section__titles">
            <h3 class="bc-section__title">{{ section.label }}</h3>
            <p v-if="section.hint" class="bc-section__hint">{{ section.hint }}</p>
          </div>
          <span class="bc-section__count">{{ section.rows.length }}</span>
        </header>
        <ul class="bc-card">
          <li v-for="row in section.rows" :key="row.id ?? row.name" class="bc-row" :class="{ 'is-off': row.enable === false }" :style="{ '--bc-accent': protoColor(row.core) }">
            <RouterLink v-slot="{ href }" :to="{ name: 'base-config-edit', params: { id: row.id } }" custom>
            <a :href="href" class="bc-row__main" @click="onLinkClick($event, row.id)">
              <span class="bc-tile"><BcGlyph :name="sideIcon(row.side)" :size="19" /></span>
              <span class="bc-row__text">
                <span class="bc-row__title">{{ row.name }}</span>
                <span v-if="row.description" class="bc-row__desc">{{ row.description }}</span>
                <span class="bc-row__tags">
                  <span class="bc-tag">{{ coreName(row.core) }}</span>
                  <span v-if="row.version" class="bc-tag bc-tag--plain" dir="ltr">≥ {{ row.version }}</span>
                  <SysBadge v-if="row.is_builtin" :customized="row.builtin_override" icon-only class="bc-sys" />
                </span>
              </span>
              <BcGlyph name="chevron" :size="16" class="bc-row__chev" />
            </a>
            </RouterLink>
            <div class="bc-row__actions">
              <!-- a built-in base is always on (the server keeps it on): its switch shows that and cannot be moved -->
              <label
                class="bc-switch"
                :class="{ 'is-locked': row.is_builtin }"
                :title="row.is_builtin ? t('baseConfig.builtinAlwaysOn') : row.enable === false ? t('common.disabled') : t('common.enabled')"
              >
                <input
                  type="checkbox"
                  role="switch"
                  :checked="row.enable !== false"
                  @click="busy.has(row.id ?? -1) && $event.preventDefault()"
                  :disabled="row.is_builtin"
                  :aria-disabled="busy.has(row.id ?? -1) || undefined"
                  :aria-label="t('baseConfig.enableLabel', { name: row.name })"
                  @change="toggleEnable(row, ($event.target as HTMLInputElement).checked)"
                />
                <span class="bc-switch__track" aria-hidden="true"><span class="bc-switch__knob" /></span>
              </label>
              <button
                type="button"
                class="bc-act"
                :disabled="busy.has(row.id ?? -1)"
                :aria-label="`${t('common.duplicate')}: ${row.name}`"
                :title="t('common.duplicate')"
                @click="duplicate(row)"
              >
                <BcGlyph name="duplicate" :size="17" />
              </button>
              <button
                v-if="!row.is_builtin"
                type="button"
                class="bc-act bc-act--danger"
                :disabled="busy.has(row.id ?? -1)"
                :aria-label="`${t('common.delete')}: ${row.name}`"
                :title="t('common.delete')"
                @click="confirmDelete(row)"
              >
                <BcGlyph name="trash" :size="17" />
              </button>
            </div>
            <!-- phones: the row's chevron sits at its far end, after the switch and buttons (the one in the link has no
                 room there); a tap on it opens the base config like the row -->
            <span class="bc-row__chev-end" aria-hidden="true" @click="row.id && openSheet(row.id)">
              <BcGlyph name="chevron" :size="15" />
            </span>
          </li>
        </ul>
      </section>
    </TransitionGroup>

    <ListNoMatch v-if="!loading && filtersActive && !filtered.length" @reset="resetFilters" />
    <p v-else-if="!loading && !loadFailed && !configs.length" class="bc-empty">{{ t('common.none') }}</p>
  </div>

  <BaseConfigEditorSheet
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
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { coreName, sideName } from '@/shared/utils/protocols'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useDangerConfirm } from '@/shared/composables/useDangerConfirm'
import { useToast } from 'primevue/usetoast'
import { protoColor, templateCategoryColor } from '@/shared/utils/proto-color'
import PageHeader from '@/shared/components/PageHeader.vue'
import SysBadge from '@/shared/components/SysBadge.vue'
import BcGlyph from '../components/BcGlyph.vue'
import BcSegmented from '../components/BcSegmented.vue'
import BaseConfigEditorSheet from '../components/BaseConfigEditorSheet.vue'
import { backGuardActive } from '@/core/layout/sakai/composables/useBackOpensMenu'
import { proxyBaseConfigsApi, type ProxyBaseConfig, type ProxyBaseConfigMeta } from '@/core/api/generated'

const { t, te } = useI18n()
const route = useRoute()
const router = useRouter()
const dangerConfirm = useDangerConfirm()
const toast = useToast()

/** The search box takes the keyboard at once, but not on a phone (it would pop the keyboard up). */
const finePointer = window.matchMedia('(pointer: fine)').matches

const configs = ref<ProxyBaseConfig[]>([])
const meta = ref<ProxyBaseConfigMeta | null>(null)
const loading = ref(false)
const loadFailed = ref(false)

const ALL = 'all'
const query = ref('')
const filterSide = ref<string | null>(null)
const filterState = ref<'on' | 'off' | null>(null)
const filterCore = ref<string | null>(null)

/* links saved before the single search box (#name= / #desc= / #ver=, #on=1|0) open as #q= and #state= (#core= stays) */
{
  const hash = new URLSearchParams(window.location.hash.replace(/^#/, ''))
  const old = ['name', 'desc', 'ver'].map((k) => hash.get(k)).filter(Boolean).join(' ')
  const on = hash.get('on')
  if ((old && !hash.get('q')) || ((on === '1' || on === '0') && !hash.get('state'))) {
    for (const k of ['name', 'desc', 'ver', 'on']) hash.delete(k)
    if (old) hash.set('q', old)
    if (on === '1' || on === '0') hash.set('state', on === '1' ? 'on' : 'off')
    window.history.replaceState(window.history.state, '', `${window.location.pathname}${window.location.search}#${hash}`)
  }
}
useHashState({ q: query, side: filterSide, state: filterState, core: filterCore })
// a state from a hand-made link (#state=yes): no filter
if (filterState.value !== null && filterState.value !== 'on' && filterState.value !== 'off') filterState.value = null

const sideChoice = computed({ get: () => filterSide.value ?? ALL, set: (v: string) => (filterSide.value = v === ALL ? null : v) })
const stateChoice = computed({
  get: () => filterState.value ?? ALL,
  set: (v: string) => (filterState.value = v === 'on' || v === 'off' ? v : null),
})

const searchEl = ref<HTMLInputElement | null>(null)
/** Clearing the search keeps the keyboard in the field (the clear button itself goes away). */
function clearSearch() {
  query.value = ''
  searchEl.value?.focus()
}
const filtersActive = computed(() => Boolean(query.value.trim() || filterSide.value || filterState.value || filterCore.value))
function resetFilters() {
  query.value = ''
  filterSide.value = null
  filterState.value = null
  filterCore.value = null
}

/** The side in the panel language ("server" → Server), English for a language without it, else as it comes. */
function sideLabel(side: string) {
  const key = `baseConfig.sides.${side}`
  return te(key) || te(key, 'en') ? t(key) : sideName(side)
}
function sideHint(side: string) {
  const key = `baseConfig.sideHints.${side}`
  return te(key) || te(key, 'en') ? t(key) : ''
}
const sideIcon = (side: string | undefined) => (side === 'server' ? 'server' : side === 'client' ? 'client' : 'config')
/** A side's colour: the one the Templates page gives it (Server Inbound: sky, Client Outbound: orange). */
const sideColor = (side: string) =>
  side === 'server' ? templateCategoryColor('server_inbound') : side === 'client' ? templateCategoryColor('client_outbound') : protoColor(side)

/** Every word of the search in the name, description, core or version (any order). */
const searched = computed(() => {
  const words = query.value.trim().toLowerCase().split(/\s+/).filter(Boolean)
  if (!words.length) return configs.value
  return configs.value.filter((row) => {
    const text = [row.name, row.description, row.core, coreName(row.core), row.version].join('\n').toLowerCase()
    return words.every((w) => text.includes(w))
  })
})
const isOn = (row: ProxyBaseConfig) => row.enable !== false
const bySide = (row: ProxyBaseConfig) => !filterSide.value || row.side === filterSide.value
const byState = (row: ProxyBaseConfig) => !filterState.value || isOn(row) === (filterState.value === 'on')
const byCore = (row: ProxyBaseConfig) => !filterCore.value || row.core === filterCore.value
const filtered = computed(() => searched.value.filter((row) => bySide(row) && byState(row) && byCore(row)))

/** The sides in the server's order, then any other side the list has. */
const sideOrder = computed(() => [...new Set([...(meta.value?.sides ?? []), ...configs.value.map((r) => r.side).filter(Boolean)])] as string[])
/** Each control counts what the other filters leave, so a number is what a tap on it would show. */
const sideSegments = computed(() => {
  const base = searched.value.filter((row) => byState(row) && byCore(row))
  return [
    { id: ALL, label: t('baseConfig.all'), count: base.length },
    ...sideOrder.value.map((side) => ({ id: side, label: sideLabel(side), count: base.filter((r) => r.side === side).length })),
  ]
})
const stateSegments = computed(() => {
  const base = searched.value.filter((row) => bySide(row) && byCore(row))
  return [
    { id: ALL, label: t('baseConfig.all'), count: base.length },
    { id: 'on', label: t('baseConfig.on'), count: base.filter(isOn).length },
    { id: 'off', label: t('baseConfig.off'), count: base.filter((r) => !isOn(r)).length },
  ]
})

/** The cores that have configs under the other filters (and the chosen one), the busiest first, then by name. */
const corePills = computed(() => {
  const base = searched.value.filter((row) => bySide(row) && byState(row))
  const counts = new Map<string, number>()
  for (const row of base) if (row.core) counts.set(row.core, (counts.get(row.core) ?? 0) + 1)
  if (filterCore.value && !counts.has(filterCore.value)) counts.set(filterCore.value, 0)
  const ids = [...counts.keys()].sort((a, b) => (counts.get(b) ?? 0) - (counts.get(a) ?? 0) || coreName(a).localeCompare(coreName(b)))
  return [
    { id: ALL, label: t('baseConfig.allCores'), color: 'var(--p-primary-color)', count: base.length, active: !filterCore.value },
    ...ids.map((id) => ({ id, label: coreName(id), color: protoColor(id), count: counts.get(id) ?? 0, active: filterCore.value === id })),
  ]
})
/* the chosen pill scrolls into view in its row (narrow screens) */
const coresEl = ref<HTMLElement | null>(null)
watch(filterCore, async (id) => {
  await nextTick()
  coresEl.value?.querySelector<HTMLElement>(`[data-core="${CSS.escape(id ?? ALL)}"]`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' })
})

/** One inset card per side, in the sides' order; a row sorted by core name inside it. */
const sections = computed(() =>
  sideOrder.value
    .map((side) => ({
      side,
      label: sideLabel(side),
      hint: sideHint(side),
      icon: sideIcon(side),
      color: sideColor(side),
      rows: filtered.value.filter((r) => r.side === side).sort((a, b) => coreName(a.core).localeCompare(coreName(b.core)) || a.name.localeCompare(b.name)),
    }))
    .filter((s) => s.rows.length),
)

/** Each load gets a number: the answer of an older one (a quick second Reload) is dropped. */
let loadGen = 0
async function load() {
  const gen = ++loadGen
  loading.value = true
  loadFailed.value = false
  try {
    // meta first: the server adds new built-in configs there, so the list after it has them
    const m = await proxyBaseConfigsApi.meta()
    const list = await proxyBaseConfigsApi.list()
    if (gen !== loadGen) return
    meta.value = m
    configs.value = list
    // a side from an old or hand-made link that the list does not have: no filter
    if (filterSide.value && !sideOrder.value.includes(filterSide.value)) filterSide.value = null
  } catch {
    if (gen !== loadGen) return
    loadFailed.value = true
    toast.add({ severity: 'error', summary: t('common.loadFailed'), life: 5000 })
  } finally {
    if (gen === loadGen) loading.value = false
  }
}

/** Rows waiting for a request (switch, duplicate): their controls wait, so a double tap does one thing. */
const busy = reactive(new Set<number>())
/** Sets `enable` on the row with this id in the list shown now (a reload may have replaced the row object). */
function setEnable(id: number, enable: boolean | undefined) {
  const current = configs.value.find((r) => r.id === id)
  if (current) current.enable = enable
}
async function toggleEnable(row: ProxyBaseConfig, enable: boolean) {
  const id = row.id
  if (!id) return
  if (busy.has(id)) {
    // still saving the last change: the switch stays where the saved state is
    setEnable(id, row.enable)
    return
  }
  busy.add(id)
  const before = row.enable
  setEnable(id, enable)
  try {
    // the state the server kept (it may refuse, e.g. a built-in base stays on)
    const saved = await proxyBaseConfigsApi.enable(id, enable)
    setEnable(id, saved.enable)
    if (saved.enable !== enable) toast.add({ severity: 'warn', summary: t('baseConfig.toggleFailed', { name: row.name }), life: 5000 })
  } catch {
    // the switch goes back: the server kept the old state
    setEnable(id, before)
    toast.add({ severity: 'error', summary: t('baseConfig.toggleFailed', { name: row.name }), life: 5000 })
  } finally {
    busy.delete(id)
  }
}

async function duplicate(row: ProxyBaseConfig) {
  if (!row.id || busy.has(row.id)) return
  busy.add(row.id)
  try {
    const dup = await proxyBaseConfigsApi.duplicate(row.id)
    toast.add({ severity: 'success', summary: t('common.duplicate'), life: 3000 })
    void load()
    openSheet(Number(dup.id))
  } catch {
    toast.add({ severity: 'error', summary: t('baseConfig.duplicateFailed'), life: 5000 })
  } finally {
    busy.delete(row.id)
  }
}

function confirmDelete(row: ProxyBaseConfig) {
  dangerConfirm({
    message: t('common.confirmDelete'),
    header: t('common.delete'),
    acceptLabel: t('common.delete'),
    rejectLabel: t('common.cancel'),
    accept: async () => {
      const id = row.id
      if (!id || busy.has(id)) return
      busy.add(id)
      try {
        await proxyBaseConfigsApi.delete(id)
        toast.add({ severity: 'success', summary: t('common.deleted'), life: 3000 })
        await load()
      } catch {
        toast.add({ severity: 'error', summary: t('baseConfig.deleteFailed', { name: row.name }), life: 5000 })
      } finally {
        busy.delete(id)
      }
    },
  })
}

/*
 * The editor sheet (the same one as the Templates list's). The open base config is in the URL (?edit=<id>, or
 * "new"): a refresh or a shared link opens it, and the browser's / phone's Back closes it. Opening pushes one history
 * entry; moving to another base config inside the sheet (a duplicate, a first save) replaces it, so one Back always
 * returns to the list.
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
const sheetRef = ref<InstanceType<typeof BaseConfigEditorSheet> | null>(null)
/** The sheet asked and the user agreed (or nothing was unsaved): the route change that closes it may go. */
let closingConfirmed = false
/* Back, or a link elsewhere, with unsaved changes asks too; "Keep Editing" cancels the move. */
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
/* the sheet's code editor (Monaco) is large: fetch it while the list is idle, not while a sheet is open */
onMounted(() => {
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
.bc-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0 1rem;
}
.bc-head > :first-child {
  flex: 1 1 16rem;
  min-width: 0;
}
.bc-new {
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
.bc-new:hover {
  filter: brightness(1.06);
}
.bc-new:active {
  transform: scale(0.95);
}
.bc-new:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 3px;
}

.bc-page {
  --bc-separator: var(--p-content-border-color);
  --bc-hover: color-mix(in srgb, var(--p-text-color) 4%, transparent);
  --bc-ease: cubic-bezier(0.2, 0.8, 0.2, 1);
  max-width: 64rem;
  margin-inline: auto;
}

/* ---------- frosted bar ---------- */
.bc-bar {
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
.bc-bar__row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}
.bc-bar__filters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
.bc-bar__side {
  flex: 1 1 16rem;
}

/* ---------- core pills ---------- */
.bc-cores {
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
.bc-cores::-webkit-scrollbar {
  display: none;
}
.bc-core {
  --bc-pill: var(--p-primary-color);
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
    background-color 0.3s var(--bc-ease),
    color 0.3s var(--bc-ease),
    transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1),
    box-shadow 0.3s var(--bc-ease);
}
.bc-core__dot {
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 50%;
  background: var(--bc-pill);
}
.bc-core:hover {
  background: color-mix(in srgb, var(--bc-pill) 12%, transparent);
}
.bc-core:active {
  transform: scale(0.95);
}
.bc-core:focus-visible {
  outline: 2px solid var(--bc-pill);
  outline-offset: 2px;
}
.bc-core__count {
  min-width: 1.3rem;
  padding: 0.05rem 0.4rem;
  border-radius: 999px;
  font-size: 0.7rem;
  font-variant-numeric: tabular-nums;
  text-align: center;
  color: var(--p-text-muted-color);
  background: color-mix(in srgb, var(--p-text-color) 7%, transparent);
}
.bc-core.is-active {
  color: #fff;
  background: var(--bc-pill);
  box-shadow: 0 4px 12px -4px color-mix(in srgb, var(--bc-pill) 70%, transparent);
}
.bc-core.is-active .bc-core__dot {
  background: #fff;
}
.bc-core.is-active .bc-core__count {
  color: #fff;
  background: rgb(255 255 255 / 22%);
}
/* wide screens: the pills all fit, so they wrap instead of scrolling */
@media (min-width: 992px) {
  .bc-cores {
    flex-wrap: wrap;
    overflow: visible;
    -webkit-mask-image: none;
    mask-image: none;
  }
}
.bc-search {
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
    box-shadow 0.25s var(--bc-ease),
    background-color 0.25s var(--bc-ease);
}
.bc-search:focus-within {
  background: var(--p-content-background);
  box-shadow:
    0 0 0 1px var(--p-primary-color),
    0 0 0 4px color-mix(in srgb, var(--p-primary-color) 18%, transparent);
}
.bc-search__input {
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
.bc-search__input::placeholder {
  color: var(--p-text-muted-color);
  opacity: 0.85;
}
.bc-search__input::-webkit-search-cancel-button {
  display: none;
}
.bc-search__clear {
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
.bc-search__clear:hover {
  opacity: 1;
}
.bc-round {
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
.bc-round:hover {
  background: color-mix(in srgb, var(--p-primary-color) 16%, transparent);
}
.bc-round:active {
  transform: scale(0.9);
}
.bc-round[aria-disabled='true'] {
  cursor: progress;
}
.bc-round.is-spinning :deep(svg) {
  animation: bc-spin 0.9s linear infinite;
}
@keyframes bc-spin {
  to {
    transform: rotate(360deg);
  }
}

/* ---------- sections ---------- */
.bc-sections {
  display: flex;
  flex-direction: column;
  gap: 1.4rem;
  margin-top: 0.75rem;
}
.bc-section {
  --bc-side: var(--p-primary-color);
}
.bc-section__head {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  padding: 0 0.35rem 0.55rem;
}
.bc-section__tile {
  flex: none;
  display: grid;
  place-items: center;
  width: 1.9rem;
  height: 1.9rem;
  border-radius: 8px;
  color: #fff;
  background: linear-gradient(160deg, color-mix(in srgb, var(--bc-side) 78%, #fff), var(--bc-side) 70%);
  box-shadow:
    inset 0 0.5px 0 rgb(255 255 255 / 35%),
    0 2px 6px -2px color-mix(in srgb, var(--bc-side) 65%, transparent);
}
.bc-section__titles {
  flex: 1;
  min-width: 0;
}
.bc-section__title {
  margin: 0;
  font-size: 1rem;
  font-weight: 650;
  letter-spacing: -0.015em;
  color: var(--p-text-color);
}
.bc-section__hint {
  margin: 0.1rem 0 0;
  font-size: 0.76rem;
  color: var(--p-text-muted-color);
  overflow-wrap: anywhere;
}
.bc-section__count {
  flex: none;
  font-size: 0.8rem;
  font-variant-numeric: tabular-nums;
  color: var(--p-text-muted-color);
}
.bc-card {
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

/* ---------- rows ---------- */
.bc-row {
  --bc-accent: var(--p-primary-color);
  position: relative;
  display: flex;
  align-items: center;
  transition:
    background-color 0.2s ease,
    opacity 0.25s ease;
}
/* the hairline between rows, inset after the tile like an iOS list */
.bc-row + .bc-row::before {
  content: '';
  position: absolute;
  top: 0;
  inset-inline: 4.1rem 0;
  height: 1px;
  background: var(--bc-separator);
  transform: scaleY(0.6);
}
@media (hover: hover) {
  .bc-row:hover {
    background: var(--bc-hover);
  }
}
.bc-row__main {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 0.8rem;
  padding-block: 0.8rem;
  padding-inline: 1rem 0.25rem;
  color: inherit;
  text-decoration: none;
  border-radius: 14px;
}
.bc-row__main:active {
  background: var(--bc-hover);
}
.bc-row__main:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -3px;
}
.bc-tile {
  flex: none;
  display: grid;
  place-items: center;
  width: 2.35rem;
  height: 2.35rem;
  border-radius: 10px;
  color: #fff;
  background: linear-gradient(160deg, color-mix(in srgb, var(--bc-accent) 75%, #fff), var(--bc-accent) 72%);
  box-shadow:
    inset 0 0.5px 0 rgb(255 255 255 / 35%),
    0 3px 8px -3px color-mix(in srgb, var(--bc-accent) 70%, transparent);
  transition: filter 0.25s ease;
}
/* a switched-off config: greyed tile and text, still readable */
.bc-row.is-off .bc-tile {
  filter: grayscale(1) opacity(0.55);
}
.bc-row.is-off .bc-row__text {
  opacity: 0.6;
}
.bc-row__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  transition: opacity 0.25s ease;
}
.bc-row__title {
  font-size: 0.95rem;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--p-text-color);
  overflow-wrap: anywhere;
}
.bc-row__desc {
  font-size: 0.8rem;
  line-height: 1.45;
  color: var(--p-text-muted-color);
  overflow-wrap: anywhere;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.bc-row__tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.3rem;
  margin-top: 0.15rem;
}
.bc-tag {
  display: inline-flex;
  align-items: center;
  height: 1.3rem;
  padding-inline: 0.5rem;
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 600;
  white-space: nowrap;
  color: color-mix(in srgb, var(--bc-accent) 82%, var(--p-text-color));
  background: color-mix(in srgb, var(--bc-accent) 13%, transparent);
}
.bc-tag--plain {
  color: var(--p-text-muted-color);
  background: color-mix(in srgb, var(--p-text-color) 7%, transparent);
  font-variant-numeric: tabular-nums;
  unicode-bidi: isolate;
}
.bc-sys {
  font-size: 0.75rem;
}
.bc-row__chev {
  flex: none;
  color: var(--p-text-muted-color);
  opacity: 0.5;
  transition: transform 0.25s var(--bc-ease);
}
html[dir='rtl'] .bc-row__chev {
  transform: scaleX(-1);
}
.bc-row__main:hover .bc-row__chev {
  transform: translateX(2px);
}
html[dir='rtl'] .bc-row__main:hover .bc-row__chev {
  transform: scaleX(-1) translateX(2px);
}
.bc-row__actions {
  flex: none;
  display: flex;
  align-items: center;
  gap: 0.45rem;
  padding-inline: 0.35rem 0.85rem;
}

/* ---------- the iOS switch ---------- */
.bc-switch {
  position: relative;
  display: inline-flex;
  flex: none;
  cursor: pointer;
}
.bc-switch input {
  position: absolute;
  inset: 0;
  margin: 0;
  opacity: 0;
  cursor: inherit;
}
.bc-switch__track {
  display: block;
  width: 2.85rem;
  height: 1.75rem;
  padding: 2px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--p-text-color) 16%, transparent);
  transition: background-color 0.25s ease;
}
.bc-switch__knob {
  display: block;
  width: calc(1.75rem - 4px);
  height: calc(1.75rem - 4px);
  border-radius: 50%;
  background: #fff;
  box-shadow:
    0 2px 4px rgb(0 0 0 / 18%),
    0 0 0 0.5px rgb(0 0 0 / 4%);
  transition: transform 0.3s cubic-bezier(0.3, 1.3, 0.5, 1);
}
.bc-switch input:checked + .bc-switch__track {
  background: #34c759;
}
.bc-switch input:checked + .bc-switch__track .bc-switch__knob {
  transform: translateX(calc(2.85rem - 1.75rem));
}
html[dir='rtl'] .bc-switch input:checked + .bc-switch__track .bc-switch__knob {
  transform: translateX(calc(1.75rem - 2.85rem));
}
.bc-switch input:focus-visible + .bc-switch__track {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.bc-switch input:disabled + .bc-switch__track,
.bc-switch input[aria-disabled='true'] + .bc-switch__track {
  opacity: 0.6;
}
/* a built-in base: on and fixed, like a greyed iOS switch */
.bc-switch.is-locked {
  cursor: default;
}
.bc-switch.is-locked input:disabled + .bc-switch__track {
  opacity: 0.45;
}

.bc-act {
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
.bc-act:hover {
  background: color-mix(in srgb, var(--p-primary-color) 16%, transparent);
}
.bc-act:active {
  transform: scale(0.88);
}
.bc-act:disabled {
  opacity: 0.5;
  cursor: progress;
}
.bc-act:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.bc-act--danger {
  color: #ff3b30;
  background: color-mix(in srgb, #ff3b30 10%, transparent);
}
.bc-act--danger:hover {
  background: color-mix(in srgb, #ff3b30 16%, transparent);
}

/* phones: the switch on top, the round buttons under it; no chevron (the whole row opens the editor) */
@media (max-width: 575px) {
  .bc-row {
    align-items: stretch;
  }
  .bc-row__main {
    padding-inline-end: 0.1rem;
    gap: 0.7rem;
  }
  .bc-row__actions {
    flex-direction: column;
    justify-content: center;
    gap: 0.4rem;
    padding-inline: 0.2rem 0.7rem;
  }
  .bc-act {
    width: 1.95rem;
    height: 1.95rem;
  }
  .bc-row__chev {
    display: none;
  }
}
/* the chevron at the row's far end: phones only (on wider screens the link's own chevron shows) */
.bc-row__chev-end {
  display: none;
  flex: none;
  place-items: center;
  align-self: stretch;
  padding-inline: 0.1rem 0.7rem;
  color: var(--p-text-muted-color);
  opacity: 0.5;
  cursor: pointer;
}
html[dir='rtl'] .bc-row__chev-end :deep(svg) {
  transform: scaleX(-1);
}
@media (max-width: 575px) {
  .bc-row__actions {
    padding-inline-end: 0.1rem;
  }
  .bc-row__chev-end {
    display: grid;
  }
}

.bc-empty {
  padding: 2rem 0;
  text-align: center;
  color: var(--p-text-muted-color);
}
.bc-notice {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 0.75rem;
  margin: 0.25rem 0 0.75rem;
  padding-block: 0.65rem;
  padding-inline: 1rem 0.75rem;
  border-radius: 14px;
  font-size: 0.85rem;
  color: #d70015;
  background: color-mix(in srgb, #ff3b30 12%, transparent);
}
.app-dark .bc-notice {
  color: #ff6961;
}
.bc-notice__btn {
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
.bc-skel-row {
  display: flex;
  align-items: center;
  gap: 0.8rem;
  padding: 0.85rem 1rem;
}
.bc-skel-row + .bc-skel-row {
  border-top: 1px solid var(--bc-separator);
}
.bc-skel-lines {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
}
.bc-skel {
  display: block;
  border-radius: 6px;
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 25%,
    color-mix(in srgb, var(--p-text-color) 11%, transparent) 50%,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 75%
  );
  background-size: 300% 100%;
  animation: bc-shimmer 1.4s ease-in-out infinite;
}
.bc-skel--tile {
  width: 2.35rem;
  height: 2.35rem;
  border-radius: 10px;
}
.bc-skel--title {
  width: 40%;
  height: 0.85rem;
}
.bc-skel--desc {
  width: 70%;
  height: 0.7rem;
}
@keyframes bc-shimmer {
  from {
    background-position: 100% 0;
  }
  to {
    background-position: 0 0;
  }
}

/* ---------- motion ---------- */
.bc-list-enter-active {
  transition:
    opacity 0.3s var(--bc-ease),
    transform 0.35s var(--bc-ease);
}
.bc-list-enter-from {
  opacity: 0;
  transform: translateY(6px);
}
.bc-list-leave-active {
  display: none;
}
.bc-fade-enter-active,
.bc-fade-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.2s ease;
}
.bc-fade-enter-from,
.bc-fade-leave-to {
  opacity: 0;
  transform: scale(0.6);
}

@media (prefers-reduced-motion: reduce) {
  .bc-skel,
  .bc-round.is-spinning :deep(svg) {
    animation: none;
  }
  .bc-list-enter-active,
  .bc-row,
  .bc-row__text,
  .bc-tile,
  .bc-round,
  .bc-act,
  .bc-new,
  .bc-search,
  .bc-row__chev,
  .bc-switch__track,
  .bc-switch__knob,
  .bc-core {
    transition: none;
  }
}
</style>

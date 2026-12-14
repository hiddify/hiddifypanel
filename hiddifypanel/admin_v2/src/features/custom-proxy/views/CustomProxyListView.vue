<template>
  <div class="px-head">
    <PageHeader :title="t('proxy.listTitle')" :subtitle="t('proxy.subtitle')" />
    <div class="px-head__actions">
      <button
        type="button"
        class="px-round px-round--plain"
        :aria-label="t('proxy.actionsMenu')"
        :title="t('proxy.actionsMenu')"
        aria-haspopup="menu"
        @click="actionsMenu?.toggle($event)"
      >
        <PxGlyph name="more" :size="20" />
      </button>
      <Menu ref="actionsMenu" :model="actionItems" popup />
      <RouterLink v-slot="{ href }" :to="{ name: 'custom-proxy-new' }" custom>
        <a :href="href" class="px-new" @click="onLinkClick($event, 'new')">
          <PxGlyph name="plus" :size="18" />
          <span>{{ t('proxy.new') }}</span>
        </a>
      </RouterLink>
    </div>
  </div>

  <div class="px-page">
    <!-- search, on / off / changed, and the filter menus: a frosted bar that stays under the topbar -->
    <div class="px-bar">
      <div class="px-bar__row">
        <label class="px-search">
          <PxGlyph name="search" :size="17" class="px-search__icon" />
          <input
            v-model="filterSearch"
            type="search"
            class="px-search__input"
            :placeholder="t('proxy.searchPlaceholder')"
            :autofocus="finePointer"
            enterkeyhint="search"
            autocomplete="off"
            spellcheck="false"
          />
          <Transition name="px-fade">
            <button v-if="filterSearch" type="button" class="px-search__clear" :aria-label="t('proxy.clearSearch')" @click="filterSearch = ''">
              <PxGlyph name="close" :size="12" />
            </button>
          </Transition>
        </label>
        <button
          type="button"
          class="px-round"
          :class="{ 'is-spinning': loading }"
          :aria-label="t('proxy.refresh')"
          :title="t('proxy.refresh')"
          @click="load()"
        >
          <PxGlyph name="refresh" :size="18" />
        </button>
      </div>

      <!-- state: an iOS segmented control with a sliding thumb -->
      <div v-edge-fade class="px-seg-scroll">
        <div ref="segEl" class="px-seg" role="radiogroup" :aria-label="t('common.enabled')">
          <span class="px-seg__thumb" :style="thumbStyle" aria-hidden="true" />
          <button
            v-for="seg in stateSegments"
            :key="seg.id"
            type="button"
            role="radio"
            class="px-seg__opt"
            :class="{ 'is-active': seg.active }"
            :aria-checked="seg.active"
            :data-seg="seg.id"
            @click="setState(seg.id)"
          >
            <PxGlyph v-if="seg.id === 'modified'" name="edited" :size="13" class="px-seg__icon" />
            <span class="px-seg__label">{{ seg.label }}</span>
            <span class="px-seg__count">{{ seg.count }}</span>
          </button>
        </div>
      </div>

      <!-- the filters: pills that open an iOS-style menu; a picked one shows what it is filtered by -->
      <div v-edge-fade class="px-pills">
        <button
          v-for="pill in pills"
          :key="pill.key"
          type="button"
          class="px-pill"
          :class="{ 'is-active': pill.picked.length }"
          :aria-haspopup="'menu'"
          :aria-expanded="openPill === pill.key"
          @click="togglePill(pill.key, $event)"
        >
          <span v-if="pill.picked.length === 1 && pill.color" class="px-pill__dot" :style="{ background: pill.color }" aria-hidden="true" />
          <span class="px-pill__label">{{ pill.label }}</span>
          <span v-if="pill.picked.length > 1" class="px-pill__count">{{ pill.picked.length }}</span>
          <PxGlyph name="down" :size="13" class="px-pill__down" />
        </button>
      </div>
    </div>

    <ListFilterStatus :shown="filteredProxies.length" :total="proxies.length" :active="anyFilterActive" @reset="resetAllFilters" />

    <div v-if="loadFailed" class="px-notice" role="alert">
      <span>{{ t('common.loadFailed') }}</span>
      <button type="button" class="px-notice__btn" :disabled="loading" @click="load()">{{ t('common.retry') }}</button>
    </div>

    <!-- first load: placeholder rows in the shape of the list -->
    <div v-if="loading && !proxies.length" class="px-card" aria-busy="true">
      <div v-for="n in 6" :key="n" class="px-skel-row">
        <span class="px-skel px-skel--tile" />
        <span class="px-skel-lines">
          <span class="px-skel px-skel--title" />
          <span class="px-skel px-skel--slug" />
        </span>
      </div>
    </div>

    <div v-else-if="sections.length" class="px-sections">
      <section v-for="section in sections" :key="section.mode" class="px-section" :style="{ '--px-side': section.color }">
        <header class="px-section__head">
          <span class="px-section__tile"><PxGlyph :name="section.glyph" :size="17" /></span>
          <div class="px-section__titles">
            <h3 class="px-section__title">{{ section.label }}</h3>
            <p v-if="section.hint" class="px-section__hint">{{ section.hint }}</p>
          </div>
          <span class="px-section__count">{{ section.rows.length }}</span>
        </header>
        <ul class="px-card">
          <li
            v-for="row in section.rows"
            :key="row.id ?? row.slug"
            class="px-row"
            :class="{ 'is-off': !isEffectivelyEnabled(row) }"
            :style="{ '--px-accent': rowColor(row) }"
          >
            <RouterLink v-slot="{ href }" :to="{ name: 'custom-proxy-edit', params: { id: row.id } }" custom>
              <a
                :href="href"
                class="px-row__main"
                @click="onLinkClick($event, row.id)"
                @pointerdown="$event.pointerType === 'mouse' && prefetchProxy(row.id)"
              >
                <span class="px-tile"><PxGlyph :name="rowGlyph(row)" :size="19" /></span>
                <span class="px-row__text">
                  <span class="px-row__title">{{ row.name || row.slug }}</span>
                  <span class="px-row__line" dir="ltr">
                    <template v-for="(part, i) in rowLine(row)" :key="i">
                      <span v-if="i" class="px-row__sep" aria-hidden="true">·</span>
                      <span v-if="part.up" class="px-row__updown"><PxGlyph name="export" :size="11" />{{ part.text }}</span>
                      <span v-else-if="part.down" class="px-row__updown px-row__updown--down"><PxGlyph name="export" :size="11" />{{ part.text }}</span>
                      <span v-else>{{ part.text }}</span>
                    </template>
                  </span>
                  <span class="px-row__tags">
                    <span v-if="row.proto && !isNoInbound(row)" class="px-tag" :style="{ '--px-tag': protoColor(row.proto) }">{{ protocolName(row.proto) }}</span>
                    <span v-for="mode in domainModeTags(row)" :key="mode" class="px-tag px-tag--plain">{{ mode }}</span>
                    <span v-if="showsCommonProxy(row)" class="px-badge px-badge--common" :title="t('proxy.commonProxyBadge')">
                      <PxGlyph name="common" :size="12" />
                    </span>
                    <span v-if="isModified(row)" class="px-badge px-badge--edited" :title="t('proxy.quick.modifiedHint')">
                      <PxGlyph name="edited" :size="12" />
                    </span>
                    <SysBadge v-if="row.is_builtin" :customized="isModified(row)" icon-only class="px-sys" />
                  </span>
                </span>
                <PxGlyph name="chevron" :size="16" class="px-row__chev" />
              </a>
            </RouterLink>
            <div class="px-row__actions">
              <label class="px-switch" :title="isEffectivelyEnabled(row) ? t('common.enabled') : t('common.disabled')">
                <input
                  :key="`${row.id}-${enableSwitchEpoch}`"
                  type="checkbox"
                  role="switch"
                  :checked="isEffectivelyEnabled(row)"
                  :aria-disabled="busy.has(row.id ?? -1) || undefined"
                  :aria-label="t('proxy.enableLabel', { name: row.name })"
                  @click="busy.has(row.id ?? -1) && $event.preventDefault()"
                  @change="toggleEnable(row, ($event.target as HTMLInputElement).checked)"
                />
                <span class="px-switch__track" aria-hidden="true"><span class="px-switch__knob" /></span>
              </label>
              <button
                type="button"
                class="px-act"
                :disabled="busy.has(row.id ?? -1)"
                :aria-label="`${t('common.duplicate')}: ${row.name}`"
                :title="t('common.duplicate')"
                @click="duplicate(row)"
              >
                <PxGlyph name="duplicate" :size="17" />
              </button>
              <button
                v-if="!row.is_builtin"
                type="button"
                class="px-act px-act--danger"
                :disabled="busy.has(row.id ?? -1)"
                :aria-label="`${t('common.delete')}: ${row.name}`"
                :title="t('common.delete')"
                @click="confirmDelete(row)"
              >
                <PxGlyph name="trash" :size="17" />
              </button>
            </div>
            <!-- phones: the row's chevron at its far end, after the switch and buttons; a tap on it opens the proxy -->
            <span class="px-row__chev-end" aria-hidden="true" @click="row.id && openSheet(row.id)">
              <PxGlyph name="chevron" :size="15" />
            </span>
          </li>
        </ul>
      </section>
    </div>

    <ListNoMatch v-else-if="!loading && anyFilterActive" @reset="resetAllFilters" />
    <p v-else-if="!loading && !loadFailed" class="px-empty">{{ t('common.none') }}</p>
  </div>

  <!-- the menu of the filter pill that was tapped (iOS pull-down menu: a check beside each picked option) -->
  <Popover ref="pillPopover" class="px-menu-pop" @hide="openPill = null">
    <div v-if="activePill" class="px-menu" role="menu" :aria-label="activePill.title">
      <p class="px-menu__title">{{ activePill.title }}</p>
      <div class="px-menu__list">
        <template v-for="opt in activePill.options" :key="opt.value">
          <p v-if="opt.header" class="px-menu__header">{{ opt.label }}</p>
          <button
            v-else
            type="button"
            role="menuitemcheckbox"
            class="px-menu__item"
            :class="{ 'is-picked': activePill.picked.includes(opt.value), 'is-child': opt.child }"
            :aria-checked="activePill.picked.includes(opt.value)"
            @click="pickOption(activePill.key, opt.value)"
          >
            <span class="px-menu__check"><PxGlyph v-if="activePill.picked.includes(opt.value)" name="check" :size="15" /></span>
            <span v-if="opt.color" class="px-menu__dot" :style="{ background: opt.color }" aria-hidden="true" />
            <span class="px-menu__label">{{ opt.label }}</span>
            <span class="px-menu__count">{{ opt.count }}</span>
          </button>
        </template>
      </div>
      <button v-if="activePill.picked.length" type="button" class="px-menu__clear" @click="clearPill(activePill.key)">
        {{ t('tags.clear') }}
      </button>
    </div>
  </Popover>

  <ProxyEditorSheet
    v-if="sheetShownId"
    ref="sheetRef"
    :id="sheetShownId"
    :open="sheetOpen"
    @close="closeSheet"
    @closed="onSheetClosed"
    @open="onSheetOpenOther"
    @changed="sheetChanged = true"
  />
  <GenerateBundleDialog v-model:visible="bundleDialogVisible" :meta="meta" />
  <ParentEnableDialog />
</template>

<script setup lang="ts">
import { apiErrorMessage } from '@/core/api/client'
defineOptions({ name: 'CustomProxyListView' })

import { computed, nextTick, onActivated, onBeforeUnmount, onMounted, reactive, ref, watch, type Directive } from 'vue'
import { useI18n } from 'vue-i18n'
import { useDangerConfirm } from '@/shared/composables/useDangerConfirm'
import { useToast } from 'primevue/usetoast'
import Menu from 'primevue/menu'
import Popover from 'primevue/popover'
import ListFilterStatus from '@/shared/components/ListFilterStatus.vue'
import ListNoMatch from '@/shared/components/ListNoMatch.vue'
import PageHeader from '@/shared/components/PageHeader.vue'
import SysBadge from '@/shared/components/SysBadge.vue'
import { categoryName, coreName, protocolName } from '@/shared/utils/protocols'
import { useHashState, triStateCodec, type HashCodec } from '@/shared/composables/useHashState'
import { useEditorSheetRoute } from '@/shared/composables/useEditorSheetRoute'
import { categoryColor, protoColor } from '@/shared/utils/proto-color'
import GenerateBundleDialog from '@/features/custom-proxy/components/GenerateBundleDialog.vue'
import ParentEnableDialog from '@/features/custom-proxy/components/ParentEnableDialog.vue'
import ProxyEditorSheet from '@/features/custom-proxy/components/ProxyEditorSheet.vue'
import PxGlyph from '@/features/custom-proxy/components/PxGlyph.vue'
import { modeGlyph, useProxyLabels } from '@/features/custom-proxy/proxy-labels'
import { forgetProxy, prefetchProxy, proxyMeta } from '@/features/custom-proxy/proxy-cache'
import { customProxiesApi, type CustomProxy, type CustomProxyMeta } from '@/core/api/generated'
import { isEffectivelyEnabled, blockedParentEnables, isBlockedByParent, parentEnableConflict, useParentEnablePrompt } from '@/features/custom-proxy/parent-enable'

/*
 * A row that scrolls sideways on a phone (the state segments, the filter pills): the edge with more behind it fades,
 * so a pill cut by the card's edge reads as "more this way", not as something spilling out.
 */
type FadeEl = HTMLElement & { _fade?: { update: () => void; ro: ResizeObserver } }
const vEdgeFade: Directive<FadeEl> = {
  mounted(el) {
    const update = () => {
      const max = el.scrollWidth - el.clientWidth
      const rtl = getComputedStyle(el).direction === 'rtl'
      const fromLeft = rtl ? el.scrollLeft + max : el.scrollLeft
      el.toggleAttribute('data-more-left', max > 1 && fromLeft > 1)
      el.toggleAttribute('data-more-right', max > 1 && max - fromLeft > 1)
    }
    const ro = new ResizeObserver(update)
    ro.observe(el)
    for (const child of el.children) ro.observe(child)
    el.addEventListener('scroll', update, { passive: true })
    el._fade = { update, ro }
    update()
  },
  updated(el) {
    el._fade?.update()
  },
  unmounted(el) {
    el._fade?.ro.disconnect()
    if (el._fade) el.removeEventListener('scroll', el._fade.update)
  },
}

const { t, te } = useI18n()
const { transportName, tlsShort } = useProxyLabels()
const dangerConfirm = useDangerConfirm()
const toast = useToast()
const { promptParentEnable } = useParentEnablePrompt()
/** Bumped when a switch must jump back to the saved state (a refused or failed change). */
const enableSwitchEpoch = ref(0)

/** The search box takes the keyboard at once, but not on a phone (it would pop the keyboard up). */
const finePointer = window.matchMedia('(pointer: fine)').matches

const proxies = ref<CustomProxy[]>([])
const meta = ref<CustomProxyMeta | null>(null)
const bundleDialogVisible = ref(false)
const loading = ref(false)
const loadFailed = ref(false)
const resetting = ref(false)

/* ---------- filters ---------- */
const filterSearch = ref('')
/** On / off (null: both), as before (the `on` link field) */
const filterEnabled = ref<boolean | null>(null)
/** Built-ins changed from the catalog only */
const filterModified = ref(false)
/** The filter menus: OR inside a menu, AND between them (`qf` in links, as before) */
const quick = ref<Record<string, string[]>>({})
/** Domain modes: leaf modes (direct-valid, relay, cdn…) */
const domainModes = ref<string[]>([])
const filterCategories = ref<string[]>([])
/* filters of the old table's column headers: still read from old links (and cleared by Reset), no control of their own */
const filterName = ref('')
const filterProto = ref<string | null>(null)
const filterMode = ref<string | null>(null)
const filterCore = ref<string | null>(null)

function rowProto(row: CustomProxy) {
  return row.proto ?? (row as { protocol?: string }).protocol
}
function rowMode(row: CustomProxy) {
  return row.mode ?? (row as { protocol?: string }).protocol
}
function isNoInbound(row: CustomProxy) {
  return row.mode === 'no_inbound'
}

/** A built-in proxy whose catalog defaults the admin changed. */
function isModified(row: CustomProxy): boolean {
  return Boolean(row.is_builtin) && (Boolean(row.server_override) || Boolean(row.client_override) || Object.values(row.builtin_overrides ?? {}).some(Boolean))
}

const COMMON_PROXY_CORES = new Set(['hiddify-core', 'xray'])
function showsCommonProxy(row: CustomProxy) {
  return Boolean(row.is_common_proxy) && (isNoInbound(row) || COMMON_PROXY_CORES.has(row.server_core ?? ''))
}

function modeLabel(mode: string | undefined) {
  if (!mode) return '—'
  return t(`proxy.modeLabels.${mode}`, mode)
}

interface QuickOption {
  value: string
  label: string
  test: (row: CustomProxy) => boolean
}
interface QuickGroup {
  key: string
  title: string
  options: QuickOption[]
}
const otherLabel = computed(() => t('proxy.quick.other'))
function listedOptions(known: Array<[string, string, string[]]>, rowValue: (row: CustomProxy) => string | undefined): QuickOption[] {
  const knownValues = new Set(known.flatMap(([, , values]) => values))
  return [
    ...known.map(([value, label, values]) => ({ value, label, test: (row: CustomProxy) => values.includes(rowValue(row) ?? '') })),
    { value: 'other', label: otherLabel.value, test: (row: CustomProxy) => !knownValues.has(rowValue(row) ?? '') },
  ]
}
const quickGroups = computed<QuickGroup[]>(() => [
  {
    key: 'proto',
    title: t('proxy.protocol'),
    options: listedOptions(
      [
        ['vless', protocolName('vless'), ['vless']],
        ['vmess', protocolName('vmess'), ['vmess']],
        ['trojan', protocolName('trojan'), ['trojan']],
      ],
      (row) => (isNoInbound(row) ? '' : rowProto(row)),
    ),
  },
  {
    key: 'transport',
    title: t('proxy.transport'),
    options: listedOptions(
      (['xhttp', 'ws', 'httpupgrade', 'tcp', 'http', 'grpc'] as const).map((tr) => [tr, transportName(tr), [tr]] as [string, string, string[]]),
      (row) => row.transport ?? undefined,
    ),
  },
  {
    key: 'mode',
    title: t('proxy.mode'),
    options: listedOptions(
      [
        ['l7', modeLabel('domains_l7_gateway'), ['domains_l7_gateway']],
        ['sni', modeLabel('domains_sni_gateway'), ['domains_sni_gateway']],
        ['dns', modeLabel('domains_dns_gateway'), ['domains_dns_gateway']],
        ['ip', modeLabel('ip'), ['ip']],
      ],
      (row) => rowMode(row),
    ),
  },
  {
    key: 'core',
    title: t('proxy.serverCore'),
    options: listedOptions(
      [
        ['xray', coreName('xray'), ['xray']],
        ['hiddify-core', coreName('hiddify-core'), ['hiddify-core']],
      ],
      (row) => row.server_core ?? undefined,
    ),
  },
  {
    key: 'tls',
    title: t('proxy.tlsFilter'),
    options: [
      { value: 'http', label: 'HTTP', test: (row) => [row.tls_layer, row.download_tls_layer].some((l) => l === 'http') },
      { value: 'tls', label: 'TLS', test: (row) => [row.tls_layer, row.download_tls_layer].some((l) => ['tls', 'tls_h1', 'tls_h2', 'quic_tcp_tls'].includes(l ?? '')) },
      { value: 'quic', label: 'QUIC', test: (row) => [row.tls_layer, row.download_tls_layer].some((l) => ['quic_tls', 'quic_tcp_tls'].includes(l ?? '')) },
    ],
  },
])

/** Each option's dot: a protocol's or a core's colour as in the rows (protoColor), the others as their tag colour. */
function optionColor(group: string, value: string): string {
  if (value === 'other') return 'var(--p-surface-400)'
  return group === 'proto' || group === 'core' ? protoColor(value) : categoryColor(value)
}

/** Domain modes: every mode the server or a proxy knows, by family (direct → valid, fake…; relay; CDN). */
const domainModeFamilies = computed(() => {
  const modes = new Set<string>(meta.value?.domain_modes ?? [])
  for (const p of proxies.value) for (const m of p.domain_modes ?? []) modes.add(m)
  const families = new Map<string, string[]>()
  for (const m of [...modes].sort()) {
    const family = m.split('-')[0] || m
    families.set(family, [...(families.get(family) ?? []), m])
  }
  return families
})
const domainModeLabel = (m: string) => t(`proxy.domainModeLabels.${m}`, m)

const categoryOptions = computed(() => {
  const cats = new Set<string>(meta.value?.suggested_categories ?? [])
  for (const p of proxies.value) for (const c of p.categories ?? []) cats.add(c)
  return [...cats].sort()
})

/** `skip`: a filter left out, so its own options can be counted against all the other filters. */
function matches(row: CustomProxy, skip?: string): boolean {
  if (skip !== 'state') {
    if (filterModified.value && !isModified(row)) return false
    if (filterEnabled.value !== null && isEffectivelyEnabled(row) !== filterEnabled.value) return false
  }
  for (const group of quickGroups.value) {
    if (group.key === skip) continue
    const picked = quick.value[group.key] ?? []
    if (picked.length && !group.options.some((o) => picked.includes(o.value) && o.test(row))) return false
  }
  if (skip !== 'domain' && domainModes.value.length && !(row.domain_modes ?? []).some((m) => domainModes.value.includes(m))) return false
  if (skip !== 'cats' && filterCategories.value.length && !filterCategories.value.some((c) => (row.categories ?? []).includes(c))) return false
  // the old table's column filters (old links)
  const nameQ = filterName.value.trim().toLowerCase()
  if (nameQ && !(row.name || '').toLowerCase().includes(nameQ) && !(row.slug || '').toLowerCase().includes(nameQ)) return false
  if (filterProto.value && (isNoInbound(row) || rowProto(row) !== filterProto.value)) return false
  if (filterMode.value && rowMode(row) !== filterMode.value) return false
  if (filterCore.value && row.server_core !== filterCore.value) return false
  const q = filterSearch.value.trim().toLowerCase()
  if (q && !(haystacks.value.get(row) ?? '').includes(q)) return false
  return true
}
/** Each row's search text, built once per load (and language), not on every count of every filter */
const haystacks = computed(() => new Map(proxies.value.map((row) => [row, searchHaystack(row)])))

function searchHaystack(row: CustomProxy): string {
  const mode = rowMode(row)
  const proto = rowProto(row)
  return [
    row.name,
    row.slug,
    isNoInbound(row) ? '' : proto,
    isNoInbound(row) ? '' : protocolName(proto),
    mode,
    modeLabel(mode),
    transportName(row.transport),
    ...(row.categories ?? []),
    row.server_core,
    coreName(row.server_core ?? ''),
    row.tls_layer,
    row.download_tls_layer,
    tlsShort(row.tls_layer),
    tlsShort(row.download_tls_layer),
    ...(row.domain_modes ?? []),
    ...(row.domain_modes ?? []).map(domainModeLabel),
    isEffectivelyEnabled(row) ? t('common.enabled') : t('common.disabled'),
    showsCommonProxy(row) ? t('proxy.commonProxyBadge') : '',
    row.is_builtin ? 'SYS' : '',
  ]
    .filter((part): part is string => Boolean(part))
    .join(' ')
    .toLowerCase()
}

const filteredProxies = computed(() => proxies.value.filter((p) => matches(p)))

/* ---------- state segments: All / On / Off / Changed ---------- */
type StateId = 'all' | 'on' | 'off' | 'modified'
const stateNow = computed<StateId>(() => (filterModified.value ? 'modified' : filterEnabled.value === true ? 'on' : filterEnabled.value === false ? 'off' : 'all'))
const stateSegments = computed(() => {
  const base = proxies.value.filter((p) => matches(p, 'state'))
  const rows: Array<{ id: StateId; label: string; count: number }> = [
    { id: 'all', label: t('proxy.stateAll'), count: base.length },
    { id: 'on', label: t('proxy.stateOn'), count: base.filter((p) => isEffectivelyEnabled(p)).length },
    { id: 'off', label: t('proxy.stateOff'), count: base.filter((p) => !isEffectivelyEnabled(p)).length },
    { id: 'modified', label: t('proxy.quick.modified'), count: base.filter((p) => isModified(p)).length },
  ]
  return rows.map((r) => ({ ...r, active: r.id === stateNow.value }))
})
function setState(id: StateId) {
  filterModified.value = id === 'modified'
  filterEnabled.value = id === 'on' ? true : id === 'off' ? false : null
}

/* the sliding thumb of the segmented control sits under the chosen option */
const segEl = ref<HTMLElement | null>(null)
const thumb = ref({ x: 0, w: 0 })
function placeThumb() {
  const el = segEl.value?.querySelector<HTMLElement>('.px-seg__opt.is-active')
  if (el) thumb.value = { x: el.offsetLeft, w: el.offsetWidth }
}
const thumbStyle = computed(() => ({ width: `${thumb.value.w}px`, transform: `translateX(${thumb.value.x}px)`, opacity: thumb.value.w ? 1 : 0 }))
let segObserver: ResizeObserver | undefined
onMounted(() => {
  segObserver = new ResizeObserver(() => placeThumb())
  if (segEl.value) segObserver.observe(segEl.value)
})
onBeforeUnmount(() => segObserver?.disconnect())
watch(
  () => stateSegments.value.map((seg) => `${seg.id}:${seg.label}:${seg.count}:${seg.active}`).join('|'),
  () => nextTick(placeThumb),
)

/* ---------- the filter pills and their menu ---------- */
interface PillOption {
  value: string
  label: string
  color?: string
  count?: number
  header?: boolean
  child?: boolean
}
interface Pill {
  key: string
  title: string
  label: string
  color?: string
  picked: string[]
  options: PillOption[]
}
const pills = computed<Pill[]>(() => {
  const list: Pill[] = quickGroups.value.map((g) => {
    const picked = quick.value[g.key] ?? []
    const base = proxies.value.filter((row) => matches(row, g.key))
    const options = g.options.map((o) => ({ value: o.value, label: o.label, color: optionColor(g.key, o.value), count: base.filter((row) => o.test(row)).length }))
    const one = picked.length === 1 ? options.find((o) => o.value === picked[0]) : undefined
    return { key: g.key, title: g.title, label: one?.label ?? g.title, color: one?.color, picked, options }
  })
  // domain modes, by family: a family header, then its modes
  {
    const base = proxies.value.filter((row) => matches(row, 'domain'))
    const options: PillOption[] = []
    for (const [family, members] of domainModeFamilies.value) {
      const single = members.length === 1 && members[0] === family
      if (!single) options.push({ value: `group:${family}`, label: domainModeLabel(family), header: true })
      for (const m of members) options.push({ value: m, label: domainModeLabel(m), color: categoryColor(family), count: base.filter((row) => (row.domain_modes ?? []).includes(m)).length, child: !single })
    }
    const picked = domainModes.value
    list.push({ key: 'domain', title: t('proxy.domainModes'), label: picked.length === 1 ? domainModeLabel(picked[0]) : t('proxy.domainModes'), color: picked.length === 1 ? categoryColor(picked[0].split('-')[0]) : undefined, picked, options })
  }
  // tags
  {
    const base = proxies.value.filter((row) => matches(row, 'cats'))
    const options = categoryOptions.value.map((c) => ({ value: c, label: categoryName(c), color: categoryColor(c), count: base.filter((row) => (row.categories ?? []).includes(c)).length }))
    const picked = filterCategories.value
    list.push({ key: 'cats', title: t('proxy.categories'), label: picked.length === 1 ? categoryName(picked[0]) : t('proxy.categories'), color: picked.length === 1 ? categoryColor(picked[0]) : undefined, picked, options })
  }
  return list
})

const pillPopover = ref<InstanceType<typeof Popover> | null>(null)
const openPill = ref<string | null>(null)
const activePill = computed(() => pills.value.find((p) => p.key === openPill.value) ?? null)
function togglePill(key: string, event: Event) {
  if (openPill.value === key) {
    pillPopover.value?.hide()
    return
  }
  const target = event.currentTarget
  pillPopover.value?.hide()
  // the menu opens under the pill that was tapped (a new one after the old one closed)
  nextTick(() => {
    openPill.value = key
    pillPopover.value?.show({ currentTarget: target } as unknown as Event, target as HTMLElement)
  })
}
function setPicked(key: string, values: string[]) {
  if (key === 'domain') domainModes.value = values
  else if (key === 'cats') filterCategories.value = values
  else quick.value = { ...quick.value, [key]: values }
}
function pickOption(key: string, value: string) {
  const pill = pills.value.find((p) => p.key === key)
  if (!pill) return
  setPicked(key, pill.picked.includes(value) ? pill.picked.filter((v) => v !== value) : [...pill.picked, value])
}
function clearPill(key: string) {
  setPicked(key, [])
  pillPopover.value?.hide()
}

const anyFilterActive = computed(
  () =>
    Boolean(filterSearch.value.trim()) ||
    filterModified.value ||
    filterEnabled.value !== null ||
    Object.values(quick.value).some((v) => v.length) ||
    domainModes.value.length > 0 ||
    filterCategories.value.length > 0 ||
    Boolean(filterName.value.trim() || filterProto.value || filterMode.value || filterCore.value),
)
function resetAllFilters() {
  filterSearch.value = ''
  filterModified.value = false
  filterEnabled.value = null
  quick.value = {}
  domainModes.value = []
  filterCategories.value = []
  filterName.value = ''
  filterProto.value = null
  filterMode.value = null
  filterCore.value = null
}

/** Domain modes in the URL: the picked modes, comma separated (the same field as the old tree filter's). */
const domainModesCodec: HashCodec<string[]> = {
  encode: (v) => v.map(encodeURIComponent).join(',') || null,
  decode: (raw) =>
    raw
      .split(',')
      .filter(Boolean)
      .map(decodeURIComponent)
      .filter((key) => !key.startsWith('group:')),
}
useHashState({
  q: filterSearch,
  name: filterName,
  proto: filterProto,
  mode: filterMode,
  core: filterCore,
  cats: filterCategories,
  on: { ref: filterEnabled, codec: triStateCodec },
  mod: filterModified,
  qf: quick,
  dm: { ref: domainModes, codec: domainModesCodec },
  // the old table's page and sort (first, sort, dir) are not fields here: an old link still opens, and the hash
  // written next leaves them out
})

// an old link with both on / off and "changed" (the old list had them apart): the state control shows one, so the
// changed filter wins and on / off is dropped (no filter the control cannot show)
if (filterModified.value && filterEnabled.value !== null) filterEnabled.value = null

/* ---------- sections: one per mode ---------- */
const MODE_ORDER = ['domains_l7_gateway', 'domains_sni_gateway', 'domains_dns_gateway', 'ip', 'domains_auto_public_ports', 'domains_single_public_port', 'no_inbound']
const MODE_COLOR: Record<string, string> = {
  domains_l7_gateway: '#0a84ff',
  domains_sni_gateway: '#5e5ce6',
  domains_dns_gateway: '#30b0c7',
  ip: '#34c759',
  domains_auto_public_ports: '#ff9f0a',
  domains_single_public_port: '#ff9f0a',
  no_inbound: '#8e8e93',
}
const sections = computed(() => {
  const groups = new Map<string, CustomProxy[]>()
  for (const row of filteredProxies.value) {
    const mode = rowMode(row) ?? 'other'
    groups.set(mode, [...(groups.get(mode) ?? []), row])
  }
  const order = [...MODE_ORDER, ...[...groups.keys()].filter((m) => !MODE_ORDER.includes(m)).sort()]
  return order
    .filter((mode) => groups.get(mode)?.length)
    .map((mode) => {
      const hintKey = `proxy.modeHints.${mode}`
      return {
        mode,
        label: mode === 'other' ? t('proxy.otherMode') : modeLabel(mode),
        hint: te(hintKey) || te(hintKey, 'en') ? t(hintKey) : '',
        glyph: modeGlyph(mode),
        color: MODE_COLOR[mode] ?? '#8e8e93',
        rows: groups.get(mode) ?? [],
      }
    })
})

/* ---------- a row ---------- */
/** The row's tile: its mode's glyph in its protocol's colour */
function rowGlyph(row: CustomProxy) {
  return modeGlyph(rowMode(row))
}
function rowColor(row: CustomProxy) {
  return isNoInbound(row) ? MODE_COLOR.no_inbound : protoColor(rowProto(row))
}
/** Transport · TLS (upload ↑ and download ↓ when they differ) · core */
function rowLine(row: CustomProxy): Array<{ text: string; up?: boolean; down?: boolean }> {
  const parts: Array<{ text: string; up?: boolean; down?: boolean }> = []
  const transport = transportName(row.transport)
  if (transport) parts.push({ text: transport })
  const up = row.tls_layer
  const down = row.download_tls_layer
  if (up && down && up !== down) {
    parts.push({ text: tlsShort(up), up: true })
    parts.push({ text: tlsShort(down), down: true })
  } else if (up || down) {
    parts.push({ text: tlsShort(up || down) })
  }
  if (row.server_core) parts.push({ text: coreName(row.server_core) })
  return parts
}
/** The domain modes as families (Direct, Relay, CDN), at most three */
function domainModeTags(row: CustomProxy): string[] {
  const families: string[] = []
  for (const m of row.domain_modes ?? []) {
    const family = String(m).split('-')[0] || String(m)
    if (!families.includes(family)) families.push(family)
  }
  return families.slice(0, 3).map(domainModeLabel)
}

/* ---------- loading ---------- */
let loadGen = 0
async function load() {
  const gen = ++loadGen
  loading.value = true
  loadFailed.value = false
  try {
    // the lists fresh (the editor sheet then finds them cached)
    const [list, metaRes] = await Promise.all([customProxiesApi.list(), proxyMeta(true)])
    if (gen !== loadGen) return
    proxies.value = list
    meta.value = metaRes
  } catch {
    if (gen !== loadGen) return
    loadFailed.value = true
    toast.add({ severity: 'error', summary: t('common.loadFailed'), life: 5000 })
  } finally {
    if (gen === loadGen) loading.value = false
  }
}

/* ---------- on / off, duplicate, delete ---------- */
/** Rows waiting for a request: their controls wait, so a double tap does one thing. */
const busy = reactive(new Set<number>())
function rejectBlockedEnable(row: CustomProxy) {
  enableSwitchEpoch.value += 1
  promptParentEnable(blockedParentEnables(row), meta.value?.parent_enable_settings_url, () => enableAfterSettings(row))
}
/** The blocking settings were just saved from the prompt: enable the proxy itself. */
async function enableAfterSettings(row: CustomProxy) {
  if (!row.id) return
  forgetProxy(row.id)
  Object.assign(row, await customProxiesApi.enable(row.id, true))
}
async function toggleEnable(row: CustomProxy, enable: boolean) {
  const id = row.id
  if (!id) return
  if (busy.has(id)) {
    enableSwitchEpoch.value += 1
    return
  }
  if (enable && isBlockedByParent(row)) {
    rejectBlockedEnable(row)
    return
  }
  busy.add(id)
  // a copy prefetched before the change would open in the sheet with the old state
  forgetProxy(id)
  try {
    const updated = await customProxiesApi.enable(id, enable)
    if (enable && isBlockedByParent(updated)) {
      rejectBlockedEnable({ ...row, ...updated })
      return
    }
    Object.assign(row, updated)
  } catch (err: unknown) {
    const conflict = parentEnableConflict(err)
    enableSwitchEpoch.value += 1
    if (conflict) {
      promptParentEnable(conflict.blocked_by, conflict.settings_url, () => enableAfterSettings(row))
      return
    }
    toast.add({ severity: 'error', summary: t('common.saveFailed'), detail: apiErrorMessage(err), life: 6000 })
  } finally {
    busy.delete(id)
  }
}
async function duplicate(row: CustomProxy) {
  const id = row.id
  if (!id || busy.has(id)) return
  busy.add(id)
  try {
    const copy = await customProxiesApi.duplicate(id)
    toast.add({ severity: 'success', summary: t('common.duplicate'), life: 3000 })
    void load()
    if (copy.id) openSheet(Number(copy.id))
  } catch (err) {
    toast.add({ severity: 'error', summary: t('proxy.duplicateFailed', { name: row.name }), detail: apiErrorMessage(err), life: 6000 })
  } finally {
    busy.delete(id)
  }
}
function confirmDelete(row: CustomProxy) {
  dangerConfirm({
    message: t('common.confirmDelete'),
    header: t('common.delete'),
    acceptLabel: t('common.delete'),
    rejectLabel: t('common.cancel'),
    accept: async () => {
      const id = row.id
      if (!id || busy.has(id)) return
      busy.add(id)
      forgetProxy(id)
      try {
        await customProxiesApi.delete(id)
        toast.add({ severity: 'success', summary: t('common.deleted'), life: 3000 })
        await load()
      } catch (err) {
        toast.add({ severity: 'error', summary: t('proxy.deleteFailed', { name: row.name }), detail: apiErrorMessage(err), life: 6000 })
      } finally {
        busy.delete(id)
      }
    },
  })
}

/* ---------- the header's "more" menu ---------- */
const actionsMenu = ref<InstanceType<typeof Menu> | null>(null)
const actionItems = computed(() => [
  { label: t('proxy.generateBundle'), icon: 'pi pi-file-export', command: () => (bundleDialogVisible.value = true) },
  { separator: true },
  { label: t('proxy.resetAll'), icon: 'pi pi-replay', class: 'px-menu-danger', disabled: resetting.value, command: confirmResetAll },
])
function confirmResetAll() {
  dangerConfirm({
    message: t('proxy.resetAllConfirm'),
    header: t('proxy.resetAll'),
    acceptLabel: t('proxy.resetAll'),
    rejectLabel: t('common.cancel'),
    accept: async () => {
      resetting.value = true
      try {
        const { reset } = await customProxiesApi.resetAll()
        toast.add({ severity: 'success', summary: t('proxy.resetAllDone', { n: reset }), life: 4000 })
        await load()
      } catch (err) {
        toast.add({ severity: 'error', summary: t('common.saveFailed'), detail: apiErrorMessage(err), life: 6000 })
      } finally {
        resetting.value = false
      }
    },
  })
}

/* ---------- the editor sheet (?edit=<id> in the URL; shared with the Templates and Base Configs lists) ---------- */
const { sheetShownId, sheetOpen, sheetChanged, sheetRef, openSheet, onLinkClick, onSheetOpenOther, closeSheet, onSheetClosed } = useEditorSheetRoute(() => load())

onMounted(load)
// back from the editor's own page (the list is kept alive): fresh rows, the filters as they were; the first
// activation is the mount itself (already loading)
let activatedOnce = false
onActivated(() => {
  if (!activatedOnce) {
    activatedOnce = true
    return
  }
  if (!sheetShownId.value) void load()
})
</script>

<style scoped>
.px-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0 1rem;
}
.px-head > :first-child {
  flex: 1 1 16rem;
  min-width: 0;
}
.px-new {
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
.px-new:hover {
  filter: brightness(1.06);
}
.px-new:active {
  transform: scale(0.95);
}
.px-new:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 3px;
}

.px-page {
  --px-separator: var(--p-content-border-color);
  --px-hover: color-mix(in srgb, var(--p-text-color) 4%, transparent);
  --px-ease: cubic-bezier(0.2, 0.8, 0.2, 1);
  max-width: 64rem;
  margin-inline: auto;
}

/* ---------- frosted bar ---------- */
.px-bar {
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
.px-bar__row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}
.px-search {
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
    box-shadow 0.25s var(--px-ease),
    background-color 0.25s var(--px-ease);
}
.px-search:focus-within {
  background: var(--p-content-background);
  box-shadow:
    0 0 0 1px var(--p-primary-color),
    0 0 0 4px color-mix(in srgb, var(--p-primary-color) 18%, transparent);
}
.px-search__input {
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
.px-search__input::placeholder {
  color: var(--p-text-muted-color);
  opacity: 0.85;
}
.px-search__input::-webkit-search-cancel-button {
  display: none;
}
.px-search__clear {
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
.px-search__clear:hover {
  opacity: 1;
}
.px-round {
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
.px-round:hover {
  background: color-mix(in srgb, var(--p-primary-color) 16%, transparent);
}
.px-round:active {
  transform: scale(0.9);
}
.px-round.is-spinning :deep(svg) {
  animation: px-spin 0.9s linear infinite;
}
@keyframes px-spin {
  to {
    transform: rotate(360deg);
  }
}

/* ---------- segmented control ---------- */
.px-seg-scroll {
  overflow-x: auto;
  scrollbar-width: none;
  margin-inline: -0.15rem;
  padding-inline: 0.15rem;
}
.px-seg-scroll::-webkit-scrollbar {
  display: none;
}
/* the edge with more behind it fades (v-edge-fade sets the attributes) */
:is(.px-seg-scroll, .px-pills) {
  --fade-l: 0px;
  --fade-r: 0px;
  -webkit-mask-image: linear-gradient(to right, transparent, #000 var(--fade-l), #000 calc(100% - var(--fade-r)), transparent);
  mask-image: linear-gradient(to right, transparent, #000 var(--fade-l), #000 calc(100% - var(--fade-r)), transparent);
}
:is(.px-seg-scroll, .px-pills)[data-more-left] {
  --fade-l: 1.75rem;
}
:is(.px-seg-scroll, .px-pills)[data-more-right] {
  --fade-r: 1.75rem;
}
.px-seg {
  position: relative;
  display: flex;
  min-width: max-content;
  padding: 3px;
  border-radius: 11px;
  background: color-mix(in srgb, var(--p-text-color) 8%, transparent);
}
.px-seg__thumb {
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
.app-dark .px-seg__thumb {
  background: color-mix(in srgb, var(--p-text-color) 16%, var(--p-content-background));
}
.px-seg__opt {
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
.px-seg__opt.is-active {
  font-weight: 650;
}
.px-seg__opt:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
}
.px-seg__count {
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
  color: var(--p-text-muted-color);
}

/* ---------- list ---------- */
.px-card {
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
.px-row {
  --px-accent: var(--p-primary-color);
  position: relative;
  display: flex;
  align-items: center;
  transition: background-color 0.2s ease;
}
/* the hairline between rows, inset after the tile like an iOS list */
.px-row + .px-row::before {
  content: '';
  position: absolute;
  top: 0;
  inset-inline: 4.1rem 0;
  height: 1px;
  background: var(--px-separator);
  transform: scaleY(0.6);
}
@media (hover: hover) {
  .px-row:hover {
    background: var(--px-hover);
  }
}
.px-row__main {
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
html[dir='rtl'] .px-row__main {
  padding: 0.75rem 1rem 0.75rem 0.25rem;
}
.px-row__main:active {
  background: var(--px-hover);
}
.px-row__main:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -3px;
}
.px-tile {
  flex: none;
  display: grid;
  place-items: center;
  width: 2.35rem;
  height: 2.35rem;
  border-radius: 10px;
  color: #fff;
  background: linear-gradient(160deg, color-mix(in srgb, var(--px-accent) 75%, #fff), var(--px-accent) 72%);
  box-shadow:
    inset 0 0.5px 0 rgb(255 255 255 / 35%),
    0 3px 8px -3px color-mix(in srgb, var(--px-accent) 70%, transparent);
}
.px-row__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}
.px-row__title {
  font-size: 0.95rem;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--p-text-color);
  overflow-wrap: anywhere;
}
.px-row__slug {
  align-self: flex-start;
  max-width: 100%;
  font-family: ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.76rem;
  color: var(--p-text-muted-color);
  overflow-wrap: anywhere;
  unicode-bidi: isolate;
  text-align: left;
}
.px-row__tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.3rem;
  margin-top: 0.15rem;
}
.px-tag {
  --px-tag: var(--px-accent);
  display: inline-flex;
  align-items: center;
  height: 1.3rem;
  padding-inline: 0.5rem;
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 600;
  white-space: nowrap;
  color: color-mix(in srgb, var(--px-tag) 82%, var(--p-text-color));
  background: color-mix(in srgb, var(--px-tag) 13%, transparent);
}
.px-sys {
  font-size: 0.75rem;
}
.px-row__chev {
  flex: none;
  color: var(--p-text-muted-color);
  opacity: 0.5;
  transition: transform 0.25s var(--px-ease);
}
html[dir='rtl'] .px-row__chev {
  transform: scaleX(-1);
}
.px-row__main:hover .px-row__chev {
  transform: translateX(2px);
}
html[dir='rtl'] .px-row__main:hover .px-row__chev {
  transform: scaleX(-1) translateX(2px);
}
.px-row__actions {
  flex: none;
  display: flex;
  align-items: center;
  gap: 0.3rem;
  padding-inline: 0.35rem 0.85rem;
}
.px-act {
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
.px-act:hover {
  background: color-mix(in srgb, var(--p-primary-color) 16%, transparent);
}
.px-act:active {
  transform: scale(0.88);
}
.px-act:disabled {
  opacity: 0.5;
  cursor: progress;
}
.px-act:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.px-act--danger {
  color: #ff3b30;
  background: color-mix(in srgb, #ff3b30 10%, transparent);
}
.px-act--danger:hover {
  background: color-mix(in srgb, #ff3b30 16%, transparent);
}

/* the chevron at the row's far end, after the buttons: phones only (wider screens show the one in the link) */
.px-row__chev-end {
  display: none;
  flex: none;
  place-items: center;
  align-self: stretch;
  padding-inline: 0.1rem 0.7rem;
  color: var(--p-text-muted-color);
  opacity: 0.5;
  cursor: pointer;
}
html[dir='rtl'] .px-row__chev-end :deep(svg) {
  transform: scaleX(-1);
}

/* phones: the actions stack in a column, smaller; the link's chevron gives its room, the row's end shows one */
@media (max-width: 575px) {
  .px-row {
    align-items: stretch;
  }
  .px-row__main {
    padding-inline-end: 0.1rem;
    gap: 0.7rem;
  }
  .px-row__actions {
    flex-direction: column;
    justify-content: center;
    padding-inline: 0.2rem 0.1rem;
  }
  .px-act {
    width: 1.95rem;
    height: 1.95rem;
  }
  .px-row__chev {
    display: none;
  }
  .px-row__chev-end {
    display: grid;
  }
}

.px-empty {
  padding: 2rem 0;
  text-align: center;
  color: var(--p-text-muted-color);
}
.px-notice {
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
.app-dark .px-notice {
  color: #ff6961;
}
.px-notice__btn {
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
.px-skel-row {
  display: flex;
  align-items: center;
  gap: 0.8rem;
  padding: 0.85rem 1rem;
}
.px-skel-row + .px-skel-row {
  border-top: 1px solid var(--px-separator);
}
.px-skel-lines {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
}
.px-skel {
  display: block;
  border-radius: 6px;
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 25%,
    color-mix(in srgb, var(--p-text-color) 11%, transparent) 50%,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 75%
  );
  background-size: 300% 100%;
  animation: px-shimmer 1.4s ease-in-out infinite;
}
.px-skel--tile {
  width: 2.35rem;
  height: 2.35rem;
  border-radius: 10px;
}
.px-skel--title {
  width: 45%;
  height: 0.85rem;
}
.px-skel--slug {
  width: 65%;
  height: 0.7rem;
}
@keyframes px-shimmer {
  from {
    background-position: 100% 0;
  }
  to {
    background-position: 0 0;
  }
}

/* ---------- motion ---------- */
.px-fade-enter-active,
.px-fade-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.2s ease;
}
.px-fade-enter-from,
.px-fade-leave-to {
  opacity: 0;
  transform: scale(0.6);
}

@media (prefers-reduced-motion: reduce) {
  .px-skel,
  .px-round.is-spinning :deep(svg) {
    animation: none;
  }
  .px-list-enter-active,
  .px-card.is-settling,
  .px-seg__thumb,
  .px-core,
  .px-round,
  .px-act,
  .px-new,
  .px-search,
  .px-row__chev {
    transition: none;
  }
}

.px-section {
  --px-side: var(--p-primary-color);
}
.px-section__head {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  padding: 0 0.35rem 0.55rem;
}
.px-section__tile {
  flex: none;
  display: grid;
  place-items: center;
  width: 1.9rem;
  height: 1.9rem;
  border-radius: 8px;
  color: #fff;
  background: linear-gradient(160deg, color-mix(in srgb, var(--px-side) 78%, #fff), var(--px-side) 70%);
  box-shadow:
    inset 0 0.5px 0 rgb(255 255 255 / 35%),
    0 2px 6px -2px color-mix(in srgb, var(--px-side) 65%, transparent);
}
.px-section__titles {
  flex: 1;
  min-width: 0;
}
.px-section__title {
  margin: 0;
  font-size: 1rem;
  font-weight: 650;
  letter-spacing: -0.015em;
  color: var(--p-text-color);
}
.px-section__hint {
  margin: 0.1rem 0 0;
  font-size: 0.76rem;
  color: var(--p-text-muted-color);
  overflow-wrap: anywhere;
}
.px-section__count {
  flex: none;
  font-size: 0.8rem;
  font-variant-numeric: tabular-nums;
  color: var(--p-text-muted-color);
}

/* ---------- the iOS switch ---------- */
.px-switch {
  position: relative;
  display: inline-flex;
  flex: none;
  cursor: pointer;
}
.px-switch input {
  position: absolute;
  inset: 0;
  margin: 0;
  opacity: 0;
  cursor: inherit;
}
.px-switch__track {
  display: block;
  width: 2.85rem;
  height: 1.75rem;
  padding: 2px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--p-text-color) 16%, transparent);
  transition: background-color 0.25s ease;
}
.px-switch__knob {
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
.px-switch input:checked + .px-switch__track {
  background: #34c759;
}
.px-switch input:checked + .px-switch__track .px-switch__knob {
  transform: translateX(calc(2.85rem - 1.75rem));
}
html[dir='rtl'] .px-switch input:checked + .px-switch__track .px-switch__knob {
  transform: translateX(calc(1.75rem - 2.85rem));
}
.px-switch input:focus-visible + .px-switch__track {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.px-switch input:disabled + .px-switch__track,
.px-switch input[aria-disabled='true'] + .px-switch__track {
  opacity: 0.6;
}
/* a built-in base: on and fixed, like a greyed iOS switch */
.px-switch.is-locked {
  cursor: default;
}
.px-switch.is-locked input:disabled + .px-switch__track {
  opacity: 0.45;
}


/* ---------- header actions ---------- */
.px-head__actions {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 1.25rem;
}
.px-head__actions .px-new {
  margin-bottom: 0;
}
.px-round--plain {
  background: color-mix(in srgb, var(--p-content-background) 80%, transparent);
  border: 1px solid color-mix(in srgb, var(--p-content-border-color) 70%, transparent);
  -webkit-backdrop-filter: saturate(180%) blur(16px);
  backdrop-filter: saturate(180%) blur(16px);
}
.px-seg__icon {
  color: #ff9f0a;
}

/* ---------- filter pills: each opens its menu ---------- */
.px-pills {
  display: flex;
  gap: 0.4rem;
  overflow-x: auto;
  scrollbar-width: none;
  margin-inline: -0.15rem;
  padding: 0.1rem 0.15rem;
}
.px-pills::-webkit-scrollbar {
  display: none;
}
.px-pill {
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  height: 2.1rem;
  padding-inline: 0.8rem 0.6rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-size: 0.84rem;
  font-weight: 600;
  white-space: nowrap;
  color: var(--p-text-color);
  background: color-mix(in srgb, var(--p-text-color) 6%, transparent);
  cursor: pointer;
  transition:
    background-color 0.2s ease,
    color 0.2s ease,
    transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1);
}
.px-pill:hover {
  background: color-mix(in srgb, var(--p-text-color) 10%, transparent);
}
.px-pill:active {
  transform: scale(0.96);
}
.px-pill:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.px-pill.is-active {
  color: var(--p-primary-contrast-color);
  background: var(--p-primary-color);
  box-shadow: 0 4px 12px -6px color-mix(in srgb, var(--p-primary-color) 80%, transparent);
}
.px-pill__dot {
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 50%;
  box-shadow: 0 0 0 1.5px color-mix(in srgb, #fff 70%, transparent);
}
.px-pill__count {
  min-width: 1.15rem;
  height: 1.15rem;
  padding-inline: 0.3rem;
  border-radius: 999px;
  font-size: 0.7rem;
  line-height: 1.15rem;
  text-align: center;
  color: var(--p-primary-color);
  background: var(--p-primary-contrast-color);
}
.px-pill__down {
  opacity: 0.6;
  transition: transform 0.25s var(--px-ease);
}
.px-pill[aria-expanded='true'] .px-pill__down {
  transform: rotate(180deg);
}

/* ---------- sections ---------- */
.px-sections {
  display: flex;
  flex-direction: column;
  gap: 1.4rem;
}

/* ---------- a row's details ---------- */
.px-row__line {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.3rem;
  font-size: 0.78rem;
  color: var(--p-text-muted-color);
  unicode-bidi: isolate;
}
html[dir='rtl'] .px-row__line {
  justify-content: flex-end;
}
.px-row__sep {
  opacity: 0.6;
}
.px-row__updown {
  display: inline-flex;
  align-items: center;
  gap: 0.15rem;
}
.px-row__updown--down :deep(svg) {
  transform: rotate(180deg);
}
.px-tag--plain {
  --px-tag: var(--p-text-muted-color);
  font-weight: 500;
}
.px-badge {
  display: inline-grid;
  place-items: center;
  width: 1.3rem;
  height: 1.3rem;
  border-radius: 50%;
}
.px-badge--common {
  color: #0a84ff;
  background: color-mix(in srgb, #0a84ff 13%, transparent);
}
.px-badge--edited {
  color: #c77700;
  background: color-mix(in srgb, #ff9f0a 16%, transparent);
}
.app-dark .px-badge--edited {
  color: #ffb340;
}
/* a proxy that is off (or kept off by a parent setting): its text and tile fade; the switch stays clear */
.px-row.is-off .px-row__main {
  opacity: 0.55;
  filter: grayscale(0.6);
  transition:
    opacity 0.2s ease,
    filter 0.2s ease;
}
@media (hover: hover) {
  .px-row.is-off:hover .px-row__main {
    opacity: 0.85;
    filter: none;
  }
}

/* ---------- the filter menu (iOS pull-down) ---------- */
.px-menu {
  display: flex;
  flex-direction: column;
  min-width: 15rem;
  max-width: min(20rem, 86vw);
}
.px-menu__title {
  margin: 0 0 0.35rem;
  padding: 0.1rem 0.6rem;
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.02em;
  text-transform: uppercase;
  color: var(--p-text-muted-color);
}
.px-menu__list {
  display: flex;
  flex-direction: column;
  max-height: min(22rem, 55vh);
  overflow-y: auto;
  overscroll-behavior: contain;
}
.px-menu__header {
  margin: 0.45rem 0 0.15rem;
  padding: 0 0.6rem;
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
}
.px-menu__item {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  min-height: 2.4rem;
  padding: 0.35rem 0.6rem;
  border: 0;
  border-radius: 10px;
  font: inherit;
  font-size: 0.9rem;
  text-align: start;
  color: var(--p-text-color);
  background: transparent;
  cursor: pointer;
}
.px-menu__item:hover,
.px-menu__item:focus-visible {
  outline: none;
  background: color-mix(in srgb, var(--p-text-color) 6%, transparent);
}
.px-menu__item.is-child {
  padding-inline-start: 1rem;
}
.px-menu__check {
  flex: none;
  display: grid;
  place-items: center;
  width: 1rem;
  color: var(--p-primary-color);
}
.px-menu__dot {
  flex: none;
  width: 0.6rem;
  height: 0.6rem;
  border-radius: 50%;
}
.px-menu__label {
  flex: 1;
  min-width: 0;
  overflow-wrap: anywhere;
}
.px-menu__item.is-picked .px-menu__label {
  font-weight: 600;
}
.px-menu__count {
  flex: none;
  font-size: 0.78rem;
  font-variant-numeric: tabular-nums;
  color: var(--p-text-muted-color);
}
.px-menu__clear {
  margin-top: 0.4rem;
  padding: 0.55rem 0.6rem;
  border: 0;
  border-top: 1px solid color-mix(in srgb, var(--p-content-border-color) 70%, transparent);
  font: inherit;
  font-size: 0.88rem;
  font-weight: 600;
  text-align: start;
  color: var(--p-primary-color);
  background: transparent;
  cursor: pointer;
}

@media (prefers-reduced-motion: reduce) {
  .px-pill,
  .px-pill__down,
  .px-row.is-off .px-row__main {
    transition: none;
  }
}
</style>

<style>
/* the header menu's destructive item (the menu is teleported: not scoped) */
.p-menu .px-menu-danger .p-menu-item-label,
.p-menu .px-menu-danger .p-menu-item-icon {
  color: #ff3b30;
}
</style>

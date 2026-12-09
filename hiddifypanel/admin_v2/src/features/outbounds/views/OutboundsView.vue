<template>
  <div class="ob-page">
    <div class="ob-head">
      <PageHeader :title="t('outbounds.title')" :subtitle="t('outbounds.subtitle')" />
      <Button
        v-if="state?.addable_modes.length"
        icon="pi pi-plus"
        :label="t('outbounds.add')"
        class="ob-head__add"
        aria-haspopup="true"
        @click="(e) => addMenu?.toggle(e)"
      />
      <Menu ref="addMenu" :model="addItems" popup />
    </div>

    <ApplyNotice v-model="pendingApply" />

    <div v-if="loading" class="ob-list">
      <Skeleton v-for="i in 3" :key="i" height="5.5rem" border-radius="16px" />
    </div>
    <Message v-else-if="loadError" severity="error" :closable="false">{{ loadError }}</Message>

    <template v-else-if="state">
      <p class="ob-howto"><i class="pi pi-info-circle" />{{ t('outbounds.howto') }}</p>
      <Message
        v-if="state.tor_available === false && state.outbounds.some((o) => o.mode === 'tor' && o.enabled)"
        severity="warn"
        :closable="false"
        class="mb-3"
      >
        {{ t('outbounds.torMissing') }}
      </Message>
      <Message v-if="warpNeedsTerms" severity="warn" :closable="false" class="mb-3">
        <div class="ob-terms-note">
          <span>{{ t(state.managed_by_parent ? 'outbounds.terms.bannerParent' : 'outbounds.terms.banner') }}</span>
          <Button
            v-if="!state.managed_by_parent"
            type="button"
            size="small"
            :label="t('outbounds.terms.review')"
            :disabled="busy"
            @click="reviewWarpTerms"
          />
        </div>
      </Message>

      <TransitionGroup ref="listEl" name="ob-row" tag="ol" class="ob-list" :class="{ 'ob-list--dragging': drag.id !== null, 'ob-list--still': drag.still }">
        <li
          v-for="(o, i) in rows"
          :key="o.id"
          class="ob-row"
          :class="[
            `ob-tone--${o.mode}`,
            {
              'ob-row--default': o.is_default,
              'ob-row--off': !o.enabled,
              'ob-row--idle': o.enabled && !o.active,
              'ob-row--new': o.id === justChanged,
              'ob-row--lifted': o.id === drag.id,
              'ob-row--settling': o.id === drag.id && drag.settling,
            },
          ]"
          :style="dragStyle(o, i)"
        >
          <!-- Order: drag handle and number (while dragging: the place it will take, and which way it goes) -->
          <div class="ob-row__order">
            <span
              class="ob-row__handle"
              :aria-label="t('outbounds.drag')"
              v-tooltip.top="drag.id === null ? t('outbounds.drag') : ''"
              @pointerdown="onDragStart($event, o, i)"
            ><i class="pi pi-bars" /></span>
            <span class="ob-row__n">{{ dragNumber(i) }}</span>
            <!-- (there for the whole drag; shown, and which way, by data-dir: set on the element as the place changes) -->
            <span v-if="o.id === drag.id" class="ob-row__dir" :data-dir="drag.to < drag.from ? 'up' : drag.to > drag.from ? 'down' : undefined" aria-hidden="true">
              <i class="pi pi-arrow-up" />
              <i class="pi pi-arrow-down" />
            </span>
          </div>

          <span class="ob-row__icon"><i :class="MODE_ICON[o.mode]" /></span>

          <div class="ob-row__body">
            <div class="ob-row__name">
              <span class="ob-row__name-text" :title="o.name">{{ o.name }}</span>
              <span class="ob-badge">{{ t(`outbounds.mode.${o.mode}`) }}</span>
              <span v-if="o.mode === 'warp' && o.enabled && state.warp_tos_accepted !== true" class="ob-badge ob-badge--warn" v-tooltip.top="t('outbounds.terms.banner')">
                <i class="pi pi-exclamation-triangle" />{{ t('outbounds.terms.badge') }}
              </span>
              <span v-if="o.is_default" class="ob-badge ob-badge--default" v-tooltip.top="t('outbounds.defaultHint')"><i class="pi pi-crown" />{{ t('outbounds.default') }}</span>
              <span v-else-if="!o.enabled" class="ob-badge ob-badge--off">{{ t('outbounds.off') }}</span>
              <span v-else-if="!o.active" class="ob-badge ob-badge--off" v-tooltip.top="t('outbounds.idleHint')"><i class="pi pi-minus-circle" />{{ t('outbounds.idle') }}</span>
            </div>

            <div class="ob-row__what">
              <template v-if="o.is_default">
                <span class="ob-row__everything"><i class="pi pi-arrow-down-right" />{{ t('outbounds.everythingElse') }}</span>
              </template>
              <template v-else>
                <span v-if="o.domestic" class="ob-count ob-count--domestic"><i class="pi pi-home" />{{ t('outbounds.domesticChip', { region: t(`outbounds.region.${state.region || 'other'}`) }) }}</span>
                <span v-for="c in counts(o)" :key="c.key" class="ob-count" :class="{ 'ob-count--zero': !c.n }"><b>{{ c.n }}</b>{{ t(`outbounds.count.${c.key}`, c.n) }}</span>
              </template>
              <span v-if="o.mode === 'socks' || o.mode === 'tor' || o.mode === 'psiphon'" class="ob-row__endpoint" dir="ltr">{{ o.host }}:{{ o.port }}</span>
              <span v-else-if="o.tag" class="ob-row__endpoint" dir="ltr" v-tooltip.top="t('outbounds.dialog.configBridge', { tag: o.tag, port: o.bridge_port })">{{ o.tag }}</span>
            </div>
            <p v-if="!o.is_default && (o.sites.length || o.geosites.length)" class="ob-row__sample" dir="ltr" :title="sample(o, 40)">{{ sample(o, 6) }}</p>

            <div v-if="o.is_builtin && !o.is_default" class="ob-row__builtin" :class="{ 'ob-row__builtin--edited': o.lists_override }">
              <i class="pi" :class="o.lists_override ? 'pi-pencil' : 'pi-sync'" />
              <span>{{ o.lists_override ? t('outbounds.edited') : t('outbounds.followsDefaults') }}</span>
            </div>
          </div>

          <div class="ob-row__side">
            <ToggleSwitch
              :model-value="o.enabled"
              :disabled="busy"
              :aria-label="t('outbounds.enabled')"
              v-tooltip.left="o.enabled ? t('outbounds.disable') : t('outbounds.enable')"
              @update:model-value="(v: boolean) => toggleEnabled(o, v)"
            />
            <div class="ob-row__actions">
              <Button icon="pi pi-arrow-up" class="ob-row__step" text rounded size="small" severity="secondary" :disabled="busy || i === 0" :aria-label="t('outbounds.moveUp')" v-tooltip.top="t('outbounds.moveUp')" @click="move(o, -1)" />
              <Button icon="pi pi-arrow-down" class="ob-row__step" text rounded size="small" severity="secondary" :disabled="busy || i === rows.length - 1" :aria-label="t('outbounds.moveDown')" v-tooltip.top="t('outbounds.moveDown')" @click="move(o, 1)" />
              <Button icon="pi pi-pencil" text rounded size="small" :aria-label="t('common.edit')" v-tooltip.top="t('common.edit')" @click="openEdit(o)" />
              <Button icon="pi pi-ellipsis-v" text rounded size="small" severity="secondary" :aria-label="t('outbounds.more')" aria-haspopup="true" @click="openMenu($event, o)" />
            </div>
          </div>
        </li>
      </TransitionGroup>
    </template>

    <Menu ref="rowMenu" :model="rowItems" popup />
    <OutboundDialog v-model:visible="dialogVisible" :outbound="editing" :mode="addMode" :state="state" @saved="onSaved" />
    <WarpTermsDialog v-model:visible="termsOpen" @accept="onWarpTermsAccepted" @cancel="onWarpTermsCancelled" />
  </div>
</template>

<script setup lang="ts">
import { dragFeedback } from '@/shared/utils/drag-feedback'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import { useConfirm } from 'primevue/useconfirm'
import Button from 'primevue/button'
import Menu from 'primevue/menu'
import type { MenuItem } from 'primevue/menuitem'
import Message from 'primevue/message'
import Skeleton from 'primevue/skeleton'
import ToggleSwitch from 'primevue/toggleswitch'
import PageHeader from '@/shared/components/PageHeader.vue'
import ApplyNotice from '@/shared/components/ApplyNotice.vue'
import { useDangerConfirm } from '@/shared/composables/useDangerConfirm'
import { apiErrorMessage } from '@/core/api/client'
import { strongerRestartMode, type RestartMode } from '@/shared/utils/restart-mode'
import OutboundDialog from '@/features/outbounds/components/OutboundDialog.vue'
import WarpTermsDialog from '@/features/outbounds/components/WarpTermsDialog.vue'
import { MODE_ICON, outboundsApi, type Outbound, type OutboundMode, type OutboundsState } from '@/features/outbounds/api'

const { t } = useI18n()
const toast = useToast()
const confirm = useConfirm()
const dangerConfirm = useDangerConfirm()

const state = ref<OutboundsState | null>(null)
const loading = ref(true)
const loadError = ref<string | null>(null)
const pendingApply = ref<RestartMode>('nothing')
const busy = ref(false)
const justChanged = ref<number | null>(null)

const dialogVisible = ref(false)
const termsOpen = ref(false)
/** Runs after the admin accepts. Null when the dialog was closed without accepting. */
const afterTerms = ref<(() => void) | null>(null)
const askedWarpTerms = ref(false)
const editing = ref<Outbound | null>(null)
const addMode = ref<OutboundMode>('socks')
const addMenu = ref<InstanceType<typeof Menu> | null>(null)
const rowMenu = ref<InstanceType<typeof Menu> | null>(null)
const menuRow = ref<Outbound | null>(null)


/** The server's order: first checked first; the last enabled one is the default. */
const rows = computed(() => state.value?.outbounds ?? [])

/** WARP is switched on, but Cloudflare's terms are not accepted, so it is not actually in use. */
const warpNeedsTerms = computed(() => {
  const current = state.value
  if (!current || current.warp_tos_accepted === true) return false
  return current.warp_mode !== 'disable' || current.outbounds.some((o) => o.mode === 'warp' && o.enabled)
})

const addItems = computed<MenuItem[]>(() =>
  (state.value?.addable_modes ?? []).map((mode) => ({ label: t(`outbounds.mode.${mode}`), icon: MODE_ICON[mode], command: () => openAdd(mode) })),
)

const rowItems = computed<MenuItem[]>(() => {
  const o = menuRow.value
  if (!o) return []
  return [
    { label: t('common.edit'), icon: 'pi pi-pencil', command: () => openEdit(o) },
    { label: t('outbounds.makeDefault'), icon: 'pi pi-crown', disabled: o.is_default || o.mode === 'block', command: () => makeDefault(o) },
    { label: t('outbounds.reset'), icon: 'pi pi-sync', visible: o.is_builtin && o.lists_override, command: () => confirmReset(o) },
    { separator: true, visible: !o.is_builtin },
    { label: t('common.delete'), icon: 'pi pi-trash', class: 'ob-menu--danger', visible: !o.is_builtin, command: () => confirmDelete(o) },
  ]
})

function counts(o: Outbound) {
  return (['sites', 'geosites', 'rule_sets'] as const).map((key) => ({ key, n: o[key].length }))
}

function sample(o: Outbound, max: number): string {
  const all = [...o.geosites, ...o.sites]
  return all.slice(0, max).join(', ') + (all.length > max ? ` +${all.length - max}` : '')
}

function apply(next: OutboundsState) {
  state.value = next
  if (next.restart_mode) pendingApply.value = strongerRestartMode(pendingApply.value, next.restart_mode)
}

function flash(id: number | null | undefined) {
  if (!id) return
  justChanged.value = id
  window.setTimeout(() => (justChanged.value = null), 2200)
}

async function load() {
  loading.value = true
  loadError.value = null
  try {
    state.value = await outboundsApi.list()
    maybeAskWarpTerms()
  } catch (err) {
    loadError.value = apiErrorMessage(err) || t('common.loadFailed')
  } finally {
    loading.value = false
  }
}

/** Runs a change; on refusal (e.g. "Block can not be last") the server's state stays as it was. */
async function run(action: () => Promise<OutboundsState>, flashId?: number, done?: string) {
  busy.value = true
  try {
    apply(await action())
    flash(flashId)
    if (done) toast.add({ severity: 'success', summary: done, life: 3000 })
  } catch (err) {
    toast.add({ severity: 'warn', summary: t('outbounds.notChanged'), detail: apiErrorMessage(err), life: 6000 })
  } finally {
    busy.value = false
  }
}

function reorder(ids: number[], flashId?: number) {
  const before = state.value
  // Show the new order right away; the server answer replaces it (or the old one comes back on refusal).
  if (before) {
    const byId = new Map(before.outbounds.map((o) => [o.id, o]))
    state.value = { ...before, outbounds: ids.map((id) => byId.get(id)!).filter(Boolean) }
  }
  return run(async () => {
    try {
      return await outboundsApi.reorder(ids)
    } catch (err) {
      if (before) state.value = before
      throw err
    }
  }, flashId)
}

function move(o: Outbound, delta: number) {
  const ids = rows.value.map((r) => r.id)
  const from = ids.indexOf(o.id)
  const to = from + delta
  if (to < 0 || to >= ids.length) return
  ids.splice(from, 1)
  ids.splice(to, 0, o.id)
  void reorder(ids, o.id)
}

/*
 * Reordering by dragging the handle (mouse, pen or touch): the row lifts and follows the pointer, the rows it passes
 * slide out of its way, its number shows the place it will take and an arrow which way it goes. On release it settles
 * into that place and the new order is saved; Escape puts it back. Rows only move by transform while dragging; the
 * real order changes once, at the end, with transitions off (the positions already match, so nothing jumps).
 */
const listEl = ref<{ $el: HTMLElement } | null>(null)
const drag = reactive({ id: null as number | null, from: -1, to: -1, dy: 0, step: 0, settling: false, still: false })
let tops: number[] = [] // each row's top and height in page coordinates, measured at the start
let heights: number[] = []
let startY = 0
let lastClientY = 0
let scrollFrame = 0
/** The dragged row, moved straight on the element while it follows the pointer: no render of the list per move (the
 *  list is a TransitionGroup, which measures every row on each render). The list renders only when the place changes. */
let liftedEl: HTMLElement | null = null
/** What pressed the handle (mouse, touch, pen): the feedback follows it (shared/utils/drag-feedback). */
let pointerKind = 'mouse'
/** At most one move per frame (a pointer can send several events per frame). */
let moveFrame = 0

function measureRows(): HTMLElement[] {
  const els = Array.from(listEl.value?.$el.querySelectorAll<HTMLElement>(':scope > .ob-row') ?? [])
  tops = els.map((el) => el.getBoundingClientRect().top + window.scrollY)
  heights = els.map((el) => el.getBoundingClientRect().height)
  return els
}

function onDragStart(e: PointerEvent, o: Outbound, index: number) {
  if (e.button !== 0 || drag.id !== null || busy.value) return
  e.preventDefault()
  const els = measureRows()
  if (els.length < 2) return
  liftedEl = els[index] ?? null
  pointerKind = e.pointerType || 'mouse'
  dragFeedback('grab', pointerKind)
  rowEls = els
  place = index
  const gap = els.length > 1 ? tops[1] - (tops[0] + heights[0]) : 0
  Object.assign(drag, { id: o.id, from: index, to: index, dy: 0, step: heights[index] + gap, settling: false, still: false })
  startY = e.clientY + window.scrollY
  lastClientY = e.clientY
  window.addEventListener('pointermove', onDragMove)
  window.addEventListener('pointerup', onDragEnd)
  window.addEventListener('pointercancel', onDragCancel)
  window.addEventListener('keydown', onDragKey)
  scrollFrame = requestAnimationFrame(autoScroll)
}

function follow() {
  if (drag.settling) return
  const dy = lastClientY + window.scrollY - startY
  if (liftedEl) liftedEl.style.transform = `translateY(${dy}px)`
  // the place: how many of the other rows have their middle above the dragged row's middle
  const middle = tops[drag.from] + dy + heights[drag.from] / 2
  let to = 0
  tops.forEach((top, j) => {
    if (j !== drag.from && top + heights[j] / 2 < middle) to++
  })
  applyPlace(to)
}

function onDragMove(e: PointerEvent) {
  lastClientY = e.clientY
  if (!moveFrame)
    moveFrame = requestAnimationFrame(() => {
      moveFrame = 0
      follow()
    })
}

/** Near the top or bottom of the window the page scrolls, so a row can go past what is on screen. */
function autoScroll() {
  const edge = 72
  const speed = lastClientY < edge ? -(edge - lastClientY) / 4 : lastClientY > window.innerHeight - edge ? (lastClientY - window.innerHeight + edge) / 4 : 0
  if (speed) {
    window.scrollBy(0, speed)
    follow()
  }
  scrollFrame = requestAnimationFrame(autoScroll)
}

function stopListening() {
  window.removeEventListener('pointermove', onDragMove)
  window.removeEventListener('pointerup', onDragEnd)
  window.removeEventListener('pointercancel', onDragCancel)
  window.removeEventListener('keydown', onDragKey)
  cancelAnimationFrame(scrollFrame)
  cancelAnimationFrame(moveFrame)
  moveFrame = 0
}

/** Where the dragged row ends: the heights of the rows it passed (and the gaps), up or down. */
function settledOffset(): number {
  const gap = drag.step - heights[drag.from]
  let offset = 0
  if (drag.to > drag.from) for (let j = drag.from + 1; j <= drag.to; j++) offset += heights[j] + gap
  else for (let j = drag.to; j < drag.from; j++) offset -= heights[j] + gap
  return offset
}

function finish(save: boolean) {
  stopListening()
  if (drag.id === null || drag.settling) return
  const id = drag.id
  // the place, into the state (a render that matches what is on screen); put back: the rows return to theirs first
  if (!save) applyPlace(drag.from, false)
  drag.to = place
  const moved = save && drag.to !== drag.from
  if (moved) dragFeedback('drop', pointerKind)
  drag.settling = true
  drag.dy = moved ? settledOffset() : 0
  window.setTimeout(async () => {
    // The rows stand where the new order puts them: switch the real order with transitions off
    drag.still = true
    if (moved) {
      const ids = rows.value.map((r) => r.id).filter((x) => x !== id)
      ids.splice(drag.to, 0, id)
      void reorder(ids, id)
    }
    Object.assign(drag, { id: null, from: -1, to: -1, dy: 0, settling: false })
    if (liftedEl) liftedEl.style.removeProperty('transform')
    liftedEl = null
    await nextTick()
    clearPlace()
    requestAnimationFrame(() => (drag.still = false))
  }, 220)
}

function onDragEnd() {
  finish(true)
}
function onDragCancel() {
  finish(false)
}
function onDragKey(e: KeyboardEvent) {
  if (e.key === 'Escape') finish(false)
}

/** How far row i stands aside when the dragged row would take place `to` (0: in its own place). */
function shiftAt(i: number, to: number): number {
  if (drag.from < to && i > drag.from && i <= to) return -drag.step
  if (to < drag.from && i >= to && i < drag.from) return drag.step
  return 0
}
/** The number row i shows when the dragged row would take place `to`. */
function numberAt(i: number, to: number): number {
  if (to === drag.from) return i + 1
  if (i === drag.from) return to + 1
  if (drag.from < to && i > drag.from && i <= to) return i
  if (to < drag.from && i >= to && i < drag.from) return i + 2
  return i + 1
}

/* The bindings: the same as what applyPlace() put on the elements, so the render at the drop changes nothing on screen */
function dragStyle(o: Outbound, i: number): Record<string, string> | undefined {
  if (drag.id === null) return undefined
  // the dragged row: moved by follow() while it follows; by its binding once it settles (a transition to its place)
  if (o.id === drag.id) return drag.settling ? { transform: `translateY(${drag.dy}px)` } : undefined
  const shift = shiftAt(i, drag.to)
  return shift ? { transform: `translateY(${shift}px)` } : undefined
}

/** The number a row will have when dropped here */
function dragNumber(i: number): number {
  return drag.id === null ? i + 1 : numberAt(i, drag.to)
}

/**
 * While the row is dragged nothing renders: a render of this TransitionGroup measures every row and runs its own move
 * animation over the rows sliding aside (a hitch each time the place changed). The place is applied straight on the
 * elements instead: the rows that stand aside (their CSS transition slides them), the numbers and the arrow. The state
 * takes it once, at the drop, with the same values.
 */
let rowEls: HTMLElement[] = []
let place = -1
function applyPlace(to: number, felt = true) {
  if (to === place) return
  // a row passed (not when the rows are put back at the end: `felt` false)
  if (felt) dragFeedback('pass', pointerKind)
  place = to
  rowEls.forEach((el, i) => {
    if (i !== drag.from) {
      const shift = shiftAt(i, to)
      if (shift) el.style.transform = `translateY(${shift}px)`
      else el.style.removeProperty('transform')
    }
    const n = el.querySelector<HTMLElement>('.ob-row__n')
    if (n) n.textContent = String(numberAt(i, to))
  })
  const dir = rowEls[drag.from]?.querySelector<HTMLElement>('.ob-row__dir')
  if (dir) {
    if (to === drag.from) delete dir.dataset.dir
    else dir.dataset.dir = to < drag.from ? 'up' : 'down'
  }
}
/** After the drop: what applyPlace() put on the elements goes (the bindings hold the same, or nothing, now). */
function clearPlace() {
  const els = Array.from(listEl.value?.$el.querySelectorAll<HTMLElement>(':scope > .ob-row') ?? [])
  els.forEach((el, i) => {
    el.style.removeProperty('transform')
    const n = el.querySelector<HTMLElement>('.ob-row__n')
    if (n) n.textContent = String(i + 1)
  })
  rowEls = []
  place = -1
}

onBeforeUnmount(stopListening)

function openMenu(e: Event, o: Outbound) {
  menuRow.value = o
  rowMenu.value?.toggle(e)
}

function openAdd(mode: OutboundMode) {
  editing.value = null
  addMode.value = mode
  dialogVisible.value = true
}

function openEdit(o: Outbound) {
  editing.value = o
  addMode.value = o.mode
  dialogVisible.value = true
}

function onSaved(next: OutboundsState, name: string) {
  apply(next)
  flash(editing.value?.id ?? next.created_id)
  toast.add({ severity: 'success', summary: t('outbounds.saved', { name }), life: 3000 })
}

function warpNeedsAcceptance(o: Outbound): boolean {
  return o.mode === 'warp' && state.value?.warp_tos_accepted !== true
}

function requireWarpTerms(then: () => void) {
  if (state.value?.warp_tos_accepted === true) {
    then()
    return
  }
  afterTerms.value = then
  termsOpen.value = true
}

function onWarpTermsAccepted() {
  const next = afterTerms.value
  afterTerms.value = null
  next?.()
}

function onWarpTermsCancelled() {
  afterTerms.value = null
}

function reviewWarpTerms() {
  requireWarpTerms(() => void run(() => outboundsApi.acceptWarpTerms(), undefined, t('outbounds.terms.accepted')))
}

function maybeAskWarpTerms() {
  if (askedWarpTerms.value || !warpNeedsTerms.value || state.value?.managed_by_parent) return
  askedWarpTerms.value = true
  reviewWarpTerms()
}

function toggleEnabled(o: Outbound, enabled: boolean) {
  const go = () => void run(() => outboundsApi.update(o.id, { enabled, accept_warp_tos: enabled && o.mode === 'warp' ? true : undefined }), o.id)
  if (enabled && warpNeedsAcceptance(o)) requireWarpTerms(go)
  else go()
}

function makeDefault(o: Outbound) {
  const go = () => void run(() => outboundsApi.makeDefault(o.id, o.mode === 'warp'), o.id, t('outbounds.nowDefault', { name: o.name }))
  if (warpNeedsAcceptance(o)) requireWarpTerms(go)
  else go()
}

function confirmReset(o: Outbound) {
  confirm.require({
    header: t('outbounds.resetTitle', { name: o.name }),
    message: t('outbounds.resetMessage'),
    icon: 'pi pi-sync',
    defaultFocus: 'reject',
    rejectProps: { label: t('common.cancel'), severity: 'secondary', outlined: true },
    acceptProps: { label: t('outbounds.reset') },
    accept: () => run(() => outboundsApi.reset(o.id), o.id, t('outbounds.resetDone', { name: o.name })),
  })
}

function confirmDelete(o: Outbound) {
  dangerConfirm({
    header: t('outbounds.deleteTitle', { name: o.name }),
    message: o.is_default ? t('outbounds.deleteMessageDefault') : t('outbounds.deleteMessage'),
    acceptLabel: t('common.delete'),
    accept: () => run(() => outboundsApi.remove(o.id), undefined, t('outbounds.deleted', { name: o.name })),
  })
}

onMounted(load)
</script>

<style scoped>
.ob-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0 1rem;
}
.ob-head__add {
  margin-bottom: 1.25rem;
}
.ob-howto {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  margin: 0 0 1rem;
  font-size: 0.88rem;
  color: var(--p-text-muted-color);
}
.ob-howto i {
  margin-top: 0.15rem;
  color: var(--p-primary-color);
}

/* Ordered list */
.ob-list {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
  margin: 0;
  padding: 0;
  list-style: none;
}
.ob-row {
  /* Same as domains: keep accent/number on the left in RTL; body text can flip. */
  direction: ltr;
  position: relative;
  display: grid;
  grid-template-columns: auto auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 0.85rem;
  padding-block: 0.85rem;
  padding-inline: 0.6rem 1rem;
  border-radius: 16px;
  background: var(--p-content-background);
  border: 1px solid var(--p-content-border-color);
  border-inline-start: 4px solid var(--ob-color);
  animation: ob-in 0.35s ease backwards; /* not "both": a held end state would override the drag transforms */
  transition:
    opacity 0.2s ease,
    box-shadow 0.2s ease,
    transform 0.15s ease,
    border-color 0.2s ease;
}
.ob-row--default {
  border-color: color-mix(in srgb, var(--ob-color) 55%, var(--p-content-border-color));
  border-inline-start-color: var(--ob-color);
  box-shadow: 0 0 0 1px color-mix(in srgb, var(--ob-color) 25%, transparent);
  background:
    linear-gradient(90deg, color-mix(in srgb, var(--ob-color) 7%, transparent), transparent 55%),
    var(--p-content-background);
}
html[dir='rtl'] .ob-row--default {
  background:
    linear-gradient(-90deg, color-mix(in srgb, var(--ob-color) 7%, transparent), transparent 55%),
    var(--p-content-background);
}
.ob-row--off,
.ob-row--idle {
  border-inline-start-color: var(--p-content-border-color);
}
.ob-row--off > :not(.ob-row__side),
.ob-row--idle > :not(.ob-row__side) {
  opacity: 0.5;
}
.ob-row--new {
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--p-primary-color) 35%, transparent);
}
.ob-list--dragging {
  user-select: none;
}
.ob-list--dragging .ob-row {
  /* the rows the dragged one passes slide out of its way */
  transition:
    opacity 0.2s ease,
    box-shadow 0.2s ease,
    transform 0.22s cubic-bezier(0.2, 0.8, 0.2, 1),
    border-color 0.2s ease;
}
.ob-list--dragging .ob-row--lifted {
  /* follows the pointer exactly; lifted above the others */
  z-index: 2;
  cursor: grabbing;
  transition: box-shadow 0.2s ease;
  box-shadow:
    0 18px 40px -14px color-mix(in srgb, var(--ob-color) 45%, rgba(0, 0, 0, 0.35)),
    0 0 0 2px color-mix(in srgb, var(--ob-color) 55%, transparent);
}
.ob-list--dragging .ob-row--lifted.ob-row--settling {
  transition:
    transform 0.22s cubic-bezier(0.2, 0.8, 0.2, 1),
    box-shadow 0.22s ease;
  box-shadow: 0 0 0 0 transparent;
}
.ob-list--still .ob-row,
.ob-list--still .ob-row-move {
  transition: none !important;
}
.ob-row__dir {
  position: absolute;
  inset-inline-start: 2.05rem;
  top: 0.35rem;
  display: grid;
  place-items: center;
  width: 1.15rem;
  height: 1.15rem;
  border-radius: 50%;
  font-size: 0.62rem;
  color: #fff;
  background: var(--p-primary-color);
  box-shadow: 0 2px 6px -2px rgba(0, 0, 0, 0.35);
  animation: ob-dir 0.9s ease-in-out infinite;
}
.ob-row__dir:not([data-dir]),
.ob-row__dir[data-dir='up'] .pi-arrow-down,
.ob-row__dir[data-dir='down'] .pi-arrow-up {
  display: none;
}
.ob-row__dir .pi-arrow-up {
  animation: ob-dir-up 0.9s ease-in-out infinite;
}
.ob-row__dir .pi-arrow-down {
  animation: ob-dir-down 0.9s ease-in-out infinite;
}
@keyframes ob-dir-up {
  0%, 100% { transform: translateY(1px); }
  50% { transform: translateY(-2px); }
}
@keyframes ob-dir-down {
  0%, 100% { transform: translateY(-1px); }
  50% { transform: translateY(2px); }
}
@keyframes ob-dir {
  from { scale: 0.6; opacity: 0; }
  20% { scale: 1; opacity: 1; }
  to { scale: 1; opacity: 1; }
}

.ob-row__order {
  display: flex;
  align-items: center;
  gap: 0.15rem;
}
.ob-row__handle {
  display: grid;
  place-items: center;
  width: 1.6rem;
  height: 2rem;
  border-radius: 8px;
  color: var(--p-text-muted-color);
  cursor: grab;
}
.ob-row__handle:hover {
  color: var(--p-primary-color);
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.08));
}
.ob-row__handle {
  touch-action: none; /* a drag on the handle moves the row, not the page */
}
.ob-row__handle:active {
  cursor: grabbing;
}
.ob-row__n {
  width: 1.5rem;
  height: 1.5rem;
  border-radius: 50%;
  display: grid;
  place-items: center;
  font-size: 0.74rem;
  font-weight: 700;
  color: #fff;
  background: var(--ob-color);
}
.ob-row--off .ob-row__n,
.ob-row--idle .ob-row__n {
  background: var(--p-text-muted-color);
}
.ob-row__icon {
  width: 2.5rem;
  height: 2.5rem;
  border-radius: 12px;
  display: grid;
  place-items: center;
  font-size: 1.05rem;
  color: var(--ob-color);
  background: color-mix(in srgb, var(--ob-color) 14%, transparent);
}
.ob-row__body {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  min-width: 0;
}
html[dir='rtl'] .ob-row__body {
  direction: rtl;
  text-align: start;
}
.ob-row__name {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem 0.5rem;
  min-width: 0;
}
.ob-row__name-text {
  font-size: 1.02rem;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}
.ob-row__what {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem;
}
.ob-row__everything {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--ob-color);
}
.ob-row__endpoint {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.75rem;
  color: var(--p-text-muted-color);
}
.ob-row__sample {
  margin: 0;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.73rem;
  color: var(--p-text-muted-color);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  text-align: start;
}
.ob-row__builtin {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.75rem;
  color: var(--p-green-600, #16a34a);
}
.ob-row__builtin--edited {
  color: var(--p-amber-700, #b45309);
}
.ob-row__side {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}
.ob-row__actions {
  display: flex;
  align-items: center;
}

.ob-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  flex-shrink: 0;
  padding: 0.05rem 0.5rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--ob-color);
  background: color-mix(in srgb, var(--ob-color) 12%, transparent);
}
.ob-badge--default {
  color: var(--p-amber-600, #d97706);
  background: color-mix(in srgb, var(--p-amber-500, #f59e0b) 16%, transparent);
}
.ob-badge--off {
  color: var(--p-text-muted-color);
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.12));
}
.ob-badge--warn {
  color: var(--p-orange-700);
  background: color-mix(in srgb, var(--p-orange-500) 16%, transparent);
}
.ob-terms-note {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.6rem 1rem;
}
.ob-count {
  display: inline-flex;
  align-items: baseline;
  gap: 0.3rem;
  padding: 0.1rem 0.5rem;
  border-radius: 8px;
  font-size: 0.76rem;
  color: var(--p-text-muted-color);
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.08));
}
.ob-count b {
  color: var(--p-text-color);
}
.ob-count--zero {
  opacity: 0.55;
}
.ob-count--domestic {
  align-items: center;
  color: var(--ob-color);
  background: color-mix(in srgb, var(--ob-color) 10%, transparent);
  font-weight: 600;
}

@keyframes ob-in {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}
.ob-row-move {
  transition: transform 0.3s ease;
}
.ob-row-leave-active {
  transition: opacity 0.2s ease;
}
.ob-row-leave-to {
  opacity: 0;
}

/* Phones: number + icon + body on top, controls below */
@media (max-width: 640px) {
  .ob-head__add {
    width: 100%;
  }
  .ob-row {
    grid-template-columns: auto auto minmax(0, 1fr);
    gap: 0.6rem 0.7rem;
    padding-block: 0.75rem 0.6rem;
    padding-inline: 0.4rem 0.75rem;
    border-radius: 14px;
  }
  /* Phones: the handle is dragged with a finger (the same smooth drag); the ↑/↓ buttons go */
  .ob-row__handle {
    width: 2rem;
    height: 2.75rem;
    font-size: 1.1rem;
    color: var(--p-text-color);
  }
  .ob-row__order {
    flex-direction: column;
    gap: 0.2rem;
  }
  .ob-row__step {
    display: none;
  }
  .ob-row__dir {
    inset-inline-start: 1.85rem;
    top: 0.5rem;
  }
  .ob-row__side {
    grid-column: 1 / -1;
    justify-content: space-between;
    padding-top: 0.5rem;
    border-top: 1px solid var(--p-content-border-color);
  }
}
@media (prefers-reduced-motion: reduce) {
  .ob-row {
    animation: none;
  }
  .ob-row-move,
  .ob-list--dragging .ob-row:not(.ob-row--lifted),
  .ob-list--dragging .ob-row--lifted.ob-row--settling {
    transition: none;
  }
  .ob-row__dir,
  .ob-row__dir i {
    animation: none;
  }
}
</style>

<style>
.ob-menu--danger .p-menu-item-icon,
.ob-menu--danger .p-menu-item-label {
  color: var(--p-red-500, #ef4444);
}
</style>

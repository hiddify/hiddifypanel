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

      <TransitionGroup name="ob-row" tag="ol" class="ob-list" :class="{ 'ob-list--dragging': rowDrag.moving.value, 'ob-list--still': rowDrag.settling.value }">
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
              'ob-row--lifted': o.id === rowDrag.lifted.value,
              'ob-row--held': o.id === rowDrag.held.value,
            },
          ]"
          :data-ob-id="o.id"
          :style="rowDrag.styleOf(o.id)"
        >
          <!-- Order: drag handle and number (while dragging: the place it will take, and which way it goes) -->
          <div class="ob-row__order">
            <span
              class="ob-row__handle"
              role="button"
              tabindex="0"
              :aria-label="t('outbounds.drag')"
              aria-keyshortcuts="ArrowUp ArrowDown"
              v-tooltip.top="rowDrag.lifted.value === null ? t('outbounds.drag') : ''"
              @pointerdown="!busy && rowDrag.start($event, o.id, rows.map((r) => r.id))"
              @keydown.up.prevent="!busy && rowDrag.lifted.value === null && i > 0 && move(o, -1)"
              @keydown.down.prevent="!busy && rowDrag.lifted.value === null && i < rows.length - 1 && move(o, 1)"
            ><i class="pi pi-bars" /></span>
            <span class="ob-row__n">{{ i + 1 }}</span>
            <!-- (there for the whole drag; shown, and which way, by data-dir: set on the element as the place changes) -->
            <span v-if="o.id === rowDrag.lifted.value" class="ob-row__dir" aria-hidden="true">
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
            <!-- (keyed: when a change is refused or cancelled the switch is rebuilt, showing the server's state) -->
            <ToggleSwitch
              :key="`on-${o.id}-${switchKey}`"
              :model-value="o.enabled"
              :disabled="saving.has(o.id)"
              :aria-label="t('outbounds.enabled')"
              v-tooltip.left="o.enabled ? t('outbounds.disable') : t('outbounds.enable')"
              @update:model-value="(v: boolean) => toggleEnabled(o, v)"
            />
            <div class="ob-row__actions">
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
import { useDragSort } from '@/shared/composables/useDragSort'
import { computed, nextTick, onMounted, ref } from 'vue'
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
/*
 * Changes go one after the other (a queue): their answers come back in order, so the last one shown is the newest;
 * nothing overlaps on the server. Only the row being changed waits (its switch greys out); the rest of the page stays
 * usable. Drags and keyboard moves wait while anything is on the way (they read the order on screen).
 */
let queue: Promise<void> = Promise.resolve()
const queued = ref(0)
const busy = computed(() => queued.value > 0)
/** Rows with a change waiting or on the way. */
const saving = ref(new Set<number>())
/** Bumped to rebuild the switches when they must show the server's state again (a change refused or cancelled: a
 *  switch keeps its own flipped value otherwise). */
const switchKey = ref(0)
const justChanged = ref<number | null>(null)
let flashTimer = 0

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
  // (a newer change keeps its highlight its full time)
  window.clearTimeout(flashTimer)
  flashTimer = window.setTimeout(() => (justChanged.value = null), 2200)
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

/**
 * Runs a change after the ones before it. On refusal (e.g. "Block can not be last") or an error (it may still have
 * been stored) the list is read again from the server, and the switches show it. `rowId`: the row it changes.
 */
function run(action: () => Promise<OutboundsState>, flashId?: number, done?: string, rowId?: number): Promise<void> {
  queued.value++
  if (rowId) saving.value = new Set(saving.value).add(rowId)
  const job = queue.then(async () => {
    try {
      apply(await action())
      flash(flashId)
      if (done) toast.add({ severity: 'success', summary: done, life: 3000 })
    } catch (err) {
      toast.add({ severity: 'warn', summary: t('outbounds.notChanged'), detail: apiErrorMessage(err), life: 6000 })
      await reloadQuietly()
    } finally {
      queued.value--
      if (rowId) {
        const left = new Set(saving.value)
        left.delete(rowId)
        saving.value = left
      }
    }
  })
  queue = job.catch(() => undefined)
  return job
}

/** The server's list again (after a refused or failed change), the switches rebuilt to show it. */
async function reloadQuietly() {
  try {
    state.value = await outboundsApi.list()
  } catch {
    /* the page keeps what it has */
  }
  switchKey.value++
}

function reorder(ids: number[], flashId?: number) {
  // Show the new order right away; the server's answer replaces it (on refusal its list is read again)
  const now = state.value
  if (now) {
    const byId = new Map(now.outbounds.map((o) => [o.id, o]))
    state.value = { ...now, outbounds: ids.map((id) => byId.get(id)!).filter(Boolean) }
  }
  return run(() => outboundsApi.reorder(ids), flashId)
}

function move(o: Outbound, delta: number) {
  const ids = rows.value.map((r) => r.id)
  const from = ids.indexOf(o.id)
  const to = from + delta
  if (to < 0 || to >= ids.length) return
  ids.splice(from, 1)
  ids.splice(to, 0, o.id)
  void reorder(ids, o.id)
  // the row moved in the page (taken out and put back): the browser lost the focus on its handle
  void nextTick(() => document.querySelector<HTMLElement>(`.ob-row[data-ob-id="${o.id}"] .ob-row__handle`)?.focus({ preventScroll: true }))
}

/*
 * Reordering by dragging the handle (shared/composables/useDragSort, as domains and users do): the row follows the
 * pointer straight on its element (nothing renders while it moves; the list is a TransitionGroup, which
 * measures every row on each render), the rows it passes slide out of its way, its number shows the place it will take
 * and an arrow which way it goes (set on the elements as the place changes). On release it glides into that place and
 * the new order is saved; Escape puts it back. The buzz or the clicks come with it.
 */
const rowDrag = useDragSort({
  item: (id) => document.querySelector<HTMLElement>(`.ob-row[data-ob-id="${id}"]`),
  onPlace: showPlace,
  onDrop: (ids, from, to) => {
    const id = ids[from] as number
    const next = (ids as number[]).filter((x) => x !== id)
    next.splice(to, 0, id)
    void reorder(next, id)
    return true
  },
})

/** The number row i shows while the dragged one (at `from`) would take place `to`. */
function numberAt(i: number, from: number, to: number): number {
  if (i === from) return to + 1
  if (from < to && i > from && i <= to) return i
  if (to < from && i >= to && i < from) return i + 2
  return i + 1
}
/** While a row is dragged the list does not render: the numbers and the arrow are set on the elements (`to === from`:
 *  as they were, at the end). */
function showPlace(from: number, to: number, els: HTMLElement[]) {
  els.forEach((el, i) => {
    const n = el.querySelector<HTMLElement>('.ob-row__n')
    if (n) n.textContent = String(numberAt(i, from, to))
  })
  const dir = els[from]?.querySelector<HTMLElement>('.ob-row__dir')
  if (dir) {
    if (to === from) delete dir.dataset.dir
    else dir.dataset.dir = to < from ? 'up' : 'down'
  }
}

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
  // the dialog saved beside the queue: once what was queued is done, the server's list (an older answer may have come)
  if (busy.value) void queue.then(() => reloadQuietly())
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
  // a switch flipped on for WARP goes back off
  switchKey.value++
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
  const go = () => void run(() => outboundsApi.update(o.id, { enabled, accept_warp_tos: enabled && o.mode === 'warp' ? true : undefined }), o.id, undefined, o.id)
  if (enabled && warpNeedsAcceptance(o)) requireWarpTerms(go)
  else go()
}

function makeDefault(o: Outbound) {
  const go = () => void run(() => outboundsApi.makeDefault(o.id, o.mode === 'warp'), o.id, t('outbounds.nowDefault', { name: o.name }), o.id)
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
    accept: () => run(() => outboundsApi.reset(o.id), o.id, t('outbounds.resetDone', { name: o.name }), o.id),
  })
}

function confirmDelete(o: Outbound) {
  dangerConfirm({
    header: t('outbounds.deleteTitle', { name: o.name }),
    message: o.is_default ? t('outbounds.deleteMessageDefault') : t('outbounds.deleteMessage'),
    acceptLabel: t('common.delete'),
    accept: () => run(() => outboundsApi.remove(o.id), undefined, t('outbounds.deleted', { name: o.name }), o.id),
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
  /* Follows the page's direction: in RTL the handle, number and accent are on the right (where a row starts), the
     switch and actions on the left. Every side here is logical (inline-start/end), and the drag only moves rows up and
     down. */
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
    translate 0.22s cubic-bezier(0.2, 0.8, 0.2, 1),
    border-color 0.2s ease;
}
.ob-list--dragging .ob-row--lifted {
  /* lifted above the others, on its own layer while it moves; it glides into its place on release */
  z-index: 2;
  cursor: grabbing;
  will-change: translate;
  box-shadow:
    0 18px 40px -14px color-mix(in srgb, var(--ob-color) 45%, rgba(0, 0, 0, 0.35)),
    0 0 0 2px color-mix(in srgb, var(--ob-color) 55%, transparent);
}
/* under the pointer: it follows it exactly (no slide) */
.ob-list--dragging .ob-row--held {
  transition: box-shadow 0.2s ease;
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
/* (the keyboard moves a row with the arrow keys on its handle) */
.ob-row__handle:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 1px;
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
  overflow: clip visible; /* cut sideways only, not the tails of Persian letters */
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
/* the arrow points down to the start side: mirrored in RTL */
html[dir='rtl'] .ob-row__everything .pi-arrow-down-right {
  transform: scaleX(-1);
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
  /* Phones: the handle is dragged with a finger (the same smooth drag) */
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
  .ob-list--dragging .ob-row {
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

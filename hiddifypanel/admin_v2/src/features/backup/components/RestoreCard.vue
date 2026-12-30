<script setup lang="ts">
/**
 * Restore: drop (or pick) a backup file, or take one of the server's backups (`source`), see what it holds,
 * choose the parts, then restore. The restore runs on the server, then the panel's reinstall (the Apply page's) starts and
 * its live log is shown here.
 */
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import RadioButton from 'primevue/radiobutton'
import Skeleton from 'primevue/skeleton'
import ToggleSwitch from 'primevue/toggleswitch'
import { apiErrorMessage } from '@/core/api/client'
import LogTile from '@/features/apply/components/LogTile.vue'
import BackupGlyph from '@/features/backup/components/BackupGlyph.vue'
import CountTile from '@/features/backup/components/CountTile.vue'
import { COUNT_LOOK, countsOf, type CountKey } from '@/features/backup/parts'
import RunPanel from '@/features/apply/components/RunPanel.vue'
import type { StartedRun } from '@/features/apply/api'
import { useDangerConfirm } from '@/shared/composables/useDangerConfirm'
import { backupApi, formatSize, type BackupSummary, type RestoreOptions, type RestoreSource } from '@/features/backup/api'

const source = defineModel<RestoreSource | null>('source', { required: true })
const { t } = useI18n()
const dangerConfirm = useDangerConfirm()

const fileInput = ref<HTMLInputElement | null>(null)
const dragging = ref(false)
const reading = ref(false)
const summary = ref<BackupSummary | null>(null)
const error = ref<string | null>(null)
const busy = ref(false)
const started = ref<StartedRun | null>(null)
const runOpen = ref(false)
const options = ref<RestoreOptions>({ settings: true, users: true, domains: true, nodes: true, replace_owner_admin: false, keep_panel_id: false })

// Each part in an iOS Settings-like tile of its own colour: the same glyph and colour as its count (COUNT_LOOK)
const PARTS = (['settings', 'users', 'domains', 'nodes'] as const).map((key) => ({ key, glyph: COUNT_LOOK[key].glyph, color: COUNT_LOOK[key].color }))
/** The backup has nodes: only then is Nodes offered (a backup of a panel without nodes has nothing to choose). */
const hasNodes = computed(() => (summary.value?.nodes ?? 0) > 0)
const shownParts = computed(() => PARTS.filter((p) => p.key !== 'nodes' || hasNodes.value))
// What only the admin knows is asked after pressing Restore, in one dialog, and has no default:
// - the backup's nodes know their panel by its ID, and this panel has another one (any new install): is the old panel
//   off, i.e. may this one take its ID? (the nodes come only with settings or domains)
// - the backup's owner has another account than this panel's: are they the same person? (the admins come with the users)
const askOpen = ref(false)
const asksPanelId = computed(() => hasNodes.value && !!summary.value?.panel_id_differs && options.value.nodes && (options.value.settings || options.value.domains))
const asksOwner = computed(() => !!summary.value?.owner_differs && options.value.users)
const answers = ref<{ panel: boolean | null; owner: boolean | null }>({ panel: null, owner: null })
const questions = computed(() => [
  ...(asksOwner.value
    ? [{ key: 'owner' as const, title: 'ownerTitle', intro: '', warn: '', choices: [{ value: true, label: 'ownerYes', hint: 'ownerYesHint', more: options.value.settings ? 'ownerYesLink' : '' }, { value: false, label: 'ownerNo', hint: 'ownerNoHint', more: '' }] }]
    : []),
  ...(asksPanelId.value
    ? [{ key: 'panel' as const, title: 'keepPanelIdTitle', intro: 'keepPanelIdIntro', warn: 'keepPanelIdWarn', choices: [{ value: true, label: 'keepPanelIdConfirm', hint: 'keepPanelIdOn', more: '' }, { value: false, label: 'keepPanelIdCancel', hint: 'keepPanelIdOff', more: '' }] }]
    : []),
])
const allAnswered = computed(() => questions.value.every((q) => answers.value[q.key] !== null))
let answered = false
function continueRestore() {
  options.value.keep_panel_id = asksPanelId.value && answers.value.panel === true
  options.value.replace_owner_admin = asksOwner.value && answers.value.owner === true
  answered = true
  askOpen.value = false // the confirm opens once this dialog is gone (both lock the page's scroll)
}

// Nodes is not a part on its own: a node comes back with its share of the parts above (alone it would be empty)
const anyPart = computed(() => options.value.settings || options.value.users || options.value.domains)

const counts = computed(() => {
  const s = summary.value
  return s ? countsOf(s, ['users', 'admins', 'domains', 'custom_proxies', 'nodes', 'settings']) : []
})

/** Will this part be brought back with the options chosen? As the server does it (set_db_from_json, run_restore):
 *  users with Users, domains with Domains, the settings with Settings, the custom proxies with Settings, the
 *  nodes with Nodes (and Settings or Domains); the admins with Users. Those that will not turn gray in the summary. */
function restored(key: CountKey): boolean {
  const o = options.value
  if (key === 'users') return o.users
  if (key === 'domains') return o.domains
  if (key === 'settings') return o.settings
  // the proxies are settings; a node comes with its settings or domains (hiddify.RESTORE_PARTS)
  if (key === 'custom_proxies') return o.settings
  if (key === 'nodes') return o.nodes && (o.settings || o.domains)
  // the admins come with the users (run_restore: set_admins = users)
  if (key === 'admins') return o.users
  return true
}

// The domains row: is there more to the left / right, and the arrows that slide it by most of its width
const domainsEl = ref<HTMLElement | null>(null)
const moreLeft = ref(false)
const moreRight = ref(false)
const leftArrow = ref<HTMLButtonElement | null>(null)
const rightArrow = ref<HTMLButtonElement | null>(null)
function measureDomains() {
  const el = domainsEl.value
  moreLeft.value = !!el && el.scrollLeft > 2
  moreRight.value = !!el && el.scrollLeft + el.clientWidth < el.scrollWidth - 2
  // an arrow that hides at the end while it has the keyboard focus hands it to the other one (else it falls to the
  // page, and the next Tab starts over from the top)
  const focused = document.activeElement
  if (focused === rightArrow.value && !moreRight.value && moreLeft.value) void nextTick(() => leftArrow.value?.focus())
  if (focused === leftArrow.value && !moreLeft.value && moreRight.value) void nextTick(() => rightArrow.value?.focus())
}
function slideDomains(way: 1 | -1) {
  const el = domainsEl.value
  if (el) el.scrollBy({ left: way * Math.max(120, el.clientWidth * 0.75), behavior: 'smooth' })
}
// measured when the row comes (a new summary) and when it is resized (the card, the window)
const domainsResize = typeof ResizeObserver === 'function' ? new ResizeObserver(measureDomains) : null
watch(domainsEl, (el, old) => {
  if (old) domainsResize?.unobserve(old)
  if (el) {
    el.scrollLeft = 0
    domainsResize?.observe(el)
    void nextTick(measureDomains)
  } else moreLeft.value = moreRight.value = false
})
onBeforeUnmount(() => domainsResize?.disconnect())

// A new source: check it with the server. Nodes is on again for each backup (an earlier backup's choice must not
// apply, unseen, to one whose Nodes is not shown; the server also ignores it for a backup without nodes).
let summaryAsk = 0
watch(
  source,
  async (src) => {
    // a later source wins: the answer for an earlier one (still on its way) is dropped, so the card never shows one
    // backup's name with another's counts and warnings
    const asked = ++summaryAsk
    options.value.nodes = true
    options.value.keep_panel_id = false
    options.value.replace_owner_admin = false
    summary.value = null
    error.value = null
    if (!src) {
      reading.value = false
      return
    }
    reading.value = true
    try {
      const got = await backupApi.summary(src)
      if (asked === summaryAsk) summary.value = got
    } catch (err) {
      if (asked === summaryAsk) error.value = apiErrorMessage(err) || t('backup.restore.unreadable')
    } finally {
      if (asked === summaryAsk) reading.value = false
    }
  },
  { immediate: true },
)

async function takeFile(file: File | undefined) {
  if (!file) return
  error.value = null
  if (!/\.json$/i.test(file.name) && file.type !== 'application/json') {
    error.value = t('backup.restore.notJson')
    return
  }
  try {
    const data = JSON.parse(await file.text())
    source.value = { kind: 'upload', name: file.name, size: file.size, data }
  } catch {
    error.value = t('backup.restore.unreadable')
  }
}

function onDrop(e: DragEvent) {
  dragging.value = false
  void takeFile(e.dataTransfer?.files?.[0])
}
function onPick(e: Event) {
  const input = e.target as HTMLInputElement
  void takeFile(input.files?.[0])
  input.value = ''
}

function clear() {
  source.value = null
}

function start() {
  if (!source.value || !anyPart.value) return
  options.value.keep_panel_id = false
  options.value.replace_owner_admin = false
  answers.value = { panel: null, owner: null }
  if (questions.value.length) askOpen.value = true
  else confirmRun()
}

function onAskHidden() {
  if (answered) confirmRun() // closed without an answer: nothing is restored
  answered = false
}

function confirmRun() {
  const parts = shownParts.value.filter((p) => options.value[p.key]).map((p) => t(`backup.restore.part.${p.key}`))
  dangerConfirm({
    header: t('backup.restore.confirmTitle'),
    message: t('backup.restore.confirmMessage', { parts: parts.join(document.documentElement.dir === 'rtl' ? '، ' : ', ') }),
    acceptLabel: t('backup.restore.run'),
    accept: () => void run(),
  })
}

/** The backup is restored: what the card says about it (and its questions) is no longer so. */
function closeRun() {
  runOpen.value = false
  clear()
}

async function run() {
  if (!source.value) return
  busy.value = true
  error.value = null
  try {
    const { token } = await backupApi.prepare(source.value, options.value)
    started.value = await backupApi.run(token)
    runOpen.value = true
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="rc">
    <header class="rc__head">
      <span class="rc__icon"><BackupGlyph name="history" /></span>
      <div>
        <h3 class="rc__title">{{ t('backup.restore.title') }}</h3>
        <p class="rc__sub">{{ t('backup.restore.sub') }}</p>
      </div>
    </header>

    <!-- 1. Choose a backup -->
    <input ref="fileInput" type="file" accept=".json,application/json" hidden @change="onPick" />
    <button
      v-if="!source"
      type="button"
      class="rc__drop"
      :class="{ 'rc__drop--over': dragging }"
      @click="fileInput?.click()"
      @dragover.prevent="dragging = true"
      @dragleave.prevent="dragging = false"
      @drop.prevent="onDrop"
    >
      <span class="rc__drop-icon"><BackupGlyph name="upload" host=".rc__drop" /></span>
      <b>{{ t('backup.restore.drop') }}</b>
      <small>{{ t('backup.restore.dropHint') }}</small>
    </button>

    <!-- 2. What it holds -->
    <div v-else class="rc__file">
      <div class="rc__file-head">
        <LogTile :glyph="source.kind === 'server' ? 'server' : 'file'" :tone="source.kind === 'server' ? 'indigo' : 'blue'" still />
        <div class="rc__file-name">
          <b dir="ltr">{{ source.name }}</b>
          <small>{{ source.kind === 'server' ? t('backup.restore.fromServer') : t('backup.restore.fromFile') }} · {{ formatSize(source.size) }}</small>
        </div>
        <Button text rounded size="small" severity="secondary" :aria-label="t('backup.restore.change')" v-tooltip.top="t('backup.restore.change')" :disabled="busy" @click="clear">
          <template #icon><BackupGlyph name="close" class="p-button-icon" /></template>
        </Button>
      </div>

      <div v-if="reading" class="rc__counts">
        <Skeleton v-for="i in 4" :key="i" height="3.2rem" border-radius="12px" />
      </div>
      <template v-else-if="summary">
        <div class="rc__counts">
          <CountTile v-for="c in counts" :key="c.key" :kind="c.key" :n="c.n" :label="t(`backup.count.${c.key}`)" :off="!restored(c.key)" />
        </div>
        <!-- The domains as chips on one line that scrolls sideways (swipe, trackpad, or the arrows that show when there
             is more that way); the edge fades where there is more -->
        <div v-if="summary.domain_names.length" class="rc__domains" :class="{ 'rc__domains--off': !restored('domains') }" dir="ltr">
          <button v-show="moreLeft" ref="leftArrow" type="button" class="rc__dom-arrow rc__dom-arrow--left" :aria-label="t('backup.restore.domainsLeft')" @click="slideDomains(-1)">
            <BackupGlyph name="chevron" />
          </button>
          <div
            ref="domainsEl"
            class="rc__dom-track"
            :class="{ 'rc__dom-track--left': moreLeft, 'rc__dom-track--right': moreRight }"
            @scroll.passive="measureDomains"
          >
            <span v-for="(d, i) in summary.domain_names" :key="`${i}:${d}`" class="rc__domain"><BackupGlyph name="globe" />{{ d }}</span>
            <span v-if="summary.domain_names_more" class="rc__domain">…</span>
          </div>
          <button v-show="moreRight" ref="rightArrow" type="button" class="rc__dom-arrow rc__dom-arrow--right" :aria-label="t('backup.restore.domainsRight')" @click="slideDomains(1)">
            <BackupGlyph name="chevron" />
          </button>
        </div>
      </template>
    </div>

    <Message v-if="error" severity="error" :closable="false" size="small">{{ error }}</Message>

    <!-- 3. What to restore -->
    <template v-if="summary">
      <div class="rc__parts">
        <label v-for="p in shownParts" :key="p.key" class="rc__part" :class="{ 'rc__part--on': options[p.key] }" :style="{ '--c': p.color }">
          <span class="rc__part-icon"><BackupGlyph :name="p.glyph" host=".rc__part" /></span>
          <span class="rc__part-text">
            <b>{{ t(`backup.restore.part.${p.key}`) }}</b>
            <small>{{ t(`backup.restore.part.${p.key}Hint`) }}</small>
          </span>
          <ToggleSwitch v-model="options[p.key]" :disabled="busy" />
        </label>
      </div>

      <Message v-if="asksPanelId" severity="info" :closable="false" size="small">
        <template #icon><BackupGlyph name="info" host=".p-message" class="p-message-icon" /></template>
        {{ t('backup.restore.otherServerNodes') }}
      </Message>

      <Message v-if="summary.admin_path_changes && options.settings" severity="warn" :closable="false" size="small">
        <template #icon><BackupGlyph name="link" host=".p-message" class="p-message-icon" /></template>
        {{ t('backup.restore.pathChanges') }}
      </Message>
      <Message severity="secondary" :closable="false" size="small">
        <template #icon><BackupGlyph name="info" host=".p-message" class="p-message-icon" /></template>
        {{ t('backup.restore.whatHappens') }}
      </Message>

      <div class="rc__actions">
        <Button :label="t('backup.restore.run')" severity="danger" :loading="busy" :disabled="!anyPart" @click="start">
          <template #icon><BackupGlyph name="replay" class="p-button-icon p-button-icon-left" /></template>
        </Button>
      </div>
    </template>

    <Dialog v-model:visible="askOpen" modal :draggable="false" :header="t('backup.restore.askTitle')" :style="{ width: 'min(36rem, calc(100vw - 1.5rem))' }" @after-hide="onAskHidden">
      <div class="rc__ask">
        <fieldset v-for="q in questions" :key="q.key" class="rc__q" :aria-describedby="q.intro ? `rc-${q.key}-intro` : undefined">
          <legend>{{ t(`backup.restore.${q.title}`) }}</legend>
          <p v-if="q.intro" :id="`rc-${q.key}-intro`">{{ t(`backup.restore.${q.intro}`) }}</p>
          <label v-for="c in q.choices" :key="c.label" class="rc__choice" :class="{ 'rc__choice--on': answers[q.key] === c.value }">
            <RadioButton v-model="answers[q.key]" :name="`rc-${q.key}`" :value="c.value" />
            <span>
              <b>{{ t(`backup.restore.${c.label}`) }}</b>
              <small>{{ t(`backup.restore.${c.hint}`) }}</small>
              <small v-if="c.more">{{ t(`backup.restore.${c.more}`) }}</small>
            </span>
          </label>
          <Message v-if="q.warn && answers[q.key]" severity="warn" :closable="false" size="small">{{ t(`backup.restore.${q.warn}`) }}</Message>
        </fieldset>
      </div>
      <template #footer>
        <Button :label="t('common.cancel')" severity="secondary" text @click="askOpen = false" />
        <Button :label="t('backup.restore.askContinue')" :disabled="!allAnswered" @click="continueRestore" />
      </template>
    </Dialog>

    <Dialog v-model:visible="runOpen" modal :draggable="false" :closable="false" :header="t('backup.restore.running')" :style="{ width: 'min(46rem, calc(100vw - 1.5rem))' }" :breakpoints="{ '640px': '100vw' }">
      <RunPanel v-if="started" :key="started.started" :action="started.action" :file="started.log" :started="started.started" :sources="started" @close="closeRun" />
    </Dialog>
  </section>
</template>

<style scoped>
/* The iOS colours (--bk-fill, --bk-hairline, --bk-green...) come from the Backup page around the card */
.rc {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding: 1.25rem;
  border-radius: 18px;
  background: var(--p-content-background);
  border: 1px solid var(--p-content-border-color);
}
html.app-dark .rc__part:not(.rc__part--on) .rc__part-icon {
  background: #48484a;
}
.rc__head {
  display: flex;
  align-items: center;
  gap: 0.8rem;
}
.rc__icon {
  flex-shrink: 0;
  width: 2.7rem;
  height: 2.7rem;
  border-radius: 13px;
  display: grid;
  place-items: center;
  color: var(--p-amber-600, #d97706);
  background: color-mix(in srgb, var(--p-amber-500, #f59e0b) 15%, transparent);
}
.rc__title {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 700;
}
.rc__sub {
  margin: 0.15rem 0 0;
  font-size: 0.84rem;
  color: var(--p-text-muted-color);
}
/* The drop area takes the card's spare height (the card is as tall as the Make a Backup card beside it) */
.rc__drop {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.35rem;
  padding: 2rem 1rem;
  border-radius: 16px;
  border: 2px dashed var(--p-content-border-color);
  background: transparent;
  color: var(--p-text-color);
  font: inherit;
  cursor: pointer;
  transition:
    border-color 0.15s ease,
    background 0.15s ease;
}
.rc__drop:hover,
.rc__drop--over {
  border-color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 6%, transparent);
}
.rc__drop-icon {
  width: 3.2rem;
  height: 3.2rem;
  border-radius: 50%;
  display: grid;
  place-items: center;
  margin-bottom: 0.3rem;
  font-size: 1.15rem;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 12%, transparent);
}
.rc__drop--over .rc__drop-icon {
  animation: rc-bounce 0.6s ease infinite alternate;
}
.rc__drop small {
  color: var(--p-text-muted-color);
  font-size: 0.8rem;
}
/* The chosen backup: an iOS grouped box */
.rc__file {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 0.85rem;
  border-radius: 16px;
  background: var(--bk-fill-soft);
}
.rc__file-head {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  min-width: 0;
}
.rc__file-name {
  display: flex;
  flex-direction: column;
  min-width: 0;
  flex: 1;
}
.rc__file-name b {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.86rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  text-align: start;
}
.rc__file-name small {
  font-size: 0.76rem;
  color: var(--p-text-muted-color);
}
.rc__counts {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(7.2rem, 1fr));
  gap: 0.45rem;
}
.rc__domains {
  position: relative;
  display: flex;
  align-items: center;
  transition:
    filter 0.3s ease,
    opacity 0.3s ease;
}
.rc__domains--off {
  filter: grayscale(1);
  opacity: 0.45;
}
.rc__dom-track {
  flex: 1;
  min-width: 0;
  display: flex;
  gap: 0.35rem;
  overflow-x: auto;
  overscroll-behavior-x: contain;
  scrollbar-width: none;
  -webkit-overflow-scrolling: touch;
  --fade-l: #000;
  --fade-r: #000;
  -webkit-mask-image: linear-gradient(to right, var(--fade-l), #000 2.2rem, #000 calc(100% - 2.2rem), var(--fade-r));
  mask-image: linear-gradient(to right, var(--fade-l), #000 2.2rem, #000 calc(100% - 2.2rem), var(--fade-r));
}
.rc__dom-track::-webkit-scrollbar {
  display: none;
}
/* the edge fades only where there is more */
.rc__dom-track--left {
  --fade-l: transparent;
}
.rc__dom-track--right {
  --fade-r: transparent;
}
/* the arrows: small frosted circles over the faded edges, in Apple's blue */
.rc__dom-arrow {
  position: absolute;
  top: 50%;
  z-index: 1;
  width: 1.55rem;
  height: 1.55rem;
  margin-top: -0.775rem;
  display: grid;
  place-items: center;
  padding: 0;
  border: 0.5px solid var(--bk-hairline);
  border-radius: 50%;
  font-size: 0.72rem;
  color: var(--bk-blue);
  background: color-mix(in srgb, var(--p-content-background) 85%, transparent);
  -webkit-backdrop-filter: blur(10px);
  backdrop-filter: blur(10px);
  box-shadow: 0 2px 8px -2px rgba(0, 0, 0, 0.18);
  cursor: pointer;
  transition:
    transform 0.12s ease,
    background-color 0.15s ease;
}
.rc__dom-arrow:hover {
  background: var(--p-content-background);
}
.rc__dom-arrow:active {
  transform: scale(0.9);
}
.rc__dom-arrow--left {
  left: -0.2rem;
}
.rc__dom-arrow--right {
  right: -0.2rem;
}
/* the chevron glyph points down: turned to point the way it slides */
.rc__dom-arrow--left .bg {
  transform: rotate(90deg);
}
.rc__dom-arrow--right .bg {
  transform: rotate(-90deg);
}
.rc__domain {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.18rem 0.55rem;
  border-radius: 999px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.72rem;
  color: var(--p-text-muted-color);
  background: var(--bk-fill);
}
.rc__domain .bg {
  font-size: 0.66rem;
  color: #34c759;
}
/* What to restore: one iOS inset group, a coloured tile per row (gray when off), hairlines under the text, the
   system green switch */
.rc__parts {
  display: flex;
  flex-direction: column;
  border-radius: 16px;
  background: var(--bk-fill-soft);
  overflow: hidden;
}
.rc__part {
  --c: var(--p-primary-color);
  position: relative;
  display: flex;
  align-items: center;
  gap: 0.8rem;
  padding: 0.7rem 0.85rem;
  cursor: pointer;
  transition: background-color 0.15s ease;
  --p-toggleswitch-checked-background: var(--bk-green);
  --p-toggleswitch-checked-hover-background: var(--bk-green);
}
.rc__part:hover {
  background: var(--bk-fill-soft);
}
.rc__parts .rc__part + .rc__part::before {
  content: '';
  position: absolute;
  top: 0;
  inset-inline-start: calc(0.85rem + 2.1rem + 0.8rem);
  inset-inline-end: 0;
  height: 1px;
  background: var(--bk-hairline);
  transform: scaleY(0.6);
  transform-origin: top;
}
.rc__part-icon {
  flex-shrink: 0;
  width: 2.1rem;
  height: 2.1rem;
  border-radius: 9px;
  display: grid;
  place-items: center;
  color: #fff;
  background: #c7c7cc;
  transition:
    background-color 0.2s ease,
    box-shadow 0.2s ease;
}
.rc__part--on .rc__part-icon {
  background: linear-gradient(160deg, color-mix(in srgb, var(--c) 80%, #fff), var(--c) 70%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.25),
    0 4px 10px -5px var(--c);
}
.rc__part-text {
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
  flex: 1;
  min-width: 0;
}
.rc__part-text b {
  font-size: 0.9rem;
  font-weight: 600;
  letter-spacing: -0.01em;
}
.rc__part-text small {
  font-size: 0.76rem;
  line-height: 1.35;
  color: var(--p-text-muted-color);
}
.rc__actions {
  display: flex;
  justify-content: flex-end;
}
@keyframes rc-bounce {
  to {
    transform: translateY(-4px);
  }
}
@media (max-width: 640px) {
  .rc {
    padding: 1rem;
  }
  .rc__actions .p-button {
    width: 100%;
  }
}
@media (prefers-reduced-motion: reduce) {
  .rc__drop--over .rc__drop-icon {
    animation: none;
  }
}
.rc__ask {
  display: grid;
  gap: 1.5rem;
  line-height: 1.7;
}
.rc__q {
  display: grid;
  gap: 0.6rem;
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}
.rc__q legend {
  padding: 0;
  margin-bottom: 0.4rem;
  font-weight: 700;
}
.rc__q p {
  margin: 0;
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
}
.rc__choice {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
  padding: 0.75rem 0.9rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 14px;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}
.rc__choice:hover {
  border-color: color-mix(in srgb, var(--p-primary-color) 45%, var(--p-content-border-color));
}
.rc__choice--on {
  border-color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 7%, transparent);
}
.rc__choice > span {
  display: grid;
  gap: 0.15rem;
  min-width: 0;
}
.rc__choice small {
  color: var(--p-text-muted-color);
  font-size: 0.8125rem;
}
</style>

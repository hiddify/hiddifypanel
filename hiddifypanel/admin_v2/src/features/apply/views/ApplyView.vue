<template>
  <div class="ap-page">
    <PageHeader :title="t('apply.title')" :subtitle="t('apply.subtitle')" />

    <div v-if="loading" class="ap-cards-box">
      <!-- one placeholder per card, in the cards' own places -->
      <div class="ap-cards">
        <Skeleton
          v-for="key in CARD_ORDER"
          :key="key"
          :class="[`ap-card--${key}`, { 'ap-card--main': key === 'apply' }]"
          :height="key === 'update' ? '100%' : '11rem'"
          border-radius="18px"
          class="ap-skel"
        />
      </div>
    </div>
    <Message v-else-if="loadError" severity="error" :closable="false">{{ loadError }}</Message>

    <template v-else-if="state">
      <!-- The run in progress (or just finished) -->
      <Transition name="ap-run">
        <RunPanel v-if="run" :key="run.started" class="ap-run" :action="run.action" :file="run.log" :started="run.started" :sources="run" @finished="onFinished" @close="closeRun" />
      </Transition>

      <Message v-if="!run && busyOutside" severity="info" :closable="false" class="ap-busy">
        <span class="ap-busy__row"><i class="pi pi-spin pi-cog" />{{ t('apply.busyOutside') }}<Button :label="t('apply.watch')" size="small" text @click="watchRunning(); showRunPanel()" /></span>
      </Message>

      <!-- Actions -->
      <div class="ap-cards-box">
      <div class="ap-cards">
        <article v-for="a in cards" :key="a.key" class="ap-card" :class="[`ap-card--${a.key}`, { 'ap-card--main': a.key === 'apply', 'ap-card--busy': a.running }]" :style="{ '--ap-color': a.meta.color }">
          <header class="ap-card__head">
            <span class="ap-card__icon"><i :class="a.running ? 'pi pi-spin pi-cog' : a.meta.icon" /></span>
            <div class="ap-card__titles">
              <h3 class="ap-card__title">{{ t(`apply.action.${a.key}.title`) }}</h3>
              <span v-if="a.key === 'apply'" class="ap-card__tag"><i class="pi pi-star-fill" />{{ t('apply.recommended') }}</span>
            </div>
            <span class="ap-card__time" v-tooltip.top="t('apply.takes')"><i class="pi pi-stopwatch" />{{ t('apply.minutes', { n: a.meta.minutes }) }}</span>
          </header>
          <p class="ap-card__desc">{{ t(`apply.action.${a.key}.desc`) }}</p>
          <PanelVersionBox v-if="a.key === 'update'" />
          <p v-if="a.when" class="ap-card__last"><i class="pi" :class="a.last?.finished ? 'pi-check-circle ap-ok' : 'pi-info-circle'" />{{ t('apply.lastRun', { when: a.when }) }}</p>
          <div class="ap-card__btns" :class="{ 'ap-card__btns--pair': a.key === 'update' }">
            <Button
              :label="t(`apply.action.${a.key}.button`)"
              :icon="a.meta.icon"
              :severity="a.meta.danger ? 'danger' : undefined"
              :outlined="a.key !== 'apply'"
              :loading="starting === a.key"
              :disabled="blocked && (!a.meta.confirm || busyAction === a.key || liveRunning.includes(a.key))"
              class="ap-card__btn"
              @click="ask(a.key)"
            />
            <!-- beside Update: is there a newer panel? -->
            <Button
              v-if="a.key === 'update'"
              :label="panelCheck.checking ? t('apply.version.checkingShort') : t('apply.version.checkShort')"
              v-tooltip.top="t('apply.version.check')"
              outlined
              class="ap-card__btn ap-card__btn--check"
              :disabled="panelCheck.checking"
              @click="checkPanelUpdate"
            >
              <template #icon><UpdateGlyph kind="check" :spinning="panelCheck.checking" size="1rem" /></template>
            </Button>
          </div>
        </article>
      </div>
      </div>

      <!-- Tools -->
      <section class="ap-tools">
        <Button :label="t('actions.resetCache')" icon="pi pi-eraser" outlined class="ap-tool ap-tool--cache" :loading="resetting" @click="resetCache" />
        <Button :label="t('actions.ports.title')" icon="pi pi-sitemap" outlined class="ap-tool ap-tool--ports" @click="portsVisible = true" />
        <Button :label="t('wsTest.button')" icon="pi pi-wifi" outlined class="ap-tool ap-tool--live" @click="wsTestVisible = true" />
      </section>

      <!-- Logs: an iOS inset grouped list (Settings-like coloured tiles, hairlines under the text) -->
      <section class="ap-logs">
        <header class="ap-logs__head">
          <span class="ap-logs__icon" aria-hidden="true"><i class="pi pi-align-left" /></span>
          <div class="ap-logs__titles">
            <h3 class="ap-logs__title">{{ t('apply.logs.title') }}</h3>
            <p class="ap-logs__sub">{{ t('apply.logs.sub') }}</p>
          </div>
          <div class="ap-logs__actions">
            <button v-if="files.length" type="button" class="ap-pill ap-pill--danger" :disabled="clearing" @click="clearAll">
              <i :class="clearing ? 'pi pi-spin pi-spinner' : 'pi pi-trash'" /><span>{{ t('apply.logs.clearAll') }}</span>
            </button>
            <button
              type="button"
              class="ap-round"
              :class="{ 'ap-round--busy': refreshing }"
              :aria-label="t('legacy.refresh')"
              v-tooltip.top="t('legacy.refresh')"
              @click="refreshLogs"
            >
              <i class="pi pi-refresh" />
            </button>
          </div>
        </header>
        <!-- How many and how big, at a glance -->
        <p v-if="files.length" class="ap-logs__summary">
          <span class="ap-chip"><i class="pi pi-copy" />{{ files.length }}</span>
          <span class="ap-chip"><i class="pi pi-database" />{{ formatSize(totalSize) }}</span>
        </p>
        <ul class="ap-files">
          <li v-for="{ f, title, part, look } in logRows" :key="f.name" class="ap-file" :class="{ 'ap-file--empty': !f.size }">
            <!-- The tile comes alive on hover / tap (it does not open the log: the name does) -->
            <LogTile class="ap-file__tile" :glyph="look.glyph" :tone="look.tone" :label="title" />
            <button type="button" class="ap-file__main" @click="openLog(f)">
              <span class="ap-file__text" :title="f.name">
                <span class="ap-file__name">
                  <!-- "Hiddify Panel Error" / "Hiddify Panel Output" (word order per language: "خطای Hiddify Panel"): the
                       part of a log pair (name.err.log / name.out.log) is a quieter word of the title, never cut off; it
                       and a count turn red when the log has real errors from the last 24 hours (any log, paired or not) -->
                  <template v-if="part">
                    <span
                      v-for="(seg, si) in namedTitle(part, title)"
                      :key="si"
                      :class="seg.title ? 'ap-file__title' : ['ap-file__part', { 'ap-file__part--bad': f.issues?.recent }]"
                      >{{ seg.text }}</span
                    >
                  </template>
                  <span v-else class="ap-file__title">{{ title }}</span>
                  <span v-if="f.issues?.recent" class="ap-file__count">{{ t('apply.logs.issues.count', { n: f.issues.recent }, f.issues.recent) }}</span>
                </span>
                <small>
                  {{ ago(f.mtime) }}
                  <span class="ap-file__dot">·</span>
                  <span :class="{ 'ap-size--big': f.size >= BIG_LOG }">{{ formatSize(f.size) }}</span>
                </small>
              </span>
            </button>
            <!-- Wide screens: the actions in a row of tinted circles -->
            <div class="ap-file__acts">
              <button type="button" class="ap-act ap-act--blue" :aria-label="t('apply.logs.view')" v-tooltip.top="t('apply.logs.view')" @click="openLog(f)">
                <i class="pi pi-eye" />
              </button>
              <a class="ap-act ap-act--gray" :href="applyApi.downloadUrl(f.name)" download @click="onDownloadLink($event, f)" :aria-label="t('apply.log.download')" v-tooltip.top="t('apply.log.download')">
                <i class="pi pi-download" />
              </a>
              <!-- To my Telegram, through the panel's bot (only when the panel has one) -->
              <span v-if="state?.telegram?.bot" v-tooltip.top="state.telegram.connected ? t('apply.log.telegram') : t('apply.log.telegramConnect')">
                <button
                  type="button"
                  class="ap-act ap-act--tg"
                  :aria-label="t('apply.log.telegram')"
                  :disabled="!state.telegram.connected || sending === f.name"
                  @click="sendToTelegram(f)"
                >
                  <i :class="sending === f.name ? 'pi pi-spin pi-spinner' : 'pi pi-telegram'" />
                </button>
              </span>
            </div>
            <!-- Phones: one ⋯ that opens the actions as a menu, as iOS does -->
            <button type="button" class="ap-act ap-act--more" :aria-label="t('admins.more')" aria-haspopup="menu" @click="openFileMenu($event, f)">
              <i :class="sending === f.name ? 'pi pi-spin pi-spinner' : 'pi pi-ellipsis-h'" />
            </button>
          </li>
          <li v-if="!files.length" class="ap-empty">
            <LogTile glyph="inbox" tone="gray" />{{ t('apply.logs.empty') }}
          </li>
        </ul>
        <Menu ref="fileMenu" :model="fileMenuItems" popup class="ap-menu" />
      </section>
    </template>

    <LogViewerDialog v-model:visible="logVisible" :file="logFile" @cleared="refresh(true)" />
    <PublicPortsDialog v-model:visible="portsVisible" />
    <ActionConfirmDialog v-model:action="confirming" :busy="busyAction" @confirm="(key) => void start(key)" />
    <WsTestDialog v-model:visible="wsTestVisible" />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onActivated, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Skeleton from 'primevue/skeleton'
import Menu from 'primevue/menu'
import type { MenuItem } from 'primevue/menuitem'
import PageHeader from '@/shared/components/PageHeader.vue'
import { useDangerConfirm } from '@/shared/composables/useDangerConfirm'
import { apiErrorMessage, getHttp } from '@/core/api/client'
import LogViewerDialog from '@/features/apply/components/LogViewerDialog.vue'
import LogTile from '@/features/apply/components/LogTile.vue'
import RunPanel from '@/features/apply/components/RunPanel.vue'
import PublicPortsDialog from '@/features/actions/components/PublicPortsDialog.vue'
import ActionConfirmDialog from '@/features/apply/components/ActionConfirmDialog.vue'
import WsTestDialog from '@/features/apply/components/WsTestDialog.vue'
import PanelVersionBox from '@/features/apply/components/PanelVersionBox.vue'
import UpdateGlyph from '@/shared/components/UpdateGlyph.vue'
import { checkPanelUpdate, panelCheck } from '@/shared/composables/usePanelUpdate'
import { liveWatch, type Subscription } from '@/core/live/live'
import { inIosApp, saveUrl } from '@/shared/utils/save-file'
import { ACTIONS, ACTION_LOG, ACTION_META, applyApi, logLabel, logLook, logTitle, formatSize, preferredAdminRedirect, type ApplyAction, type ApplyState, type LogFile, type StartedRun } from '@/features/apply/api'

const { t, locale } = useI18n()
const toast = useToast()
const route = useRoute()
const router = useRouter()
const dangerConfirm = useDangerConfirm()

const state = ref<ApplyState | null>(null)
const loading = ref(true)
const loadError = ref<string | null>(null)
const run = ref<StartedRun | null>(null)
const starting = ref<ApplyAction | null>(null)
const resetting = ref(false)
const portsVisible = ref(false)
const logVisible = ref(false)
const logFile = ref<LogFile | null>(null)
const wsTestVisible = ref(false)
let feed: Subscription | null = null
/** The latest state (live channel or refresh); while a run is shown it waits, and is shown when the run panel closes. */
let latest: ApplyState | null = null

const files = computed(() => state.value?.files ?? [])
const busyOutside = computed(() => !!state.value?.running.length)
/** The cards in page order, Update last (also its keyboard / screen reader order); on desktop the grid puts it in its
 *  own last column beside the two rows (see .ap-cards). */
const CARD_ORDER: ApplyAction[] = [...ACTIONS.filter((key) => key !== 'update'), 'update']
const cards = computed(() =>
  CARD_ORDER.map((key) => {
    const last = state.value?.last[key]
    return { key, meta: ACTION_META[key], last, when: last ? ago(last.mtime) : '', running: liveRunning.value.includes(key) }
  }),
)

/** What runs on the server, live: kept up to date also while a run panel holds `state` back (see `latest`). */
const liveRunning = ref<ApplyAction[]>([])
/** Live deliveries so far: an HTTP snapshot that was asked for before the latest one must not overwrite it. */
let liveSeq = 0
/** The server has reported this page's run as running: from then on, its saying nothing runs means the run is over,
 *  even when the run panel never hears the end (an update that restarts the panel, a stalled log). */
const ownSeen = ref(false)
const runDone = ref(false)
/** How long the server must keep not reporting this page's run before it counts as over: one answer can miss a running
 *  action (systemctl answering slowly under a heavy install), and that blip must not turn the cards and the alert on. */
const OWN_GONE_MS = 15_000
const ownGone = ref(false)
let goneTimer = 0
watch([liveRunning, run, ownSeen], () => {
  const key = run.value?.action
  const missing = !!key && ownSeen.value && !liveRunning.value.includes(key)
  if (!missing) {
    window.clearTimeout(goneTimer)
    goneTimer = 0
    ownGone.value = false
  } else if (!goneTimer && !ownGone.value) {
    goneTimer = window.setTimeout(() => {
      goneTimer = 0
      ownGone.value = true
    }, OWN_GONE_MS)
  }
})
onBeforeUnmount(() => window.clearTimeout(goneTimer))
const ownBusy = computed<ApplyAction | null>(() => (run.value && !runDone.value && (!ownSeen.value || !ownGone.value) ? run.value.action : null))
/** The action running now (this page's, or one started elsewhere: another admin, the console, cron), live: the alert
 *  keeps its yes off and says why while it runs, and turns it on by itself when it ends. */
const busyAction = computed<ApplyAction | null>(() => starting.value ?? ownBusy.value ?? liveRunning.value[0] ?? null)
/** Only one action at a time. */
const blocked = computed(() => !!busyAction.value)

function ago(seconds: number): string {
  const diff = seconds - Date.now() / 1000
  const rtf = new Intl.RelativeTimeFormat(locale.value, { numeric: 'auto' })
  const units: [Intl.RelativeTimeFormatUnit, number][] = [
    ['year', 31536000],
    ['month', 2592000],
    ['week', 604800],
    ['day', 86400],
    ['hour', 3600],
    ['minute', 60],
  ]
  const [unit, size] = units.find(([, s]) => Math.abs(diff) >= s) ?? ['minute', 60]
  return rtf.format(Math.round(diff / size), unit)
}

async function refresh(quiet = false) {
  try {
    const seq = liveSeq
    const fresh = await applyApi.state()
    // A live push that came while this was on its way is newer: keep it, for what runs and for the whole state (the
    // live channel does not send the same state twice, so a stale one shown here would stay)
    if (seq === liveSeq || !latest) {
      latest = fresh
      liveRunning.value = fresh.running
    }
    state.value = latest
    loadError.value = null
  } catch (err) {
    if (!quiet) loadError.value = apiErrorMessage(err) || t('common.loadFailed')
  } finally {
    loading.value = false
  }
}

/** The heavy action waiting for a yes (its iOS-style alert is open). */
const confirming = ref<ApplyAction | null>(null)
function ask(key: ApplyAction) {
  if (!ACTION_META[key].confirm) return void start(key)
  confirming.value = key
}

/** Jump to the absolute top of the page so the run panel (under the title) is on screen after a click far down. */
/** The glide to the top under way, if any: showRunPanel runs twice when an action starts (the click, then the
 *  running-action check); a second call joins the glide instead of starting a rival one. */
let gliding = false
function showRunPanel() {
  if (gliding) return
  void nextTick(() => {
    // The page's scroller: the window, or a layout ancestor that scrolls itself
    let box: HTMLElement | null = null
    for (let el = document.querySelector('.ap-page')?.parentElement; el; el = el.parentElement) {
      if (!(el instanceof HTMLElement)) continue
      const oy = getComputedStyle(el).overflowY
      if ((oy === 'auto' || oy === 'scroll') && el.scrollTop) box = el
    }
    const read = () => (box ? box.scrollTop : window.scrollY)
    const write = (y: number) => (box ? (box.scrollTop = y) : window.scrollTo(0, y))
    if (read() <= 0) return
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return void write(0)
    gliding = true
    // A glide of our own, frame by frame: the browser's smooth scroll stopped short while the run panel appeared
    // above (the page moved under it). Each frame sets where the page should be, so it always ends at the top.
    const ease = (x: number) => 1 - Math.pow(1 - x, 3)
    // where it starts is read in the first frame, once the run panel above is laid out
    let from = 0
    let duration = 0
    // the glide's own clock: a frame moves it at most 20ms on, so a slow frame (the run panel being built) pauses
    // the glide for a moment instead of making it leap
    let clock = 0
    let last = 0
    const step = (now: number) => {
      if (!last) {
        from = read()
        duration = Math.min(700, 300 + from * 0.25)
      } else clock += Math.min(now - last, 20)
      last = now
      const p = duration ? Math.min(1, clock / duration) : 1
      write(Math.round(from * (1 - ease(p))))
      if (p < 1) return void requestAnimationFrame(step)
      gliding = false
    }
    requestAnimationFrame(step)
  })
}

/** A running action the admin closed: not opened again by itself until another one runs. */
let closedRunning = ''
function closeRun() {
  // Domain changed under the run: leave this origin for a new admin link (same as ApplyRunDialog).
  if (runDone.value) {
    const links = run.value?.admin_links?.length ? run.value.admin_links : state.value?.admin_links
    const next = links?.length ? preferredAdminRedirect(links) : null
    if (next) {
      window.location.assign(next)
      return
    }
  }
  // what runs now (live): `state` is still the snapshot the run panel held back
  closedRunning = liveRunning.value.join(',')
  run.value = null
}

/** Something runs (started here before, elsewhere, or by cron) and no panel shows it: open it. */
function openRunning() {
  const key = (state.value?.running ?? []).join(',')
  if (run.value || !key || key === closedRunning) return
  watchRunning()
  showRunPanel()
}

async function start(key: ApplyAction) {
  starting.value = key
  try {
    const seq = liveSeq
    run.value = await applyApi.start(key)
    runDone.value = false
    state.value = run.value
    // (a live push that came while the start was on its way is newer: keep it)
    if (seq === liveSeq) liveRunning.value = run.value.running
    ownSeen.value = run.value.running.includes(key) || liveRunning.value.includes(key)
    closedRunning = ''
    showRunPanel()
  } catch (err) {
    toast.add({ severity: 'warn', summary: t('apply.notStarted'), detail: apiErrorMessage(err), life: 7000 })
  } finally {
    starting.value = null
  }
}

/** Something started outside this page (console, cron): follow its log. */
function watchRunning() {
  const key = state.value?.running[0]
  if (!key) return
  run.value = { ...(state.value as ApplyState), action: key, log: ACTION_LOG[key], started: 0 }
  runDone.value = false
  ownSeen.value = true
}

async function onFinished() {
  runDone.value = true
  await refresh(true)
  // Keep the run panel's links in sync with the refreshed state (new domains after install).
  if (run.value && state.value) {
    run.value = { ...run.value, admin_links: state.value.admin_links, domains: state.value.domains, api_bases: state.value.api_bases }
  }
}

const clearing = ref(false)
function clearAll() {
  dangerConfirm({
    header: t('apply.logs.clearAll'),
    message: t('apply.logs.clearAllConfirm'),
    acceptLabel: t('apply.logs.clearAll'),
    accept: async () => {
      clearing.value = true
      try {
        const out = await applyApi.clearAll()
        const kept = out.skipped.length ? ` · ${t('apply.logs.clearSkipped', { n: out.skipped.length })}` : ''
        toast.add({ severity: out.failed.length ? 'warn' : 'success', summary: out.failed.length ? t('apply.logs.clearFailed') : t('apply.logs.clearedAll'), detail: (out.failed.map(label).join(', ') + kept).replace(/^ · /, '') || undefined, life: 4000 })
        await refresh(true)
      } catch (err) {
        toast.add({ severity: 'error', summary: t('apply.logs.clearFailed'), detail: apiErrorMessage(err), life: 5000 })
      } finally {
        clearing.value = false
      }
    },
  })
}

/** A log's readable name for a message (WARP (Errors)), not its file name. */
const label = (name: string) => logLabel(name, (part, title) => t(`apply.logs.label.${part}`, { title }))
/** A paired log's title in the language's order ("Hiddify Panel Error", "خطای Hiddify Panel"): the name and the part
 *  word as separate pieces, so the word can be styled (and never cut off). */
function namedTitle(part: 'err' | 'out', title: string): { text: string; title: boolean }[] {
  const MARK = '\u0001'
  const [before = '', after = ''] = t(`apply.logs.named.${part}`, { title: MARK }).split(MARK)
  return [
    { text: before.trim(), title: false },
    { text: title, title: true },
    { text: after.trim(), title: false },
  ].filter((s) => s.text)
}

const sending = ref<string | null>(null)
async function sendToTelegram(f: LogFile) {
  sending.value = f.name
  try {
    await applyApi.sendToTelegram(f.name)
    toast.add({ severity: 'success', summary: t('apply.log.telegramSent', { name: label(f.name) }), life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: t('apply.log.telegramFailed'), detail: apiErrorMessage(err), life: 6000 })
  } finally {
    sending.value = null
  }
}

function openLog(f: LogFile) {
  logFile.value = f
  logVisible.value = true
}

/** A log this big gets its size in orange: worth a look (or a clear). */
const BIG_LOG = 10 * 1024 * 1024
const totalSize = computed(() => files.value.reduce((sum, f) => sum + (f.size || 0), 0))
/** Each log with its readable name and its tile, worked out once per list (not several times per row and render). */
const logRows = computed(() => files.value.map((f) => ({ f, ...logTitle(f.name), look: logLook(f) })))

const refreshing = ref(false)
async function refreshLogs() {
  refreshing.value = true
  try {
    await refresh()
  } finally {
    refreshing.value = false
  }
}

/** Phones: the actions of one log in a menu. */
const fileMenu = ref<InstanceType<typeof Menu> | null>(null)
const menuFile = ref<LogFile | null>(null)
const fileMenuItems = computed<MenuItem[]>(() => {
  const f = menuFile.value
  if (!f) return []
  const tg = state.value?.telegram
  return [
    { label: t('apply.logs.view'), icon: 'pi pi-eye', command: () => openLog(f) },
    { label: t('apply.log.download'), icon: 'pi pi-download', command: () => download(f) },
    ...(tg?.bot
      ? [{ label: tg.connected ? t('apply.log.telegram') : t('apply.log.telegramConnect'), icon: 'pi pi-telegram', disabled: !tg.connected || sending.value === f.name, command: () => sendToTelegram(f) }]
      : []),
  ]
})
async function openFileMenu(event: Event, f: LogFile) {
  const target = event.currentTarget as HTMLElement
  if (menuFile.value === f) return fileMenu.value?.toggle(event, target)
  // Another row's ⋯ while the menu is open: close it and open it again, so it is placed at this row (a hide and a show
  // in the same tick would leave it at the old row, with this row's actions)
  fileMenu.value?.hide()
  menuFile.value = f
  await nextTick()
  fileMenu.value?.show(event, target)
}
/** The link downloads by itself, except in the app installed on an iPhone: there it goes to the share sheet (a plain
 *  download gets stuck in iOS's preview). */
function onDownloadLink(e: MouseEvent, f: LogFile) {
  if (!inIosApp()) return
  e.preventDefault()
  void download(f)
}
async function download(f: LogFile) {
  // The file did not come: say so (a plain download would leave the user stuck in iOS's preview)
  if ((await saveUrl(applyApi.downloadUrl(f.name), f.name, label(f.name))) === 'failed') toast.add({ severity: 'error', summary: t('common.loadFailed'), detail: label(f.name), life: 5000 })
}

async function resetCache() {
  resetting.value = true
  try {
    await getHttp().post('reset-cache/')
    toast.add({ severity: 'success', summary: t('actions.resetCacheDone'), life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: t('actions.resetCacheFailed'), detail: apiErrorMessage(err), life: 5000 })
  } finally {
    resetting.value = false
  }
}

watch(run, (shown) => {
  if (!shown && latest) state.value = latest
})

onMounted(async () => {
  // What runs and the logs: pushed when it changes (at once when an action starts).
  feed = liveWatch<ApplyState>('apply/', {
    intervalMs: 10_000,
    tags: ['apply'],
    onData: (next) => {
      latest = next
      liveSeq++
      liveRunning.value = next.running
      if (run.value && next.running.includes(run.value.action)) ownSeen.value = true
      if (!run.value) {
        state.value = next
        openRunning() // started meanwhile (another tab, the console, cron)
      }
      if (!next.running.length) closedRunning = '' // over: the next run opens again
    },
  })
  await refresh()
  openRunning()
  // Sent here by "Apply" notices elsewhere: ?run=apply asks for it right away.
  const wanted = String(route.query.run ?? '') as ApplyAction
  // A heavy action asked for while another runs still opens its alert, which says why it waits (not for itself, though)
  if (ACTIONS.includes(wanted) && (ACTION_META[wanted].confirm ? busyAction.value !== wanted : !blocked.value)) {
    void router.replace({ query: {} })
    ask(wanted)
  }
})
// The page is kept alive between visits: coming back while something runs opens it too.
onActivated(() => {
  if (state.value) openRunning()
})
onBeforeUnmount(() => feed?.stop())
</script>

<style scoped>
.ap-run {
  margin-bottom: 1.25rem;
}
.ap-busy {
  margin-bottom: 1rem;
}
.ap-busy__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.6rem;
}
/* The action cards. Update is about as tall as two rows of the others (its version box), so on desktop it takes the
   last column beside both rows (placed there: it is last in the page, and in the keyboard order), and the cards of a
   row are as tall as each other. The columns follow the width the cards have (the side menu takes some), in rem so a
   larger font gets fewer columns, as before (cards at least 20rem):
   - 4 columns: Apply (2), Reinstall | Restart, Check Status (2) | Update, both rows
   - 3 columns: Apply, Reinstall | Restart, Check Status | Update, both rows
   - 2 columns and 1: in page order, Update last across the row
   Without container queries (old browsers): as many 20rem columns as fit, in page order. */
/* the Update placeholder fills its place beside the two rows; alone on a row it keeps a card's height */
.ap-skel.ap-card--update {
  min-height: 11rem;
}
.ap-cards-box {
  container-type: inline-size;
  margin-bottom: 1rem;
}
.ap-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(20rem, 100%), 1fr));
  gap: 1rem;
}
@container (min-width: 41rem) {
  .ap-cards {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .ap-cards .ap-card--update {
    grid-column: 1 / -1;
  }
}
@container (min-width: 62rem) {
  .ap-cards {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .ap-cards .ap-card--update {
    grid-column: 3;
    grid-row: 1 / span 2;
  }
}
@container (min-width: 83rem) {
  .ap-cards {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
  .ap-cards .ap-card--main,
  .ap-cards .ap-card--status {
    grid-column: span 2;
  }
  .ap-cards .ap-card--update {
    grid-column: 4;
  }
}
.ap-card {
  display: flex;
  flex-direction: column;
  gap: 0.7rem;
  padding: 1.1rem 1.2rem;
  border-radius: 18px;
  background: var(--p-content-background);
  border: 1px solid var(--p-content-border-color);
  border-top: 3px solid var(--ap-color);
  animation: ap-in 0.4s ease both;
  transition:
    box-shadow 0.2s ease,
    transform 0.2s ease;
}
.ap-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.07);
}
.ap-card--main {
  background: linear-gradient(135deg, color-mix(in srgb, var(--ap-color) 9%, transparent), transparent 70%), var(--p-content-background);
}
.ap-card__head {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}
.ap-card__icon {
  flex-shrink: 0;
  width: 2.6rem;
  height: 2.6rem;
  border-radius: 13px;
  display: grid;
  place-items: center;
  color: var(--ap-color);
  background: color-mix(in srgb, var(--ap-color) 14%, transparent);
}
.ap-card__titles {
  flex: 1;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.2rem 0.5rem;
  min-width: 0;
}
.ap-card__title {
  margin: 0;
  font-size: 1.02rem;
  font-weight: 700;
}
.ap-card__tag {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  padding: 0 0.5rem;
  border-radius: 999px;
  font-size: 0.68rem;
  font-weight: 700;
  color: var(--ap-color);
  background: color-mix(in srgb, var(--ap-color) 13%, transparent);
}
.ap-card__tag i {
  font-size: 0.6rem;
}
.ap-card__time {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  font-size: 0.74rem;
  color: var(--p-text-muted-color);
  white-space: nowrap;
}
.ap-card__desc {
  margin: 0;
  flex: 1;
  font-size: 0.86rem;
  line-height: 1.5;
  color: var(--p-text-muted-color);
}
/* Update: the room left (it is as tall as the two rows beside it) goes above its last run and buttons, so they sit
   at the bottom in line with the cards beside it, not under its description */
.ap-card--update .ap-card__desc {
  flex: none;
}
.ap-card--update .ap-card__last,
.ap-card--update .ap-card__btns {
  margin-top: auto;
}
/* with a last run: the room goes above it, and it stays right above the buttons */
.ap-card--update .ap-card__last ~ .ap-card__btns {
  margin-top: 0;
}
.ap-card__last {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  margin: 0;
  font-size: 0.76rem;
  color: var(--p-text-muted-color);
}
.ap-ok {
  color: var(--p-green-500, #22c55e);
}
.ap-card__btns {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
}
/* Update and Check side by side, half each, on every screen */
.ap-card__btns--pair {
  flex-wrap: nowrap;
}
.ap-card__btns--pair > .ap-card__btn {
  flex: 1 1 0;
  min-width: 0;
  white-space: nowrap;
}
.ap-card__btn--check {
  gap: 0.45rem;
  color: var(--p-primary-color);
  border-color: color-mix(in srgb, var(--p-primary-color) 35%, transparent);
}
.ap-card__btn {
  align-self: flex-start;
}
.ap-tools {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
  margin-bottom: 1.5rem;
}
/* The tools: one color each, none of the action cards' (primary, orange, violet, red, green) */
.ap-tool {
  --tool: var(--p-teal-600, #0d9488);
  padding: 0.6rem 1.1rem;
  border-radius: 12px;
  font-weight: 600;
  color: var(--tool);
  border-color: color-mix(in srgb, var(--tool) 45%, transparent);
  background: color-mix(in srgb, var(--tool) 10%, transparent);
}
.ap-tool:not(:disabled):hover {
  color: var(--tool);
  border-color: var(--tool);
  background: color-mix(in srgb, var(--tool) 18%, transparent);
}
.ap-tool--ports {
  --tool: var(--p-pink-500, #ec4899);
}
.ap-tool--live {
  --tool: var(--p-yellow-600, #ca8a04);
}
/* Logs: an iOS inset grouped list. System colours (light / dark), Settings-like tiles, hairlines under the text. */
.ap-logs {
  --ap-fill: rgba(120, 120, 128, 0.12);
  --ap-fill-soft: rgba(120, 120, 128, 0.07);
  --ap-hairline: rgba(60, 60, 67, 0.14);
  --ap-tint: #007aff;
  --ap-red: #ff3b30;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 1.15rem 1.15rem 1rem;
  border-radius: 22px;
  background: var(--p-content-background);
  border: 1px solid color-mix(in srgb, var(--p-content-border-color) 70%, transparent);
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.04),
    0 10px 28px -16px rgba(15, 23, 42, 0.18);
}
html.app-dark .ap-logs {
  --ap-fill: rgba(118, 118, 128, 0.24);
  --ap-fill-soft: rgba(118, 118, 128, 0.12);
  --ap-hairline: rgba(84, 84, 88, 0.5);
  --ap-tint: #0a84ff;
  --ap-red: #ff453a;
  box-shadow: 0 10px 28px -16px rgba(0, 0, 0, 0.6);
}
.ap-logs__head {
  display: flex;
  align-items: center;
  gap: 0.85rem;
}
/* Like the Console app's icon: a dark tile, a green glyph */
.ap-logs__icon {
  flex-shrink: 0;
  width: 2.75rem;
  height: 2.75rem;
  border-radius: 13px;
  display: grid;
  place-items: center;
  font-size: 1.05rem;
  color: #32d74b;
  background: linear-gradient(160deg, #48484a, #1c1c1e 70%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.14),
    0 6px 14px -6px rgba(0, 0, 0, 0.45);
}
.ap-logs__titles {
  flex: 1;
  min-width: 0;
}
.ap-logs__title {
  margin: 0;
  font-size: 1.3rem;
  font-weight: 700;
  letter-spacing: -0.022em;
  line-height: 1.2;
}
.ap-logs__sub {
  margin: 0.15rem 0 0;
  font-size: 0.82rem;
  line-height: 1.35;
  color: var(--p-text-muted-color);
}
.ap-logs__actions {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  flex-shrink: 0;
}
.ap-pill,
.ap-round,
.ap-act {
  border: 0;
  font: inherit;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition:
    transform 0.12s ease,
    background-color 0.15s ease,
    opacity 0.15s ease;
}
.ap-pill:active:not(:disabled),
.ap-round:active,
.ap-act:active:not(:disabled) {
  transform: scale(0.92);
}
.ap-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.38rem;
  height: 2rem;
  padding: 0 0.85rem;
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 600;
  white-space: nowrap;
}
.ap-pill i {
  font-size: 0.78rem;
}
.ap-pill--danger {
  color: var(--ap-red);
  background: color-mix(in srgb, var(--ap-red) 12%, transparent);
}
.ap-pill--danger:hover:not(:disabled) {
  background: color-mix(in srgb, var(--ap-red) 18%, transparent);
}
.ap-pill:disabled {
  opacity: 0.6;
  cursor: default;
}
.ap-round {
  width: 2rem;
  height: 2rem;
  border-radius: 50%;
  display: grid;
  place-items: center;
  color: var(--p-text-muted-color);
  background: var(--ap-fill);
}
.ap-round:hover {
  color: var(--p-text-color);
}
.ap-round i {
  font-size: 0.85rem;
}
.ap-round--busy i {
  animation: ap-spin 0.8s linear infinite;
}
@keyframes ap-spin {
  to {
    transform: rotate(360deg);
  }
}
.ap-logs__summary {
  display: flex;
  gap: 0.4rem;
  margin: -0.15rem 0 0;
}
.ap-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
  padding: 0.2rem 0.62rem;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--p-text-muted-color);
  background: var(--ap-fill-soft);
}
.ap-chip i {
  font-size: 0.7rem;
}
/* The list: one rounded group; on wide screens two columns of it, filled down the first column, then the
   next, so the newest logs read top to bottom from the start (a grid would fill row by row, zig-zagging) */
.ap-files {
  columns: 2 22rem;
  column-gap: 0;
  margin: 0;
  padding: 0.2rem 0;
  list-style: none;
  border-radius: 16px;
  background: var(--ap-fill-soft);
  overflow: hidden;
}
.ap-file {
  position: relative;
  break-inside: avoid;
  display: flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0 0.55rem 0 0.8rem;
  transition: background-color 0.15s ease;
}
.ap-file:hover,
.ap-file:has(.ap-file__main:active) {
  background: var(--ap-fill-soft);
}
/* iOS separators: under the text only, not under the tile */
.ap-file::after {
  content: '';
  position: absolute;
  bottom: 0;
  inset-inline-start: calc(0.8rem + 30px + 0.8rem);
  inset-inline-end: 0;
  height: 1px;
  background: var(--ap-hairline);
  transform: scaleY(0.6);
  transform-origin: bottom;
}
.ap-file:last-child::after {
  display: none;
}
.ap-file__tile {
  margin-inline-end: 0.45rem;
}
.ap-file__main {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 0.8rem;
  min-width: 0;
  padding: 0.62rem 0;
  border: 0;
  background: transparent;
  color: var(--p-text-color);
  font: inherit;
  text-align: start;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}
.ap-file--empty .ap-file__main,
.ap-file--empty .ap-file__tile {
  opacity: 0.5;
}
.ap-file__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.06rem;
}
.ap-file__name {
  display: flex;
  align-items: baseline;
  gap: 0.3em;
  min-width: 0;
}
/* The part word of the title ("Error" / "Output"): quieter than the name; "Error" red when the log has recent errors */
/* The title's pieces: the name may be cut off (ellipsis), the part word and the count never are */
.ap-file__title {
  min-width: 0;
  font-size: 0.9rem;
  font-weight: 600;
  letter-spacing: -0.01em;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ap-file__part {
  flex-shrink: 0;
  font-size: 0.9rem;
  font-weight: 500;
  color: var(--p-text-muted-color);
  white-space: nowrap;
}
.ap-file__part--bad,
.ap-file__count {
  font-weight: 700;
  color: var(--ap-red);
}
.ap-file__count {
  flex-shrink: 0;
  font-size: 0.75rem;
  white-space: nowrap;
}
.ap-file__text small {
  font-size: 0.76rem;
  color: var(--p-text-muted-color);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.ap-file__dot {
  margin: 0 0.15rem;
  opacity: 0.7;
}
.ap-size--big {
  color: #ff9500;
  font-weight: 600;
}
/* Actions: tinted circles (wide screens), one ⋯ (phones) */
.ap-file__acts {
  display: flex;
  align-items: center;
  gap: 0.35rem;
}
.ap-act {
  width: 1.9rem;
  height: 1.9rem;
  border-radius: 50%;
  display: grid;
  place-items: center;
  font-size: 0.8rem;
  text-decoration: none;
}
.ap-act--blue {
  color: var(--ap-tint);
  background: color-mix(in srgb, var(--ap-tint) 11%, transparent);
}
.ap-act--gray {
  color: var(--p-text-muted-color);
  background: var(--ap-fill);
}
.ap-act--tg {
  color: #229ed9;
  background: rgba(34, 158, 217, 0.12);
}
.ap-act:disabled {
  opacity: 0.4;
  cursor: default;
}
.ap-act--more {
  display: none;
  color: var(--ap-tint);
  background: color-mix(in srgb, var(--ap-tint) 11%, transparent);
}
.ap-empty {
  display: flex;
  align-items: center;
  gap: 0.8rem;
  padding: 0.8rem;
  color: var(--p-text-muted-color);
}
.ap-run-enter-active,
.ap-run-leave-active {
  transition:
    opacity 0.25s ease,
    transform 0.25s ease;
}
.ap-run-enter-from,
.ap-run-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}
@keyframes ap-in {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}
@media (max-width: 700px) {
  /* Phones: the three tools side by side as equal tiles, icon over a label that may take two lines */
  .ap-tools {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.5rem;
  }
  .ap-tool {
    flex-direction: column;
    justify-content: center;
    gap: 0.35rem;
    min-width: 0;
    padding: 0.7rem 0.4rem;
    border-radius: 14px;
  }
  .ap-tool :deep(.p-button-icon) {
    margin: 0;
    font-size: 1.05rem;
  }
  .ap-tool :deep(.p-button-label) {
    font-size: 0.76rem;
    line-height: 1.2;
    text-align: center;
    white-space: normal;
    overflow-wrap: anywhere;
  }
  .ap-card__btns > .ap-card__btn {
    flex: 1 1 100%;
  }

  .ap-files {
    columns: auto;
  }
  .ap-file__acts {
    display: none;
  }
  .ap-act--more {
    display: grid;
  }
  .ap-logs {
    padding: 1rem 0.85rem 0.85rem;
  }
}
@media (prefers-reduced-motion: reduce) {
  .ap-card,
  .ap-round--busy i {
    animation: none;
  }
}
</style>

<style>
/* The ⋯ menu (teleported to <body>, so not scoped): an iOS context menu, frosted */
.ap-menu.p-menu {
  min-width: 13.5rem;
  padding: 0.3rem;
  border-radius: 14px;
  border: 0.5px solid rgba(60, 60, 67, 0.18);
  background: color-mix(in srgb, var(--p-content-background) 80%, transparent);
  -webkit-backdrop-filter: blur(24px) saturate(1.8);
  backdrop-filter: blur(24px) saturate(1.8);
  box-shadow: 0 16px 44px -10px rgba(0, 0, 0, 0.28);
}
.ap-menu .p-menu-item-link {
  gap: 0.75rem;
  padding: 0.68rem 0.8rem;
  border-radius: 10px;
  font-weight: 500;
}
.ap-menu .p-menu-item + .p-menu-item {
  border-top: 0.5px solid rgba(60, 60, 67, 0.14);
}
.ap-menu .p-menu-item-icon {
  color: var(--p-primary-color);
}
html.app-dark .ap-menu.p-menu {
  border-color: rgba(84, 84, 88, 0.6);
}
</style>

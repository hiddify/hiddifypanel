<template>
  <div class="bk-page">
    <PageHeader :title="t('backup.title')" :subtitle="t('backup.subtitle')">
      <template #icon><BackupGlyph name="save" /></template>
    </PageHeader>

    <div v-if="loading" class="bk-grid">
      <Skeleton height="17rem" border-radius="18px" />
      <Skeleton height="17rem" border-radius="18px" />
    </div>
    <Message v-else-if="loadError" severity="error" :closable="false">{{ loadError }}</Message>

    <template v-else-if="state">
      <!-- Side by side, both as tall as the taller one; not while a backup is chosen for restoring (the Restore card
           is then much taller, and the Make a Backup card would be left half empty) -->
      <div ref="gridEl" class="bk-grid" :class="{ 'bk-grid--even': !restoreSource }">
        <!-- Download -->
        <section class="bk-card bk-card--save">
          <header class="bk-card__head">
            <span class="bk-card__icon"><BackupGlyph name="download" /></span>
            <div>
              <h3 class="bk-card__title">{{ t('backup.save.title') }}</h3>
              <p class="bk-card__sub">{{ t('backup.save.sub') }}</p>
            </div>
          </header>

          <div class="bk-counts">
            <CountTile v-for="c in counts" :key="c.key" :kind="c.key" :n="c.n" :label="t(`backup.count.${c.key}`)" />
          </div>

          <p class="bk-secret"><BackupGlyph name="lock" />{{ t('backup.save.secret') }}</p>

          <div class="bk-card__actions" :class="{ 'bk-card__actions--tg': state.telegram.bot && state.telegram.connected }">
            <Button :label="t('backup.save.download')" :loading="downloading" class="bk-main-btn" @click="download">
              <template #icon><BackupGlyph name="download" class="p-button-icon p-button-icon-left" /></template>
            </Button>
            <Button :label="t('backup.save.onServer')" severity="secondary" outlined class="bk-tint bk-tint--server" :loading="creating" @click="createOnServer">
              <template #icon><BackupGlyph name="server" class="p-button-icon p-button-icon-left" /></template>
            </Button>
            <!-- With this admin's Telegram linked to the panel's bot: the backup goes there, not to the server -->
            <Button
              v-if="state.telegram.bot && state.telegram.connected"
              :label="t('backup.save.onTelegram')"
              severity="secondary"
              outlined
              class="bk-tint bk-tint--tg"
              :loading="sending"
              @click="sendToTelegram"
            >
              <template #icon><BackupGlyph name="plane" class="p-button-icon p-button-icon-left" /></template>
            </Button>
          </div>
        </section>

        <!-- Restore -->
        <RestoreCard ref="restoreCard" v-model:source="restoreSource" />
      </div>

      <!-- Automatic backups on the server: an iOS inset grouped list (like the Apply page's logs) -->
      <section ref="historyEl" class="bk-list">
        <header class="bk-list__head">
          <span class="bk-list__icon" aria-hidden="true"><BackupGlyph name="history" /></span>
          <div class="bk-list__titles">
            <h3 class="bk-list__title">{{ t('backup.auto.title') }}</h3>
            <p class="bk-list__sub">{{ t('backup.auto.sub') }}</p>
          </div>
        </header>

        <!-- How many and how big, at a glance -->
        <p v-if="state.files.length" class="bk-list__summary">
          <span class="bk-chip"><BackupGlyph name="copy" />{{ state.files.length.toLocaleString() }}</span>
          <span class="bk-chip"><BackupGlyph name="database" />{{ formatSize(totalSize) }}</span>
        </p>

        <!-- Telegram delivery -->
        <div v-if="state.telegram.bot" class="bk-tg" :class="{ 'bk-tg--on': state.telegram.connected }">
          <BackupGlyph name="plane" />
          <span>{{ state.telegram.connected ? t('backup.auto.telegramOn') : t('backup.auto.telegramOff') }}</span>
          <RouterLink v-if="!state.telegram.connected" to="/account" class="bk-tg__link">{{ t('backup.auto.connect') }}</RouterLink>
        </div>

        <p v-if="!state.files.length" class="bk-empty"><LogTile glyph="inbox" tone="gray" still />{{ t('backup.auto.empty') }}</p>
        <TransitionGroup v-else name="bk-row" tag="ul" class="bk-files">
          <li
            v-for="(f, i) in shownFiles"
            :key="f.name"
            class="bk-file"
            :class="{ 'bk-file--new': f.name === justCreated, 'bk-file--col-end': i === Math.ceil(shownFiles.length / 2) - 1 }"
          >
            <!-- The newest in green, the older ones in blue: the tile comes alive on hover / tap -->
            <LogTile class="bk-file__tile" glyph="save" :tone="i === 0 ? 'green' : 'blue'" still />
            <div class="bk-file__text">
              <span class="bk-file__name">
                <b>{{ when(f.created) }}</b>
                <span v-if="i === 0" class="bk-file__tag">{{ t('backup.auto.latest') }}</span>
              </span>
              <small>{{ new Date(f.created).toLocaleString() }}<span class="bk-file__dot">·</span>{{ formatSize(f.size) }}</small>
            </div>
            <!-- Wide screens: the actions in a row of tinted circles -->
            <div class="bk-file__acts">
              <button type="button" class="bk-act bk-act--blue" :aria-label="t('backup.auto.download')" v-tooltip.top="t('backup.auto.download')" @click="downloadFile(f)">
                <BackupGlyph name="download" />
              </button>
              <button type="button" class="bk-act bk-act--orange" :aria-label="t('backup.auto.restore')" v-tooltip.top="t('backup.auto.restore')" @click="restoreFrom(f)">
                <BackupGlyph name="replay" />
              </button>
              <button type="button" class="bk-act bk-act--red" :aria-label="t('common.delete')" v-tooltip.top="t('common.delete')" @click="confirmDelete(f)">
                <BackupGlyph name="trash" />
              </button>
            </div>
            <!-- Phones: one ⋯ that opens the actions as a menu, as iOS does -->
            <button type="button" class="bk-act bk-act--more" :aria-label="t('admins.more')" aria-haspopup="menu" @click="openFileMenu($event, f)">
              <BackupGlyph name="dots" />
            </button>
          </li>
        </TransitionGroup>
        <button v-if="state.files.length > PAGE" type="button" class="bk-more" @click="showAll = !showAll">
          {{ showAll ? t('backup.auto.showLess') : t('backup.auto.showAll', { n: state.files.length }) }}
          <BackupGlyph name="chevron" class="bk-more__chev" :class="{ 'bk-more__chev--up': showAll }" />
        </button>
        <Menu ref="fileMenu" :model="fileMenuItems" popup class="ios-menu bk-menu">
          <template #itemicon="{ item, class: cls }"><BackupGlyph :name="item.glyph" :class="cls" /></template>
        </Menu>
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Menu from 'primevue/menu'
import type { MenuItem } from 'primevue/menuitem'
import Message from 'primevue/message'
import Skeleton from 'primevue/skeleton'
import PageHeader from '@/shared/components/PageHeader.vue'
import { useDangerConfirm } from '@/shared/composables/useDangerConfirm'
import { apiErrorMessage } from '@/core/api/client'
import { glideToTop } from '@/shared/utils/glide-to-top'
import { holdScroll } from '@/shared/utils/scroll-hold'
import LogTile from '@/features/apply/components/LogTile.vue'
import BackupGlyph from '@/features/backup/components/BackupGlyph.vue'
import CountTile from '@/features/backup/components/CountTile.vue'
import { countsOf } from '@/features/backup/parts'
import RestoreCard from '@/features/backup/components/RestoreCard.vue'
import { backupApi, formatSize, type BackupFile, type BackupState, type RestoreSource } from '@/features/backup/api'

// Six: three rows of the two-column list, with no empty spot
const PAGE = 6
const { t, locale } = useI18n()
const toast = useToast()
const dangerConfirm = useDangerConfirm()

const state = ref<BackupState | null>(null)
const loading = ref(true)
const loadError = ref<string | null>(null)
const downloading = ref(false)
const creating = ref(false)
const sending = ref(false)
const justCreated = ref<string | null>(null)
const showAll = ref(false)
const restoreSource = ref<RestoreSource | null>(null)
const historyEl = ref<HTMLElement | null>(null)
const gridEl = ref<HTMLElement | null>(null)
const restoreCard = ref<InstanceType<typeof RestoreCard> | null>(null)

const counts = computed(() => {
  const c = state.value?.current
  return c ? countsOf(c, ['users', 'admins', 'domains', 'custom_proxies', 'nodes']) : []
})
const totalSize = computed(() => (state.value?.files ?? []).reduce((sum, f) => sum + f.size, 0))
const shownFiles = computed(() => (showAll.value ? state.value?.files ?? [] : (state.value?.files ?? []).slice(0, PAGE)))

/** "3 hours ago", "yesterday". */
function when(iso: string): string {
  const seconds = (new Date(iso).getTime() - Date.now()) / 1000
  const rtf = new Intl.RelativeTimeFormat(locale.value, { numeric: 'auto' })
  const units: [Intl.RelativeTimeFormatUnit, number][] = [
    ['year', 31536000],
    ['month', 2592000],
    ['week', 604800],
    ['day', 86400],
    ['hour', 3600],
    ['minute', 60],
  ]
  const [unit, size] = units.find(([, s]) => Math.abs(seconds) >= s) ?? ['minute', 60]
  return rtf.format(Math.round(seconds / size), unit)
}

async function load() {
  loading.value = true
  loadError.value = null
  try {
    state.value = await backupApi.state()
  } catch (err) {
    loadError.value = apiErrorMessage(err) || t('common.loadFailed')
  } finally {
    loading.value = false
  }
}

async function download() {
  holdScroll()
  downloading.value = true
  try {
    await backupApi.download()
    toast.add({ severity: 'success', summary: t('backup.save.downloaded'), life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: t('backup.save.failed'), detail: apiErrorMessage(err), life: 6000 })
  } finally {
    downloading.value = false
  }
}

async function createOnServer() {
  creating.value = true
  try {
    state.value = await backupApi.createOnServer()
    justCreated.value = state.value.created ?? null
    window.setTimeout(() => (justCreated.value = null), 2500)
    toast.add({ severity: 'success', summary: t('backup.save.created'), life: 3000 })
    await nextTick()
    historyEl.value?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  } catch (err) {
    toast.add({ severity: 'error', summary: t('backup.save.failed'), detail: apiErrorMessage(err), life: 6000 })
  } finally {
    creating.value = false
  }
}

async function sendToTelegram() {
  sending.value = true
  try {
    await backupApi.sendToTelegram()
    toast.add({ severity: 'success', summary: t('backup.save.sentTelegram'), life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: t('backup.save.failed'), detail: apiErrorMessage(err), life: 6000 })
  } finally {
    sending.value = false
  }
}

async function downloadFile(f: BackupFile) {
  // the page stays where it was when the button was pressed, until the file is saved
  holdScroll()
  try {
    await backupApi.downloadFile(f.name)
  } catch (err) {
    toast.add({ severity: 'error', summary: t('backup.save.failed'), detail: apiErrorMessage(err), life: 6000 })
  }
}

/** Where the page glides for a restore: its top when the cards stand side by side; on one column (phones, narrow
 *  windows) the Restore card is below Make a Backup, so to the card itself, just under the top bar. */
function restoreCardTarget(): { el: Element; gap: number } | null {
  const grid = gridEl.value
  const card = restoreCard.value?.$el as Element | undefined
  if (!grid || !card || getComputedStyle(grid).gridTemplateColumns.split(' ').length > 1) return null
  const bar = document.querySelector('.layout-topbar')?.getBoundingClientRect().bottom ?? 0
  return { el: card, gap: Math.max(0, bar) + 12 }
}

let restorePress = 0
/** Restore from one of the server's backups: the page glides up to the Restore card first, and the card takes the
 *  backup once it is there (it grows as it loads: done during the glide, that moved the page under it, in jumps). The
 *  same backup again: only the glide (no new load). */
async function restoreFrom(f: BackupFile) {
  // a later press (another backup) wins: this one's glide was replaced, it takes nothing
  const press = ++restorePress
  const same = restoreSource.value?.kind === 'server' && restoreSource.value.name === f.name
  // the glide always ends (it lands within twice its time); the 3 s are only a last guard so the backup is always taken
  await Promise.race([glideToTop(historyEl.value, { to: restoreCardTarget, holdWheel: true }), new Promise((done) => window.setTimeout(done, 3000))])
  if (!same && press === restorePress) restoreSource.value = { kind: 'server', name: f.name, size: f.size }
}

function confirmDelete(f: BackupFile) {
  dangerConfirm({
    header: t('backup.auto.deleteTitle'),
    message: t('backup.auto.deleteMessage', { when: new Date(f.created).toLocaleString() }),
    acceptLabel: t('common.delete'),
    accept: async () => {
      try {
        state.value = await backupApi.removeFile(f.name)
        if (restoreSource.value?.kind === 'server' && restoreSource.value.name === f.name) restoreSource.value = null
      } catch (err) {
        toast.add({ severity: 'error', summary: t('backup.auto.deleteFailed'), detail: apiErrorMessage(err), life: 6000 })
      }
    },
  })
}

// Phones: the row's actions in one ⋯ menu
const fileMenu = ref<InstanceType<typeof Menu> | null>(null)
const menuFile = ref<BackupFile | null>(null)
const fileMenuItems = computed<MenuItem[]>(() => {
  const f = menuFile.value
  if (!f) return []
  return [
    { label: t('backup.auto.download'), glyph: 'download', command: () => downloadFile(f) },
    { label: t('backup.auto.restore'), glyph: 'replay', command: () => restoreFrom(f) },
    { label: t('common.delete'), glyph: 'trash', class: 'bk-menu__danger', command: () => confirmDelete(f) },
  ]
})
async function openFileMenu(event: Event, f: BackupFile) {
  const target = event.currentTarget as HTMLElement
  if (menuFile.value === f) return fileMenu.value?.toggle(event, target)
  // Another row's ⋯ while the menu is open: close it and open it again at this row
  fileMenu.value?.hide()
  menuFile.value = f
  await nextTick()
  fileMenu.value?.show(event, target)
}

onMounted(load)
</script>

<style scoped>
/* The iOS system colours (light / dark), for the whole page: the list, and the Restore card inside it */
.bk-page {
  --bk-fill: rgba(120, 120, 128, 0.12);
  --bk-fill-soft: rgba(120, 120, 128, 0.07);
  --bk-hairline: rgba(60, 60, 67, 0.14);
  --bk-blue: #007aff;
  --bk-orange: #ff9500;
  --bk-red: #ff3b30;
  --bk-green: #34c759;
}
html.app-dark .bk-page {
  --bk-fill: rgba(118, 118, 128, 0.24);
  --bk-fill-soft: rgba(118, 118, 128, 0.12);
  --bk-hairline: rgba(84, 84, 88, 0.5);
  --bk-blue: #0a84ff;
  --bk-orange: #ff9f0a;
  --bk-red: #ff453a;
  --bk-green: #30d158;
}
.bk-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1.25rem;
  align-items: start;
  margin-bottom: 1.25rem;
}
/* Both cards as tall as the taller one (Restore's drop area takes the room) */
.bk-grid--even {
  align-items: stretch;
}
.bk-card {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding: 1.25rem;
  border-radius: 18px;
  background: var(--p-content-background);
  border: 1px solid var(--p-content-border-color);
  animation: bk-in 0.4s ease both;
}
.bk-card--save {
  background:
    radial-gradient(circle at 100% 0%, color-mix(in srgb, var(--p-primary-color) 12%, transparent), transparent 55%),
    var(--p-content-background);
}
.bk-card__head {
  display: flex;
  align-items: center;
  gap: 0.8rem;
}
.bk-card__icon {
  flex-shrink: 0;
  width: 2.7rem;
  height: 2.7rem;
  border-radius: 13px;
  display: grid;
  place-items: center;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 14%, transparent);
}
.bk-card__title {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 700;
}
.bk-card__sub {
  margin: 0.15rem 0 0;
  font-size: 0.84rem;
  color: var(--p-text-muted-color);
}
.bk-counts {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(7.2rem, 1fr));
  gap: 0.45rem;
}
.bk-secret {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  margin: 0;
  font-size: 0.8rem;
  color: var(--p-amber-700, #b45309);
}
.bk-secret .bg {
  margin-top: 0.05rem;
  font-size: 0.85rem;
}
.bk-card__actions {
  margin-top: auto;
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
.bk-main-btn {
  flex: 1 1 auto;
}
/* Three buttons: the download on its own row, the two "Save on…" side by side under it */
.bk-card__actions--tg .bk-main-btn {
  flex-basis: 100%;
}
.bk-card__actions--tg .p-button:not(.bk-main-btn) {
  flex: 1 1 0;
}
/* "Save on the Server" / "on Telegram": a very light wash of their colour (Apple purple, Telegram blue) */
.bk-card__actions .bk-tint {
  --p-button-outlined-secondary-border-color: color-mix(in srgb, var(--tint) 22%, transparent);
  background: color-mix(in srgb, var(--tint) 6%, transparent);
}
.bk-card__actions .bk-tint:not(:disabled):hover {
  background: color-mix(in srgb, var(--tint) 11%, transparent);
  border-color: color-mix(in srgb, var(--tint) 35%, transparent);
}
.bk-card__actions .bk-tint:not(:disabled):active {
  background: color-mix(in srgb, var(--tint) 16%, transparent);
}
.bk-tint :deep(.p-button-icon) {
  color: var(--tint);
}
.bk-tint--server {
  --tint: #af52de;
}
.bk-tint--tg {
  --tint: #229ed9;
}
html.app-dark .bk-card__actions .bk-tint {
  background: color-mix(in srgb, var(--tint) 12%, transparent);
}
html.app-dark .bk-tint--server {
  --tint: #bf5af2;
}

/* Backups on the server: an iOS inset grouped list. System colours (light / dark), Settings-like tiles, hairlines
   under the text: the same look as the Apply page's logs. */
.bk-list {
  container: bk-list / inline-size;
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
  animation: bk-in 0.4s ease both;
}
html.app-dark .bk-list {
  box-shadow: 0 10px 28px -16px rgba(0, 0, 0, 0.6);
}
.bk-list__head {
  display: flex;
  align-items: center;
  gap: 0.85rem;
}
/* Like the Time Machine icon: a dark tile, a green clock turning back */
.bk-list__icon {
  flex-shrink: 0;
  width: 2.75rem;
  height: 2.75rem;
  border-radius: 13px;
  display: grid;
  place-items: center;
  font-size: 1.1rem;
  color: #32d74b;
  background: linear-gradient(160deg, #48484a, #1c1c1e 70%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.14),
    0 6px 14px -6px rgba(0, 0, 0, 0.45);
}
.bk-list__titles {
  flex: 1;
  min-width: 0;
}
.bk-list__title {
  margin: 0;
  font-size: 1.3rem;
  font-weight: 700;
  letter-spacing: -0.022em;
  line-height: 1.2;
}
.bk-list__sub {
  margin: 0.15rem 0 0;
  font-size: 0.82rem;
  line-height: 1.35;
  color: var(--p-text-muted-color);
}
.bk-list__summary {
  display: flex;
  gap: 0.4rem;
  margin: -0.15rem 0 0;
}
.bk-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
  padding: 0.2rem 0.62rem;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--p-text-muted-color);
  background: var(--bk-fill-soft);
}
.bk-chip .bg {
  font-size: 0.72rem;
}
.bk-tg {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  padding: 0.6rem 0.85rem;
  border-radius: 14px;
  font-size: 0.84rem;
  color: #1d8cc4;
  background: color-mix(in srgb, #229ed9 10%, transparent);
}
.bk-tg--on {
  color: var(--p-green-700, #15803d);
  background: color-mix(in srgb, var(--bk-green) 11%, transparent);
}
html.app-dark .bk-tg--on {
  color: var(--bk-green);
}
.bk-tg__link {
  margin-inline-start: auto;
  font-weight: 600;
  color: inherit;
}
.bk-empty {
  display: flex;
  align-items: center;
  gap: 0.8rem;
  margin: 0;
  padding: 0.8rem;
  border-radius: 16px;
  color: var(--p-text-muted-color);
  background: var(--bk-fill-soft);
}
/* The list: one rounded group; on wide screens two columns of it, filled down the first column, then the next, so
   the newest backups read top to bottom from the start */
.bk-files {
  columns: 2 22rem;
  column-gap: 0;
  margin: 0;
  padding: 0.2rem 0;
  list-style: none;
  border-radius: 16px;
  background: var(--bk-fill-soft);
  overflow: hidden;
}
.bk-file {
  position: relative;
  break-inside: avoid;
  display: flex;
  align-items: center;
  gap: 0.8rem;
  padding-block: 0.62rem;
  padding-inline: 0.8rem 0.55rem;
  transition: background-color 0.2s ease;
}
.bk-file:hover {
  background: var(--bk-fill-soft);
}
.bk-file--new {
  background: color-mix(in srgb, var(--bk-blue) 10%, transparent);
}
/* iOS separators: under the text only, not under the tile */
.bk-file::after {
  content: '';
  position: absolute;
  bottom: 0;
  inset-inline-start: calc(0.8rem + 30px + 0.8rem);
  inset-inline-end: 0;
  height: 1px;
  background: var(--bk-hairline);
  transform: scaleY(0.6);
  transform-origin: bottom;
}
.bk-file:last-child::after {
  display: none;
}
/* two columns (the list as wide as two 22rem columns, as `columns: 2 22rem` splits it, balanced): the last row of the
   first column ends its group too */
@container bk-list (min-width: 44rem) {
  .bk-file--col-end::after {
    display: none;
  }
}
.bk-file__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.06rem;
}
.bk-file__name {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  min-width: 0;
}
.bk-file__name b {
  min-width: 0;
  font-size: 0.9rem;
  font-weight: 600;
  letter-spacing: -0.01em;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.bk-file__tag {
  flex-shrink: 0;
  padding: 0.05rem 0.5rem;
  border-radius: 999px;
  font-size: 0.68rem;
  font-weight: 700;
  color: var(--p-green-700, #15803d);
  background: color-mix(in srgb, var(--bk-green) 16%, transparent);
}
html.app-dark .bk-file__tag {
  color: var(--bk-green);
}
.bk-file__text small {
  font-size: 0.76rem;
  color: var(--p-text-muted-color);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.bk-file__dot {
  margin: 0 0.3rem;
  opacity: 0.7;
}
/* Actions: tinted circles (wide screens), one ⋯ (phones) */
.bk-file__acts {
  display: flex;
  align-items: center;
  gap: 0.35rem;
}
.bk-act,
.bk-more {
  border: 0;
  font: inherit;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition:
    transform 0.12s ease,
    background-color 0.15s ease;
}
.bk-act:active,
.bk-more:active {
  transform: scale(0.92);
}
.bk-act {
  --a: var(--bk-blue);
  width: 1.9rem;
  height: 1.9rem;
  border-radius: 50%;
  display: grid;
  place-items: center;
  font-size: 0.8rem;
  color: var(--a);
  background: color-mix(in srgb, var(--a) 11%, transparent);
}
.bk-act:hover {
  background: color-mix(in srgb, var(--a) 18%, transparent);
}
.bk-act--orange {
  --a: var(--bk-orange);
}
.bk-act--red {
  --a: var(--bk-red);
}
.bk-act--more {
  display: none;
}
/* "Show all 119": an iOS text button in the system blue */
.bk-more {
  align-self: center;
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.4rem 0.9rem;
  border-radius: 999px;
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--bk-blue);
  background: transparent;
}
.bk-more:hover {
  background: color-mix(in srgb, var(--bk-blue) 9%, transparent);
}
.bk-more__chev {
  font-size: 0.74rem;
  transition: transform 0.25s ease;
}
.bk-more__chev--up {
  transform: rotate(180deg);
}
@keyframes bk-in {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}
.bk-row-move {
  transition: transform 0.3s ease;
}
.bk-row-enter-active,
.bk-row-leave-active {
  transition: opacity 0.25s ease;
}
.bk-row-enter-from,
.bk-row-leave-to {
  opacity: 0;
}
@media (max-width: 900px) {
  .bk-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
@media (max-width: 700px) {
  .bk-files {
    columns: auto;
  }
  .bk-file__acts {
    display: none;
  }
  .bk-act--more {
    display: grid;
  }
  .bk-list {
    padding: 1rem 0.85rem 0.85rem;
  }
}
@media (max-width: 640px) {
  .bk-card {
    padding: 1rem;
  }
  .bk-card__actions .p-button,
  .bk-card__actions--tg .p-button:not(.bk-main-btn) {
    flex: 1 1 100%;
    width: 100%;
  }
}
@media (prefers-reduced-motion: reduce) {
  .bk-card,
  .bk-list {
    animation: none;
  }
}
</style>

<style>
/* The ⋯ menu (teleported to <body>, so not scoped): the shared iOS menu (ios-menu), Apple's blue icons, a red Delete */
.bk-menu {
  --ios-menu-tint: #007aff;
}
.app-dark .bk-menu {
  --ios-menu-tint: #0a84ff;
}
.bk-menu .bk-menu__danger .p-menu-item-label,
.bk-menu .bk-menu__danger .p-menu-item-icon {
  color: #ff3b30;
}
.app-dark .bk-menu .bk-menu__danger .p-menu-item-label,
.app-dark .bk-menu .bk-menu__danger .p-menu-item-icon {
  color: #ff453a;
}
</style>

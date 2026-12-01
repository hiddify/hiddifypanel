<script setup lang="ts">
/**
 * The Update card's version box, in the style of iOS's Software Update: the panel as an app (its icon, name and
 * version, the channel), and under a hairline the answer of the check (the button sits beside Update): checking, a
 * newer release (which one), up to date, or could not check. Then the latest version of each track (release and
 * beta; on a develop install also develop and the build it runs, four in all), and a Changelog row that opens what
 * changed in each. A footnote says when the panel last looked.
 */
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import HiddifyLogo from '@/shared/components/HiddifyLogo.vue'
import UpdateGlyph from '@/shared/components/UpdateGlyph.vue'
import ChangelogDialog from '@/features/apply/components/ChangelogDialog.vue'
import ChangelogGlyph from '@/features/apply/components/ChangelogGlyph.vue'
import { loadPanelUpdate, panelCheck, panelUpdate } from '@/shared/composables/usePanelUpdate'
import { TRACK_LOOK, ownTrack, shownTracks } from '@/features/apply/track-look'

const { t, locale } = useI18n()

const status = computed(() => panelUpdate.value)
/** The channel in Settings' own colour and icon (release green, beta orange, develop red; develop on a develop install) */
const channelLook = computed(() => TRACK_LOOK[ownTrack(status.value)])
/** "Up to date" only after the admin asked; a new version whenever it is known */
const state = computed<'checking' | 'new' | 'ok' | 'warn' | null>(() => {
  if (panelCheck.checking) return 'checking'
  if (status.value?.outdated) return 'new'
  if (!panelCheck.asked) return null
  if (panelCheck.failed || status.value?.error) return 'warn'
  return 'ok'
})

const changelog = ref(false)

interface TrackCard {
  key: string
  label: string
  icon: string
  color: string
  version: string | null
  commit?: string
  date?: string | null
  /** the panel follows this track */
  yours: boolean
  installed: boolean
}

/** The cards: each track in its colour (release green, beta orange, develop red); a develop install adds the build it runs */
const tracks = computed<TrackCard[]>(() => {
  const s = status.value
  if (!s?.release && !s?.beta) return []
  const own = ownTrack(s)
  const cards: TrackCard[] = shownTracks(s).map((key) => {
    const info = s[key]
    return {
      key,
      label: t(`apply.version.track.${key}`),
      ...TRACK_LOOK[key],
      version: info?.version ?? null,
      commit: info?.commit,
      date: info?.date,
      yours: key === own,
      // a develop build carries a release's number: only its develop card is the installed one
      installed: !!info && (key === 'develop' ? !!info.commit && info.commit === s.installed?.commit : !s.installed && info.version === s.current),
    }
  })
  if (s.installed)
    cards.push({ key: 'installed', label: t('apply.version.track.installed'), icon: 'pi pi-server', color: 'var(--p-primary-color)', version: s.installed.version, commit: s.installed.commit, yours: false, installed: false })
  return cards
})

function day(iso: string | null | undefined) {
  if (!iso) return ''
  return new Intl.DateTimeFormat(locale.value, { month: 'short', day: 'numeric', year: 'numeric' }).format(new Date(iso))
}

const checkedAgo = computed(() => {
  const at = status.value?.checked_at
  if (!at) return ''
  const diff = at - Date.now() / 1000
  const rtf = new Intl.RelativeTimeFormat(locale.value, { numeric: 'auto' })
  for (const [unit, size] of [
    ['day', 86400],
    ['hour', 3600],
    ['minute', 60],
  ] as const)
    if (Math.abs(diff) >= size) return rtf.format(Math.round(diff / size), unit)
  return rtf.format(0, 'minute')
})

onMounted(() => void loadPanelUpdate())
</script>

<template>
  <section class="pv" :class="state ? `pv--${state}` : ''" :style="{ '--pv-channel': channelLook.color }">
    <div class="pv__group">
      <div class="pv__app">
        <!-- the panel's own app icon, in the theme's colour -->
        <HiddifyLogo class="pv__icon" aria-hidden="true" />
        <div class="pv__app-text">
          <b>{{ t('apply.version.app') }}</b>
          <span
            >{{ t('apply.version.current') }} <bdi class="pv__number" dir="ltr">{{ status?.current ?? '—' }}</bdi></span
          >
        </div>
        <span v-if="status" class="pv__channel"><i :class="channelLook.icon" aria-hidden="true" />{{ t(`apply.version.track.${ownTrack(status)}`) }}</span>
      </div>

      <Transition name="pv-row">
        <div v-if="state" :key="state" class="pv__status">
          <span class="pv__glyph">
            <UpdateGlyph v-if="state === 'checking'" kind="check" spinning size="1.35rem" class="pv__spin" />
            <UpdateGlyph v-else :kind="state" size="1.9rem" :tint="state === 'ok' ? 'var(--pv-channel)' : undefined" />
          </span>
          <div class="pv__status-text">
            <template v-if="state === 'checking'">
              <b>{{ t('apply.version.checking') }}</b>
            </template>
            <template v-else-if="state === 'new'">
              <b
                >{{ t('apply.version.newTitle') }} <bdi class="pv__new-number" dir="ltr">{{ status?.latest }}</bdi></b
              >
              <span>{{ t('apply.version.newHint') }}</span>
            </template>
            <template v-else-if="state === 'ok'">
              <b>{{ t('apply.version.latest') }}</b>
              <span>{{ t('apply.version.latestHint', { version: status?.current }) }}</span>
            </template>
            <template v-else>
              <b>{{ t('apply.version.failed') }}</b>
              <span>{{ t('apply.version.failedHint') }}</span>
            </template>
          </div>
          <span v-if="state === 'new'" class="pv__badge">{{ t('apply.version.newBadge') }}</span>
        </div>
      </Transition>

      <!-- the latest version of each track (two, or four on a develop install) -->
      <div v-if="tracks.length" class="pv__tracks">
        <div
          v-for="tr in tracks"
          :key="tr.key"
          class="pv__track"
          :class="{ 'is-yours': tr.yours, 'is-empty': !tr.version, 'is-build': tr.key === 'installed' }"
          :style="{ '--tk': tr.color }"
        >
          <span class="pv__track-label"><i :class="tr.icon" aria-hidden="true" />{{ tr.label }}</span>
          <template v-if="tr.version">
            <bdi class="pv__track-version" dir="ltr">{{ tr.version }}</bdi>
            <span class="pv__track-date"
              ><bdi v-if="tr.commit" class="pv__track-commit" dir="ltr">{{ tr.commit }}</bdi>{{ tr.commit && tr.date ? ' · ' : '' }}{{ day(tr.date) }}</span
            >
            <span v-if="tr.installed" class="pv__track-tag">{{ t('apply.version.installed') }}</span>
            <span v-else-if="tr.yours" class="pv__track-tag pv__track-tag--soft">{{ t('apply.version.yourChannel') }}</span>
          </template>
          <span v-else class="pv__track-none">{{ t('apply.version.noVersion') }}</span>
        </div>
      </div>

      <!-- what changed between the versions -->
      <button v-if="tracks.length" type="button" class="pv__row" @click="changelog = true">
        <ChangelogGlyph class="pv__row-icon" size="2rem" />
        <span class="pv__row-text">
          <b>{{ t('apply.version.changelog') }}</b>
          <span>{{ t('apply.version.changelogHint') }}</span>
        </span>
        <i class="pi pi-angle-right pv__row-chevron" aria-hidden="true" />
      </button>
    </div>
    <ChangelogDialog v-model:visible="changelog" />
    <p class="pv__foot">
      {{ t('apply.version.daily') }}<template v-if="checkedAgo"> · {{ t('apply.version.lastChecked', { when: checkedAgo }) }}</template>
    </p>
  </section>
</template>

<style scoped>
.pv {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}
/* iOS's inset grouped cell: a soft fill, round corners, a hairline between rows */
.pv__group {
  position: relative;
  overflow: hidden;
  border-radius: 1.15rem;
  background: color-mix(in srgb, var(--p-text-color) 4.5%, transparent);
  box-shadow:
    inset 0 1px 0 rgb(255 255 255 / 0.45),
    inset 0 0 0 0.5px color-mix(in srgb, var(--p-text-color) 9%, transparent);
  transition:
    background 0.45s,
    box-shadow 0.45s;
}
html.app-dark .pv__group {
  box-shadow:
    inset 0 1px 0 rgb(255 255 255 / 0.06),
    inset 0 0 0 0.5px rgb(255 255 255 / 0.08);
}
.pv--new .pv__group {
  background: radial-gradient(130% 120% at 100% 100%, color-mix(in srgb, #22c55e 16%, transparent), transparent 62%), color-mix(in srgb, var(--p-text-color) 4%, transparent);
}
.pv__app {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.75rem 0.85rem;
}
/* the panel as an app: its own icon, a hexagon that carries its own glass and outline */
.pv__icon {
  display: block;
  flex: none;
  width: 2.75rem;
  height: 2.75rem;
  filter: drop-shadow(0 4px 8px color-mix(in srgb, var(--p-primary-color) 30%, transparent));
}
.pv__app-text {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  line-height: 1.3;
}
.pv__app-text b {
  font-size: 0.95rem;
  font-weight: 650;
  letter-spacing: -0.01em;
}
.pv__app-text span {
  font-size: 0.8rem;
  color: var(--p-text-muted-color);
}
.pv__number {
  font-weight: 650;
  color: var(--p-text-color);
  font-variant-numeric: tabular-nums;
}
.pv__channel {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  flex: none;
  padding: 0.15rem 0.55rem;
  border-radius: 999px;
  font-size: 0.68rem;
  font-weight: 650;
  color: var(--pv-channel);
  background: color-mix(in srgb, var(--pv-channel) 14%, transparent);
  box-shadow: inset 0 0 0 0.5px color-mix(in srgb, var(--pv-channel) 30%, transparent);
}
.pv__channel i {
  font-size: 0.62rem;
}
/* the check's answer, under an inset hairline (from the text on, as iOS draws it) */
.pv__status {
  position: relative;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.7rem 0.85rem 0.75rem;
}
.pv__status::before {
  content: '';
  position: absolute;
  top: 0;
  inset-inline: 4.35rem 0;
  border-top: 0.5px solid color-mix(in srgb, var(--p-text-color) 12%, transparent);
}
.pv__glyph {
  display: grid;
  place-items: center;
  flex: none;
  width: 2.75rem;
}
.pv__spin {
  color: var(--p-text-muted-color);
}
.pv__status-text {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 0.1rem;
  min-width: 0;
  line-height: 1.35;
}
.pv__status-text b {
  font-size: 0.88rem;
  font-weight: 650;
}
.pv__status-text span {
  font-size: 0.76rem;
  color: var(--p-text-muted-color);
}
.pv__new-number {
  color: #16a34a;
  font-variant-numeric: tabular-nums;
}
html.app-dark .pv__new-number {
  color: #4ade80;
}
.pv__badge {
  flex: none;
  padding: 0.18rem 0.6rem;
  border-radius: 999px;
  font-size: 0.68rem;
  font-weight: 700;
  color: #fff;
  background: linear-gradient(180deg, #34d058, #16a34a);
  box-shadow:
    0 4px 10px -4px rgb(22 163 74 / 0.7),
    inset 0 1px 0 rgb(255 255 255 / 0.35);
  animation: pv-badge 2.4s ease-in-out infinite;
}
@keyframes pv-badge {
  50% {
    box-shadow:
      0 4px 14px -2px rgb(22 163 74 / 0.75),
      inset 0 1px 0 rgb(255 255 255 / 0.35);
  }
}
/* the two tracks, as two small cards under a hairline */
.pv__tracks {
  position: relative;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.55rem;
  padding: 0.75rem 0.85rem;
}
.pv__tracks::before,
.pv__row::before {
  content: '';
  position: absolute;
  top: 0;
  inset-inline: 0.85rem 0;
  border-top: 0.5px solid color-mix(in srgb, var(--p-text-color) 12%, transparent);
}
.pv__track {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
  min-width: 0;
  padding: 0.6rem 0.7rem;
  border-radius: 0.85rem;
  background: color-mix(in srgb, var(--p-content-background) 70%, transparent);
  box-shadow: inset 0 0 0 0.5px color-mix(in srgb, var(--p-text-color) 10%, transparent);
  transition:
    box-shadow 0.3s,
    background 0.3s;
}
/* the track the panel follows: lit in its colour */
.pv__track.is-yours {
  background:
    radial-gradient(120% 130% at 100% 0%, color-mix(in srgb, var(--tk) 18%, transparent), transparent 65%),
    color-mix(in srgb, var(--p-content-background) 80%, transparent);
  box-shadow:
    inset 0 0 0 1px color-mix(in srgb, var(--tk) 45%, transparent),
    0 6px 16px -10px color-mix(in srgb, var(--tk) 70%, transparent);
}
.pv__track-label {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  font-size: 0.68rem;
  font-weight: 650;
  color: var(--tk);
}
.pv__track-label i {
  font-size: 0.62rem;
}
.pv__track-version {
  font-size: 1.05rem;
  font-weight: 700;
  letter-spacing: -0.01em;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
  text-align: start;
}
.pv__track-date {
  font-size: 0.68rem;
  color: var(--p-text-muted-color);
}
.pv__track-tag {
  position: absolute;
  top: 0.5rem;
  inset-inline-end: 0.55rem;
  padding: 0.05rem 0.45rem;
  border-radius: 999px;
  font-size: 0.6rem;
  font-weight: 700;
  color: #fff;
  background: var(--tk);
}
.pv__track-tag--soft {
  color: var(--tk);
  background: color-mix(in srgb, var(--tk) 15%, transparent);
}
.pv__track.is-empty .pv__track-label {
  color: var(--p-text-muted-color);
}
.pv__track-commit {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}
/* the build a develop panel runs: a plain card, not a track */
.pv__track.is-build {
  background: color-mix(in srgb, var(--tk) 6%, var(--p-content-background));
}
.pv__track-none {
  margin-top: 0.2rem;
  font-size: 0.72rem;
  line-height: 1.35;
  color: var(--p-text-muted-color);
}
/* the Changelog row: an iOS disclosure cell */
.pv__row {
  position: relative;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  width: 100%;
  padding: 0.65rem 0.85rem;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: start;
  cursor: pointer;
  transition: background 0.2s;
}
.pv__row:hover {
  background: color-mix(in srgb, var(--p-text-color) 4%, transparent);
}
.pv__row:active {
  background: color-mix(in srgb, var(--p-text-color) 8%, transparent);
}
.pv__row:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
}
.pv__row-icon {
  margin-inline: 0.375rem;
}
.pv__row-text {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  line-height: 1.3;
}
.pv__row-text b {
  font-size: 0.88rem;
  font-weight: 650;
}
.pv__row-text span {
  font-size: 0.74rem;
  color: var(--p-text-muted-color);
}
.pv__row-chevron {
  flex: none;
  font-size: 0.85rem;
  color: var(--p-text-muted-color);
  transition: transform 0.2s;
}
.pv__row:hover .pv__row-chevron {
  transform: translateX(2px);
}
html[dir='rtl'] .pv__row-chevron {
  transform: scaleX(-1);
}
html[dir='rtl'] .pv__row:hover .pv__row-chevron {
  transform: scaleX(-1) translateX(2px);
}
/* iOS's footnote under a group */
.pv__foot {
  margin: 0;
  padding-inline: 0.85rem;
  font-size: 0.7rem;
  line-height: 1.4;
  color: var(--p-text-muted-color);
}
.pv-row-enter-active {
  transition:
    opacity 0.35s ease,
    transform 0.5s cubic-bezier(0.32, 0.72, 0, 1);
}
.pv-row-leave-active {
  position: absolute;
  inset-inline: 0;
  bottom: 0;
  transition: opacity 0.12s ease;
}
.pv-row-enter-from {
  opacity: 0;
  transform: translateY(-6px);
}
.pv-row-leave-to {
  opacity: 0;
}
@media (prefers-reduced-motion: reduce) {
  .pv-row-enter-active {
    transition: none;
  }
  .pv__badge {
    animation: none;
  }
}
</style>

<script setup lang="ts">
/**
 * The panel's changelog: what changed between two versions, from GitHub's compare of their tags. The admin picks the
 * comparison (their own update, the pre-release against the release, or what the latest release brought); a hero shows
 * the two versions, chips count each kind of change and filter the list, and the list groups the changes by kind.
 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import HiddifyLogo from '@/shared/components/HiddifyLogo.vue'
import UpdateGlyph from '@/shared/components/UpdateGlyph.vue'
import { loadPanelChanges, panelUpdate, type ChangeKind, type PanelChanges } from '@/shared/composables/usePanelUpdate'

const visible = defineModel<boolean>('visible', { required: true })
const { t, locale } = useI18n()

/** Each kind's look: its icon and colour */
const KINDS: Record<ChangeKind, { icon: string; color: string }> = {
  feat: { icon: 'pi pi-sparkles', color: '#7c3aed' },
  fix: { icon: 'pi pi-wrench', color: '#e11d48' },
  perf: { icon: 'pi pi-bolt', color: '#d97706' },
  style: { icon: 'pi pi-palette', color: '#db2777' },
  other: { icon: 'pi pi-ellipsis-h', color: '#64748b' },
}

interface Comparison {
  key: 'update' | 'pre' | 'release'
  base: string
  head: string
  /** the head is a pre-release */
  pre: boolean
}

const status = computed(() => panelUpdate.value)

/** The comparisons there are, the most useful first; two with the same versions are one */
const comparisons = computed<Comparison[]>(() => {
  const s = status.value
  if (!s) return []
  const list: Comparison[] = []
  if (s.outdated && s.latest) list.push({ key: 'update', base: s.current, head: s.latest, pre: s.latest === s.prerelease?.version })
  if (s.release && s.prerelease) list.push({ key: 'pre', base: s.release.version, head: s.prerelease.version, pre: true })
  if (s.release && s.previous_release) list.push({ key: 'release', base: s.previous_release, head: s.release.version, pre: false })
  return list.filter((c, i) => list.findIndex((o) => o.base === c.base && o.head === c.head) === i)
})

const picked = ref<Comparison['key'] | null>(null)
const comparison = computed(() => comparisons.value.find((c) => c.key === picked.value) ?? comparisons.value[0] ?? null)

const changes = ref<PanelChanges | null>(null)
const loading = ref(false)
const failed = ref(false)
const filter = ref<ChangeKind | null>(null)

async function load() {
  const c = comparison.value
  if (!c) return
  loading.value = true
  failed.value = false
  filter.value = null
  try {
    const answer = await loadPanelChanges(c.base, c.head)
    // the admin may have picked another comparison meanwhile
    if (comparison.value === c) changes.value = answer
  } catch {
    if (comparison.value === c) failed.value = true
  } finally {
    if (comparison.value === c) loading.value = false
  }
}

watch([visible, comparison], ([open]) => {
  if (!open) return
  changes.value = null
  void load()
})
watch(visible, (open) => {
  if (open) picked.value = null
})

/** The head's release, for its date and its own notes */
const headRelease = computed(() => {
  const c = comparison.value
  const s = status.value
  if (!c || !s) return null
  return [s.release, s.prerelease].find((r) => r?.version === c.head) ?? null
})

const counts = computed(() => changes.value?.groups.map((g) => ({ kind: g.kind, count: g.items.length })) ?? [])
const shown = computed(() => (changes.value?.groups ?? []).filter((g) => !filter.value || g.kind === filter.value))
const total = computed(() => counts.value.reduce((sum, c) => sum + c.count, 0))

function day(iso: string | null | undefined) {
  if (!iso) return ''
  return new Intl.DateTimeFormat(locale.value, { year: 'numeric', month: 'short', day: 'numeric' }).format(new Date(iso))
}

function toggle(kind: ChangeKind | null) {
  filter.value = filter.value === kind ? null : kind
}

/** The stagger of the rows coming in: the first ones one after another, then all at once */
const delay = (i: number) => `${Math.min(i, 14) * 28}ms`
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    dismissable-mask
    :draggable="false"
    class="cl-dialog"
    :style="{ width: 'min(44rem, calc(100vw - 1.5rem))' }"
    :breakpoints="{ '640px': 'calc(100vw - 1rem)' }"
  >
    <template #header>
      <div class="cl-head">
        <HiddifyLogo class="cl-head__logo" />
        <div class="cl-head__text">
          <b>{{ t('apply.version.changelog') }}</b>
          <span>{{ t('apply.version.app') }}</span>
        </div>
      </div>
    </template>

    <div class="cl">
      <!-- which two versions: an iOS segmented control -->
      <div v-if="comparisons.length > 1" class="cl-seg" role="tablist">
        <button
          v-for="c in comparisons"
          :key="c.key"
          type="button"
          role="tab"
          class="cl-seg__item"
          :class="{ 'is-on': comparison?.key === c.key }"
          :aria-selected="comparison?.key === c.key"
          @click="picked = c.key"
        >
          {{ t(`apply.version.compare.${c.key}`) }}
        </button>
      </div>

      <template v-if="comparison">
        <!-- the two versions, with the jump between them -->
        <div class="cl-hero" :class="{ 'cl-hero--pre': comparison.pre }">
          <div class="cl-hero__ver">
            <span>{{ t('apply.version.from') }}</span>
            <bdi dir="ltr">{{ comparison.base }}</bdi>
          </div>
          <div class="cl-hero__arrow" aria-hidden="true">
            <i class="pi pi-arrow-right" />
          </div>
          <div class="cl-hero__ver cl-hero__ver--to">
            <span
              >{{ t('apply.version.to') }}
              <em class="cl-hero__kind">{{ t(comparison.pre ? 'apply.version.prerelease' : 'apply.version.release') }}</em></span
            >
            <bdi dir="ltr">{{ comparison.head }}</bdi>
          </div>
          <p v-if="headRelease?.date" class="cl-hero__date"><i class="pi pi-calendar" aria-hidden="true" /> {{ t('apply.version.published', { when: day(headRelease.date) }) }}</p>
        </div>

        <!-- the release's own notes, when its workflow wrote any -->
        <section v-if="headRelease?.notes" class="cl-notes">
          <h4><i class="pi pi-megaphone" aria-hidden="true" /> {{ t('apply.version.notes') }}</h4>
          <p dir="auto">{{ headRelease.notes }}</p>
        </section>

        <!-- loading: rows of shimmer -->
        <div v-if="loading" class="cl-skel" aria-busy="true">
          <div class="cl-skel__chips"><span v-for="i in 4" :key="i" /></div>
          <div v-for="i in 6" :key="i" class="cl-skel__row" :style="{ '--w': `${92 - ((i * 17) % 40)}%` }"><span /><span /></div>
        </div>

        <div v-else-if="failed" class="cl-empty">
          <UpdateGlyph kind="warn" size="2.4rem" />
          <b>{{ t('apply.version.changesFailed') }}</b>
          <span>{{ t('apply.version.failedHint') }}</span>
          <Button :label="t('apply.version.retry')" icon="pi pi-refresh" size="small" severity="secondary" rounded @click="load" />
        </div>

        <template v-else-if="changes">
          <div v-if="!total" class="cl-empty">
            <UpdateGlyph kind="ok" size="2.4rem" />
            <b>{{ t('apply.version.noChanges') }}</b>
          </div>
          <template v-else>
            <!-- the counts, which also filter the list -->
            <div class="cl-chips">
              <button type="button" class="cl-chip" :class="{ 'is-on': !filter }" @click="toggle(null)">
                {{ t('apply.version.all') }} <b>{{ total }}</b>
              </button>
              <button
                v-for="c in counts"
                :key="c.kind"
                type="button"
                class="cl-chip"
                :class="{ 'is-on': filter === c.kind }"
                :style="{ '--k': KINDS[c.kind].color }"
                @click="toggle(c.kind)"
              >
                <i :class="KINDS[c.kind].icon" aria-hidden="true" />{{ t(`apply.version.kind.${c.kind}`) }} <b>{{ c.count }}</b>
              </button>
            </div>

            <TransitionGroup name="cl-group" tag="div" class="cl-groups">
              <section v-for="g in shown" :key="g.kind" class="cl-group" :style="{ '--k': KINDS[g.kind].color }">
                <h4 class="cl-group__head">
                  <span class="cl-group__icon"><i :class="KINDS[g.kind].icon" aria-hidden="true" /></span>
                  {{ t(`apply.version.kind.${g.kind}`) }}
                  <span class="cl-group__count">{{ g.items.length }}</span>
                </h4>
                <ul class="cl-list">
                  <li v-for="(item, i) in g.items" :key="item.sha" class="cl-item" :style="{ animationDelay: delay(i) }">
                    <span class="cl-item__dot" aria-hidden="true" />
                    <div class="cl-item__body">
                      <p dir="ltr">{{ item.text }}</p>
                      <div class="cl-item__meta" dir="ltr">
                        <span v-if="item.scope" class="cl-item__scope">{{ item.scope }}</span>
                        <a :href="item.url" target="_blank" rel="noopener" class="cl-item__sha" :title="t('apply.version.openCommit')">{{ item.sha }}</a>
                        <a v-if="item.pr" :href="item.pr" target="_blank" rel="noopener" class="cl-item__pr" :title="t('apply.version.openPr')"
                          ><i class="pi pi-github" aria-hidden="true" />#{{ item.pr.split('/').pop() }}</a
                        >
                        <span v-if="item.date" class="cl-item__date">{{ day(item.date) }}</span>
                      </div>
                    </div>
                  </li>
                </ul>
              </section>
            </TransitionGroup>
          </template>
        </template>
      </template>

      <div v-else class="cl-empty">
        <UpdateGlyph kind="check" size="2.4rem" />
        <b>{{ t('apply.version.noReleases') }}</b>
      </div>
    </div>

    <template #footer>
      <div class="cl-foot">
        <span v-if="changes?.partial" class="cl-foot__note">{{ t('apply.version.partial', { total: changes.total }) }}</span>
        <a v-if="changes" :href="changes.url" target="_blank" rel="noopener" class="cl-foot__gh"><i class="pi pi-github" aria-hidden="true" />{{ t('apply.version.onGithub') }}</a>
        <Button :label="t('apply.version.close')" rounded @click="visible = false" />
      </div>
    </template>
  </Dialog>
</template>

<style scoped>
.cl-head {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}
.cl-head__logo {
  width: 2.6rem;
  height: 2.6rem;
  flex: none;
  filter: drop-shadow(0 6px 12px color-mix(in srgb, var(--p-primary-color) 35%, transparent));
}
.cl-head__text {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
}
.cl-head__text b {
  font-size: 1.15rem;
  font-weight: 700;
  letter-spacing: -0.015em;
}
.cl-head__text span {
  font-size: 0.78rem;
  color: var(--p-text-muted-color);
}

.cl {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

/* iOS segmented control */
.cl-seg {
  display: flex;
  padding: 0.2rem;
  border-radius: 0.8rem;
  background: color-mix(in srgb, var(--p-text-color) 7%, transparent);
}
.cl-seg__item {
  flex: 1;
  min-width: 0;
  padding: 0.45rem 0.5rem;
  border: 0;
  border-radius: 0.62rem;
  background: transparent;
  color: var(--p-text-muted-color);
  font: inherit;
  font-size: 0.8rem;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  cursor: pointer;
  transition:
    background 0.25s,
    color 0.25s,
    box-shadow 0.25s;
}
.cl-seg__item.is-on {
  background: var(--p-content-background);
  color: var(--p-text-color);
  box-shadow:
    0 3px 8px -2px rgb(0 0 0 / 0.14),
    0 0 0 0.5px rgb(0 0 0 / 0.05);
}

/* the two versions on a soft glow of the theme colour (amber when the head is a pre-release) */
.cl-hero {
  --h: var(--p-primary-color);
  position: relative;
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 0.75rem;
  padding: 1.1rem 1.1rem 0.95rem;
  border-radius: 1.2rem;
  overflow: hidden;
  background:
    radial-gradient(120% 140% at 100% 0%, color-mix(in srgb, var(--h) 22%, transparent), transparent 60%),
    radial-gradient(90% 120% at 0% 100%, color-mix(in srgb, var(--h) 12%, transparent), transparent 65%),
    color-mix(in srgb, var(--p-text-color) 3.5%, transparent);
  box-shadow: inset 0 0 0 0.5px color-mix(in srgb, var(--h) 30%, transparent);
}
.cl-hero--pre {
  --h: #f59e0b;
}
.cl-hero__ver {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  min-width: 0;
}
.cl-hero__ver--to {
  align-items: flex-end;
  text-align: end;
}
.cl-hero__ver span {
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
}
.cl-hero__ver bdi {
  font-size: 1.45rem;
  font-weight: 750;
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}
.cl-hero__ver--to bdi {
  background: linear-gradient(135deg, var(--h), color-mix(in srgb, var(--h) 55%, var(--p-text-color)));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
.cl-hero__kind {
  margin-inline-start: 0.25rem;
  padding: 0.05rem 0.4rem;
  border-radius: 999px;
  font-style: normal;
  font-size: 0.64rem;
  color: var(--h);
  background: color-mix(in srgb, var(--h) 15%, transparent);
}
.cl-hero__arrow {
  display: grid;
  place-items: center;
  width: 2.4rem;
  height: 2.4rem;
  border-radius: 50%;
  color: #fff;
  background: linear-gradient(145deg, color-mix(in srgb, var(--h) 80%, #fff), var(--h));
  box-shadow:
    0 8px 18px -6px color-mix(in srgb, var(--h) 70%, transparent),
    inset 0 1px 0 rgb(255 255 255 / 0.4);
}
.cl-hero__arrow i {
  font-size: 0.9rem;
  animation: cl-nudge 2.2s ease-in-out infinite;
}
html[dir='rtl'] .cl-hero__arrow i {
  transform: scaleX(-1);
  animation-name: cl-nudge-rtl;
}
@keyframes cl-nudge {
  50% {
    transform: translateX(3px);
  }
}
@keyframes cl-nudge-rtl {
  0%,
  100% {
    transform: scaleX(-1);
  }
  50% {
    transform: scaleX(-1) translateX(3px);
  }
}
.cl-hero__date {
  grid-column: 1 / -1;
  margin: 0.15rem 0 0;
  font-size: 0.72rem;
  color: var(--p-text-muted-color);
  text-align: center;
}
.cl-hero__date i {
  font-size: 0.68rem;
}

.cl-notes {
  padding: 0.85rem 1rem;
  border-radius: 1rem;
  background: color-mix(in srgb, var(--p-text-color) 4%, transparent);
}
.cl-notes h4 {
  margin: 0 0 0.4rem;
  font-size: 0.82rem;
  font-weight: 650;
}
.cl-notes p {
  margin: 0;
  font-size: 0.82rem;
  line-height: 1.55;
  white-space: pre-line;
  max-height: 12rem;
  overflow: auto;
}

/* the counts, which are also the filter */
.cl-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}
.cl-chip {
  --k: var(--p-text-color);
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.32rem 0.7rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-size: 0.76rem;
  font-weight: 600;
  color: var(--k);
  background: color-mix(in srgb, var(--k) 10%, transparent);
  box-shadow: inset 0 0 0 0.5px color-mix(in srgb, var(--k) 25%, transparent);
  cursor: pointer;
  transition:
    background 0.2s,
    color 0.2s,
    transform 0.2s;
}
.cl-chip i {
  font-size: 0.72rem;
}
.cl-chip b {
  padding: 0 0.35rem;
  border-radius: 999px;
  font-size: 0.68rem;
  background: color-mix(in srgb, var(--k) 16%, transparent);
  font-variant-numeric: tabular-nums;
}
.cl-chip:hover {
  transform: translateY(-1px);
}
.cl-chip.is-on {
  color: #fff;
  background: var(--k);
  box-shadow: 0 6px 14px -6px color-mix(in srgb, var(--k) 80%, transparent);
}
.cl-chip:first-child.is-on {
  color: var(--p-content-background);
}
.cl-chip.is-on b {
  background: rgb(255 255 255 / 0.25);
}

.cl-groups {
  display: flex;
  flex-direction: column;
  gap: 1.1rem;
}
.cl-group__head {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  margin: 0 0 0.45rem;
  font-size: 0.9rem;
  font-weight: 700;
}
.cl-group__icon {
  display: grid;
  place-items: center;
  width: 1.85rem;
  height: 1.85rem;
  border-radius: 0.6rem;
  color: #fff;
  background: linear-gradient(145deg, color-mix(in srgb, var(--k) 70%, #fff), var(--k));
  box-shadow: 0 5px 12px -5px color-mix(in srgb, var(--k) 80%, transparent);
}
.cl-group__icon i {
  font-size: 0.85rem;
}
.cl-group__count {
  margin-inline-start: auto;
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
  font-variant-numeric: tabular-nums;
}
/* the rows hang on a thin rail in the group's colour */
.cl-list {
  position: relative;
  margin: 0;
  padding: 0;
  list-style: none;
}
.cl-list::before {
  content: '';
  position: absolute;
  inset-block: 0.6rem;
  inset-inline-start: 0.88rem;
  border-inline-start: 2px solid color-mix(in srgb, var(--k) 18%, transparent);
  border-radius: 2px;
}
.cl-item {
  position: relative;
  display: flex;
  gap: 0.6rem;
  padding-block: 0.45rem;
  padding-inline-end: 0.55rem;
  border-radius: 0.75rem;
  animation: cl-in 0.45s cubic-bezier(0.32, 0.72, 0, 1) both;
  transition: background 0.2s;
}
.cl-item:hover {
  background: color-mix(in srgb, var(--k) 6%, transparent);
}
.cl-item__dot {
  position: relative;
  flex: none;
  width: 1.85rem;
  display: grid;
  place-items: start center;
  padding-top: 0.42rem;
}
.cl-item__dot::after {
  content: '';
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 50%;
  background: var(--k);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--k) 18%, var(--p-content-background));
}
.cl-item__body {
  min-width: 0;
  flex: 1;
}
.cl-item__body p {
  margin: 0;
  font-size: 0.86rem;
  line-height: 1.45;
  text-align: start;
}
html[dir='rtl'] .cl-item__body p,
html[dir='rtl'] .cl-item__meta {
  text-align: right;
  justify-content: flex-end;
}
.cl-item__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem;
  margin-top: 0.22rem;
  font-size: 0.7rem;
  color: var(--p-text-muted-color);
}
.cl-item__scope {
  padding: 0.02rem 0.42rem;
  border-radius: 0.4rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.66rem;
  color: var(--k);
  background: color-mix(in srgb, var(--k) 10%, transparent);
}
.cl-item__sha,
.cl-item__pr {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  color: var(--p-text-muted-color);
  text-decoration: none;
}
.cl-item__sha:hover,
.cl-item__pr:hover {
  color: var(--p-primary-color);
}
.cl-item__pr i {
  font-size: 0.68rem;
}
@keyframes cl-in {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
}

.cl-group-enter-active {
  transition:
    opacity 0.3s,
    transform 0.4s cubic-bezier(0.32, 0.72, 0, 1);
}
.cl-group-enter-from {
  opacity: 0;
  transform: translateY(8px);
}
.cl-group-leave-active {
  display: none;
}

/* loading shimmer */
.cl-skel {
  display: flex;
  flex-direction: column;
  gap: 0.7rem;
}
.cl-skel span {
  display: block;
  border-radius: 999px;
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 25%,
    color-mix(in srgb, var(--p-text-color) 12%, transparent) 50%,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 75%
  );
  background-size: 300% 100%;
  animation: cl-shimmer 1.4s linear infinite;
}
.cl-skel__chips {
  display: flex;
  gap: 0.4rem;
}
.cl-skel__chips span {
  width: 5.5rem;
  height: 1.7rem;
}
.cl-skel__row {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  padding-inline-start: 2.4rem;
}
.cl-skel__row span:first-child {
  width: var(--w);
  height: 0.8rem;
}
.cl-skel__row span:last-child {
  width: 30%;
  height: 0.6rem;
}
@keyframes cl-shimmer {
  to {
    background-position: -300% 0;
  }
}

.cl-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.45rem;
  padding: 1.6rem 1rem;
  text-align: center;
}
.cl-empty span {
  font-size: 0.8rem;
  color: var(--p-text-muted-color);
}

.cl-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  width: 100%;
}
.cl-foot__note {
  flex-basis: 100%;
  font-size: 0.72rem;
  color: var(--p-text-muted-color);
}
.cl-foot__gh {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  margin-inline-end: auto;
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--p-primary-color);
  text-decoration: none;
}
.cl-foot__gh:hover {
  text-decoration: underline;
}
.cl-foot > :last-child {
  margin-inline-start: auto;
}

@media (max-width: 480px) {
  .cl-hero {
    padding: 0.95rem 0.85rem 0.85rem;
  }
  .cl-hero__ver bdi {
    font-size: 1.15rem;
  }
}
@media (prefers-reduced-motion: reduce) {
  .cl-item,
  .cl-hero__arrow i,
  .cl-skel span {
    animation: none;
  }
}
</style>

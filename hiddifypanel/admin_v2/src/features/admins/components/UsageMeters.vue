<template>
  <div class="meters" :class="{ 'meters--large': large }">
    <!-- (the hints on the label and the bar, not the cell: not over the badges, which have their own cards) -->
    <div v-for="row in rows" :key="row.key" class="meter">
      <span class="meter__label"><i :class="row.icon" />{{ row.label }}</span>
      <div class="meter__bar">
        <!-- its card: what it counts, the number, and what is used, the limit and what is left -->
        <MeterTip class="meter__tip" :tone="row.key" :title="row.label" :value="row.text" :note="row.note" :facts="row.facts">
          <MeterBar :used="row.used" :max="row.max" :text="row.text" :label="row.label" :size="large ? 'lg' : 'md'" :zero-limit="split || (row.key !== 'traffic' && !!limits)" :variant="row.key === 'online' ? 'count' : undefined" :reserve-end="!!row.gift || !!row.shared" fit />
        </MeterTip>
        <!-- No limit of its own: it spends the quota of an agent above it (its limit shown is what is left there) -->
        <MeterTip v-if="row.shared" class="meter__badge meter__badge--shared" tone="shared" :title="t('admins.meter.sharedTitle')" :label="row.label" :label-tone="row.key" :value="row.shared.value" :note="row.shared.note" :items="row.shared.items" :extra="row.shared.more" :more-text="(n: number) => t('admins.meter.more', { n })" :close-label="t('common.close')" keep-order>
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <path d="M8 2.2 11.6 6H9.2v3.4a2.6 2.6 0 0 1-2.6 2.6H4v-1.9h2.6a.7.7 0 0 0 .7-.7V6H4.4Z" />
          </svg>
        </MeterTip>
        <!-- Part of this limit is the super admin's gift: a small gift on the meter of the one who got it -->
        <MeterTip v-if="row.gift" class="meter__badge meter__gift" tone="gift" :title="t('admins.meter.giftTitle')" :label="row.label" :label-tone="row.key" :value="row.gift.value" :note="row.gift.note">
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <rect class="meter__gift-box" x="2.5" y="7" width="11" height="7" rx="1.2" />
            <rect class="meter__gift-lid" x="1.5" y="4.6" width="13" height="3" rx="1" />
            <rect class="meter__gift-ribbon" x="7.1" y="4.6" width="1.8" height="9.4" />
            <path class="meter__gift-bow" d="M8 4.6C6.9 2.6 4.6 2.2 4.4 3.5 4.2 4.6 6.4 4.7 8 4.6Zm0 0c1.1-2 3.4-2.4 3.6-1.1.2 1.1-2 1.2-3.6 1.1Z" />
          </svg>
        </MeterTip>
      </div>
    </div>
    <!-- An agent with sub-admins: above, only its own; here, what it gave them of its quotas (gray, dashed) -->
    <template v-if="given">
      <!-- (on wide screens in the cell under Online: its users online are not a quota; the others stay under their columns) -->
      <span class="meters__given-title"><i class="pi pi-sitemap" /><span class="meters__given-text">{{ givenTitle }}</span></span>
      <div v-for="row in given" :key="`given-${row.key}`" class="meter meter--given">
        <span class="meter__label meter__label--given"><i :class="row.icon" />{{ row.label }}</span>
        <MeterTip class="meter__given-tip" tone="given" :title="t('admins.meter.given')" :label="row.label" :label-tone="row.key" :value="row.text" :note="t(isSuper ? 'admins.meter.superGivenNote' : 'admins.meter.givenNote')" :items="row.items" :more-text="(n: number) => t('admins.meter.more', { n })" :close-label="t('common.close')">
          <MeterBar :used="row.used" :max="row.max" :text="row.text" :label="`${t('admins.meter.given')}: ${row.label}`" :size="large ? 'md' : 'sm'" variant="given" fit />
        </MeterTip>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import MeterBar from '@/shared/components/MeterBar.vue'
import MeterTip, { type MeterTipFact, type MeterTipItem } from '@/features/admins/components/MeterTip.vue'
import { formatCount, formatGb } from '@/shared/utils/format-metrics'
import type { AdminLimits, AdminStats, QuotaKey } from '@/features/admins/api'
import { relativeDays } from '@/features/users/format'

const props = defineProps<{
  stats: AdminStats
  /** Null: no limits (super admin). */
  limits: AdminLimits | null
  /** Days to the next reset of the traffic (null or left out: it never resets). */
  daysToReset?: number | null
  /** Its sub-admins: with some, its own use and what it gave them are shown apart. */
  subAdmins?: number
  large?: boolean
}>()

const { t, locale } = useI18n()

function gb(value: number): string {
  return formatGb(value, value >= 100 ? 0 : 1)
}

/** `1.2 / 10 GB`: the unit once when both sides share it. */
function trafficText(used: number, max: number | null | undefined): string {
  const a = gb(used)
  if (max === 0 && split.value) return `${a} / ${gb(0)}`
  if (!max) return `${a} / ∞`
  const b = gb(max)
  const unitA = a.split(' ')[1]
  return unitA && unitA === b.split(' ')[1] ? `${a.split(' ')[0]} / ${b}` : `${a} / ${b}`
}

function countText(used: number, max: number | null | undefined): string {
  // (a count limit of 0 is a limit of nothing, not no limit; only traffic 0 means no limit)
  return `${formatCount(used)} / ${max ? formatCount(max) : max === 0 && !!props.limits ? '0' : '∞'}`
}

/** Apart, its own meter is against what is left for itself: its limit less what it gave its sub-admins (500 GB, 250
 *  given: its own use of 250 GB). No limit stays no limit. */
function room(key: QuotaKey, limit: number | null | undefined): number | null | undefined {
  if (!split.value || !limit) return limit
  return Math.max(0, Math.round((limit - (props.stats.quota_given?.[key] ?? 0)) * 1000) / 1000)
}

function quota(key: QuotaKey, fallback: number): number {
  return (apart.value ? props.stats.quota_own?.[key] : props.stats.quota_used?.[key]) ?? fallback
}

/** What it gave its sub-admins out of its quotas: only that amount (no limit beside it, no fill: it is not a meter of
 *  its own). What the super admin gave them on top is not in it: it shows on their own meters, as their gift. */
const given = computed(() => {
  const g = props.stats.quota_given
  if (!(split.value || superGives.value) || !g) return null
  return (
    [
      { key: 'active', icon: 'pi pi-bolt', used: g.max_active_users, max: props.limits?.max_active_users },
      { key: 'total', icon: 'pi pi-users', used: g.max_users, max: props.limits?.max_users },
      { key: 'traffic', icon: 'pi pi-arrow-right-arrow-left', used: g.max_total_usage_GB, max: props.limits?.max_total_usage_GB },
    ] as const
  ).map((row) => ({
    ...row,
    label: t(`admins.meter.${row.key}`),
    text: givenText(row.key === 'traffic' ? 'max_total_usage_GB' : row.key === 'total' ? 'max_users' : 'max_active_users', row.used),
    items: givenTo(row.key === 'traffic' ? 'max_total_usage_GB' : row.key === 'total' ? 'max_users' : 'max_active_users', row.used),
  }))
})

/** `200`; the super admin's, with an agent given no limit: `200 + ∞` (only that: `∞`). */
function givenText(key: QuotaKey, value: number): string {
  const fmt = (v: number) => (key === 'max_total_usage_GB' ? gb(v) : formatCount(v))
  if (!props.stats.quota_given_unlimited?.[key]) return fmt(value)
  return value > 0 ? `${fmt(value)} + ∞` : '∞'
}

/** Which sub-agents got it, and how much each (its limit; its use where it has no limit of its own; the super admin's:
 *  no limit, `∞`, and its gifts to agents further down). */
function givenTo(key: QuotaKey, whole: number): MeterTipItem[] {
  // only those that got some of it (none: the card has no list)
  return (props.stats.quota_given_to ?? [])
    .filter((sub) => sub[key] === null || (sub[key] ?? 0) > 0)
    .map((sub) => {
      const part = sub[key]
      return {
        name: sub.name,
        value: part === null ? '∞' : key === 'max_total_usage_GB' ? gb(part) : formatCount(part),
        ratio: part === null ? 1 : whole > 0 ? Math.min(1, part / whole) : 0,
        tag: sub.gift ? t('admins.meter.giftTag') : part === null ? t('admins.form.noLimit') : sub.by_use[key] ? t('admins.meter.byUse') : undefined,
      }
    })
}

/** The title on two lines where it sits in the narrow cell: its last word below (Given to / Sub-Agents). */
const givenTitle = computed(() => t('admins.meter.given').replace(/\s+(\S+)$/, '\n$1'))

/** A super admin (no limits of its own): its meters show its own use (the users it made itself), and a given row tells
 *  what it handed out. */
const isSuper = computed(() => !props.limits)
const superGives = computed(() => isSuper.value && !!props.subAdmins && !!props.stats.quota_given_to?.length && !!props.stats.quota_own)
/** Its own use above, what it gave below (an agent with sub-agents, or the super admin). */
const apart = computed(() => split.value || superGives.value)

/** Shown apart: an agent with sub-admins (not a super admin: no quotas to give out of), when the server sends the parts. */
const split = computed(() => !!props.limits && !!props.subAdmins && !!props.stats.quota_own && !!props.stats.quota_given)

const rows = computed(() =>
  (
    [
      // (no limit: only how many are online)
      { key: 'online', icon: 'pi pi-wifi', used: apart.value ? (props.stats.online_own ?? props.stats.online) : props.stats.online, max: null },
      // Quotas: what is used of them, the sub-admins' quotas included (they leave this one's at once); apart, its own
      { key: 'active', icon: 'pi pi-bolt', used: quota('max_active_users', props.stats.active), max: room('max_active_users', limitOf('max_active_users', props.stats.active)) },
      { key: 'total', icon: 'pi pi-users', used: quota('max_users', props.stats.total), max: room('max_users', limitOf('max_users', props.stats.total)) },
      { key: 'traffic', icon: 'pi pi-arrow-right-arrow-left', used: quota('max_total_usage_GB', props.stats.usage_GB), max: room('max_total_usage_GB', limitOf('max_total_usage_GB', props.stats.usage_GB)) },
    ] as const
  ).map((row) => ({
    ...row,
    label: t(`admins.meter.${row.key}`),
    note: t(`admins.meter.${row.key}Note`),
    facts: factsOf(row.key, row.used, row.max),
    text: row.key === 'online' ? formatCount(row.used) : row.key === 'traffic' ? trafficText(row.used, row.max) : countText(row.used, row.max),
    gift: giftText(row.key),
    shared: sharedText(row.key),
  })),
)

const FIELD: Partial<Record<'online' | 'active' | 'total' | 'traffic', QuotaKey>> = { active: 'max_active_users', total: 'max_users', traffic: 'max_total_usage_GB' }

/** Whose quota it spends, with no limit of its own (null: its own limit, or no limit up to the super admin). */
function sharedFrom(key: QuotaKey): string | null {
  const from = props.stats.quota_shared_from?.[key]
  const reach = props.stats.quota_left?.[key] != null || !!props.stats.quota_shared?.[key]?.unlimited
  // ('': an agent above the viewer, not named)
  return from != null && props.limits && !props.limits[key] && reach ? from : null
}

/** It shares a quota that has no limit (no agent above it has one): its meter stays "no limit". */
function sharesUnlimited(key: QuotaKey): boolean {
  return !!sharedFrom(key) && !!props.stats.quota_shared?.[key]?.unlimited
}

/** Its limit; with none of its own, what it can reach: what it used of the quota it shares, and what is left there. */
function limitOf(key: QuotaKey, fallback: number): number | null | undefined {
  // (a traffic limit of 0 is no limit)
  const own = key === 'max_total_usage_GB' && !props.limits?.[key] ? null : props.limits?.[key]
  if (!sharedFrom(key) || sharesUnlimited(key)) return own
  return Math.round(((props.stats.quota_used?.[key] ?? fallback) + Math.max(0, props.stats.quota_left?.[key] ?? 0)) * 1000) / 1000
}

/** Its card's lines: used, its limit (or none) and what is left; traffic: when it next goes back to zero. */
function factsOf(key: 'online' | 'active' | 'total' | 'traffic', used: number, max: number | null | undefined): MeterTipFact[] {
  if (key === 'online') return []
  const fmt = (v: number) => (key === 'traffic' ? gb(v) : formatCount(v))
  const limited = !!max || (max === 0 && (split.value || (key !== 'traffic' && !!props.limits)))
  const field = FIELD[key]!
  // apart: its whole limit, what of it went to its sub-agents, and what is left for itself (its meter's limit)
  const given = split.value && limited ? (props.stats.quota_given?.[field] ?? 0) : 0
  const whole = limitOf(field, used)
  const facts: MeterTipFact[] = [
    { label: t('admins.meter.factUsed'), value: fmt(used) },
    { label: t('admins.meter.factLimit'), value: limited ? fmt(whole ?? max ?? 0) : t('admins.form.noLimit') },
  ]
  if (given > 0) facts.push({ label: t('admins.meter.given'), value: fmt(given) })
  if (limited) facts.push({ label: t('admins.meter.factLeft'), value: fmt(Math.max(0, (max ?? 0) - used)), strong: true })
  if (key === 'traffic' && props.daysToReset != null) facts.push({ label: t('admins.meter.factNextReset'), value: relativeDays(props.daysToReset, locale.value) })
  return facts
}

/** Its card: `980 GB left`, `No limit of its own: it spends Full's quota` (null with a limit of its own). */
function sharedText(key: 'online' | 'active' | 'total' | 'traffic'): { value: string; note: string; items: MeterTipItem[]; more: number } | null {
  const field = FIELD[key]
  const from = field && sharedFrom(field)
  if (!field || from == null) return null
  const fmt = (v: number) => (field === 'max_total_usage_GB' ? gb(v) : formatCount(v))
  const left = Math.max(0, props.stats.quota_left?.[field] ?? 0)
  // who it is shared with: first the one whose quota it is (what is used of its limit), then each one that spends it
  const shared = props.stats.quota_shared?.[field]
  const unlimited = !!shared?.unlimited
  // (no limit: the bars show each one's part of what is used there)
  // (the holder above the viewer: not named, its limit and use not known; the bars: each one's part of all theirs)
  const seen = !!shared?.holder
  const theirs = shared ? shared.sharers.reduce((sum, sub) => sum + sub.used, 0) : 0
  const whole = shared ? (!seen ? theirs : unlimited ? (shared.used ?? 0) : (shared.limit ?? 0)) : 0
  const holderRow: MeterTipItem[] =
    shared && seen
      ? [
          {
            name: shared.holder!,
            value: field === 'max_total_usage_GB' ? trafficText(shared.used ?? 0, unlimited ? null : shared.limit) : countText(shared.used ?? 0, unlimited ? null : shared.limit),
            ratio: unlimited ? 0 : (shared.limit ?? 0) > 0 ? Math.min(1, (shared.used ?? 0) / shared.limit!) : 0,
            tag: t('admins.meter.quotaOwner'),
          },
        ]
      : []
  const items: MeterTipItem[] = shared
    ? [
        ...holderRow,
        ...shared.sharers.map((sub) => ({
          name: sub.name,
          value: fmt(sub.used),
          ratio: whole > 0 ? Math.min(1, sub.used / whole) : 0,
          tag: sub.self ? t('admins.meter.thisAgent') : undefined,
        })),
      ]
    : []
  const note = !from ? t('admins.meter.sharedNoteAbove') : t(unlimited ? 'admins.meter.sharedUnlimitedNote' : 'admins.meter.sharedNote', { name: from })
  return { value: unlimited ? t('admins.form.noLimit') : t('admins.meter.sharedLeft', { left: fmt(left) }), note, items, more: shared?.more ?? 0 }
}

/** Its card: `1 of 100`, the part of its limit the super admin gave it (null with none). */
function giftText(key: 'online' | 'active' | 'total' | 'traffic'): { value: string; note: string } | null {
  const field = FIELD[key]
  const gift = field ? (props.limits?.gifts?.[field] ?? 0) : 0
  const limit = field ? props.limits?.[field] : 0
  if (!field || gift <= 0 || !limit) return null
  const fmt = (v: number) => (field === 'max_total_usage_GB' ? gb(v) : formatCount(v))
  return { value: t('admins.meter.giftOf', { gift: fmt(gift), limit: fmt(limit) }), note: t('admins.meter.giftNote') }
}
</script>

<style scoped>
/* Phones: one meter per line (label beside the bar); tablets: two per row; desktop: side by side (label above). */
.meters {
  display: grid;
  gap: 0.45rem;
  min-width: 11.5rem;
}
.meter {
  display: grid;
  grid-template-columns: 5.25rem minmax(0, 1fr);
  align-items: center;
  gap: 0.5rem;
  font-size: 0.78rem;
}
.meter__label {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  min-width: 0;
  color: var(--p-text-muted-color);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.meter__label i {
  font-size: 0.7rem;
}

@media (min-width: 480px) and (max-width: 860px) {
  .meters {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.5rem 1rem;
  }
  .meter {
    grid-template-columns: 4.5rem minmax(0, 1fr);
  }
}
@media (min-width: 861px) {
  .meters {
    /* the same four columns in every row (nothing in a cell may widen its column: the meters line up row to row) */
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.4rem 0.75rem;
  }
  .meter {
    grid-template-columns: 1fr;
    gap: 0.25rem;
  }
}

/* The super admin's gift: a small white badge with a pale red gift, on the meter's corner */
.meter__bar {
  position: relative;
  min-width: 0;
}
.meter__bar :deep(.meter__badge) {
  position: absolute;
  top: -0.55rem;
  inset-inline-end: -0.4rem;
  display: grid;
  place-items: center;
  width: 1.3rem;
  height: 1.3rem;
  border-radius: 50%;
  background: #fff;
  box-shadow:
    0 0 0 1px rgba(239, 68, 68, 0.22),
    0 1px 3px rgba(15, 23, 42, 0.16);
  cursor: help;
  /* a soft spring, only a little larger: under the mouse, and while its card is open (a tap on a phone) */
  transition:
    transform 0.35s cubic-bezier(0.25, 1.4, 0.4, 1),
    box-shadow 0.25s ease;
}
.meter__bar :deep(.meter__tip),
.meter--given :deep(.meter__given-tip) {
  display: block;
  min-width: 0;
}
@media (hover: hover) {
  .meter__bar :deep(.meter__badge:hover) {
    transform: scale(1.08);
  }
}
.meter__bar :deep(.meter__badge.mtip-anchor--open),
.meter__bar :deep(.meter__badge:focus-visible) {
  transform: scale(1.08);
  outline: none;
}
.meter__bar :deep(.meter__badge) svg {
  width: 0.88rem;
  height: 0.88rem;
}
/* sharing the quota of an agent above: the same badge, a blue arrow up */
.meter__bar :deep(.meter__badge--shared) {
  box-shadow:
    0 0 0 1px rgba(59, 130, 246, 0.25),
    0 1px 3px rgba(15, 23, 42, 0.16);
}
.meter__bar :deep(.meter__badge--shared) svg {
  fill: #3b82f6;
}
.meter__gift-box {
  fill: #fecaca;
}
.meter__gift-lid {
  fill: #fca5a5;
}
.meter__gift-ribbon,
.meter__gift-bow {
  fill: #ef4444;
}

/* What the agent gave its sub-admins: under its own meters, a small title over the row */
.meters__given-title {
  grid-column: 1 / -1;
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  margin-top: 0.15rem;
  font-size: 0.68rem;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--p-text-muted-color);
}
.meters__given-title i {
  font-size: 0.66rem;
}
.meter__label--given {
  opacity: 0.8;
}
/* Two per row (phones, tablets): the title takes Online's cell, so each given meter sits under its own (Active beside
   the title, then Total and Traffic) */
@media (min-width: 480px) and (max-width: 860px) {
  .meters:not(.meters--large) .meters__given-title {
    grid-column: auto;
    align-self: center;
    margin-top: 0;
    min-width: 0;
    line-height: 1.25;
  }
}

/* Wide screens: the title in the cell under Online, on the line of the given meters (their labels are left out: the
   columns tell them), and a dashed arrow from each meter above down to what of it was given */
@media (min-width: 861px) {
  .meters:not(.meters--large) .meters__given-title {
    grid-column: auto;
    align-self: center;
    margin-top: 0.85rem;
    /* on two lines: its last word below */
    align-items: center;
    line-height: 1.2;
    min-width: 0;
  }
  .meters:not(.meters--large) .meters__given-text {
    white-space: pre-line;
    min-width: 0;
    overflow-wrap: anywhere;
  }

  .meters:not(.meters--large) .meter__label--given {
    display: none;
  }
  .meters:not(.meters--large) .meter--given {
    position: relative;
    margin-top: 0.85rem;
  }
  .meters:not(.meters--large) .meter--given::before,
  .meters:not(.meters--large) .meter--given::after {
    content: '';
    position: absolute;
    left: 50%;
    pointer-events: none;
  }
  /* the shaft */
  .meters:not(.meters--large) .meter--given::before {
    top: -1.05rem;
    height: 0.8rem;
    border-left: 1.5px dashed rgba(120, 125, 140, 0.6);
    transform: translateX(-0.75px);
  }
  /* the head */
  .meters:not(.meters--large) .meter--given::after {
    top: -0.38rem;
    border: 4px solid transparent;
    border-top: 5px solid rgba(120, 125, 140, 0.75);
    border-bottom: 0;
    transform: translateX(-50%);
  }
}

/* Large (My account) */
.meters--large {
  gap: 0.9rem 1.5rem;
}
.meters--large .meter {
  grid-template-columns: 1fr;
  gap: 0.4rem;
  font-size: 0.9rem;
}
@media (min-width: 861px) {
  .meters--large {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

</style>

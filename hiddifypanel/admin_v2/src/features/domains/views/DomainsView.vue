<template>
  <div class="dm-page">
    <div class="dm-head">
      <PageHeader :title="t('domains.title')" :subtitle="t('domains.subtitle')" />
      <Button icon="pi pi-plus" :label="t('domains.add')" class="dm-head__add" @click="wizardVisible = true" />
    </div>

    <ApplyNotice v-model="pendingApply" />

    <div v-if="loading" class="dm-list">
      <Skeleton v-for="i in 3" :key="i" height="6rem" border-radius="16px" />
    </div>
    <Message v-else-if="loadError" severity="error" :closable="false">{{ loadError }}</Message>

    <template v-else-if="state">
      <!-- Search and filters: one row of same-shaped pills -->
      <div class="dm-filters">
        <IconField v-if="state.domains.length > 4" class="dm-filters__search">
          <InputIcon class="pi pi-search" />
          <InputText v-model="search" :placeholder="t('domains.search')" fluid />
        </IconField>
        <button
          v-for="s in stats"
          :key="s.key"
          type="button"
          class="dm-pill dm-stat"
          :class="[`dm-stat--${s.key}`, { 'dm-pill--on': tlsFilter === s.key }]"
          :aria-pressed="tlsFilter === s.key"
          @click="tlsFilter = tlsFilter === s.key ? null : s.key"
        >
          <i :class="s.icon" />
          <b>{{ s.n }}</b>
          <span>{{ t(`domains.stats.${s.key}`) }}</span>
        </button>
        <template v-if="state.domains.length > 4">
          <button
            v-for="k in presentKinds"
            :key="k"
            type="button"
            class="dm-pill dm-kind-chip"
            :class="{ 'dm-pill--on': kindFilter === k }"
            :style="{ '--tone': KIND_META[k].color }"
            :aria-pressed="kindFilter === k"
            @click="kindFilter = kindFilter === k ? null : k"
          >
            <i :class="KIND_META[k].icon" aria-hidden="true" />
            <span>{{ t(`domains.kind.${k}.name`) }}</span>
          </button>
        </template>
      </div>

      <ListFilterStatus :shown="rows.length" :total="state.domains.length" :active="filtering" @reset="resetFilters" />
      <p class="dm-howto"><i class="pi pi-sort-alt" /><IconText :text="filtering ? t('domains.howtoFiltered') : t('domains.howto')" /></p>

      <TransitionGroup name="dm-row" tag="ol" class="dm-list" :class="{ 'dm-list--moving': rowDrag.moving.value, 'dm-list--settling': rowDrag.settling.value }">
        <li
          v-for="d in rows"
          :key="d.id"
          class="dm-row"
          :data-domain-id="d.id"
          :style="[{ '--kind-color': KIND_META[kindOf(d.mode)].color }, rowDrag.styleOf(d.id)]"
          :class="{
            'dm-row--minor': isFakeProxyMode(d.fake_mode),
            'dm-row--dead': dnsProblems.has(d.id),
            'dm-row--new': d.id === justChanged,
            'dm-row--lifted': d.id === rowDrag.lifted.value,
            'dm-row--held': d.id === rowDrag.held.value,
            'dm-row--bumped': d.id === rowDrag.bumped.value,
          }"
        >
          <!-- Head: order, type, the address (copy) and its badges; the actions at the far side -->
          <div class="dm-row__head">
            <div class="dm-row__order">
              <span
                v-if="!filtering"
                class="dm-row__handle"
                role="button"
                tabindex="0"
                :aria-label="t('domains.drag')"
                aria-keyshortcuts="ArrowUp ArrowDown"
                v-tooltip.top="t('domains.drag')"
                @pointerdown="!busy && rowDrag.start($event, d.id, rows.map((r) => r.id))"
                @keydown.up.prevent="!busy && rowDrag.lifted.value === null && position(d) > 0 && move(d, -1)"
                @keydown.down.prevent="!busy && rowDrag.lifted.value === null && position(d) < state.domains.length - 1 && move(d, 1)"
              ><i class="pi pi-bars" /></span>
              <span
                class="dm-row__n"
                :aria-label="pinned(d) ? `${position(d) + 1} · ${t('domains.pinnedTop')}` : undefined"
                v-tooltip.top="pinned(d) ? t('domains.pinnedTop') : undefined"
                >{{ position(d) + 1 }}<i v-if="pinned(d)" class="pi pi-thumbtack dm-row__pin" aria-hidden="true"
              /></span>
            </div>

            <span class="dm-row__icon" v-tooltip.top="t(`domains.kind.${kindOf(d.mode)}.name`)"><i :class="KIND_META[kindOf(d.mode)].icon" /></span>

            <div class="dm-row__main">
              <div class="dm-row__title">
                <button
                  v-if="d.domain"
                  type="button"
                  class="dm-row__copy"
                  :aria-label="t('domains.copyDomain')"
                  v-tooltip.top="copiedId === d.id ? t('common.copied') : t('domains.copyDomain')"
                  @click="copyAddress(d)"
                ><i :class="copiedId === d.id ? 'pi pi-check' : 'pi pi-copy'" /></button>
                <a v-if="d.panel_link" :href="d.panel_link" class="dm-row__domain" dir="ltr" target="_blank" rel="noopener" v-tooltip.top="t('domains.openPanel')">{{ d.domain }}</a>
                <span v-else class="dm-row__domain" dir="ltr">{{ d.domain || t('domains.noName') }}</span>
                <span v-if="d.alias && d.alias !== d.domain" class="dm-row__alias"><IconText :text="d.alias" /></span>
              </div>
              <div class="dm-row__chips">
                <!-- Not in DNS any more, or pointing to another server: first, since nothing else of the row matters then -->
                <button v-if="dnsProblems.has(d.id)" type="button" class="dm-badge dm-badge--dns" v-tooltip.top="dnsTip(d)" @click="openIps(d)">
                  <i :class="DNS_ICON[dnsProblems.get(d.id)!.kind]" /><span>{{ t(`domains.dns.${dnsProblems.get(d.id)!.kind}`) }}</span>
                </button>
                <span class="dm-badge dm-badge--kind">{{ t(`domains.kind.${kindOf(d.mode)}.name`) }}</span>
                <span
                  v-if="d.tls.needs_valid"
                  class="dm-badge"
                  :class="`dm-tls--${certState(d)}`"
                  v-tooltip.top="tlsTip(d)"
                >
                  <i :class="certIcon(d)" />
                  {{ certLabel(d) }}
                  <template v-if="d.tls.status === 'valid' && expiresIn(d) !== null"> · {{ t('domains.tls.expiresIn', { n: expiresIn(d) }) }}</template>
                </span>
                <!-- A failed certificate: why, in a few words; the rest opens under the row (the row keeps its height) -->
                <button
                  v-if="certFailed(d)"
                  type="button"
                  class="dm-cert-why"
                  :class="{ 'dm-cert-why--open': certOpen.has(d.id) }"
                  :aria-expanded="certOpen.has(d.id)"
                  :aria-controls="`dm-cert-${d.id}`"
                  @click="toggleCert(d.id)"
                >
                  <span class="dm-cert-why__kind">{{ isRateLimited(d) ? t('domains.tls.rateLimited') : t(`domains.certError.${certKind(d)}.title`) }}</span>
                  <span class="dm-cert-why__more">{{ certOpen.has(d.id) ? t('domains.certError.showLess') : t('domains.certError.showMore') }}<i class="pi pi-chevron-down" /></span>
                </button>
                <!-- No certificate of its own: its TLS mode, each in its own colour (Valid is the certificate badge above) -->
                <span v-else class="dm-badge dm-mode" :class="`dm-mode--${isFakeProxyMode(d.fake_mode) ? 'proxy' : d.fake_mode}`" v-tooltip.top="modeTip(d)">
                  <i :class="MODE_ICON[d.fake_mode] ?? 'pi pi-eye-slash'" />{{ t(`domains.tlsMode.${d.fake_mode}`) }}
                </span>
                <span v-if="d.ech" class="dm-badge dm-badge--soft"><i class="pi pi-envelope" />ECH</span>
                <span v-if="d.resolve_ip" class="dm-badge dm-badge--soft"><i class="pi pi-search" />{{ t('domains.badge.resolveIp') }}</span>
                <span v-if="d.cdn_ip && d.fake_mode === 'valid'" class="dm-badge dm-badge--soft" v-tooltip.top="d.cdn_ip"><i class="pi pi-map-marker" />{{ t('domains.badge.cdnIp') }}</span>
                <span v-if="d.tls_port" class="dm-badge dm-badge--port" dir="ltr">TLS :{{ d.tls_port }}</span>
                <span v-if="d.http_port" class="dm-badge dm-badge--port" dir="ltr">HTTP :{{ d.http_port }}</span>
                <span v-if="d.mode === 'cdn' && d.servernames" class="dm-badge dm-badge--soft" dir="ltr" v-tooltip.top="t('domains.badge.frontingHint')"><i class="pi pi-id-card" />{{ d.servernames.split(',')[0] }}<template v-if="d.servernames.split(',').length > 1"> +{{ d.servernames.split(',').length - 1 }}</template></span>
                <span v-if="d.server_domain_id" class="dm-badge dm-badge--soft" dir="ltr"><i class="pi pi-arrow-right" />{{ domainName(d.server_domain_id) }}</span>
                <span v-if="d.download_domain_id" class="dm-badge dm-badge--soft" dir="ltr"><i class="pi pi-download" />{{ domainName(d.download_domain_id) }}</span>
              </div>
              <!-- Its proxies and the configs it shows, side by side on one wrapping line (no empty room around them) -->
              <!-- Proxies (chosen or "automatic") and "show configs of", all in the middle block -->
              <div v-if="hasChosenProxies(d) || (!isFakeProxyMode(d.fake_mode) && (d.mode !== 'sub_link_only' || showsConfigs(d)))" class="dm-row__lines">
                <div v-if="hasChosenProxies(d)" class="dm-row__line">
                  <span class="dm-row__key"><i class="pi pi-sitemap" />{{ t('domains.field.proxies') }}</span>
                  <span v-for="p in proxiesOf(d)" :key="p.id" class="dm-proxy" :class="{ 'dm-proxy--off': !p.enabled }">
                    <span class="dm-proxy__kind">{{ p.kind === 'sni' ? 'SNI' : p.kind === 'ip' ? 'IP' : 'L7' }}</span>{{ p.name }}
                  </span>
                </div>
                <div v-else-if="!isFakeProxyMode(d.fake_mode) && d.mode !== 'sub_link_only'" class="dm-row__line">
                  <span class="dm-row__key"><i class="pi pi-sitemap" />{{ t('domains.field.proxies') }}</span>
                  <span class="dm-row__auto">{{ t('domains.proxies.autoShort') }}</span>
                </div>
                <div v-if="!isFakeProxyMode(d.fake_mode) && showsConfigs(d)" class="dm-row__line">
                  <span class="dm-row__key"><i class="pi pi-eye" />{{ t('domains.field.showDomains') }}</span>
                  <template v-if="d.show_domain_ids.length">
                    <span v-for="id in d.show_domain_ids.slice(0, 4)" :key="id" class="dm-proxy" dir="ltr">{{ showName(id) }}</span>
                    <span v-if="d.show_domain_ids.length > 4" class="dm-row__auto">+{{ d.show_domain_ids.length - 4 }}</span>
                  </template>
                  <span v-else class="dm-row__auto">{{ t('domains.field.showAll') }}</span>
                </div>
              </div>
            </div>

            <div class="dm-row__side">
              <Button
                v-if="canGetCert(d)"
                :label="t('domains.getCert')"
                icon="pi pi-verified"
                size="small"
                :severity="d.tls.status === 'valid' ? 'secondary' : 'success'"
                outlined
                class="dm-row__cert"
                :disabled="certState(d) === 'running'"
                @click="openCert(d)"
              />
              <div class="dm-row__actions">
                <Button v-if="d.domain" icon="pi pi-compass" text rounded severity="secondary" :aria-label="t('domains.ips.title')" v-tooltip.top="t('domains.ips.title')" @click="openIps(d)" />
                <Button icon="pi pi-pencil" text rounded :aria-label="t('common.edit')" v-tooltip.top="t('common.edit')" @click="openEdit(d)" />
                <Button icon="pi pi-ellipsis-v" text rounded severity="secondary" :aria-label="t('domains.more')" aria-haspopup="true" @click="openMenu($event, d)" />
              </div>
            </div>
          </div>

          <!-- The last certificate request failed: shown on the row, not only in the badge's tooltip -->
          <!-- The whole story, opened from "Show more": why it failed, the steps that fix it, the CA's own message -->
          <Transition name="dm-cert">
            <section v-if="certFailed(d) && certOpen.has(d.id)" :id="`dm-cert-${d.id}`" class="dm-cert" role="region" :aria-label="t('domains.tls.failed')">
              <div class="dm-cert__in">
                <header class="dm-cert__head">
                  <span class="dm-cert__icon"><i :class="isRateLimited(d) ? 'pi pi-hourglass' : 'pi pi-exclamation-triangle'" /></span>
                  <div class="min-w-0">
                    <h3 class="dm-cert__title">{{ isRateLimited(d) ? t('domains.tls.rateLimited') : t(`domains.certError.${certKind(d)}.title`) }}</h3>
                    <p class="dm-cert__lead">{{ isRateLimited(d) ? t('domains.cert.rateLimitedHint') : t(`domains.certError.${certKind(d)}.lead`, { domain: d.domain }) }}</p>
                  </div>
                </header>
                <template v-if="!isRateLimited(d)">
                  <h4 class="dm-cert__how">{{ t('domains.certError.howToFix') }}</h4>
                  <ol class="dm-cert__steps">
                    <li v-for="n in CERT_ERROR_STEPS[certKind(d)]" :key="n">{{ t(`domains.certError.${certKind(d)}.step${n}`) }}</li>
                  </ol>
                </template>
                <div class="dm-cert__foot">
                  <details v-if="certError(d)" class="dm-cert__details">
                    <summary>{{ t('domains.certError.details') }}</summary>
                    <code dir="ltr">{{ certError(d) }}</code>
                  </details>
                  <Button :label="t('domains.cert.retry')" icon="pi pi-refresh" size="small" class="dm-cert__retry" @click.stop="openCert(d)" />
                </div>
              </div>
            </section>
          </Transition>

        </li>
      </TransitionGroup>
      <ListNoMatch v-if="!rows.length" @reset="resetFilters" />
    </template>

    <Menu :key="menuKey" ref="rowMenu" :model="rowItems" popup />
    <DomainIpsDialog v-model:visible="ipsVisible" :domain-id="ipsId" />
    <DomainDialog v-model:visible="editVisible" :row="editing" :state="state" :options="options" @saved="onSaved" />
    <DomainsGuideDialog v-model:visible="guideVisible" @got-it="guideSeen" />
    <AddDomainWizard v-model:visible="wizardVisible" :state="state" @added="onAdded" @edit="openEdit" />

    <Dialog v-model:visible="certVisible" modal :draggable="false" :header="t('domains.getCert')" :style="{ width: 'min(32rem, calc(100vw - 1.5rem))' }" @after-hide="onCertClosed">
      <CertProgress v-if="certRow" :key="certKey" :domain-id="certRow.id" :domain="certRow.domain" :start="certStart" @finished="onCertFinished" />
      <!-- In the content, stuck to the bottom (as in the user form), not the dialog's footer -->
      <div class="dialog-actions flex flex-wrap items-center justify-end gap-2">
        <Button :label="certDone ? t('domains.wizard.finish') : t('domains.wizard.continueBackground')" icon="pi pi-check" @click="certVisible = false" />
      </div>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import ListFilterStatus from '@/shared/components/ListFilterStatus.vue'
import ListNoMatch from '@/shared/components/ListNoMatch.vue'
import { useHashState } from '@/shared/composables/useHashState'
import { useDragSort } from '@/shared/composables/useDragSort'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import { daysUntil, longDate } from '@/shared/utils/dates'
import Dialog from 'primevue/dialog'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Menu from 'primevue/menu'
import type { MenuItem } from 'primevue/menuitem'
import Message from 'primevue/message'
import Skeleton from 'primevue/skeleton'
import PageHeader from '@/shared/components/PageHeader.vue'
import ApplyNotice from '@/shared/components/ApplyNotice.vue'
import { useDangerConfirm } from '@/shared/composables/useDangerConfirm'
import { apiErrorMessage } from '@/core/api/client'
import { liveWatch, type Subscription } from '@/core/live/live'
import { strongerRestartMode, type RestartMode } from '@/shared/utils/restart-mode'
import AddDomainWizard from '@/features/domains/components/AddDomainWizard.vue'
import CertProgress from '@/features/domains/components/CertProgress.vue'
import DomainIpsDialog from '@/features/domains/components/DomainIpsDialog.vue'
import DomainDialog from '@/features/domains/components/DomainDialog.vue'
import { loadDomainProblems, rememberDomainWarnings } from '@/shared/composables/useDomainNotices'
import DomainsGuideDialog from '@/features/domains/components/DomainsGuideDialog.vue'
import { CERT_ERROR_STEPS, certErrorKind } from '@/features/domains/cert-error'
import { KIND_META, KINDS, TLS_ICON, domainsApi, isFakeProxyMode, kindOf, type DomainDnsProblem, type DomainKind, type DomainProxy, type DomainRow, type DomainTls, type DomainsOptions, type TlsStatus, type DomainsState } from '@/features/domains/api'
import IconText from '@/shared/components/IconText.vue'

const { t, locale } = useI18n()
const toast = useToast()
const dangerConfirm = useDangerConfirm()

/** The TLS mode's badge icon (domains without a certificate of their own) */
const MODE_ICON: Record<string, string> = { reality: 'pi pi-eye-slash', fake: 'pi pi-clone', dns: 'pi pi-database' }
const state = ref<DomainsState | null>(null)
// The notifications follow the list (a certificate obtained or failed, a domain removed)
watch(state, () => void loadDomainProblems())

/** Domains that do not work in DNS any more, by id. The list comes with what the server knows from its last check, so they are
 *  marked at once; DNS is asked again after it (seconds), which the list does not wait for. */
const dnsProblems = computed(() => new Map((state.value?.domains ?? []).flatMap((d) => (d.dns ? [[d.id, d.dns] as const] : []))))
/** What a domain's DNS answer is about: once this changes, the last answer is not about it any more */
const dnsKey = (d: DomainRow) => [d.id, d.domain, d.mode, d.fake_mode, d.cdn_ip, d.server_domain_id].join(' ')
const dnsKeys = computed(() => new Map((state.value?.domains ?? []).map((d) => [d.id, dnsKey(d)])))
const DNS_ICON: Record<DomainDnsProblem['kind'], string> = { no_dns: 'pi pi-ban', elsewhere: 'pi pi-directions-alt' }
let dnsAsked = 0
let dnsTimer: number | undefined
/** Asked again: soon when a domain could not be checked (over the minute the server keeps an answer, and wants between two
 *  failures before it marks), while something is marked (the mark goes once DNS is fixed), and now and then otherwise */
const DNS_AGAIN_MS = { unsettled: 65_000, marked: 90_000, fine: 5 * 60_000 }
/** Put the answers on the rows; not on the ones that could not be checked, nor on the ones changed since they were asked about */
function showDns(found: Map<number, DomainDnsProblem>, unsure: Set<number>, asked: Map<number, string>) {
  if (!state.value) return
  const domains = state.value.domains.map((d) => {
    const dns = found.get(d.id) ?? (unsure.has(d.id) ? d.dns : null)
    return asked.get(d.id) !== dnsKey(d) || JSON.stringify(dns) === JSON.stringify(d.dns) ? d : { ...d, dns }
  })
  if (domains.some((d, i) => d !== state.value!.domains[i])) state.value = { ...state.value, domains }
}
async function loadDnsProblems() {
  const asked = ++dnsAsked
  const keys = dnsKeys.value
  window.clearTimeout(dnsTimer)
  let unsettled = true
  try {
    const { problems, unknown } = await domainsApi.dnsProblems()
    if (asked !== dnsAsked) return
    showDns(new Map(problems.map(({ id, ...p }) => [id, p])), new Set(unknown), keys)
    unsettled = unknown.length > 0
  } catch {
    if (asked !== dnsAsked) return // the marks stay as they were
  }
  askDnsAgain(unsettled ? DNS_AGAIN_MS.unsettled : dnsProblems.value.size ? DNS_AGAIN_MS.marked : DNS_AGAIN_MS.fine)
}
function askDnsAgain(ms: number) {
  dnsTimer = window.setTimeout(() => (document.hidden ? askDnsAgain(ms) : void loadDnsProblems()), ms)
}
// Not on every new list: a new order or certificate changes nothing in DNS
watch(
  () => [...dnsKeys.value.values()].sort().join('\n'),
  (keys) => keys && void loadDnsProblems(),
)
onBeforeUnmount(() => {
  dnsAsked++ // an answer still on its way starts no timer
  window.clearTimeout(dnsTimer)
})

/** How to reorder, once in this browser: when the list first shows at least two domains (something to reorder). */
const GUIDE_KEY = 'hiddify.domains.guide.seen'
const guideVisible = ref(false)
function guideWasSeen(): boolean {
  try {
    return localStorage.getItem(GUIDE_KEY) === '1'
  } catch {
    return true // no storage: it could not be kept from showing every visit
  }
}
function guideSeen() {
  try {
    localStorage.setItem(GUIDE_KEY, '1')
  } catch {
    /* private mode */
  }
}
const stopGuideWatch = watch(state, (s) => {
  if (!s || s.domains.length < 2) return
  stopGuideWatch()
  if (!guideWasSeen()) window.setTimeout(() => (guideVisible.value = true), 700)
})
/** Loaded after the list so the page shows right away. */
const options = ref<DomainsOptions | null>(null)
const loading = ref(true)
const loadError = ref<string | null>(null)
const pendingApply = ref<RestartMode>('nothing')
const busy = ref(false)
const justChanged = ref<number | null>(null)

const search = ref('')
const kindFilter = ref<DomainKind | null>(null)
type TlsFilter = 'all' | 'valid' | 'attention' | 'decoy'
const tlsFilter = ref<TlsFilter | null>(null)
useHashState({ q: search, kind: kindFilter, tls: tlsFilter })

const editVisible = ref(false)
const editing = ref<DomainRow | null>(null)
const wizardVisible = ref(false)
const rowMenu = ref<InstanceType<typeof Menu> | null>(null)
const menuRow = ref<DomainRow | null>(null)
// Recreating the popup after each change drops its stale scroll handler/target.
const menuKey = ref(0)

const ipsVisible = ref(false)
const ipsId = ref<number | null>(null)
// The dialog asked DNS anew: the marks follow it
watch(ipsVisible, (open) => !open && void loadDnsProblems())
function openIps(d: DomainRow) {
  ipsId.value = d.id
  ipsVisible.value = true
}

const certVisible = ref(false)
const certRow = ref<DomainRow | null>(null)
const certKey = ref(0)
const certDone = ref(false)
/** Ask for a certificate when the dialog opens (false: one was just asked for by saving). */
const certStart = ref(true)


const byId = computed(() => new Map((state.value?.domains ?? []).map((d) => [d.id, d])))
const proxyById = computed(() => new Map((state.value?.meta.proxies ?? []).map((p) => [p.id, p])))

function needsAttention(d: DomainRow): boolean {
  return d.tls.needs_valid && d.tls.status !== 'valid' && !d.domain.includes('*')
}

const stats = computed(() => {
  const all = state.value?.domains ?? []
  return [
    { key: 'all' as TlsFilter, icon: 'pi pi-globe', n: all.length },
    { key: 'valid' as TlsFilter, icon: 'pi pi-verified', n: all.filter((d) => d.tls.needs_valid && d.tls.status === 'valid').length },
    { key: 'attention' as TlsFilter, icon: 'pi pi-exclamation-triangle', n: all.filter(needsAttention).length },
    { key: 'decoy' as TlsFilter, icon: 'pi pi-eye-slash', n: all.filter((d) => !d.tls.needs_valid).length },
  ].filter((s) => s.key === 'all' || s.n > 0)
})

const presentKinds = computed(() => [...KINDS, 'worker' as DomainKind].filter((k) => (state.value?.domains ?? []).some((d) => kindOf(d.mode) === k)))
const filtering = computed(() => !!search.value.trim() || kindFilter.value !== null || (tlsFilter.value !== null && tlsFilter.value !== 'all'))

function resetFilters() {
  search.value = ''
  kindFilter.value = null
  tlsFilter.value = null
}

const rows = computed(() => {
  const q = search.value.trim().toLowerCase()
  return (state.value?.domains ?? []).filter((d) => {
    if (q && !`${d.domain} ${d.alias}`.toLowerCase().includes(q)) return false
    if (kindFilter.value && kindOf(d.mode) !== kindFilter.value) return false
    if (tlsFilter.value === 'valid' && !(d.tls.needs_valid && d.tls.status === 'valid')) return false
    if (tlsFilter.value === 'attention' && !needsAttention(d)) return false
    if (tlsFilter.value === 'decoy' && d.tls.needs_valid) return false
    return true
  })
})

function position(d: DomainRow): number {
  return (state.value?.domains ?? []).findIndex((x) => x.id === d.id)
}
function domainName(id: number | null): string {
  return (id && byId.value.get(id)?.domain) || '—'
}
/** A shown domain, also a node's (as `Node[name] domain`). */
function showName(id: number): string {
  const o = (state.value?.show_options ?? options.value?.show_options)?.find((x) => x.id === id)
  if (!o) return domainName(id)
  return o.node ? `Node[${o.node}] ${o.domain}` : o.domain
}
function proxiesOf(d: DomainRow): DomainProxy[] {
  return d.custom_proxy_ids.map((id) => proxyById.value.get(id)).filter(Boolean) as DomainProxy[]
}
/** Same rule as the editor: sub-link domains, or every domain while there is no sub-link domain. */
function showsConfigs(d: DomainRow): boolean {
  return d.mode === 'sub_link_only' || !state.value?.meta.has_sublink
}
function canGetCert(d: DomainRow): boolean {
  return d.tls.needs_valid && !!d.domain && !d.domain.includes('*') && d.tls.status !== 'valid'
}
/** The last request failed (ACME error kept on the certificate, or the page's job) and none is running now. */
function certFailed(d: DomainRow): boolean {
  if (!d.tls.needs_valid || d.tls.job?.state === 'running') return false
  return d.tls.job?.state === 'failed' || !!d.tls.error
}
/** Every CA refused for its rate limits (the job says so; after it expires, the stored error does). */
function isRateLimited(d: DomainRow): boolean {
  return !!d.tls.job?.rate_limited || certError(d).startsWith('rate limited')
}
function certError(d: DomainRow): string {
  return (d.tls.job?.state === 'failed' && d.tls.job.error) || d.tls.error || ''
}
function certKind(d: DomainRow) {
  return certErrorKind(certError(d))
}
/** Rows whose certificate error is opened ("Show more"); closed by default so every row keeps the same height. */
const certOpen = ref(new Set<number>())
function toggleCert(id: number) {
  const next = new Set(certOpen.value)
  if (!next.delete(id)) next.add(id)
  certOpen.value = next
}
type CertState = TlsStatus | 'running' | 'failed' | 'renew_failed' | 'not_default'
function certState(d: DomainRow): CertState {
  if (d.tls.job?.state === 'running') return 'running'
  if (certFailed(d)) return d.tls.status === 'valid' ? 'renew_failed' : 'failed'
  // an IP whose own certificate is valid but not the one a browser opening the panel by this IP gets (yet)
  if (d.tls.status === 'valid' && d.tls.ip_default === false) return 'not_default'
  return d.tls.status
}
function certIcon(d: DomainRow): string {
  const state = certState(d)
  if (state === 'running') return 'pi pi-spin pi-spinner'
  if (state === 'failed') return 'pi pi-times-circle'
  if (state === 'renew_failed' || state === 'not_default') return 'pi pi-exclamation-triangle'
  return TLS_ICON[state]
}
function certLabel(d: DomainRow): string {
  const state = certState(d)
  if (state === 'running') return t('domains.tls.running')
  if (state === 'failed') return t(isRateLimited(d) ? 'domains.tls.rateLimited' : 'domains.tls.failed')
  if (state === 'renew_failed') return t('domains.tls.renewFailed')
  if (state === 'not_default') return t('domains.tls.notDefault')
  return t(`domains.tls.${state}`)
}
function expiresIn(d: DomainRow): number | null {
  return daysUntil(d.tls.expires_at)
}
const esc = (text: string) => text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)
const TIP_TONE: Record<string, string> = {
  valid: '#16a34a',
  renew_failed: '#d97706',
  not_default: '#d97706',
  self_signed: '#d97706',
  running: 'var(--p-primary-color)',
  expired: '#dc2626',
  invalid: '#dc2626',
  failed: '#dc2626',
  missing: '#64748b',
  reality: '#8b5cf6',
  fake: '#f97316',
  dns: '#64748b',
  proxy: '#0ea5e9',
}
/** A hover card (PrimeVue tooltip with HTML, styled in the unscoped block below): an icon, a title and a line, then rows */
function tipCard(tone: string, icon: string, title: string, sub: string, body: string) {
  const value = `<div class="dm-tip__card" style="--tip-tone:${tone}"><div class="dm-tip__head"><span class="dm-tip__icon"><i class="${icon}"></i></span><div><div class="dm-tip__title">${esc(title)}</div><div class="dm-tip__sub">${esc(sub)}</div></div></div>${body}</div>`
  return { value, escape: false, class: 'dm-tip' }
}
const tipRow = (label: string, value: string, raw = false) => `<div class="dm-tip__row"><dt>${esc(label)}</dt><dd>${raw ? value : esc(value)}</dd></div>`

/** The certificate badge's card: its state, how much of its life is left, and what the certificate is */
function tlsTip(d: DomainRow) {
  const state = certState(d)
  const tls = d.tls
  const days = expiresIn(d)
  let life = ''
  if (tls.issued_at && tls.expires_at) {
    const start = Date.parse(tls.issued_at)
    const end = Date.parse(tls.expires_at)
    const left = Math.max(0, Math.min(1, (end - Date.now()) / Math.max(1, end - start)))
    const urgency = days === null ? '' : days < 7 ? ' dm-tip__life--urgent' : days < 21 ? ' dm-tip__life--soon' : ''
    life = `<div class="dm-tip__life${urgency}"><div class="dm-tip__bar"><span style="width:${(left * 100).toFixed(1)}%"></span></div><div class="dm-tip__dates"><span>${esc(longDate(tls.issued_at, locale.value))}</span><b>${esc(days !== null && days >= 0 ? t('domains.tls.expiresIn', { n: days }) : t('domains.tls.expired'))}</b><span>${esc(longDate(tls.expires_at, locale.value))}</span></div></div>`
  } else if (tls.expires_at) {
    life = `<dl class="dm-tip__rows">${tipRow(t('domains.tls.expires'), `${longDate(tls.expires_at, locale.value)} · ${t('domains.tls.expiresIn', { n: days ?? 0 })}`)}</dl>`
  }
  const rows: string[] = []
  if (tls.ca || tls.issuer) rows.push(tipRow(t('domains.tip.issuedBy'), [tls.ca, tls.issuer].filter(Boolean).join(' · ')))
  if (tls.names?.length) {
    const chips = tls.names.slice(0, 4).map((n) => `<span class="dm-tip__chip" dir="ltr">${esc(n)}</span>`).join('') + (tls.names.length > 4 ? `<span class="dm-tip__more">+${tls.names.length - 4}</span>` : '')
    rows.push(tipRow(t('domains.tip.covers'), `<span class="dm-tip__chips">${chips}</span>`, true))
  }
  if (tls.key) rows.push(tipRow(t('domains.tip.key'), tls.key))
  if (tls.expires_at) rows.push(tipRow(t('domains.tip.autoRenew'), t(tls.auto_renew ? 'domains.tip.on' : 'domains.tip.off')))
  if (tls.fingerprint) rows.push(tipRow(t('domains.tip.fingerprint'), `<code dir="ltr">${esc(tls.fingerprint.slice(0, 23))}…</code>`, true))
  const error = tls.error && state !== 'valid' ? `<div class="dm-tip__note">${esc(tls.error.length > 160 ? `${tls.error.slice(0, 160)}…` : tls.error)}</div>` : ''
  const hint =
    state === 'running'
      ? t('domains.cert.waiting')
      : state === 'failed' || state === 'renew_failed'
        ? t('domains.cert.failedHint')
        : state === 'not_default'
          ? t('domains.tls.notDefaultHint')
          : t(`domains.tls.${tls.status}Hint`)
  return tipCard(TIP_TONE[state] ?? '#64748b', certIcon(d), certLabel(d), hint, `${life}${rows.length ? `<dl class="dm-tip__rows">${rows.join('')}</dl>` : ''}${error}`)
}

/** The DNS problem's card: what it means, and where the domain points instead */
function dnsTip(d: DomainRow) {
  const problem = dnsProblems.value.get(d.id)
  if (!problem) return undefined
  const chips = problem.ips.slice(0, 4).map((ip) => `<span class="dm-tip__chip" dir="ltr">${esc(ip)}</span>`).join('')
  const body = chips ? `<dl class="dm-tip__rows">${tipRow(t('domains.ips.title'), `<span class="dm-tip__chips">${chips}</span>`, true)}</dl>` : ''
  return tipCard('#dc2626', DNS_ICON[problem.kind], t(`domains.dns.${problem.kind}`), t(`domains.dns.${problem.kind}_hint`), body)
}

/** A decoy TLS mode's card (Reality, Fake, DNS, a built-in server's fake-TLS name): what it does, no certificate of its own */
function modeTip(d: DomainRow) {
  const key = isFakeProxyMode(d.fake_mode) ? 'proxy' : d.fake_mode
  const hint = t(`domains.tlsMode.${d.fake_mode}Hint`)
  const rows = [tipRow(t('domains.tip.certificate'), t('domains.tip.noCertNeeded'))]
  if (d.domain) rows.push(tipRow(t('domains.tip.sni'), `<span class="dm-tip__chip" dir="ltr">${esc(d.domain)}</span>`, true))
  return tipCard(TIP_TONE[key] ?? '#64748b', MODE_ICON[d.fake_mode] ?? 'pi pi-eye-slash', t(`domains.tlsMode.${d.fake_mode}`), hint, `<dl class="dm-tip__rows">${rows.join('')}</dl>`)
}

const rowItems = computed<MenuItem[]>(() => {
  const d = menuRow.value
  if (!d) return []
  return [
    { label: t('common.edit'), icon: 'pi pi-pencil', command: () => openEdit(d) },
    { label: t('domains.openPanel'), icon: 'pi pi-external-link', visible: !!d.panel_link, url: d.panel_link ?? undefined, target: '_blank' },
    { label: t('domains.ips.title'), icon: 'pi pi-compass', visible: !!d.domain, command: () => openIps(d) },
    { label: t('domains.copyDomain'), icon: 'pi pi-copy', visible: !!d.domain, command: () => copy(d.domain) },
    { label: d.tls.status === 'valid' ? t('domains.renewCert') : t('domains.getCert'), icon: 'pi pi-verified', visible: d.tls.needs_valid && !!d.domain && !d.domain.includes('*'), command: () => openCert(d) },
    { separator: true },
    { label: t('common.delete'), icon: 'pi pi-trash', class: 'dm-menu--danger', disabled: (state.value?.domains.length ?? 0) <= 1, command: () => confirmDelete(d) },
  ]
})

function apply(next: DomainsState) {
  state.value = next
  menuKey.value++
  void loadOptions()
  if (next.restart_mode) pendingApply.value = strongerRestartMode(pendingApply.value, next.restart_mode)
  const warnings = (next.warnings ?? []).map((w) => w.replace(/<br\s*\/?>/gi, '\n').replace(/<[^>]+>/g, ''))
  for (const w of warnings) toast.add({ severity: 'warn', summary: t('domains.warning'), detail: w, life: 9000 })
  // Also in the topbar's notifications, for when the toast went by unread
  rememberDomainWarnings(warnings)
}

function flash(id: number | null | undefined) {
  if (!id) return
  justChanged.value = id
  window.setTimeout(() => (justChanged.value = null), 2200)
}

async function loadOptions() {
  try {
    options.value = await domainsApi.options()
  } catch {
    // the dialog falls back to every proxy, and shown domains to this panel's names
  }
}

async function load(quiet = false) {
  if (!quiet) loading.value = true
  loadError.value = null
  try {
    state.value = await domainsApi.list()
    void loadOptions()
  } catch (err) {
    if (!quiet) loadError.value = apiErrorMessage(err) || t('common.loadFailed')
  } finally {
    loading.value = false
  }
}

async function run(action: () => Promise<DomainsState>, flashId?: number, done?: string) {
  busy.value = true
  try {
    apply(await action())
    flash(flashId)
    if (done) toast.add({ severity: 'success', summary: done, life: 3000 })
  } catch (err) {
    toast.add({ severity: 'warn', summary: t('domains.notChanged'), detail: apiErrorMessage(err), life: 7000 })
  } finally {
    busy.value = false
  }
}

/** Sub-link-only domains are pinned: the server always lists them first, whatever order they were given */
function pinned(d: DomainRow): boolean {
  return d.mode === 'sub_link_only'
}

function reorder(ids: number[], flashId?: number) {
  const before = state.value
  // The pinned ones first, as the server keeps them: a domain dragged above them would jump back after the save
  if (before) {
    const isPinned = new Set(before.domains.filter(pinned).map((d) => d.id))
    ids = [...ids.filter((id) => isPinned.has(id)), ...ids.filter((id) => !isPinned.has(id))]
  }
  if (before) {
    const map = new Map(before.domains.map((d) => [d.id, d]))
    state.value = { ...before, domains: ids.map((id) => map.get(id)!).filter(Boolean) }
  }
  return run(async () => {
    try {
      return await domainsApi.reorder(ids)
    } catch (err) {
      if (before) state.value = before
      throw err
    }
  }, flashId)
}

function move(d: DomainRow, delta: number) {
  const ids = (state.value?.domains ?? []).map((r) => r.id)
  const from = ids.indexOf(d.id)
  const to = from + delta
  if (to < 0 || to >= ids.length) return
  ids.splice(from, 1)
  ids.splice(to, 0, d.id)
  void reorder(ids, d.id)
  // the row moved in the page (taken out and put back): the browser lost the focus on its handle
  void nextTick(() => document.querySelector<HTMLElement>(`[data-domain-id="${d.id}"] .dm-row__handle`)?.focus({ preventScroll: true }))
}

/**
 * Moving a domain by its handle, live (mouse, finger or pen): it follows the pointer, the others make room, and on
 * release it glides into its place and the new order is saved.
 */
const rowDrag = useDragSort({
  item: (id) => document.querySelector<HTMLElement>(`[data-domain-id="${id}"]`),
  // Pinned domains stay on top: one dragged above them stops under them, and they shake (locked)
  locked: (id) => {
    const row = state.value?.domains.find((r) => r.id === id)
    return !!row && pinned(row)
  },
  onDrop: (ids, from, to) => {
    if (filtering.value) return false
    const id = ids[from] as number
    const all = (state.value?.domains ?? []).map((r) => r.id).filter((x) => x !== id)
    const target = ids[to] as number
    all.splice(all.indexOf(target) + (to > from ? 1 : 0), 0, id)
    void reorder(all, id)
    return true
  },
})

/** A domain with proxies picked for it (not "automatic"): that list stays under its badges */
function hasChosenProxies(d: DomainRow): boolean {
  return d.mode !== 'sub_link_only' && !isFakeProxyMode(d.fake_mode) && proxiesOf(d).length > 0
}

/** The address itself, from the copy button before it (the tick shows for a moment) */
const copiedId = ref<number | null>(null)
async function copyAddress(d: DomainRow) {
  await copy(d.domain)
  copiedId.value = d.id
  window.setTimeout(() => copiedId.value === d.id && (copiedId.value = null), 1500)
}

function openMenu(e: Event, d: DomainRow) {
  menuRow.value = d
  const menu = rowMenu.value
  const target = e.currentTarget as HTMLElement | null
  // Always re-show instead of toggling so a stuck open state can't swallow the tap.
  menu?.hide()
  void nextTick(() => menu?.show(e, target ?? undefined))
}

function openEdit(d: DomainRow) {
  editing.value = state.value?.domains.find((x) => x.id === d.id) ?? d
  editVisible.value = true
}

function onSaved(next: DomainsState, row: DomainRow) {
  apply(next)
  flash(row.id)
  toast.add({ severity: 'success', summary: t('domains.saved', { name: row.domain || row.alias }), life: 3000 })
  if (next.certificate_requested) openCert(row, false)
}

function onAdded(next: DomainsState, row: DomainRow) {
  apply({ ...next, warnings: [] })
  flash(row.id)
}

function openCert(d: DomainRow, start = true) {
  certStart.value = start
  certRow.value = d
  certDone.value = false
  certKey.value++
  certVisible.value = true
}
function onCertFinished(_tls: DomainTls | null, ok: boolean) {
  certDone.value = true
  if (ok) toast.add({ severity: 'success', summary: t('domains.cert.ok'), detail: certRow.value?.domain, life: 4000 })
  void load(true)
}
function onCertClosed() {
  certRow.value = null
  void load(true)
}

async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    toast.add({ severity: 'success', summary: t('common.copied'), life: 1500 })
  } catch {
    /* clipboard blocked */
  }
}

function confirmDelete(d: DomainRow) {
  dangerConfirm({
    header: t('domains.deleteTitle', { name: d.domain || d.alias }),
    message: t('domains.deleteMessage'),
    acceptLabel: t('common.delete'),
    accept: () => run(() => domainsApi.remove(d.id), undefined, t('domains.deleted', { name: d.domain || d.alias })),
  })
}

// Certificates requested elsewhere finish in the background: the list is pushed again when a certificate job moves on.
// So do the DNS marks when the server's own check finds something. (Not on every domain change: this page's own saves answer with the new list, and the list request itself may write.)
let feed: Subscription | null = null
onMounted(async () => {
  feed = liveWatch<DomainsState>('domains-page/', {
    intervalMs: 5 * 60_000,
    tags: ['cert', 'domain-dns'],
    onData: (next) => {
      if (!certVisible.value) state.value = next // as load() does (no warnings again: they came with the save)
    },
  })
  await load()
})
onBeforeUnmount(() => feed?.stop())
</script>

<style scoped>
.dm-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0 1rem;
}
.dm-head__add {
  margin-bottom: 1.25rem;
}

/* Overview tiles (also TLS filters) */
.dm-filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.45rem;
  margin-bottom: 1rem;
}
.dm-filters__search {
  flex: 1 1 14rem;
  max-width: 20rem;
}
.dm-filters__search :deep(input) {
  height: 2.4rem;
  border-radius: 12px;
  font-size: 0.84rem;
}
/* Every filter is the same pill: one height, radius, border and font. */
.dm-pill {
  --tone: var(--p-primary-color);
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  height: 2.4rem;
  padding: 0 0.8rem;
  border-radius: 12px;
  border: 1px solid var(--p-content-border-color);
  background: var(--p-content-background);
  color: var(--p-text-muted-color);
  font: inherit;
  font-size: 0.84rem;
  cursor: pointer;
  transition:
    border-color 0.15s ease,
    background 0.15s ease;
}
.dm-pill:hover {
  border-color: var(--tone);
}
.dm-pill b {
  color: var(--p-text-color);
  font-variant-numeric: tabular-nums;
}
.dm-stat i {
  color: var(--tone);
}
.dm-stat--valid {
  --tone: var(--p-green-500, #22c55e);
}
.dm-stat--attention {
  --tone: var(--p-amber-500, #f59e0b);
}
.dm-stat--decoy {
  --tone: var(--p-violet-500, #8b5cf6);
}
.dm-pill--on {
  border-color: var(--tone);
  box-shadow: inset 0 0 0 1px var(--tone);
  background: color-mix(in srgb, var(--tone) 11%, var(--p-content-background));
  color: var(--p-text-color);
}
@media (max-width: 560px) {
  .dm-filters__search {
    flex-basis: 100%;
    max-width: none;
  }
}

.dm-howto {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  margin: 0 0 1rem;
  font-size: 0.86rem;
  color: var(--p-text-muted-color);
}
.dm-howto i {
  margin-top: 0.15rem;
  color: var(--p-primary-color);
}

/* Ordered list */
.dm-list {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
  margin: 0;
  padding: 0;
  list-style: none;
}
/* The whole row follows the page's direction (in Persian the handle, number and icon on the right, the actions on the
   left); only the domain name itself stays left-to-right. */
.dm-row {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 0.7rem 0.9rem 0.7rem 0.6rem;
  border-radius: 16px;
  background: var(--row-bg, var(--p-content-background));
  border: 1px solid var(--row-border, var(--p-content-border-color));
  border-inline-start: 4px solid var(--kind-color);
  animation: dm-in 0.35s ease both;
  transition:
    opacity 0.2s ease,
    box-shadow 0.2s ease,
    transform 0.15s ease;
}
.dm-row:hover {
  box-shadow: 0 4px 18px rgba(0, 0, 0, 0.05);
}
/* Desktop: name and badges, then the proxies and "show configs of" one above the other in the middle (the card's
   empty room), then the buttons. The phone layout is in the media query below. */
/* Every row as tall as the tallest kind (name, badges and two middle lines), so the boxes match; the lines stay
   together in the middle (the extra room is not shared out between them) */
.dm-row__head {
  min-height: 4.7rem;
  align-content: center;
  display: grid;
  /* The middle block starts at the same place in every row: each row is its own grid, so the name's column must not depend
     on the buttons (some rows have "Get Certificate" too). 23rem: the number, the icon, the gaps and all the buttons. */
  grid-template-columns: auto auto calc((100% - 23rem) * 0.52) minmax(0, 1fr) auto;
  grid-template-areas:
    'order icon title lines side'
    'order icon chips lines side';
  align-items: center;
  gap: 0.3rem 0.85rem;
}
.dm-row__order {
  grid-area: order;
}
.dm-row__icon {
  grid-area: icon;
}
.dm-row__title {
  grid-area: title;
}
.dm-row__chips {
  grid-area: chips;
}
.dm-row__side {
  grid-area: side;
}
/* Telegram / ShadowTLS / SS FakeTLS front domains follow their own setting: the same box, only quieter. */
.dm-row.dm-row--minor {
  opacity: 0.72;
}
.dm-row.dm-row--minor:hover {
  opacity: 1;
}
/* Its domain is gone or points to another server: a pale red box */
.dm-row--dead {
  --row-bg: color-mix(in srgb, var(--p-red-500, #ef4444) 7%, var(--p-content-background));
  --row-border: color-mix(in srgb, var(--p-red-500, #ef4444) 45%, var(--p-content-border-color));
  border-inline-start-color: var(--p-red-500, #ef4444);
}
.dm-row--new {
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--p-primary-color) 35%, transparent);
}
/* A row moved by its handle: it rides above the others, which slide to make room, and glides into its place */
.dm-list--moving {
  user-select: none;
  -webkit-user-select: none;
}
.dm-list--moving .dm-row {
  transition:
    opacity 0.2s ease,
    box-shadow 0.2s ease,
    translate 0.2s ease;
}
.dm-list--moving .dm-row--lifted {
  position: relative;
  z-index: 5;
  opacity: 1;
  background: var(--row-bg, var(--p-content-background));
  box-shadow: 0 18px 36px -14px rgb(15 23 42 / 45%);
}
.dm-list--moving .dm-row--lifted .dm-row__handle {
  color: var(--p-primary-color);
  cursor: grabbing;
}
.dm-list--moving .dm-row--held,
.dm-list--settling .dm-row {
  transition: none !important;
}
.dm-row__order {
  display: flex;
  align-items: center;
  gap: 0.15rem;
}
.dm-row__handle {
  display: grid;
  place-items: center;
  width: 1.6rem;
  height: 2rem;
  border-radius: 8px;
  color: var(--p-text-muted-color);
  cursor: grab;
  /* a finger drags it instead of scrolling the page */
  touch-action: none;
}
.dm-row__handle:hover {
  color: var(--p-primary-color);
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.08));
}
.dm-row__handle:active {
  cursor: grabbing;
}
/* Reordering by keyboard (↑ / ↓) since there are no move buttons */
.dm-row__handle:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 1px;
  color: var(--p-primary-color);
}
/* Indigo: a colour no type or badge of the row uses, so the number reads as the order, not as a state */
.dm-row__n {
  position: relative;
  width: 1.6rem;
  height: 1.6rem;
  border-radius: 50%;
  display: grid;
  place-items: center;
  font-size: 0.78rem;
  font-weight: 700;
  color: #fff;
  background: var(--p-indigo-500, #6366f1);
  box-shadow: 0 2px 6px -2px color-mix(in srgb, var(--p-indigo-500, #6366f1) 70%, transparent);
}
/* A pinned row another domain is dragged against: a small shake, it is locked in its place */
.dm-row--bumped {
  animation: dm-locked-shake 0.4s ease-in-out;
}
@keyframes dm-locked-shake {
  0%,
  100% {
    transform: translateX(0);
  }
  20% {
    transform: translateX(-4px);
  }
  40% {
    transform: translateX(4px);
  }
  60% {
    transform: translateX(-3px);
  }
  80% {
    transform: translateX(2px);
  }
}
@media (prefers-reduced-motion: reduce) {
  .dm-row--bumped {
    animation: none;
    outline: 2px solid var(--p-amber-500, #f59e0b);
  }
}
/* Pinned (sub-link only): always first in the list, a pin on the number's corner */
.dm-row__pin {
  position: absolute;
  top: -0.35rem;
  inset-inline-end: -0.4rem;
  width: 1rem;
  height: 1rem;
  border-radius: 50%;
  display: grid;
  place-items: center;
  font-size: 0.55rem;
  color: #fff;
  background: var(--p-amber-500, #f59e0b);
  box-shadow: 0 0 0 2px var(--p-content-background);
}
.dm-row__icon {
  display: grid;
  place-items: center;
  width: 3.1rem;
  height: 3.1rem;
  border-radius: 14px;
  font-size: 1.45rem;
  color: var(--kind-color);
  background: color-mix(in srgb, var(--kind-color) 13%, transparent);
}
/* Its children are placed in the head's grid */
.dm-row__main {
  display: contents;
}
.dm-row__lines {
  grid-area: lines;
  justify-self: start;
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  min-width: 0;
  max-width: 30rem;
}
.dm-row__line {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.3rem 0.4rem;
  font-size: 0.86rem;
}
.dm-row__key {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  color: var(--p-text-muted-color);
}
.dm-row__key i {
  font-size: 0.8rem;
  color: color-mix(in srgb, var(--kind-color) 80%, var(--p-text-muted-color));
}
/* Copy button, name and alias on one line: a long name ends in "…" rather than leaving the button alone above it */
.dm-row__title {
  display: flex;
  align-items: center;
  gap: 0.15rem 0.5rem;
  min-width: 0;
}
.dm-row__copy {
  display: grid;
  place-items: center;
  flex: none;
  width: 1.65rem;
  height: 1.65rem;
  padding: 0;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--p-text-muted-color);
  font-size: 0.8rem;
  cursor: pointer;
  transition:
    color 0.15s ease,
    background-color 0.15s ease;
}
.dm-row__copy:hover,
.dm-row__copy:focus-visible {
  color: var(--p-primary-color);
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.08));
  outline: none;
}
.dm-row__copy .pi-check {
  color: var(--p-green-500);
}
.dm-row__domain {
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  overflow: clip visible; /* cut sideways only, not the tails of Persian letters */
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 1.02rem;
  font-weight: 650;
  color: var(--p-text-color);
  text-decoration: none;
}
a.dm-row__domain:hover {
  color: var(--p-primary-color);
  text-decoration: underline;
}
.dm-row__alias {
  min-width: 0;
  flex: 0 1 auto;
  font-size: 0.84rem;
  color: var(--p-text-muted-color);
  overflow: hidden;
  overflow: clip visible; /* cut sideways only, not the tails of Persian letters */
  text-overflow: ellipsis;
  white-space: nowrap;
}
.dm-row__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.3rem;
}
.dm-row__side {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}
.dm-row__actions {
  display: flex;
  align-items: center;
}
.dm-row__auto {
  font-size: 0.82rem;
  font-style: italic;
  color: var(--p-text-muted-color);
}
.dm-badge {
  --tone: var(--kind-color);
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.12rem 0.6rem;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--tone);
  background: color-mix(in srgb, var(--tone) 12%, transparent);
  white-space: nowrap;
}
.dm-badge i {
  font-size: 0.76rem;
}
.dm-badge--soft,
.dm-badge--port {
  color: var(--p-text-muted-color);
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.1));
}
.dm-badge--port {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}
.dm-badge--dns {
  --tone: var(--p-red-500, #ef4444);
  max-width: 100%;
  border: 0;
  font-family: inherit;
  cursor: pointer;
}
/* A long translation is cut here, not laid over the middle column (its card has all of it) */
.dm-badge--dns span {
  overflow: hidden;
  text-overflow: ellipsis;
}
.dm-tls--valid {
  --tone: var(--p-green-600, #16a34a);
}
.dm-tls--self_signed,
.dm-tls--missing {
  --tone: var(--p-amber-600, #d97706);
}
.dm-tls--renew_failed,
.dm-tls--not_default {
  --tone: var(--p-amber-600, #d97706);
}
.dm-tls--expired,
.dm-tls--failed,
.dm-tls--invalid {
  --tone: var(--p-red-500, #ef4444);
}
.dm-tls--running {
  --tone: var(--p-primary-color);
}
.dm-cert-why {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  max-width: 100%;
  padding: 0.1rem 0.15rem 0.1rem 0.35rem;
  border: 0;
  border-radius: 999px;
  background: transparent;
  font: inherit;
  font-size: 0.75rem;
  cursor: pointer;
}
.dm-cert-why__kind {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 600;
  color: var(--p-red-600, #dc2626);
}
.dm-cert-why__more {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  flex: none;
  padding: 0.1rem 0.5rem;
  border-radius: 999px;
  font-weight: 600;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
  transition: background-color 0.15s ease;
}
.dm-cert-why:hover .dm-cert-why__more {
  background: color-mix(in srgb, var(--p-primary-color) 18%, transparent);
}
.dm-cert-why__more i {
  font-size: 0.65rem;
  transition: transform 0.25s ease;
}
.dm-cert-why--open .dm-cert-why__more i {
  transform: rotate(180deg);
}
.dm-cert-why:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 1px;
}
/* The opened error: a soft card under the row, its parts as in a guide (icon, title, numbered steps, details) */
.dm-cert {
  display: grid;
  grid-template-rows: 1fr;
}
.dm-cert__in {
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
  padding: 0.85rem 1rem 0.75rem;
  border-radius: 12px;
  border: 1px solid color-mix(in srgb, var(--p-red-500, #ef4444) 22%, transparent);
  background: linear-gradient(180deg, color-mix(in srgb, var(--p-red-500, #ef4444) 7%, transparent), color-mix(in srgb, var(--p-red-500, #ef4444) 2%, transparent));
  font-size: 0.84rem;
}
.dm-cert__head {
  display: flex;
  align-items: flex-start;
  gap: 0.7rem;
}
.dm-cert__icon {
  flex: none;
  display: grid;
  place-items: center;
  width: 2rem;
  height: 2rem;
  border-radius: 10px;
  color: var(--p-red-500, #ef4444);
  background: color-mix(in srgb, var(--p-red-500, #ef4444) 13%, transparent);
}
.dm-cert__title {
  margin: 0.1rem 0 0.2rem;
  font-size: 0.92rem;
  font-weight: 700;
}
.dm-cert__lead {
  margin: 0;
  line-height: 1.55;
  color: var(--p-text-muted-color);
}
.dm-cert__how {
  margin: 0.15rem 0 0;
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--p-text-muted-color);
}
.dm-cert__steps {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
  margin: 0;
  padding: 0;
  list-style: none;
  counter-reset: step;
}
.dm-cert__steps li {
  position: relative;
  padding-inline-start: 1.85rem;
  line-height: 1.55;
  counter-increment: step;
}
.dm-cert__steps li::before {
  content: counter(step);
  position: absolute;
  inset-inline-start: 0;
  top: 0.05rem;
  display: grid;
  place-items: center;
  width: 1.3rem;
  height: 1.3rem;
  border-radius: 50%;
  font-size: 0.7rem;
  font-weight: 700;
  color: var(--p-primary-contrast-color, #fff);
  background: var(--p-primary-color);
}
.dm-cert__foot {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
  padding-top: 0.55rem;
  border-top: 1px dashed color-mix(in srgb, var(--p-red-500, #ef4444) 22%, transparent);
}
.dm-cert__details {
  min-width: 0;
  flex: 1;
}
.dm-cert__details summary {
  width: fit-content;
  cursor: pointer;
  color: var(--p-text-muted-color);
}
.dm-cert__details code {
  display: block;
  margin-top: 0.35rem;
  padding: 0.45rem 0.6rem;
  border-radius: 8px;
  font-size: 0.74rem;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  color: var(--p-text-muted-color);
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.08));
}
.dm-cert__retry {
  flex: none;
}
/* Opening: the card unfolds (its height from 0) and fades in */
.dm-cert-enter-active,
.dm-cert-leave-active {
  transition:
    grid-template-rows 0.28s ease,
    opacity 0.28s ease;
}
.dm-cert-enter-from,
.dm-cert-leave-to {
  grid-template-rows: 0fr;
  opacity: 0;
}
/* TLS modes without a certificate of their own: Reality, Fake, DNS, the built-in fake-TLS servers */
.dm-mode--reality {
  --tone: var(--p-violet-500, #8b5cf6);
}
.dm-mode--fake {
  --tone: var(--p-orange-500, #f97316);
}
.dm-mode--dns {
  --tone: var(--p-slate-500, #64748b);
}
.dm-mode--proxy {
  --tone: var(--p-sky-500, #0ea5e9);
}
.dm-proxy {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  max-width: 14rem;
  padding: 0.05rem 0.5rem 0.05rem 0.15rem;
  border-radius: 8px;
  border: 1px solid var(--p-content-border-color);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.dm-proxy:not(:has(.dm-proxy__kind)) {
  padding-inline-start: 0.5rem;
}
.dm-proxy--off {
  opacity: 0.55;
}
.dm-proxy__kind {
  padding: 0 0.3rem;
  border-radius: 6px;
  font-size: 0.64rem;
  font-weight: 700;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 12%, transparent);
}
.dm-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  padding: 2rem 0;
  color: var(--p-text-muted-color);
}

@keyframes dm-in {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}
.dm-row-move {
  transition: transform 0.3s ease;
}
.dm-row-leave-active {
  transition: opacity 0.2s ease;
}
.dm-row-leave-to {
  opacity: 0;
}

@media (max-width: 760px) {
  .dm-head__add {
    width: 100%;
  }
  /* Phone: no row of its own for the buttons (it made the card tall and half empty). The name and badges sit beside
     the handle, number and icon; the proxies line and the buttons share the last line. */
  .dm-row {
    padding: 0.6rem 0.65rem 0.55rem 0.5rem;
    border-radius: 14px;
  }
  .dm-row__head {
    /* the phone layout's lines already make every card as tall: no desktop minimum here */
    min-height: 0;
    grid-template-columns: auto auto minmax(0, 1fr) auto;
    grid-template-areas:
      'order icon title title'
      'order icon chips chips'
      'lines lines lines side';
    gap: 0.3rem 0.55rem;
  }
  .dm-row__order {
    grid-area: order;
  }
  .dm-row__icon {
    grid-area: icon;
    width: 2.5rem;
    height: 2.5rem;
    border-radius: 12px;
    font-size: 1.15rem;
  }
  .dm-row__main {
    display: contents;
  }
  .dm-row__title {
    grid-area: title;
  }
  .dm-row__chips {
    grid-area: chips;
  }
  .dm-row__lines {
    grid-area: lines;
    flex-direction: row;
    flex-wrap: wrap;
    align-self: center;
    max-width: none;
    gap: 0.15rem 0.9rem;
  }
  .dm-row__line {
    font-size: 0.8rem;
  }
  .dm-row__side {
    grid-area: side;
    align-self: end;
    justify-content: flex-end;
    flex-wrap: wrap;
    gap: 0.25rem;
  }
  .dm-row__actions :deep(.p-button) {
    width: 2.1rem;
    height: 2.1rem;
  }
  .dm-filters__search {
    max-width: none;
  }
}
@media (prefers-reduced-motion: reduce) {
  .dm-row {
    animation: none;
  }
  .dm-row-move {
    transition: none;
  }
}
</style>

<style>
/* The badges' hover cards (tlsTip / modeTip; PrimeVue puts the tooltip in <body>): a light card in the page's
   colours with the badge's own colour on its top edge and icon */
.p-tooltip.dm-tip {
  max-width: 22rem;
}
.p-tooltip.dm-tip .p-tooltip-text {
  padding: 0;
  border-radius: 14px;
  background: var(--p-content-background);
  color: var(--p-text-color);
  border: 1px solid var(--p-content-border-color);
  box-shadow: 0 18px 40px -16px rgb(15 23 42 / 35%), 0 2px 6px rgb(15 23 42 / 6%);
  white-space: normal;
  overflow: hidden;
}
html.theme-glass .p-tooltip.dm-tip .p-tooltip-text {
  background: var(--p-surface-0);
}
html.theme-glass.app-dark .p-tooltip.dm-tip .p-tooltip-text {
  background: var(--p-surface-900);
}
.p-tooltip.dm-tip.p-tooltip-top .p-tooltip-arrow {
  border-top-color: var(--p-content-border-color);
}
.dm-tip__card {
  min-width: 17rem;
  border-top: 3px solid var(--tip-tone);
  font-size: 0.8rem;
}
.dm-tip__head {
  display: flex;
  align-items: flex-start;
  gap: 0.6rem;
  padding: 0.7rem 0.85rem 0.55rem;
}
.dm-tip__icon {
  flex: none;
  display: grid;
  place-items: center;
  width: 1.8rem;
  height: 1.8rem;
  border-radius: 9px;
  color: var(--tip-tone);
  background: color-mix(in srgb, var(--tip-tone) 14%, transparent);
}
.dm-tip__title {
  font-size: 0.88rem;
  font-weight: 700;
}
.dm-tip__sub {
  margin-top: 0.1rem;
  line-height: 1.45;
  color: var(--p-text-muted-color);
}
.dm-tip__life {
  --life: var(--tip-tone);
  padding: 0 0.85rem 0.55rem;
}
.dm-tip__life--soon {
  --life: #d97706;
}
.dm-tip__life--urgent {
  --life: #dc2626;
}
.dm-tip__bar {
  height: 6px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--life) 15%, transparent);
  overflow: hidden;
}
.dm-tip__bar span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--life);
}
.dm-tip__dates {
  display: flex;
  justify-content: space-between;
  gap: 0.5rem;
  margin-top: 0.3rem;
  font-size: 0.7rem;
  color: var(--p-text-muted-color);
}
.dm-tip__dates b {
  color: var(--life);
}
.dm-tip__rows {
  margin: 0;
  padding: 0 0.85rem 0.6rem;
}
.dm-tip__row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.35rem 0;
  border-top: 1px solid var(--p-content-border-color);
}
.dm-tip__row dt {
  flex: none;
  color: var(--p-text-muted-color);
}
.dm-tip__row dd {
  margin: 0;
  min-width: 0;
  font-weight: 600;
  text-align: end;
}
.dm-tip__row code {
  font-size: 0.72rem;
  font-weight: 500;
}
.dm-tip__chips {
  display: inline-flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.25rem;
}
.dm-tip__chip {
  padding: 0.05rem 0.4rem;
  border-radius: 6px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.7rem;
  font-weight: 500;
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.1));
}
.dm-tip__more {
  font-size: 0.7rem;
  color: var(--p-text-muted-color);
}
.dm-tip__note {
  margin: 0 0.85rem 0.65rem;
  padding: 0.4rem 0.55rem;
  border-radius: 8px;
  font-size: 0.72rem;
  line-height: 1.45;
  color: #b91c1c;
  background: color-mix(in srgb, #dc2626 8%, transparent);
  overflow-wrap: anywhere;
}
.dm-menu--danger .p-menu-item-icon,
.dm-menu--danger .p-menu-item-label {
  color: var(--p-red-500, #ef4444);
}
</style>

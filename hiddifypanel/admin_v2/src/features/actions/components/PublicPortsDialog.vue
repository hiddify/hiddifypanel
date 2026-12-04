<script setup lang="ts">
/** Every port this server needs open to the internet (TCP and UDP) and what uses it, ready for a firewall. */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Skeleton from 'primevue/skeleton'
import { apiErrorMessage, getHttp } from '@/core/api/client'
import PortGlyph from '@/features/actions/components/PortGlyph.vue'

type PortMap = Record<string, string>
interface PublicPorts {
  tcp: PortMap
  udp: PortMap
  /** Service name -> custom proxy id, for the ports that belong to a custom proxy. */
  proxies?: Record<string, { id: number; name: string }>
}

const visible = defineModel<boolean>('visible', { required: true })
const { t } = useI18n()
const toast = useToast()
const router = useRouter()

const data = ref<PublicPorts | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await getHttp().get<PublicPorts | string>('all-public-port/')
    data.value = typeof res.data === 'string' ? (JSON.parse(res.data) as PublicPorts) : res.data
  } catch (err) {
    error.value = apiErrorMessage(err) || t('common.loadFailed')
  } finally {
    loading.value = false
  }
}
watch(visible, (open) => open && load(), { immediate: true })

/** Ports grouped by what uses them (one row per service, its ports in order). */
function groups(map: PortMap | undefined) {
  const byService = new Map<string, number[]>()
  for (const [port, service] of Object.entries(map ?? {})) {
    byService.set(service, [...(byService.get(service) ?? []), Number(port)])
  }
  return [...byService.entries()].map(([service, ports]) => ({ service, ports: ports.sort((a, b) => a - b) })).sort((a, b) => a.ports[0]! - b.ports[0]!)
}
const sections = computed(() => [
  { proto: 'tcp' as const, rows: groups(data.value?.tcp), count: Object.keys(data.value?.tcp ?? {}).length },
  { proto: 'udp' as const, rows: groups(data.value?.udp), count: Object.keys(data.value?.udp ?? {}).length },
])

function openProxy(service: string) {
  const id = data.value?.proxies?.[service]?.id
  if (id == null) return
  visible.value = false
  void router.push({ name: 'custom-proxy-edit', params: { id: String(id) } })
}

function list(proto: 'tcp' | 'udp'): string {
  return Object.keys(data.value?.[proto] ?? {}).join(',')
}

async function copy(text: string, what: string) {
  try {
    await navigator.clipboard.writeText(text)
    toast.add({ severity: 'success', summary: t('actions.ports.copied', { what }), life: 2000 })
  } catch {
    /* clipboard blocked */
  }
}

/** A service's name for people: the custom proxy's own name, else the service in its usual case. */
const ACRONYMS = new Set(['tls', 'http', 'https', 'quic', 'ssh', 'dns', 'udp', 'tcp'])
function displayName(service: string): string {
  const own = data.value?.proxies?.[service]?.name
  if (own) return own
  // Other services in their usual case: TLS, HTTP... and the rest capitalized (wireguard -> Wireguard), as before
  return ACRONYMS.has(service.toLowerCase()) ? service.toUpperCase() : service.charAt(0).toUpperCase() + service.slice(1)
}

/** One port copied by a tap: its capsule shows a tick for a moment. */
const copiedKey = ref<string | null>(null)
let copiedTimer = 0
async function copyPort(proto: string, port: number) {
  try {
    await navigator.clipboard.writeText(String(port))
    copiedKey.value = `${proto}:${port}`
    window.clearTimeout(copiedTimer)
    copiedTimer = window.setTimeout(() => (copiedKey.value = null), 1400)
  } catch {
    /* clipboard blocked */
  }
}
</script>

<template>
  <Dialog v-model:visible="visible" modal :draggable="false" :header="t('actions.ports.title')" class="pp-dialog" :style="{ width: 'min(54rem, calc(100vw - 1.5rem))' }" :breakpoints="{ '640px': '100vw' }">
    <!-- Hero: a firewall shield the network runs through, its ports glowing -->
    <section class="pp-hero">
      <svg class="pp-hero__art" viewBox="0 0 120 120" aria-hidden="true">
        <defs>
          <linearGradient id="pp-shield" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stop-color="#fff" stop-opacity="0.95" />
            <stop offset="1" stop-color="#fff" stop-opacity="0.55" />
          </linearGradient>
        </defs>
        <path class="pp-hero__net" d="M8 40h30M8 60h26M8 80h30M82 40h30M86 60h26M82 80h30" />
        <path class="pp-hero__shield" d="M60 16 88 27v22c0 18-12 32-28 39-16-7-28-21-28-39V27z" fill="url(#pp-shield)" />
        <path class="pp-hero__slot" d="M50 46h20M50 56h20M50 66h20" />
        <circle class="pp-hero__dot pp-hero__dot--1" cx="8" cy="40" r="3.2" />
        <circle class="pp-hero__dot pp-hero__dot--2" cx="8" cy="80" r="3.2" />
        <circle class="pp-hero__dot pp-hero__dot--3" cx="112" cy="60" r="3.2" />
        <circle class="pp-hero__dot pp-hero__dot--4" cx="112" cy="40" r="3.2" />
      </svg>
      <div class="pp-hero__text">
        <p class="pp-hero__lead">{{ t('actions.ports.lead') }}</p>
        <div v-if="data" class="pp-hero__stats">
          <span v-for="s in sections" :key="s.proto" class="pp-stat" :class="`pp-stat--${s.proto}`">
            <b>{{ s.count }}</b><small>{{ s.proto.toUpperCase() }}</small>
          </span>
        </div>
      </div>
    </section>

    <div v-if="loading && !data" class="pp-grid">
      <Skeleton height="12rem" border-radius="18px" />
      <Skeleton height="12rem" border-radius="18px" />
    </div>
    <Message v-else-if="error" severity="error" :closable="false">{{ error }}</Message>

    <div v-else-if="data" class="pp-grid">
      <section v-for="s in sections" :key="s.proto" class="pp-sec" :class="`pp-sec--${s.proto}`">
        <!-- iOS grouped list: a small section header, the copy-all capsule on its end -->
        <header class="pp-sec__head">
          <span class="pp-sec__title"><i class="pp-sec__dot" />{{ s.proto.toUpperCase() }}</span>
          <span class="pp-sec__count">{{ t('actions.ports.count', { n: s.count }) }}</span>
          <button
            type="button"
            class="pp-copyall"
            :disabled="!s.count"
            :aria-label="t('actions.ports.copyList')"
            v-tooltip.top="t('actions.ports.copyList')"
            @click="copy(list(s.proto), s.proto.toUpperCase())"
          >
            <i class="pi pi-copy" />
          </button>
        </header>
        <ul class="pp-list">
          <li
            v-for="r in s.rows"
            :key="r.service"
            class="pp-row"
            :class="{ 'pp-row--link': data.proxies?.[r.service] }"
            :role="data.proxies?.[r.service] ? 'link' : undefined"
            :tabindex="data.proxies?.[r.service] ? 0 : undefined"
            v-tooltip.top="data.proxies?.[r.service] ? `${t('actions.ports.openProxy')} (${r.service})` : undefined"
            @click="openProxy(r.service)"
            @keydown.enter="openProxy(r.service)"
          >
            <PortGlyph :service="r.service" />
            <span class="pp-row__name">{{ displayName(r.service) }}</span>
            <span class="pp-row__ports" dir="ltr">
              <!-- A tap copies the port -->
              <button
                v-for="p in r.ports"
                :key="p"
                type="button"
                class="pp-port"
                :class="{ 'pp-port--done': copiedKey === `${s.proto}:${p}` }"
                :aria-label="`${p}`"
                @click.stop="copyPort(s.proto, p)"
              >
                <i v-if="copiedKey === `${s.proto}:${p}`" class="pi pi-check" />{{ p }}
              </button>
            </span>
            <i v-if="data.proxies?.[r.service]" class="pi pi-angle-right pp-row__chev" aria-hidden="true" />
          </li>
          <li v-if="!s.rows.length" class="pp-row pp-row--empty">{{ t('actions.ports.none') }}</li>
        </ul>
      </section>
    </div>

    <!-- In the content, stuck to the bottom (as in the user form), not the dialog's footer -->
    <div class="dialog-actions flex flex-wrap items-center justify-end gap-2">
      <Button :label="t('actions.ports.refresh')" icon="pi pi-refresh" severity="secondary" text :loading="loading" @click="load" />
      <Button :label="t('donation.close')" severity="secondary" @click="visible = false" />
    </div>
  </Dialog>
</template>

<style scoped>
/* iOS 27-like: a gradient hero with a vector shield, Liquid Glass grouped lists, Settings-like tiles, SF Mono ports */
.pp-hero {
  position: relative;
  display: flex;
  align-items: center;
  gap: 1rem;
  margin-bottom: 1.1rem;
  padding: 1rem 1.1rem;
  border-radius: 22px;
  overflow: hidden;
  color: #fff;
  background:
    radial-gradient(120% 140% at 0% 0%, rgba(255, 255, 255, 0.28), transparent 55%),
    linear-gradient(135deg, #5e5ce6 0%, #007aff 55%, #30b0c7 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.35),
    0 12px 28px -14px rgba(0, 122, 255, 0.55);
}
.pp-hero__art {
  flex-shrink: 0;
  width: 5.6rem;
  height: 5.6rem;
  filter: drop-shadow(0 6px 10px rgba(0, 0, 0, 0.18));
}
.pp-hero__net,
.pp-hero__slot {
  fill: none;
  stroke: rgba(255, 255, 255, 0.55);
  stroke-width: 2.4;
  stroke-linecap: round;
}
.pp-hero__slot {
  stroke: rgba(0, 72, 160, 0.55);
  stroke-width: 3.2;
}
.pp-hero__dot {
  fill: #fff;
  animation: pp-glow 2.4s ease-in-out infinite;
}
.pp-hero__dot--2 {
  animation-delay: 0.6s;
}
.pp-hero__dot--3 {
  animation-delay: 1.2s;
}
.pp-hero__dot--4 {
  animation-delay: 1.8s;
}
@keyframes pp-glow {
  0%,
  100% {
    opacity: 0.45;
  }
  50% {
    opacity: 1;
    filter: drop-shadow(0 0 4px #fff);
  }
}
.pp-hero__text {
  flex: 1;
  min-width: 0;
}
.pp-hero__lead {
  margin: 0;
  font-size: 0.86rem;
  line-height: 1.4;
  color: rgba(255, 255, 255, 0.92);
}
.pp-hero__stats {
  display: flex;
  gap: 0.5rem;
  margin-top: 0.7rem;
}
.pp-stat {
  display: inline-flex;
  align-items: baseline;
  gap: 0.35rem;
  padding: 0.3rem 0.75rem;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.2);
  border: 1px solid rgba(255, 255, 255, 0.35);
}
.pp-stat b {
  font-size: 1.05rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.pp-stat small {
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  opacity: 0.85;
}

.pp-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem;
}
.pp-sec {
  --tone: #007aff;
  --fill: rgba(120, 120, 128, 0.12);
  --hairline: rgba(60, 60, 67, 0.14);
  min-width: 0;
}
.pp-sec--udp {
  --tone: #af52de;
}
html.app-dark .pp-sec {
  --tone: #0a84ff;
  --fill: rgba(118, 118, 128, 0.24);
  --hairline: rgba(84, 84, 88, 0.5);
}
html.app-dark .pp-sec--udp {
  --tone: #bf5af2;
}
/* The small section header of an iOS grouped list */
.pp-sec__head {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0 0.4rem 0.45rem 0.9rem;
}
.pp-sec__title {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.8rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--tone);
}
.pp-sec__dot {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 50%;
  background: var(--tone);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--tone) 20%, transparent);
}
.pp-sec__count {
  flex: 1;
  font-size: 0.76rem;
  color: var(--p-text-muted-color);
}
.pp-copyall {
  width: 1.9rem;
  height: 1.9rem;
  border: 0;
  border-radius: 50%;
  display: grid;
  place-items: center;
  font-size: 0.8rem;
  color: var(--tone);
  background: color-mix(in srgb, var(--tone) 12%, transparent);
  cursor: pointer;
  transition:
    transform 0.12s ease,
    background-color 0.15s ease;
  -webkit-tap-highlight-color: transparent;
}
.pp-copyall:active:not(:disabled) {
  transform: scale(0.9);
}
.pp-copyall:disabled {
  opacity: 0.4;
  cursor: default;
}
/* Liquid Glass look: a bright rim on top, hairlines under the text. No backdrop-filter: the dialog is already glass,
   and Safari (above all in the installed app) draws the text inside a glass-in-glass layer soft and blurry */
.pp-list {
  margin: 0;
  padding: 0.2rem 0;
  list-style: none;
  border-radius: 18px;
  background: color-mix(in srgb, var(--p-content-background) 82%, transparent);
  border: 1px solid color-mix(in srgb, var(--p-content-border-color) 65%, transparent);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.6),
    0 8px 24px -16px rgba(15, 23, 42, 0.25);
  overflow: hidden;
}
html.app-dark .pp-list {
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.08),
    0 8px 24px -16px rgba(0, 0, 0, 0.6);
}
.pp-row {
  position: relative;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  min-height: 2.9rem;
  padding: 0.4rem 0.75rem 0.4rem 0.8rem;
}
.pp-row::after {
  content: '';
  position: absolute;
  bottom: 0;
  inset-inline-start: calc(0.8rem + 30px + 0.75rem);
  inset-inline-end: 0;
  height: 1px;
  background: var(--hairline);
  transform: scaleY(0.6);
  transform-origin: bottom;
}
.pp-row:last-child::after {
  display: none;
}
.pp-row--link {
  cursor: pointer;
}
.pp-row--link:active {
  background: var(--fill);
}
/* Only a real mouse hovers: on a phone the tapped row would stay grey */
@media (hover: hover) {
  .pp-row--link:hover {
    background: var(--fill);
  }
}
.pp-row--empty {
  justify-content: center;
  color: var(--p-text-muted-color);
  font-size: 0.85rem;
}
.pp-row__name {
  flex: 1;
  min-width: 0;
  font-size: 0.9rem;
  font-weight: 600;
  letter-spacing: -0.01em;
  line-height: 1.25;
  /* A long name (Hysteria 2 QUIC HC) goes on to a second line instead of being cut */
  overflow-wrap: anywhere;
}
.pp-row__ports {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.3rem;
}
/* SF Mono capsule; a tap copies it and shows a tick */
.pp-port {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  padding: 0.18rem 0.55rem;
  border: 0;
  border-radius: 999px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.8rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--tone);
  background: color-mix(in srgb, var(--tone) 11%, transparent);
  cursor: pointer;
  transition:
    transform 0.12s ease,
    background-color 0.2s ease,
    color 0.2s ease;
  -webkit-tap-highlight-color: transparent;
}
.pp-port:active {
  transform: scale(0.92);
}
.pp-port--done {
  color: #fff;
  background: #34c759;
}
.pp-port i {
  font-size: 0.65rem;
}
.pp-row__chev {
  font-size: 0.85rem;
  color: var(--p-text-muted-color);
  opacity: 0.6;
}
@media (max-width: 640px) {
  .pp-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .pp-hero {
    padding: 0.9rem;
    gap: 0.8rem;
  }
  .pp-hero__art {
    width: 4.6rem;
    height: 4.6rem;
  }
}
@media (prefers-reduced-motion: reduce) {
  .pp-hero__dot {
    animation: none;
    opacity: 0.85;
  }
}
</style>

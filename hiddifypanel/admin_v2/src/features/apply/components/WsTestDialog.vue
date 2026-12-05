<template>
  <Dialog
    :visible="visible"
    modal
    :header="t('wsTest.title')"
    class="wt-dialog"
    :style="{ width: 'min(62rem, calc(100vw - 1.5rem))' }"
    :breakpoints="{ '640px': '100vw' }"
    @update:visible="emit('update:visible', $event)"
  >
    <p class="wt-sub">{{ t('wsTest.subtitle') }}</p>

    <!-- The channel's state: a signal glyph in the state's colour, the way it goes, the last round trip -->
    <section class="wt-hero" :class="`wt-hero--${liveState}`">
      <span class="wt-orb" aria-hidden="true">
        <span class="wt-orb__halo" />
        <svg viewBox="0 0 48 48">
          <path class="wt-arc wt-arc--3" d="M8.6 22.6a22 22 0 0 1 30.8 0" />
          <path class="wt-arc wt-arc--2" d="M14 28a14.4 14.4 0 0 1 20 0" />
          <path class="wt-arc wt-arc--1" d="M19.4 33.4a6.8 6.8 0 0 1 9.2 0" />
          <circle class="wt-dot" cx="24" cy="38.5" r="2.8" />
          <path v-if="liveState === 'offline'" class="wt-slash" d="M10 10l28 28" />
        </svg>
      </span>
      <div class="wt-hero__text">
        <b class="wt-hero__state">{{ t(`wsTest.state.${liveState}`) }}</b>
        <span class="wt-hero__chips">
          <span v-if="liveTransport" class="wt-chip">{{ t(`wsTest.transport.${liveTransport}`) }}</span>
          <span v-if="liveProtocol && liveProtocol !== 'websocket'" class="wt-chip wt-chip--proto" :class="{ 'wt-chip--weak': protoWeak }"><LiveGlyph v-if="protoWeak" name="warn" />{{ liveProtocol }}</span>
        </span>
      </div>
      <div v-if="rtts.length" class="wt-hero__ms" :title="t('wsTest.last')">
        <b>{{ rtts.at(-1)!.toFixed(0) }}</b><small>ms</small>
      </div>
      <button type="button" class="wt-round" :aria-label="t('wsTest.reconnect')" :title="t('wsTest.reconnect')" @click="reconnect">
        <LiveGlyph name="refresh" :active="liveState === 'connecting'" />
      </button>
    </section>

    <!-- Why the channel is down, or took another way: in plain words, with what to do; the raw reason small below -->
    <!-- The live region stays in the page (one added together with its text is often not read out) -->
    <div role="status" aria-live="polite">
      <Transition name="wt-diag">
        <section v-if="diagnosis" class="wt-diag" :class="`wt-diag--${diagnosis.tone}`">
          <LiveGlyph :name="diagnosis.tone === 'info' ? 'check' : 'warn'" tile />
          <div class="wt-diag__body">
            <b class="wt-diag__title">{{ t(`wsTest.diag.${diagnosis.key}.title`, diagnosis.params) }}</b>
            <p class="wt-diag__text">{{ t(`wsTest.diag.${diagnosis.key}.text`, diagnosis.params) }}</p>
            <div v-if="diagnosis.action" class="wt-diag__actions">
              <button v-if="diagnosis.action === 'auto'" type="button" class="wt-btn" @click="transportChoice = 'auto'"><LiveGlyph name="refresh" />{{ t('wsTest.diag.useAuto') }}</button>
              <button v-else type="button" class="wt-btn" @click="reconnect"><LiveGlyph name="refresh" />{{ t('wsTest.reconnect') }}</button>
            </div>
            <small class="wt-diag__detail"><span>{{ t('wsTest.diag.detail') }}:</span> <bdi dir="ltr">{{ diagnosis.detail }}</bdi></small>
          </div>
        </section>
      </Transition>
    </div>
    <!-- A test that did not go through (not repeated while the channel itself is down) -->
    <section v-if="testError && !(testError.key === 'notOpen' && diagnosis)" class="wt-diag wt-diag--error wt-diag--small" role="alert">
      <LiveGlyph name="warn" tile />
      <div class="wt-diag__body">
        <b class="wt-diag__title">{{ t(`wsTest.diag.${testError.key}.title`) }}</b>
        <p class="wt-diag__text">{{ t(`wsTest.diag.${testError.key}.text`) }}</p>
        <small class="wt-diag__detail"><span>{{ t('wsTest.diag.detail') }}:</span> <bdi dir="ltr">{{ testError.detail }}</bdi></small>
      </div>
    </section>

    <!-- Which way: an iOS segmented control with a sliding thumb -->
    <!-- A tap picks a way; a finger can also slide the thumb along and pick the way it is let go on -->
    <div
      ref="segEl"
      class="wt-seg"
      data-no-menu-swipe
      :class="{ 'wt-seg--drag': seg.dragging.value }"
      role="radiogroup"
      :aria-label="t('wsTest.title')"
      :style="{ '--n': transportOptions.length }"
      @keydown="transportChoice = radioKey($event, transportOptions.map((o) => o.value as LiveChoice), transportChoice)"
      v-on="seg.handlers"
    >
      <span class="wt-seg__thumb" data-seg-thumb aria-hidden="true" />
      <button
        v-for="(o, i) in transportOptions"
        :key="o.value"
        type="button"
        role="radio"
        class="wt-seg__opt"
        :class="{ 'wt-seg__opt--on': seg.shown.value === i }"
        :aria-checked="transportChoice === o.value"
        :tabindex="transportChoice === o.value ? 0 : -1"
        @click="segClick(o.value as LiveChoice)"
      >
        {{ o.label }}
      </button>
    </div>
    <!-- The panel on the server: its process, threads, node protocol, and how far this device's clock is from it -->
    <ul v-if="hello" class="wt-facts-strip">
      <li v-for="(fact, i) in serverFacts" :key="i" :class="i === 3 ? grade(skewGrade) : ''">
        <LiveGlyph :name="(['chip', 'threads', 'nodes', 'clock'] as const)[i]!" />
        <span>{{ fact }}</span>
      </li>
    </ul>

    <div class="wt-grid">
      <!-- Latency -->
      <section class="wt-card" style="--tone: #007aff">
        <header class="wt-card__head">
          <LiveGlyph name="bolt" tile />
          <h4>{{ t('wsTest.latency') }}</h4>
        </header>
        <div class="wt-row">
          <button type="button" class="wt-btn" :class="{ 'wt-btn--busy': pinging > 0 || autoRunning, 'wt-btn--stop': autoRunning }" :aria-disabled="pinging > 0 && !autoRunning" :aria-busy="pinging > 0 || autoRunning" @click="autoRunning ? stopPing() : startPing()"><LiveGlyph :name="autoRunning ? 'stop' : 'send'" :active="pinging > 0 || autoRunning" />{{ autoRunning ? t('wsTest.stop') : t('wsTest.ping') }}</button>
          <label class="wt-switch"><ToggleSwitch v-model="autoPing" />{{ t('wsTest.autoPing') }}</label>
        </div>
        <!-- Shown once there is a reading (no row of dashes before the first ping) -->
        <div v-if="rtts.length" class="wt-big wt-appear" :class="grade(rttGrade(rtts.at(-1)))">
          <b>{{ rtts.at(-1)!.toFixed(1) }}</b><small>ms</small>
          <!-- The last 20 round trips; the top's value small and grey at the end of a dashed line at its height -->
          <div v-if="spark" class="wt-chart" dir="ltr">
            <svg class="wt-spark" viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true">
              <line class="wt-spark__max" x1="0" x2="100" y1="2" y2="2" />
              <path :d="`${spark} L100 28 L0 28 Z`" class="wt-spark__fill" />
              <path :d="spark" class="wt-spark__line" />
            </svg>
            <small class="wt-axis">{{ Math.round(rttMax!) }} ms</small>
          </div>
        </div>
        <!-- Each box says what it is (its glyph) and how good it is (a faint colour: green fast, orange slow, red very slow) -->
        <div v-if="rtts.length" class="wt-stats wt-appear">
          <span :class="grade(rttGrade(rttMin))"><small><LiveGlyph name="down" />{{ t('wsTest.min') }}</small>{{ ms(rttMin) }}</span>
          <span :class="grade(rttGrade(avg(rtts)))"><small><LiveGlyph name="avg" />{{ t('wsTest.avg') }}</small>{{ ms(avg(rtts)) }}</span>
          <span :class="grade(rttGrade(rttMax))"><small><LiveGlyph name="up" />{{ t('wsTest.max') }}</small>{{ ms(rttMax) }}</span>
        </div>
      </section>

      <!-- Throughput -->
      <section class="wt-card" style="--tone: #34c759">
        <header class="wt-card__head">
          <LiveGlyph name="download" tile />
          <h4>{{ t('wsTest.throughput') }}</h4>
        </header>
        <div class="wt-row">
          <div class="wt-pills" role="radiogroup" :aria-label="t('wsTest.throughput')" @keydown="echoKb = radioKey($event, ECHO_SIZES, echoKb)">
            <button v-for="(kb, i) in ECHO_SIZES" :key="kb" type="button" role="radio" class="wt-pill" :class="{ 'wt-pill--on': echoKb === kb }" :aria-checked="echoKb === kb" :tabindex="echoKb === kb || (!ECHO_SIZES.includes(echoKb) && !i) ? 0 : -1" dir="ltr" @click="echoKb = kb">
              {{ kb >= 1024 ? `${kb / 1024} MB` : `${kb} KB` }}
            </button>
          </div>
          <!-- any other size, in MB (decimals too), up to the server's 32 MB: an editable field with a pencil -->
          <label class="wt-custom">
            <LiveGlyph name="pencil" />
            <InputNumber
              v-model="echoMb"
              :min="0.01"
              :max="ECHO_MAX_MB"
              :min-fraction-digits="0"
              :max-fraction-digits="2"
              suffix=" MB"
              :use-grouping="false"
              class="wt-num wt-num--custom"
              input-class="wt-num__input"
              :aria-label="t('wsTest.throughput')"
            />
          </label>
          <button type="button" class="wt-btn" :class="{ 'wt-btn--busy': echoing }" :aria-disabled="echoing" :aria-busy="echoing" @click="echo"><LiveGlyph name="download" :active="echoing" />{{ t('wsTest.echo') }}</button>
        </div>
        <!-- The speed, what it means (a verdict pill, a meter, a plain line), and what was measured (size, time) -->
        <div v-if="echoResult" class="wt-result wt-appear" :class="grade(speedVerdict)">
          <div class="wt-result__head">
            <LiveGlyph name="gauge" tile class="wt-result__glyph" />
            <div class="wt-result__text">
              <span class="wt-result__line">
                <b>{{ echoResult.speed }}</b>
                <span v-if="speedVerdict" class="wt-verdict-pill">{{ t(`wsTest.speed.${speedVerdict}`) }}</span>
              </span>
              <small dir="ltr">≈ {{ formatBitRate(echoResult.bps) }}</small>
            </div>
          </div>
          <!-- Where it sits: a red-to-green track (log scale, 10 KB/s to 10 MB/s), a marker at this speed -->
          <div class="wt-meter" dir="ltr" aria-hidden="true">
            <div class="wt-meter__track"><i class="wt-meter__mark" :style="{ left: `${meterPos(echoResult.bps)}%` }" /></div>
            <div class="wt-meter__ticks"><span style="left: 33.3%">100 KB/s</span><span style="left: 66.7%">1 MB/s</span></div>
          </div>
          <div class="wt-result__chips">
            <span><LiveGlyph name="database" />{{ t('wsTest.speed.size') }} <b dir="ltr">{{ echoResult.size }}</b></span>
            <span><LiveGlyph name="clock" />{{ t('wsTest.speed.time') }} <b>{{ echoTime(echoResult.ms) }}</b></span>
          </div>
          <p class="wt-result__hint">{{ t(speedVerdict ? `wsTest.speed.${speedVerdict}Hint` : 'wsTest.speed.smallHint') }}</p>
        </div>
      </section>

      <!-- Server push: five messages the server sends on its own -->
      <section class="wt-card" style="--tone: #af52de">
        <header class="wt-card__head">
          <LiveGlyph name="broadcast" tile />
          <h4>{{ t('wsTest.serverPush') }}</h4>
        </header>
        <p class="wt-hint">{{ t('wsTest.serverPushHint') }}</p>
        <div class="wt-row">
          <button type="button" class="wt-btn" :class="{ 'wt-btn--busy wt-btn--stop': pushing }" :aria-busy="pushing" @click="pushing ? stopTicks() : startTicks()"><LiveGlyph :name="pushing ? 'stop' : 'play'" :active="pushing" />{{ pushing ? t('wsTest.stop') : t('wsTest.startPush') }}</button>
          <span class="wt-ticks" role="img" :aria-label="`${ticks.length} / ${TICK_COUNT}`">
            <i v-for="n in TICK_COUNT" :key="n" :class="{ 'wt-tick--on': ticks.length >= n, 'wt-tick--next': pushing && ticks.length === n - 1 }" />
          </span>
        </div>
        <div v-if="ticks.length" class="wt-stats">
          <span :class="grade(pushVerdict ? receivedGrade(ticks.length) : null)"><small><LiveGlyph name="inbox" />{{ t('wsTest.received') }}</small>{{ ticks.length }} / {{ TICK_COUNT }}</span>
          <span :class="grade(gapGrade(avg(gaps)))"><small><LiveGlyph name="clock" />{{ t('wsTest.gapAvg') }}</small>{{ ms(avg(gaps)) }}</span>
          <span :class="grade(jitterGrade(jitter))"><small><LiveGlyph name="wave" />{{ t('wsTest.jitter') }}</small>{{ ms(jitter) }}</span>
        </div>
        <p v-if="pushVerdict" class="wt-verdict" :class="`wt-verdict--${pushVerdict}`" :role="pushVerdict === 'missing' ? 'alert' : 'status'">
          <LiveGlyph :name="pushVerdict === 'ok' ? 'check' : 'warn'" />{{ t(`wsTest.pushVerdict.${pushVerdict}`) }}
        </p>
      </section>

      <!-- Change notification: a change published on Redis comes back over the channel -->
      <section class="wt-card" style="--tone: #ff9500">
        <header class="wt-card__head">
          <LiveGlyph name="bell" tile />
          <h4>{{ t('wsTest.push') }}</h4>
        </header>
        <p class="wt-hint">{{ t('wsTest.pushHint') }}</p>
        <div class="wt-row">
          <button type="button" class="wt-btn" :class="{ 'wt-btn--busy': publishing }" :aria-disabled="publishing" :aria-busy="publishing" @click="publish"><LiveGlyph name="bolt" :active="publishing" />{{ t('wsTest.publish') }}</button>
        </div>
        <!-- How long an edit takes to reach open pages and nodes: the time, a verdict, the path, and what it means -->
        <div v-if="pushGrade" class="wt-result wt-appear" :class="grade(pushGrade)" :role="pushTimedOut ? 'alert' : 'status'">
          <div class="wt-result__head">
            <LiveGlyph :name="pushTimedOut ? 'warn' : 'bell'" tile class="wt-result__glyph" />
            <div class="wt-result__text">
              <span class="wt-result__line">
                <b v-if="pushMs !== null">{{ echoTime(pushMs.toFixed(0)) }}</b>
                <span class="wt-verdict-pill">{{ pushTimedOut ? t('wsTest.notify.missing') : t(`wsTest.notify.${pushGrade}`) }}</span>
              </span>
              <small>{{ t('wsTest.notify.route') }}</small>
            </div>
          </div>
          <p class="wt-result__hint">{{ pushTimedOut ? t('wsTest.pushTimeout') : t(`wsTest.notify.${pushGrade}Hint`) }}</p>
        </div>
      </section>

      <!-- Node feed preview -->
      <section class="wt-card wt-card--wide" style="--tone: #30b0c7">
        <header class="wt-card__head">
          <LiveGlyph name="database" tile />
          <h4>{{ t('wsTest.feed') }}</h4>
        </header>
        <p class="wt-hint">{{ t('wsTest.feedHint') }}</p>
        <div class="wt-row">
          <div class="wt-pills" role="radiogroup" :aria-label="t('wsTest.feed')" @keydown="feedLimit = radioKey($event, FEED_LIMITS, feedLimit)">
            <button v-for="(n, i) in FEED_LIMITS" :key="n" type="button" role="radio" class="wt-pill" :class="{ 'wt-pill--on': feedLimit === n }" :aria-checked="feedLimit === n" :tabindex="feedLimit === n || (!FEED_LIMITS.includes(feedLimit) && !i) ? 0 : -1" dir="ltr" @click="feedLimit = n">
              {{ n }}
            </button>
          </div>
          <!-- any other number of users, up to the server's cap: an editable field with a pencil -->
          <label class="wt-custom">
            <LiveGlyph name="pencil" />
            <InputNumber v-model="feedLimit" :min="1" :max="FEED_MAX" :use-grouping="false" class="wt-num wt-num--custom" input-class="wt-num__input" :aria-label="t('wsTest.feed')" />
          </label>
          <button type="button" class="wt-btn" :class="{ 'wt-btn--busy': feedLoading }" :aria-disabled="feedLoading" :aria-busy="feedLoading" @click="loadFeed"><LiveGlyph name="database" :active="feedLoading" />{{ t('wsTest.preview') }}</button>
        </div>
        <p class="wt-note">{{ t('wsTest.feedLimitHint') }}</p>
        <div v-if="feed" class="wt-facts">
          <span><small>{{ t('wsTest.admins') }}</small>{{ feed.admins }}</span>
          <span><small>{{ t('wsTest.users') }}</small>{{ feed.users }}{{ feed.more ? '+' : '' }}</span>
          <span><small>{{ t('wsTest.jsonSize') }}</small>{{ bytes(feed.json_bytes) }}</span>
          <span><small>{{ t('wsTest.wireSize') }}</small>{{ bytes(feed.wire_bytes) }} ({{ ratio }}×)</span>
          <span><small>{{ t('wsTest.buildTime') }}</small>{{ feed.build_ms }} ms</span>
        </div>
      </section>
    </div>

    <!-- Nodes: an iOS inset grouped list -->
    <section class="wt-card wt-card--list" style="--tone: #5856d6">
      <header class="wt-card__head">
        <LiveGlyph name="nodes" tile />
        <h4>{{ t('wsTest.nodes') }}</h4>
        <button type="button" class="wt-link" :aria-disabled="statusLoading" :aria-busy="statusLoading" @click="loadStatus"><LiveGlyph name="refresh" :active="statusLoading" />{{ t('wsTest.refresh') }}</button>
      </header>
      <template v-if="status">
        <ul v-if="status.parent" class="wt-list">
          <li>
            <span class="wt-node"><i class="wt-led" :class="status.parent.connected ? 'wt-led--on' : 'wt-led--warn'" />{{ t('wsTest.toParent') }}</span>
            <b class="wt-state" :class="status.parent.connected ? 'wt-state--on' : 'wt-state--warn'">{{ status.parent.connected ? t('wsTest.connected') : t('wsTest.notConnected') }}</b>
          </li>
          <li><span>{{ t('wsTest.parentHost') }}</span><b dir="ltr">{{ status.parent.host || '—' }}</b></li>
          <li><span>{{ t('wsTest.rows') }}</span><b>{{ status.parent.rows }}</b></li>
          <li><span>{{ t('wsTest.lastBatch') }}</span><b>{{ when(status.parent.last_batch_at) }}</b></li>
          <li><span>{{ t('wsTest.lastError') }}</span><b>{{ status.parent.last_error || '—' }}</b></li>
        </ul>
        <ul v-if="status.nodes.length" class="wt-list">
          <li v-for="n in status.nodes" :key="n.unique_id">
            <span class="wt-node">
              <i class="wt-led" :class="`wt-led--${nodeState(n)}`" />
              <span>
                {{ n.name }}
                <small>{{ t('wsTest.lastSeen') }}: {{ n.last_seen ? new Date(n.last_seen).toLocaleString() : '—' }}</small>
              </span>
            </span>
            <b class="wt-state" :class="`wt-state--${nodeState(n)}`">{{ n.websocket ? t('wsTest.connected') : t('wsTest.notConnected') }}</b>
          </li>
        </ul>
        <p v-if="!status.parent && !status.nodes.length" class="wt-hint">{{ t('wsTest.noNodes') }}</p>
      </template>
    </section>

    <!-- What happened: a dark console card -->
    <section class="wt-console">
      <header class="wt-console__head">
        <span class="wt-console__dots" aria-hidden="true"><i /><i /><i /></span>
        <span>{{ t('wsTest.log') }}</span>
        <button type="button" class="wt-link wt-link--dark" @click="log = []"><LiveGlyph name="trash" />{{ t('wsTest.clear') }}</button>
      </header>
      <div class="wt-console__body" dir="ltr">
        <div v-for="(entry, i) in log" :key="i"><span class="wt-console__time">{{ entry.time }}</span> {{ entry.text }}</div>
        <div v-if="!log.length" class="wt-console__time">{{ t('wsTest.empty') }}</div>
      </div>
    </section>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import Dialog from 'primevue/dialog'
import ToggleSwitch from 'primevue/toggleswitch'
import InputNumber from 'primevue/inputnumber'
import LiveGlyph from '@/features/apply/components/LiveGlyph.vue'
import { formatBitRate } from '@/shared/utils/format-metrics'
import { useSegmentDrag } from '@/shared/composables/useSegmentDrag'
import { LiveNotSent, liveCall, liveChoose, liveCurrentChoice, liveIssue, liveProtocol, liveReconnect, liveState, liveStream, liveTransport, type LiveChoice, type Subscription } from '@/core/live/live'

const props = defineProps<{ visible: boolean }>()
const emit = defineEmits<{ 'update:visible': [value: boolean] }>()
const { t } = useI18n()

interface Hello {
  pid: number
  threads: number
  protocol: number
  server_time: number
}
interface Feed {
  admins: number
  users: number
  more: boolean
  json_bytes: number
  wire_bytes: number
  build_ms: number
}
interface Status {
  nodes: { name: string; unique_id: string; websocket: boolean; last_seen: string | null }[]
  parent: { connected: boolean; host: string; rows: number; last_batch_at: number | null; last_error: string } | null
}

const PUSH_TIMEOUT_MS = 5000
const LOG_SIZE = 200

const hello = ref<Hello | null>(null)
const skew = ref('—')
const rtts = ref<number[]>([])
const autoPing = ref(false)
const echoKb = ref(1024)
const echoing = ref(false)
const echoResult = ref<{ size: string; ms: string; speed: string; bps: number; bytes: number } | null>(null)
const pushMs = ref<number | null>(null)
const pushTimedOut = ref(false)
const feedLimit = ref(100)
const feed = ref<Feed | null>(null)
const status = ref<Status | null>(null)
const log = ref<{ time: string; text: string }[]>([])

/** Which way the channel goes: automatic (HTTP/3, then HTTP/2, then a WebSocket), or only one of them. */
const transportChoice = ref<LiveChoice>('auto')
const transportOptions = computed(() => [
  { label: t('wsTest.choice.auto'), value: 'auto' },
  { label: 'HTTP/3', value: 'h3' },
  { label: 'HTTP/2', value: 'h2' },
  { label: 'WebSocket', value: 'ws' },
])
watch(transportChoice, (next) => {
  note(`way: ${next}`)
  // close() may have chosen it already (directly, for an unmount): not a second reconnect
  if (next !== liveCurrentChoice()) liveChoose(next)
})
watch(liveProtocol, (protocol) => protocol && note(`riding ${protocol} (${liveTransport.value})`))

/** Server push: the server sends TICK_COUNT messages on its own; the page asks nothing in between. */
const TICK_COUNT = 5
const TICK_MS = 1000
const ticks = ref<number[]>([])
const gaps = computed(() => ticks.value.slice(1).map((at, i) => at - ticks.value[i]!))
const pushing = ref(false)
const pushVerdict = ref<'ok' | 'missing' | null>(null)
let tickFeed: Subscription | null = null

function startTicks() {
  tickFeed?.stop()
  ticks.value = []
  pushVerdict.value = null
  pushing.value = true
  tickFeed = liveStream<{ n: number }>('ticks', () => ({ count: TICK_COUNT, interval_ms: TICK_MS }), {
    pauseWhenHidden: false,
    onData: (data) => {
      ticks.value = [...ticks.value, performance.now()]
      note(`push ${data.n}/${TICK_COUNT}`)
    },
    onError: (e) => note(`push ✗ ${e.status} ${e.message}`),
    onEnd: () => {
      // stopped by hand: no verdict on a run cut short
      if (!pushing.value) return
      pushing.value = false
      pushVerdict.value = ticks.value.length === TICK_COUNT ? 'ok' : 'missing'
    },
  })
}

/** Stop: the rest of the server's messages are not waited for. */
function stopTicks() {
  pushing.value = false
  pushVerdict.value = null
  tickFeed?.stop()
  tickFeed = null
}

let pingTimer: number | undefined
let pushTimer: number | undefined
let pushStarted: number | null = null
let changes: Subscription | null = null

/** How good a reading is, for its box's faint colour: green good, orange fair, red poor (none before a reading). */
type Grade = 'good' | 'fair' | 'poor' | 'bad'
const by = (value: number | undefined | null, good: number, fair: number, higherIsBetter = false): Grade | null =>
  value === undefined || value === null || Number.isNaN(value) ? null : higherIsBetter ? (value >= good ? 'good' : value >= fair ? 'fair' : 'poor') : value <= good ? 'good' : value <= fair ? 'fair' : 'poor'
/** A round trip: under 500 ms green, up to 1 s orange, more red, over 2 s a deeper red. */
const rttGrade = (value?: number | null): Grade | null =>
  value === undefined || value === null || Number.isNaN(value) ? null : value < 500 ? 'good' : value <= 1000 ? 'fair' : value <= 2000 ? 'poor' : 'bad'
/** This device's clock against the server's (sign-ins and certificates go wrong when it is far off): coloured only when off. */
const skewMs = ref<number | null>(null)
const skewGrade = computed((): Grade | null => {
  const off = skewMs.value === null ? 0 : Math.abs(skewMs.value)
  return off < 2000 ? null : off < 30_000 ? 'fair' : 'poor'
})
/** The server facts sentence, already translated, cut at its " · " into its four facts. */
const serverFacts = computed(() =>
  hello.value ? t('wsTest.server', { pid: hello.value.pid, threads: hello.value.threads, protocol: hello.value.protocol, skew: skew.value }).split(' · ') : [],
)
/** Download speed in bytes a second: 1 MB/s and more is good, 200 KB/s usable. */
const speedGrade = (value?: number | null) => by(value, 1024 * 1024, 200 * 1024, true)
/** Under 1 MB a download measures the round trip more than the bandwidth (speed.smallHint): its speed is shown, not graded. */
const SPEED_GRADED_FROM = 1024 * 1024
/** The last download's verdict (null for a small one): its pill, colour and line. */
const speedVerdict = computed((): 'good' | 'fair' | 'poor' | null => {
  const r = echoResult.value
  if (!r || r.bytes < SPEED_GRADED_FROM) return null
  return speedGrade(r.bps) as 'good' | 'fair' | 'poor' | null
})
/** The marker on the meter: 10 KB/s at the left, 10 MB/s at the right, a log scale (each third ten times more). */
const meterPos = (bps: number) => Math.min(100, Math.max(0, ((Math.log10(Math.max(bps, 1)) - 4) / 3) * 100))
/** The change notification's grade: a round trip's colours; no notification at all is the worst. */
const pushGrade = computed((): Grade | null => (pushTimedOut.value ? 'bad' : rttGrade(pushMs.value)))
/** A node's light: connected; dropped in the last two minutes (reconnecting); or gone. */
const NODE_RECENT_MS = 2 * 60 * 1000
/** What is left of the clock difference after skewMs (half a round trip, at most): a node seen "in the future" by that much. */
const NODE_CLOCK_SLACK_MS = 5000
function nodeState(n: { websocket: boolean; last_seen: string | null }): 'on' | 'warn' | 'off' {
  if (n.websocket) return 'on'
  // last_seen is UTC with its offset (live/debug.py), so the age does not depend on either side's time zone; it is
  // measured on the server's clock (this device's may be off by skewMs), a little below zero is a just-now
  const age = n.last_seen ? Date.now() + (skewMs.value ?? 0) - new Date(n.last_seen).getTime() : NaN
  return age > -NODE_CLOCK_SLACK_MS && age < NODE_RECENT_MS ? 'warn' : 'off'
}
/** The time it took: ms under a second, else seconds. */
const echoTime = (ms: string) => (Number(ms) < 1000 ? `${ms} ms` : t('wsTest.speed.seconds', { n: (Number(ms) / 1000).toFixed(1) }))
/** All the server's messages came, most of them, or few. */
const receivedGrade = (n: number) => by(n, TICK_COUNT, 3, true)
/** The server sends one a second: the gap's distance from a second (a buffering proxy bunches them). */
const gapGrade = (value?: number) => by(value === undefined ? undefined : Math.abs(value - TICK_MS), 150, 500)
/** How uneven the gaps are. */
const jitterGrade = (value?: number) => by(value, 150, 600)
const grade = (g: Grade | null) => (g ? `wt-g wt-g--${g}` : '')
const rttMin = computed(() => (rtts.value.length ? Math.min(...rtts.value) : undefined))
const rttMax = computed(() => (rtts.value.length ? Math.max(...rtts.value) : undefined))
const jitter = computed(() => (gaps.value.length ? Math.max(...gaps.value) - Math.min(...gaps.value) : undefined))

/** The throughput test's largest download (the server's MAX_ECHO). */
const ECHO_MAX_MB = 32
/** The custom size in MB, for the field (the test itself counts KB). */
const echoMb = computed({
  get: () => Math.round((echoKb.value / 1024) * 100) / 100,
  set: (mb: number | null) => {
    // PrimeVue writes the shown (rounded) value back on blur: 64 KB shows 0.06 MB, which must not turn it into 61 KB
    if (mb && mb > 0 && mb !== Math.round((echoKb.value / 1024) * 100) / 100) echoKb.value = Math.max(1, Math.min(ECHO_MAX_MB * 1024, Math.round(mb * 1024)))
  },
})
/** Quick sizes for the throughput test and the feed preview (any other value goes in the small field beside them). */
const ECHO_SIZES = [64, 256, 1024, 8192]
const FEED_LIMITS = [100, 1000, 5000]
/** The server's cap on a preview (live/debug.py MAX_FEED_LIMIT): five of the 1000-user batches a node really gets. */
const FEED_MAX = 5000
/** The selected way's place in the segmented control (its sliding thumb). */
const choiceIndex = computed(() => Math.max(0, transportOptions.value.findIndex((o) => o.value === transportChoice.value)))
/** The segmented control's thumb: slid by a finger and moved on a spring, like iOS (shared/composables/useSegmentDrag). */
const seg = useSegmentDrag({
  count: () => transportOptions.value.length,
  selected: () => choiceIndex.value,
  pick: (i) => (transportChoice.value = transportOptions.value[i]!.value as LiveChoice),
})
const segEl = seg.el
function segClick(value: LiveChoice) {
  if (seg.tapped()) transportChoice.value = value
}
/** The last 20 round trips as a sparkline path (0..100 x 0..28), the newest on the right, 0 ms at the bottom. */
const spark = computed(() => {
  const values = rtts.value
  if (values.length < 2) return ''
  // from zero (the floor is 0 ms, so a small jitter stays small) up to the highest, which the dashed top line labels
  const top = rttMax.value || 1
  return values.map((v, i) => `${i ? 'L' : 'M'}${((i / (values.length - 1)) * 100).toFixed(1)} ${(26 - (v / top) * 24).toFixed(1)}`).join(' ')
})
/** A protocol that is neither HTTP/3 nor HTTP/2 (HTTP/1.1, or one the browser does not say): the stream may be held back. */
const protoWeak = computed(() => !!liveProtocol.value && !['h3', 'h2'].includes(liveProtocol.value))
const ratio = computed(() => (feed.value?.wire_bytes ? (feed.value.json_bytes / feed.value.wire_bytes).toFixed(1) : '—'))

function note(text: string) {
  log.value.unshift({ time: new Date().toLocaleTimeString(), text: text.length > 300 ? `${text.slice(0, 300)}…` : text })
  if (log.value.length > LOG_SIZE) log.value.length = LOG_SIZE
}
/**
 * Arrow keys (mirrored in RTL) and Home/End on a radio group: the choice it moves to, focused; the current one for any other key.
 */
function radioKey<T>(event: KeyboardEvent, values: readonly T[], current: T): T {
  const group = event.currentTarget as HTMLElement
  const rtl = getComputedStyle(group).direction === 'rtl'
  const steps: Record<string, number> = { ArrowRight: rtl ? -1 : 1, ArrowLeft: rtl ? 1 : -1, ArrowDown: 1, ArrowUp: -1 }
  const at = values.indexOf(current)
  let next: number
  // from a value that is not one of them (typed in the field beside): forward to the first, back to the last
  if (event.key in steps) next = at < 0 ? (steps[event.key]! > 0 ? 0 : values.length - 1) : (at + steps[event.key]! + values.length) % values.length
  else if (event.key === 'Home') next = 0
  else if (event.key === 'End') next = values.length - 1
  else return current
  event.preventDefault()
  group.querySelectorAll<HTMLElement>('[role="radio"]')[next]?.focus()
  return values[next]!
}
function ms(value: number | undefined): string {
  return value === undefined ? '—' : `${value.toFixed(1)} ms`
}
function avg(values: number[]): number | undefined {
  return values.length ? values.reduce((a, b) => a + b, 0) / values.length : undefined
}
function bytes(n: number): string {
  return n >= 1048576 ? `${(n / 1048576).toFixed(2)} MB` : n >= 1024 ? `${(n / 1024).toFixed(1)} KB` : `${n} B`
}
function when(epoch: number | null): string {
  return epoch ? new Date(epoch * 1000).toLocaleTimeString() : '—'
}

/** How long a test waits for the channel to open before it gives up (the channel's own default). */
const CALL_OPEN_WAIT_MS = 15_000
async function call<T>(method: string, params: Record<string, unknown> = {}, timeoutMs?: number, holdsChannel = false): Promise<T | null> {
  try {
    const result = await liveCall<T>(method, params, timeoutMs, timeoutMs === undefined ? undefined : CALL_OPEN_WAIT_MS, holdsChannel)
    if (testError.value?.method === method) testError.value = null
    note(`${method} ✓`)
    return result
  } catch (e) {
    const message = (e as Error).message
    testError.value = { key: testErrorKey(e), detail: `${method}: ${message}`, method }
    note(`${method} ✗ ${message}`)
    return null
  }
}

/** Why a test did not go through, in words for people (the channel's own messages are fixed English). */
function testErrorKey(e: unknown): DiagKey {
  if (e instanceof LiveNotSent) return 'notOpen'
  const message = (e as Error)?.message ?? ''
  if (message === 'No answer from the live connection') return 'noAnswer'
  if (message === 'The live connection closed') return 'closed'
  return 'failed'
}

type DiagKey = 'h3Missing' | 'h1Only' | 'h3Preferred' | 'wsBlocked' | 'auth' | 'forbidden' | 'notFound' | 'server' | 'unreachable' | 'fallback' | 'notOpen' | 'noAnswer' | 'closed' | 'failed'
interface Diagnosis {
  key: DiagKey
  tone: 'info' | 'warn' | 'error'
  params: Record<string, string | number>
  /** The channel's own words (English), shown small for whoever wants them. */
  detail: string
  /** What the card offers: go back to Automatic, or reconnect. */
  action: 'auto' | 'retry' | null
}
/** A test's failure, shown under the state. */
const testError = ref<{ key: DiagKey; detail: string; method: string } | null>(null)

/**
 * Why the channel is down (or took another way), from the channel's last issue: "<way> rode <protocol>" when the way
 * was reached over a protocol the choice does not take, "<way>: <error>" when it could not be opened at all.
 */
const diagnosis = computed((): Diagnosis | null => {
  const issue = liveIssue.value
  if (!issue) return null
  // Connected, but not on the first way: name the way that was not taken (technical names, no raw English sentence)
  if (liveState.value === 'open') return { key: 'fallback', tone: 'info', params: { detail: issue.startsWith('websocket') ? 'WebSocket' : 'HTTP/3 · HTTP/2' }, detail: issue, action: null }
  const rode = /^(\w+) rode (.+)$/.exec(issue)
  if (rode) {
    const protocol = rode[2]!
    // HTTP/2 chosen, but the browser took HTTP/3 (it prefers it when it can): nothing on the way is wrong
    if (transportChoice.value === 'h2' && protocol === 'h3') return { key: 'h3Preferred', tone: 'info', params: { protocol }, detail: issue, action: 'auto' }
    // HTTP/3 chosen, HTTP/2 came: UDP (QUIC) does not get through, Automatic rides HTTP/2
    if (transportChoice.value === 'h3' && protocol === 'h2') return { key: 'h3Missing', tone: 'warn', params: { protocol }, detail: issue, action: 'auto' }
    // anything older (HTTP/1.1, or unknown): a proxy that speaks only HTTP/1.1, Automatic falls back to a WebSocket
    if (transportChoice.value === 'h3' || transportChoice.value === 'h2') return { key: 'h1Only', tone: 'warn', params: { protocol }, detail: issue, action: 'auto' }
  }
  const failed = /^(\w+): (.*)$/.exec(issue)
  if (failed) {
    const status = Number(/answered (\d{3})/.exec(failed[2]!)?.[1] ?? 0)
    // A WebSocket gives no status: blame the way only when this device is online at all
    if (failed[1] === 'websocket' && navigator.onLine) return { key: 'wsBlocked', tone: 'warn', params: {}, detail: issue, action: transportChoice.value === 'ws' ? 'auto' : 'retry' }
    if (status === 401) return { key: 'auth', tone: 'error', params: {}, detail: issue, action: 'retry' }
    // the channel's address check (live/channel.py): the page is not on the panel's own address
    if (status === 403) return { key: 'forbidden', tone: 'error', params: {}, detail: issue, action: 'retry' }
    if (status === 404) return { key: 'notFound', tone: 'error', params: {}, detail: issue, action: 'retry' }
    // any other answer (5xx, or a 4xx such as 400, 421, 429): the server was reached, it refused
    if (status) return { key: 'server', tone: 'error', params: { status }, detail: issue, action: 'retry' }
  }
  return { key: 'unreachable', tone: 'error', params: {}, detail: issue, action: transportChoice.value === 'auto' ? 'retry' : 'auto' }
})

async function loadHello() {
  const result = await call<Hello>('hello')
  if (!result) return
  hello.value = result
  skewMs.value = result.server_time * 1000 - Date.now()
  skew.value = `${skewMs.value.toFixed(0)} ms`
}

/** A busy button stays busy at least this long: a 60 ms ping would otherwise flash by unseen. */
const BUSY_MIN_MS = 700
const busyRest = (since: number) => new Promise<void>((done) => window.setTimeout(done, Math.max(0, BUSY_MIN_MS - (performance.now() - since))))

/** Pings on their way (the button is busy until each comes back; Every Second keeps its glyph alive). */
const pinging = ref(0)
/** Every Second only arms the repeat: it starts with the next tap on Ping, and stops when switched off. */
const autoRunning = ref(false)
function startPing() {
  if (pinging.value > 0) return
  void ping()
  if (autoPing.value && !autoRunning.value) {
    autoRunning.value = true
    pingTimer = window.setInterval(() => liveState.value === 'open' && void ping(), 1000)
  }
}
function stopPing() {
  window.clearInterval(pingTimer)
  autoRunning.value = false
}
async function ping() {
  pinging.value++
  const started = performance.now()
  try {
    if (await call('ping', { t: started })) rtts.value = [...rtts.value.slice(-19), performance.now() - started]
  } finally {
    if (!autoRunning.value) await busyRest(started)
    pinging.value--
  }
}

/**
 * A download's time limit: the usual 15 s plus its size at 256 KB/s (32 MB: about 2.4 minutes), so a big download on a
 * slow but working link is measured instead of cut off. There is no Stop: the server cannot recall a reply, and one left
 * on the way would hold up (and slow down) every test after it on the same channel.
 */
const ECHO_FLOOR_BPS = 256 * 1024
const echoTimeout = (size: number) => 15_000 + Math.ceil((size / ECHO_FLOOR_BPS) * 1000)
/** Each download's number: one the dialog closed under (its channel cut) drops what comes back, error included. */
let echoRun = 0
async function echo() {
  if (echoing.value) return
  const run = ++echoRun
  echoing.value = true
  const size = echoKb.value * 1024
  const started = performance.now()
  const result = await call<{ size: number; data: string }>('echo', { size }, echoTimeout(size), true)
  const tookMs = performance.now() - started
  if (run !== echoRun) {
    if (testError.value?.method === 'echo') testError.value = null
    return
  }
  await busyRest(started)
  echoing.value = false
  if (!result) return
  const took = tookMs
  const bps = (result.data.length / took) * 1000
  echoResult.value = { size: bytes(result.data.length), ms: took.toFixed(0), speed: `${bytes(bps)}/s`, bps, bytes: result.data.length }
}

/** A change was published and its notification has not come back yet (nor timed out). */
const publishing = ref(false)
/** Each publish's number: a late answer of an earlier one does not touch the current one. */
let pushRun = 0
let publishedAt = 0
/**
 * The time counts from when the change goes out: now if the channel is open, else from when it opens (the call waits
 * for it). The 5 s for the notification start once the server said it published; nothing sent, no Redis verdict.
 */
async function publish() {
  if (publishing.value) return
  const run = ++pushRun
  publishing.value = true
  publishedAt = performance.now()
  pushMs.value = null
  pushTimedOut.value = false
  window.clearTimeout(pushTimer)
  pushStarted = liveState.value === 'open' ? performance.now() : null
  const sent = await call('publish')
  if (run !== pushRun) return
  if (!sent) {
    // not sent, or no answer: the test's error card says why, Redis is not blamed
    pushStarted = null
    publishing.value = false
    return
  }
  if (pushMs.value !== null) return // the notification came before the answer
  pushTimer = window.setTimeout(() => {
    if (run !== pushRun || pushMs.value !== null) return
    pushTimedOut.value = true
    pushStarted = null
    publishing.value = false
  }, PUSH_TIMEOUT_MS)
}
/** The channel opened while a publish waited for it: that is when the change goes out. */
watch(liveState, (state) => {
  if (state === 'open' && publishing.value && pushStarted === null && pushMs.value === null && !pushTimedOut.value) pushStarted = performance.now()
})

const feedLoading = ref(false)
async function loadFeed() {
  if (feedLoading.value) return
  feedLoading.value = true
  const started = performance.now()
  try {
    feed.value = await call<Feed>('feed', { limit: feedLimit.value })
    await busyRest(started)
  } finally {
    feedLoading.value = false
  }
}

/** The nodes' status is being read: the Refresh glyph turns until it comes. */
const statusLoading = ref(false)
async function loadStatus() {
  if (statusLoading.value) return
  statusLoading.value = true
  try {
    // a failed read leaves no list: an old one would show nodes as connected that may not be
    status.value = await call<Status>('status')
  } finally {
    statusLoading.value = false
  }
}

function reconnect() {
  testError.value = null
  note('reconnect')
  liveReconnect()
}

function open() {
  changes = liveStream<{ tags: string[] }>('changes', () => ({ tags: ['debug', 'user', 'admin_user'] }), {
    onData: (data) => {
      note(`change ${data.tags.join(', ')}`)
      if (pushStarted !== null && data.tags.includes('debug')) {
        const run = pushRun
        pushMs.value = performance.now() - pushStarted
        pushStarted = null
        window.clearTimeout(pushTimer)
        void busyRest(publishedAt).then(() => run === pushRun && (publishing.value = false))
      }
    },
    onError: (e) => note(`changes ✗ ${e.status} ${e.message}`),
  })
  void loadHello()
  void loadStatus()
}

function close() {
  // the rest of the panel goes back to the usual order; called directly, as on unmount (Back) the watcher no longer runs
  if (transportChoice.value !== 'auto') {
    liveChoose('auto')
    transportChoice.value = 'auto'
  }
  // a download in flight: nobody waits for it any more, and its big answer would hold the whole panel's channel for
  // minutes: the channel is reconnected (the server's answer goes with the old connection), the result dropped
  if (echoing.value) {
    echoRun++
    echoing.value = false
    liveReconnect()
  }
  // a run in flight is cut short (no verdict); a finished one keeps its result for when the dialog opens again
  if (pushing.value) stopTicks()
  changes?.stop()
  changes = null
  autoPing.value = false
  stopPing()
  // a publish in flight: its notification can no longer come (the stream is closed)
  pushRun++
  window.clearTimeout(pushTimer)
  pushStarted = null
  publishing.value = false
  // a drag the dialog closed under ends without a pick; the thumb sits on the (now Automatic) choice at once: nothing
  // animates behind a closed dialog
  seg.reset()
}

watch(() => props.visible, (shown) => (shown ? open() : close()), { immediate: true })
watch(liveState, (state) => {
  note(`connection: ${state}`)
  // Open again: a test that failed while it was down (not open, closed, no answer) is no longer the news
  if (state === 'open') testError.value = null
})
watch(autoPing, (on) => {
  if (on) return
  window.clearInterval(pingTimer)
  autoRunning.value = false
})
onBeforeUnmount(close)
</script>

<style scoped>
.wt-sub {
  margin: 0 0 1rem;
  font-size: 0.9rem;
  line-height: 1.45;
  color: var(--p-text-muted-color);
}
/* ---- The state card: a gradient in the state's colour, the signal glyph, the way and the last round trip ---- */
.wt-hero {
  --state: #8e8e93;
  display: flex;
  align-items: center;
  gap: 0.9rem;
  padding: 0.9rem 1rem;
  border-radius: 22px;
  color: #fff;
  background:
    radial-gradient(120% 140% at 0% 0%, rgba(255, 255, 255, 0.14), transparent 55%),
    linear-gradient(120deg, color-mix(in srgb, var(--state) 80%, #fff), color-mix(in srgb, var(--state) 92%, #000));
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.3),
    0 10px 24px -16px color-mix(in srgb, var(--state) 70%, transparent);
  transition: background 0.4s ease;
}
.wt-hero--open {
  --state: #30d158;
}
.wt-hero--connecting {
  --state: #0a84ff;
}
.wt-hero--offline {
  --state: #ff9f0a;
}
.wt-orb {
  position: relative;
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 3.6rem;
  height: 3.6rem;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.18);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.3);
}
.wt-orb__halo {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  border: 2px solid rgba(255, 255, 255, 0.55);
  opacity: 0;
}
.wt-hero--open .wt-orb__halo {
  animation: wt-halo 2.4s ease-out infinite;
}
@keyframes wt-halo {
  0% {
    transform: scale(1);
    opacity: 0.7;
  }
  100% {
    transform: scale(1.6);
    opacity: 0;
  }
}
.wt-orb svg {
  width: 2.3rem;
  height: 2.3rem;
  fill: none;
  stroke: #fff;
  stroke-width: 3.4;
  stroke-linecap: round;
}
.wt-dot {
  fill: #fff;
  stroke: none;
}
.wt-slash {
  stroke-width: 3.6;
}
/* Connecting: the arcs light up one after another, reaching out */
.wt-hero--connecting .wt-arc {
  animation: wt-reach 1.4s ease-in-out infinite;
}
.wt-hero--connecting .wt-arc--2 {
  animation-delay: 0.2s;
}
.wt-hero--connecting .wt-arc--3 {
  animation-delay: 0.4s;
}
.wt-hero--offline .wt-arc,
.wt-hero--idle .wt-arc {
  opacity: 0.4;
}
@keyframes wt-reach {
  0%,
  60%,
  100% {
    opacity: 0.3;
  }
  25% {
    opacity: 1;
  }
}
.wt-hero__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}
.wt-hero__state {
  font-size: 1.12rem;
  font-weight: 700;
  letter-spacing: -0.01em;
  line-height: 1.25;
}
.wt-hero__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
}
.wt-chip {
  padding: 0.12rem 0.55rem;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.2);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.28);
}
.wt-chip--proto {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  text-transform: uppercase;
}
.wt-chip--weak {
  background: rgba(0, 0, 0, 0.3);
}
.wt-hero__ms {
  display: flex;
  align-items: baseline;
  gap: 0.15rem;
  font-variant-numeric: tabular-nums;
}
.wt-hero__ms b {
  font-size: 1.7rem;
  font-weight: 700;
  letter-spacing: -0.02em;
}
.wt-hero__ms small {
  font-size: 0.78rem;
  opacity: 0.85;
}
.wt-round {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 2.5rem;
  height: 2.5rem;
  border: 0;
  border-radius: 50%;
  color: #fff;
  background: rgba(255, 255, 255, 0.2);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.3);
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition: transform 0.12s ease;
}
.wt-round:active {
  transform: scale(0.92);
}
/* ---- Which way: the iOS segmented control ---- */
.wt-seg {
  position: relative;
  touch-action: pan-y;
  user-select: none;
  -webkit-user-select: none;
  display: grid;
  grid-template-columns: repeat(var(--n), minmax(0, 1fr));
  margin-top: 0.9rem;
  padding: 3px;
  border-radius: 12px;
  background: color-mix(in srgb, var(--p-text-color) 8%, transparent);
}
/* The thumb: one slot wide, moved by whole slots (100% of its own width) by the spring (an inline transform; RTL the other way) */
.wt-seg__thumb {
  position: absolute;
  top: 3px;
  bottom: 3px;
  inset-inline-start: 3px;
  width: calc((100% - 6px) / var(--n));
  border-radius: 9px;
  background: var(--p-content-background);
  box-shadow:
    0 3px 8px rgba(0, 0, 0, 0.12),
    0 0 0 0.5px rgba(0, 0, 0, 0.04);
  transform: scale(var(--s, 1));
  will-change: transform;
  transition:
    --s 0.4s cubic-bezier(0.34, 1.56, 0.64, 1),
    box-shadow 0.3s ease;
}
/* Dark: the chosen way is lighter than the track, as on iOS (the dialog's own colour would read as a hole) */
html.app-dark .wt-seg__thumb {
  background: color-mix(in srgb, var(--p-text-color) 20%, var(--p-content-background));
}
/* While a finger holds it: a little larger and lifted, like the iOS lens under a finger (the scale springs in and out) */
.wt-seg--drag .wt-seg__thumb {
  --s: 1.06;
  box-shadow:
    0 6px 16px rgba(0, 0, 0, 0.16),
    0 0 0 0.5px rgba(0, 0, 0, 0.05);
}
@property --s {
  syntax: '<number>';
  inherits: false;
  initial-value: 1;
}
.wt-seg__opt {
  position: relative;
  min-height: 2.1rem;
  padding: 0 0.3rem;
  border: 0;
  background: none;
  font: inherit;
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
  cursor: pointer;
  white-space: nowrap;
  transition: color 0.25s ease;
  overflow: hidden;
  text-overflow: ellipsis;
  -webkit-tap-highlight-color: transparent;
}
@media (max-width: 480px) {
  .wt-seg__opt {
    padding: 0 0.1rem;
    font-size: 0.76rem;
    letter-spacing: -0.01em;
  }
}
/* The way under the thumb: the full text colour (one weight for all, so the labels never shift as it moves) */
.wt-seg__opt--on {
  color: var(--p-text-color);
}
/* ---- The test cards: iOS widgets, each with its glyph tile and tone ---- */
.wt-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.85rem;
  margin-top: 1rem;
}
.wt-card {
  display: flex;
  flex-direction: column;
  gap: 0.7rem;
  min-width: 0;
  padding: 0.95rem;
  border-radius: 20px;
  background: color-mix(in srgb, var(--p-text-color) 4%, transparent);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--p-text-color) 7%, transparent);
}
.wt-card--wide {
  grid-column: 1 / -1;
}
.wt-card--list {
  margin-top: 0.85rem;
}
.wt-card__head {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}
.wt-card__head h4 {
  flex: 1;
  margin: 0;
  font-size: 1rem;
  font-weight: 700;
  letter-spacing: -0.01em;
}
.wt-hint {
  margin: 0;
  font-size: 0.82rem;
  line-height: 1.45;
  color: var(--p-text-muted-color);
}
.wt-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.55rem;
}
/* A tinted capsule in the card's tone */
.wt-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  min-height: 2.25rem;
  padding: 0 0.95rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-size: 0.86rem;
  font-weight: 600;
  /* Filled in the card's tone, a shade deeper than its glyph tile */
  color: #fff;
  background: linear-gradient(180deg, color-mix(in srgb, var(--tone) 88%, #fff), color-mix(in srgb, var(--tone) 90%, #000));
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.22),
    0 4px 10px -6px color-mix(in srgb, var(--tone) 70%, transparent);
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition:
    transform 0.12s ease,
    opacity 0.15s ease;
}
/* Dark mode: the verdict pill's tone is bright enough with less of the text colour */
html.app-dark .wt-verdict-pill {
  color: color-mix(in srgb, var(--g) 78%, var(--p-text-color));
}
.wt-btn:active:not(:disabled):not([aria-disabled='true']) {
  transform: scale(0.96);
}
.wt-btn:hover:not(:disabled):not([aria-disabled='true']) {
  filter: brightness(1.06);
}
.wt-btn:disabled,
.wt-btn[aria-disabled='true'] {
  opacity: 0.6;
  cursor: default;
}
/* Busy: faded (it was pressed and is working), its glyph alive, a faint light sweeping across */
.wt-btn--busy[aria-disabled='true'] {
  position: relative;
  overflow: hidden;
  opacity: 0.55;
  cursor: progress;
  box-shadow: none;
}
.wt-btn--busy::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(100deg, transparent 20%, rgba(255, 255, 255, 0.35) 50%, transparent 80%);
  transform: translateX(-100%);
  animation: wt-sweep 1.3s ease-in-out infinite;
}
/* Busy and stoppable: the label is Stop, only lightly faded so it reads as a button that still answers */
.wt-btn--stop {
  position: relative;
  overflow: hidden;
  opacity: 0.82;
  box-shadow: none;
}
@keyframes wt-sweep {
  to {
    transform: translateX(100%);
  }
}
/* The server facts: four small tiles, each with its glyph; the clock one coloured when this device is far off */
.wt-facts-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.3rem;
  margin: 0.55rem 0 0;
  padding: 0;
  list-style: none;
}
.wt-facts-strip li {
  display: flex;
  align-items: center;
  gap: 0.3rem;
  min-width: 0;
  padding: 0.3rem 0.5rem;
  border-radius: 9px;
  font-size: 0.68rem;
  line-height: 1.25;
  color: var(--p-text-muted-color);
  background: color-mix(in srgb, var(--p-text-color) 4%, transparent);
}
.wt-facts-strip li .lg {
  font-size: 0.8rem;
  color: var(--p-text-color);
  opacity: 0.7;
}
.wt-facts-strip li.wt-g {
  color: color-mix(in srgb, var(--g) 65%, var(--p-text-color));
  background: color-mix(in srgb, var(--g) 10%, transparent);
}
.wt-facts-strip li.wt-g .lg {
  color: var(--g);
  opacity: 1;
}
@media (max-width: 640px) {
  .wt-facts-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.wt-switch {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.86rem;
  cursor: pointer;
}
.wt-pills {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 0.3rem;
}
.wt-pill {
  min-height: 2rem;
  padding: 0 0.65rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-size: 0.8rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--p-text-muted-color);
  background: color-mix(in srgb, var(--p-text-color) 7%, transparent);
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition:
    background-color 0.15s ease,
    color 0.15s ease;
}
/* The custom size: a dashed capsule with a pencil, so it reads as something to type in */
.wt-custom {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding-inline-start: 0.6rem;
  border-radius: 999px;
  border: 1.5px dashed color-mix(in srgb, var(--tone) 45%, transparent);
  background: color-mix(in srgb, var(--tone) 5%, transparent);
  cursor: text;
}
.wt-custom:focus-within {
  border-style: solid;
  border-color: color-mix(in srgb, var(--tone) 70%, transparent);
}
.wt-custom > .lg {
  font-size: 0.85rem;
  color: var(--tone);
}
/* Any other value: a small capsule field beside the quick values */
.wt-num {
  width: 6.2rem;
}
.wt-num :deep(.wt-num__input) {
  width: 100%;
  min-height: 2rem;
  padding: 0 0.7rem;
  border: 0;
  border-radius: 999px;
  font-size: 0.8rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  text-align: center;
  background: color-mix(in srgb, var(--p-text-color) 7%, transparent);
  box-shadow: none;
}
.wt-num :deep(.wt-num__input:focus) {
  box-shadow: inset 0 0 0 1.5px color-mix(in srgb, var(--tone) 60%, transparent);
}
/* Inside the pencil capsule (after the general field rules it refines) */
.wt-custom .wt-num--custom {
  width: 5.6rem;
}
.wt-custom :deep(.wt-num__input) {
  background: transparent;
  padding-inline-start: 0.2rem;
  text-align: start;
}
.wt-pill--on {
  color: color-mix(in srgb, var(--tone) 85%, var(--p-text-color));
  background: color-mix(in srgb, var(--tone) 16%, transparent);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--tone) 40%, transparent);
}
/* The big reading of a test, its sparkline beside it */
.wt-big {
  display: flex;
  align-items: baseline;
  gap: 0.2rem;
  min-height: 2.3rem;
  font-variant-numeric: tabular-nums;
}
.wt-big b {
  font-size: 1.85rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--p-text-color);
}
.wt-big small {
  font-size: 0.85rem;
  color: var(--p-text-muted-color);
}
.wt-chart {
  flex: 1;
  display: flex;
  align-items: stretch;
  gap: 0.25rem;
  min-width: 0;
  height: 2.2rem;
  /* the chart is dir=ltr (newest on the right), so its own inline-start is always left: the gap goes toward the reading */
  margin-left: 0.6rem;
  align-self: center;
}
html[dir='rtl'] .wt-chart {
  margin-left: 0;
  margin-right: 0.6rem;
}
.wt-spark {
  flex: 1;
  min-width: 0;
  height: 100%;
}
/* The chart's top: the highest round trip's height, a faint dashed line */
.wt-spark__max {
  stroke: color-mix(in srgb, var(--p-text-color) 28%, transparent);
  stroke-width: 1;
  stroke-dasharray: 3 3;
  vector-effect: non-scaling-stroke;
}
/* The chart's top in ms: small and grey, level with the dashed line (only says how high the chart goes) */
.wt-axis {
  flex-shrink: 0;
  align-self: flex-start;
  margin-top: -0.3em;
  font-size: 0.6rem;
  font-weight: 500;
  line-height: 1;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  color: var(--p-text-muted-color);
}
.wt-spark__line {
  fill: none;
  stroke: var(--tone);
  stroke-width: 2;
  vector-effect: non-scaling-stroke;
  stroke-linejoin: round;
}
.wt-spark__fill {
  fill: color-mix(in srgb, var(--tone) 14%, transparent);
}
.wt-stats,
.wt-facts {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.4rem;
}
.wt-facts {
  grid-template-columns: repeat(auto-fill, minmax(8.5rem, 1fr));
}
.wt-stats > span,
.wt-facts > span {
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
  padding: 0.45rem 0.6rem;
  border-radius: 12px;
  font-size: 0.86rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  background: color-mix(in srgb, var(--p-text-color) 4%, transparent);
}
.wt-stats small,
.wt-facts small {
  font-size: 0.72rem;
  font-weight: 500;
  color: var(--p-text-muted-color);
}
/* ---- The faint quality colour of a reading's box ---- */
.wt-g {
  --g: #8e8e93;
}
.wt-g--good {
  --g: #34c759;
}
.wt-g--fair {
  --g: #ff9500;
}
.wt-g--poor {
  --g: #ff3b30;
}
.wt-g--bad {
  --g: #c0201a;
}
html.app-dark .wt-g--good {
  --g: #30d158;
}
html.app-dark .wt-g--fair {
  --g: #ff9f0a;
}
html.app-dark .wt-g--poor {
  --g: #ff453a;
}
html.app-dark .wt-g--bad {
  --g: #d93a30;
}
.wt-stats > span.wt-g,
.wt-facts > span.wt-g {
  color: color-mix(in srgb, var(--g) 62%, var(--p-text-color));
  background: color-mix(in srgb, var(--g) 9%, transparent);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--g) 22%, transparent);
  transition:
    background-color 0.3s ease,
    color 0.3s ease;
}
/* Over 2 s: a stronger box (after the general rule it refines) */
.wt-stats > span.wt-g--bad,
.wt-facts > span.wt-g--bad {
  background: color-mix(in srgb, var(--g) 16%, transparent);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--g) 40%, transparent);
}
.wt-stats small {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  line-height: 1.35;
  margin-bottom: 0.1rem;
}
.wt-stats small .lg {
  font-size: 0.85rem;
  opacity: 0.8;
}
.wt-stats > span.wt-g small .lg {
  color: var(--g);
  opacity: 1;
}
.wt-big.wt-g b {
  color: color-mix(in srgb, var(--g) 70%, var(--p-text-color));
}
/* The throughput's speed in its own box */
.wt-result {
  display: flex;
  flex-direction: column;
  gap: 0.7rem;
  padding: 0.75rem 0.85rem;
  border-radius: 16px;
  background: color-mix(in srgb, var(--g) 8%, transparent);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--g) 20%, transparent);
  transition: background-color 0.3s ease;
}
.wt-result:not(.wt-g) {
  --g: #8e8e93;
}
.wt-result__head {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}
.wt-result__line {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}
.wt-verdict-pill {
  padding: 0.12rem 0.6rem;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 700;
  color: color-mix(in srgb, var(--g) 50%, var(--p-text-color));
  background: color-mix(in srgb, var(--g) 18%, transparent);
}
/* The meter: a soft red-orange-green track and a white marker with the grade's ring */
.wt-meter {
  padding: 0 0.2rem;
}
.wt-meter__track {
  position: relative;
  height: 0.5rem;
  border-radius: 999px;
  background: linear-gradient(90deg, color-mix(in srgb, #ff3b30 55%, transparent), color-mix(in srgb, #ff9500 55%, transparent) 45%, color-mix(in srgb, #34c759 60%, transparent) 75%);
}
.wt-meter__mark {
  position: absolute;
  top: 50%;
  width: 0.95rem;
  height: 0.95rem;
  border-radius: 50%;
  background: #fff;
  box-shadow:
    0 0 0 3px var(--g),
    0 2px 6px rgba(0, 0, 0, 0.25);
  transform: translate(-50%, -50%);
  transition: left 0.6s cubic-bezier(0.2, 0.8, 0.2, 1);
}
.wt-meter__ticks {
  position: relative;
  height: 1rem;
  margin-top: 0.3rem;
}
.wt-meter__ticks span {
  position: absolute;
  font-size: 0.66rem;
  color: var(--p-text-muted-color);
  transform: translateX(-50%);
  white-space: nowrap;
}
.wt-meter__ticks span::before {
  content: '';
  position: absolute;
  left: 50%;
  top: -0.35rem;
  width: 1px;
  height: 0.25rem;
  background: currentColor;
  opacity: 0.6;
}
.wt-result__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}
.wt-result__chips > span {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.3rem 0.65rem;
  border-radius: 999px;
  font-size: 0.78rem;
  color: var(--p-text-muted-color);
  background: color-mix(in srgb, var(--p-content-background) 70%, transparent);
}
.wt-result__chips b {
  font-weight: 700;
  color: var(--p-text-color);
  font-variant-numeric: tabular-nums;
}
.wt-result__hint {
  margin: 0;
  font-size: 0.8rem;
  line-height: 1.45;
  color: color-mix(in srgb, var(--g) 45%, var(--p-text-muted-color));
}
.wt-result:not(.wt-g) .wt-result__hint {
  color: var(--p-text-muted-color);
}
.wt-result__glyph {
  --tone: var(--g);
}
.wt-result__text {
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
  min-width: 0;
  font-variant-numeric: tabular-nums;
}
.wt-result__text b {
  font-size: 1.6rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: color-mix(in srgb, var(--g) 70%, var(--p-text-color));
}
.wt-result:not(.wt-g) .wt-result__text b {
  color: var(--p-text-color);
}
.wt-result__text small {
  font-size: 0.78rem;
  color: var(--p-text-muted-color);
}
/* A result box arriving with the first reading */
.wt-appear {
  animation: wt-appear 0.35s cubic-bezier(0.2, 0.8, 0.2, 1);
}
@keyframes wt-appear {
  from {
    opacity: 0;
    transform: translateY(-4px);
  }
}
.wt-note {
  margin: 0;
  font-size: 0.82rem;
  color: var(--p-text-muted-color);
}
/* Five messages: a dot lights up as each comes, the next one breathes */
.wt-ticks {
  display: inline-flex;
  gap: 0.4rem;
}
.wt-ticks i {
  width: 0.85rem;
  height: 0.85rem;
  border-radius: 50%;
  background: color-mix(in srgb, var(--p-text-color) 12%, transparent);
  transition:
    background-color 0.3s ease,
    transform 0.3s cubic-bezier(0.34, 1.56, 0.64, 1);
}
.wt-ticks .wt-tick--on {
  background: var(--tone);
  transform: scale(1.15);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--tone) 20%, transparent);
}
.wt-ticks .wt-tick--next {
  animation: wt-breathe 1s ease-in-out infinite;
}
@keyframes wt-breathe {
  50% {
    background: color-mix(in srgb, var(--tone) 45%, transparent);
  }
}
.wt-verdict {
  display: flex;
  align-items: flex-start;
  gap: 0.45rem;
  margin: 0;
  padding: 0.6rem 0.75rem;
  border-radius: 14px;
  font-size: 0.82rem;
  line-height: 1.4;
}
.wt-verdict--ok {
  color: color-mix(in srgb, #34c759 75%, var(--p-text-color));
  background: color-mix(in srgb, #34c759 12%, transparent);
}
.wt-verdict--missing {
  color: color-mix(in srgb, #ff9500 70%, var(--p-text-color));
  background: color-mix(in srgb, #ff9500 13%, transparent);
}
/* ---- Why: a diagnosis card in the problem's tone, its glyph tile, plain words, an action, the raw reason small ---- */
.wt-diag {
  --tone: #ff9500;
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
  margin-top: 0.85rem;
  padding: 0.9rem;
  border-radius: 20px;
  background: color-mix(in srgb, var(--tone) 11%, var(--p-content-background));
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--tone) 28%, transparent);
}
.wt-diag--error {
  --tone: #ff3b30;
}
.wt-diag--info {
  --tone: #34c759;
}
.wt-diag--small {
  padding: 0.75rem 0.85rem;
}
.wt-diag__body {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  min-width: 0;
}
.wt-diag__title {
  font-size: 0.95rem;
  font-weight: 700;
  line-height: 1.3;
  color: var(--p-text-color);
}
.wt-diag__text {
  margin: 0;
  font-size: 0.85rem;
  line-height: 1.5;
  color: var(--p-text-muted-color);
}
.wt-diag__actions {
  margin-top: 0.2rem;
}
.wt-diag__detail {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.72rem;
  color: color-mix(in srgb, var(--p-text-muted-color) 80%, transparent);
  overflow-wrap: anywhere;
}
.wt-diag__detail span {
  font-family: inherit;
  opacity: 0.8;
}
.wt-diag-enter-active,
.wt-diag-leave-active {
  transition:
    opacity 0.3s ease,
    transform 0.3s ease;
}
.wt-diag-enter-from,
.wt-diag-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
.wt-link:disabled,
.wt-link[aria-disabled='true'] {
  cursor: default;
}
.wt-link {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  border: 0;
  background: none;
  font: inherit;
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--p-primary-color);
  cursor: pointer;
}
/* ---- Nodes: an inset grouped list ---- */
.wt-list {
  margin: 0;
  padding: 0;
  list-style: none;
  border-radius: 14px;
  overflow: hidden;
  background: var(--p-content-background);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--p-text-color) 7%, transparent);
}
.wt-list li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  min-height: 2.75rem;
  padding: 0.45rem 0.85rem;
  font-size: 0.88rem;
}
.wt-list li + li {
  border-top: 1px solid color-mix(in srgb, var(--p-text-color) 7%, transparent);
}
.wt-list li > b {
  font-weight: 600;
  text-align: end;
  overflow-wrap: anywhere;
}
.wt-node {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  min-width: 0;
}
.wt-node > span {
  display: flex;
  flex-direction: column;
  min-width: 0;
  font-weight: 600;
}
.wt-node small {
  font-size: 0.74rem;
  font-weight: 400;
  color: var(--p-text-muted-color);
}
/* A node's light: green and gently breathing while connected, orange (slower) while it reconnects, red when gone */
.wt-led {
  --led: #8e8e93;
  position: relative;
  flex-shrink: 0;
  width: 0.6rem;
  height: 0.6rem;
  border-radius: 50%;
  background: var(--led);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--led) 20%, transparent);
}
.wt-led--on {
  --led: #34c759;
  animation: wt-led-breathe 2.4s ease-in-out infinite;
}
.wt-led--warn {
  --led: #ff9500;
  animation: wt-led-breathe 3.4s ease-in-out infinite;
}
.wt-led--off {
  --led: #ff3b30;
}
.wt-led--on::after,
.wt-led--warn::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background: var(--led);
  animation: wt-led-ring 2.4s ease-out infinite;
}
.wt-led--warn::after {
  animation-duration: 3.4s;
}
@keyframes wt-led-breathe {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.55;
  }
}
@keyframes wt-led-ring {
  0% {
    transform: scale(1);
    opacity: 0.5;
  }
  70%,
  100% {
    transform: scale(2.6);
    opacity: 0;
  }
}
.wt-state {
  flex-shrink: 0;
  padding: 0.15rem 0.6rem;
  border-radius: 999px;
  font-size: 0.75rem;
}
.wt-state--on {
  color: color-mix(in srgb, #34c759 75%, var(--p-text-color));
  background: color-mix(in srgb, #34c759 14%, transparent);
}
.wt-state--warn {
  color: color-mix(in srgb, #ff9500 75%, var(--p-text-color));
  background: color-mix(in srgb, #ff9500 14%, transparent);
}
.wt-state--off {
  color: color-mix(in srgb, #ff3b30 75%, var(--p-text-color));
  background: color-mix(in srgb, #ff3b30 12%, transparent);
}
/* ---- The log: a dark console card ---- */
.wt-console {
  margin-top: 0.85rem;
  border-radius: 18px;
  overflow: hidden;
  background: #121318;
  box-shadow: 0 10px 24px -16px rgba(0, 0, 0, 0.6);
}
.wt-console__head {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.6rem 0.85rem;
  font-size: 0.8rem;
  color: rgba(235, 235, 245, 0.6);
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}
.wt-console__head > span:nth-child(2) {
  flex: 1;
}
.wt-console__dots {
  display: inline-flex;
  gap: 0.35rem;
}
.wt-console__dots i {
  width: 0.62rem;
  height: 0.62rem;
  border-radius: 50%;
  background: #ff5f57;
}
.wt-console__dots i:nth-child(2) {
  background: #febc2e;
}
.wt-console__dots i:nth-child(3) {
  background: #28c840;
}
.wt-link--dark {
  color: rgba(235, 235, 245, 0.7);
}
.wt-console__body {
  max-height: 14rem;
  overflow: auto;
  padding: 0.7rem 0.85rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.78rem;
  line-height: 1.55;
  color: #e5e7eb;
  word-break: break-all;
}
.wt-console__time {
  color: rgba(235, 235, 245, 0.45);
}
@media (max-width: 640px) {
  .wt-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .wt-hero {
    padding: 0.8rem;
    gap: 0.7rem;
  }
  .wt-hero__ms b {
    font-size: 1.4rem;
  }
}
@media (prefers-reduced-motion: reduce) {
  .wt-meter__mark {
    transition: none;
  }
  .wt-led,
  .wt-led::after {
    animation: none !important;
  }
  .wt-btn--busy::after,
  .wt-appear,
  .wt-orb__halo,
  .wt-arc,
  .wt-ticks i {
    animation: none !important;
  }
  .wt-seg__thumb,
  .wt-hero,
  .wt-ticks i {
    transition: none;
  }
  .wt-seg--drag .wt-seg__thumb {
    --s: 1;
  }
}
</style>

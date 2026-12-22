<script setup lang="ts">
/**
 * A traffic amount: a NumberStepper with a GB / TB switch in it. The value (v-model) is always in GB.
 *
 * Smart: once the number is changed and the field is left (or − / + pressed), it is shown in the unit it reads best
 * in: 1024 GB becomes 1 TB, 1536 GB 1.5 TB, 0.5 TB 512 GB. Never while typing (a pause between digits must not change
 * the number under the finger), and TB only when the amount is exact there (1500 GB stays 1500 GB, so an edit in TB
 * never shifts it). The switch gives the number shown that unit (2, then TB: 2 TB), and the unit stays until the
 * number changes again. A value that comes from outside (another admin opened) is shown in its best unit at once.
 * Under it, always, the amount in the unit it reads best in: 1 GB, 0.5 GB is 512 MB, 2048 TB is 2 PB.
 */
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import NumberStepper from '@/shared/components/NumberStepper.vue'
import { leftControl } from '@/shared/utils/focus'
import { unitLabel } from '@/shared/utils/format-metrics'
import { bestTrafficUnit, GB_PER_TB, TB_DIGITS, trafficReadout, type TrafficUnit } from '@/shared/utils/traffic-unit'

const props = withDefaults(
  defineProps<{
  /** In GB. */
  min?: number
  /** In GB. */
  max?: number
  placeholder?: string
  invalid?: boolean
  disabled?: boolean
  inputId?: string
  /** As NumberStepper's, on by default (off: a typed value outside min / max stays, and the form says why). */
  clampOnBlur?: boolean
  /** In GB: any value above this amount means "unlimited" (a user's ∞): the field is empty and shows
   *  `unlimitedText`, not "1000000 GB", and the value is kept as it is until a number is typed. */
  unlimited?: number
  unlimitedText?: string
  /** Shown under the field (in red) while a typed amount is over `max`, e.g. "At most 975.6 TB: for no limit, pick
   *  ∞"; the field then holds `max`, and shows it when it is left. Without it, an amount over max is just clamped. */
  overMaxText?: string
  /** Decimals of an amount in GB: 2 by default (the admin form), 3 where 0.125 GB (128 MB) must stay (users). */
  gbDigits?: number
  /** A typed (or stepped to) 0 stays 0, apart from empty: a user's limit, where 0 GB is a value of its own. */
  keepZero?: boolean
  /** Focus the field when it appears. */
  autofocus?: boolean
}>(),
  // as NumberStepper: a typed value outside min / max is brought back into them when the field is left
  { min: undefined, max: undefined, placeholder: undefined, inputId: undefined, clampOnBlur: true, unlimited: undefined, unlimitedText: undefined, overMaxText: undefined, gbDigits: 2, keepZero: false, autofocus: false },
)
const gb = defineModel<number | null>({ default: null })
const { t, locale } = useI18n()

const UNITS: TrafficUnit[] = ['GB', 'TB']
/** After − / +, how long the unit waits for another press before it follows the number. */
const SETTLE_MS = 800

const unit = ref<TrafficUnit>(bestTrafficUnit(gb.value))
const stepper = ref<InstanceType<typeof NumberStepper> | null>(null)
const factor = computed(() => (unit.value === 'TB' ? GB_PER_TB : 1))
const digits = computed(() => (unit.value === 'TB' ? TB_DIGITS : props.gbDigits))
const round = (value: number, places: number) => Math.round(value * 10 ** places) / 10 ** places

/** The value this field last set (to tell its own changes from one that comes from outside). */
let mine: number | null | undefined
/** The number changed since the unit last followed it. */
let changed = false
/** The admin is typing in it. */
const typing = ref(false)
let settle = 0

function setGb(value: number | null) {
  mine = value
  gb.value = value
}

/** A typed amount is over max (see overMaxText); cleared when the field is left or the value comes from outside. */
const over = ref(false)

/** The value is the "unlimited" one (see the prop). */
const isUnlimited = computed(() => props.unlimited !== undefined && gb.value !== null && gb.value > props.unlimited)

/** What the stepper shows and edits: the GB value in the chosen unit. */
const shown = computed<number | null>({
  get: () => (gb.value === null || isUnlimited.value ? null : round(gb.value / factor.value, digits.value)),
  set: (value) => {
    // without keepZero, 0 and an empty field are the same value (null); the form decides what it means (an admin's
    // limit: none) and says so in the placeholder
    let next = value === null || (value === 0 && !props.keepZero) ? null : round(value * factor.value, props.gbDigits)
    // over max (clamped on leaving anyway): hold max now and say why, so the readout never shows a different amount
    // than the one typed without a word (1024 TB typed read "≈ 976 TB")
    over.value = next !== null && props.clampOnBlur && props.max !== undefined && next > props.max
    if (over.value && props.max !== undefined) next = props.max
    // a typed amount never becomes the unlimited one (the field would turn empty and the stepper could not bring it
    // back): it stops at max (below unlimited), or just under unlimited
    if (next !== null && props.unlimited !== undefined && next > props.unlimited) next = Math.min(props.max ?? props.unlimited, props.unlimited)
    setGb(next)
    changed = true
    window.clearTimeout(settle)
    // typed: when the field is left; stepped with − / + (the field not focused): after a moment
    if (!typing.value) settle = window.setTimeout(follow, SETTLE_MS)
  },
})

/** The unit follows a changed number. */
function follow() {
  window.clearTimeout(settle)
  if (!changed) return
  changed = false
  const best = bestTrafficUnit(gb.value)
  if (gb.value === null || best === unit.value) return
  unit.value = best
  void nextTick(() => stepper.value?.sync())
}

function onFocusIn() {
  typing.value = true
}
function onFocusOut(event: FocusEvent) {
  // the focus moved within the field (Tab to the unit switch), or the window went to the background: still in it
  if (!leftControl(event)) return
  typing.value = false
  over.value = false
  follow()
}

/** The switch: the number shown, in that unit (2 typed, then TB: 2 TB). */
function choose(next: TrafficUnit) {
  if (props.disabled || next === unit.value) return
  window.clearTimeout(settle)
  changed = false
  const number = shown.value
  unit.value = next
  if (number !== null) setGb(round(number * factor.value, props.gbDigits))
  void nextTick(() => stepper.value?.sync())
}

// A value from outside (the form filled for another admin): shown in its best unit
watch(gb, (value) => {
  if (value === mine) return
  mine = undefined
  over.value = false
  changed = false
  window.clearTimeout(settle)
  unit.value = bestTrafficUnit(value)
  void nextTick(() => stepper.value?.sync())
})

onBeforeUnmount(() => window.clearTimeout(settle))

/** The amount, always, in the unit it reads best in (1 GB; 0.5 GB: 512 MB; 2048 TB: 2 PB; 1500 GB: about 1.46 TB). */
const readout = computed(() => {
  if (gb.value === null || gb.value <= 0 || isUnlimited.value) return null
  const r = trafficReadout(gb.value, locale.value)
  return `${r.exact ? '=' : '≈'} ${r.text}`
})
</script>

<template>
  <div class="ti" @focusin="onFocusIn" @focusout="onFocusOut">
  <NumberStepper
    ref="stepper"
    v-model="shown"
    :input-id="inputId"
    :min="min === undefined ? undefined : min / factor"
    :max="max === undefined ? undefined : max / factor"
    :step="unit === 'TB' ? 0.1 : 1"
    :fraction-digits="digits"
    :placeholder="isUnlimited ? unlimitedText : placeholder"
    :invalid="invalid || (over && !!overMaxText)"
    :disabled="disabled"
    :clamp-on-blur="clampOnBlur"
    :no-step="isUnlimited"
    :autofocus="autofocus"
  >
    <template #end>
      <!-- the unit: an iOS segmented control, its thumb sliding to the chosen one -->
      <div class="tu" :class="{ 'tu--tb': unit === 'TB', 'tu--disabled': disabled }" role="radiogroup" :aria-label="t('admins.form.trafficUnit')">
        <span class="tu__thumb" aria-hidden="true" />
        <button
          v-for="u in UNITS"
          :key="u"
          type="button"
          role="radio"
          class="tu__opt"
          :class="{ 'tu__opt--on': unit === u }"
          :aria-checked="unit === u"
          :disabled="disabled"
          @mousedown.prevent
          @click="choose(u)"
        >
          {{ unitLabel(u) }}
        </button>
      </div>
    </template>
  </NumberStepper>
  <!-- what the number means in the unit it reads best in, e.g. "= 512 MB" -->
  <small v-if="over && overMaxText" class="ti__readout ti__readout--over" role="alert">{{ overMaxText }}</small>
  <small v-else-if="readout" class="ti__readout">{{ readout }}</small>
  </div>
</template>

<style scoped>
.ti {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}
html.app-dark .ti__readout.ti__readout--over {
  color: var(--p-red-300);
}
.ti__readout.ti__readout--over {
  color: var(--p-red-600);
  background: color-mix(in srgb, var(--p-red-500) 10%, transparent);
}
/* at the end of the field, where its unit switch is (flex-end follows the reading direction) */
.ti__readout {
  align-self: flex-end;
  padding: 0.05rem 0.5rem;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
}
.tu {
  position: relative;
  flex: none;
  align-self: center;
  display: grid;
  grid-template-columns: 1fr 1fr;
  margin-inline: 0.15rem 0.4rem;
  padding: 2px;
  border-radius: 999px;
  background: rgba(120, 120, 128, 0.12);
  isolation: isolate;
}
html.app-dark .tu {
  background: rgba(118, 118, 128, 0.24);
}
.tu__thumb {
  position: absolute;
  z-index: -1;
  top: 2px;
  bottom: 2px;
  inset-inline-start: 2px;
  width: calc(50% - 2px);
  border-radius: 999px;
  background: var(--p-content-background);
  box-shadow:
    0 1px 2px rgba(0, 0, 0, 0.12),
    0 2px 6px -2px rgba(0, 0, 0, 0.16);
  transition: transform 0.28s cubic-bezier(0.32, 0.72, 0, 1);
}
html.app-dark .tu__thumb {
  background: rgba(99, 99, 102, 0.9);
}
.tu--tb .tu__thumb {
  transform: translateX(100%);
}
html[dir='rtl'] .tu--tb .tu__thumb {
  transform: translateX(-100%);
}
.tu__opt {
  min-width: 2.1rem;
  padding: 0.18rem 0.5rem;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: var(--p-text-muted-color);
  font: inherit;
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.01em;
  line-height: 1.4;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition: color 0.2s ease;
}
.tu__opt--on {
  color: var(--p-text-color);
}
.tu__opt:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 1px;
}
.tu--disabled {
  opacity: 0.55;
}
.tu--disabled .tu__opt {
  cursor: default;
}
@media (prefers-reduced-motion: reduce) {
  .tu__thumb {
    transition: none;
  }
}
</style>

<script setup lang="ts">
/**
 * A traffic amount: a NumberStepper with a GB / TB switch in it. The value (v-model) is always in GB.
 *
 * Smart: after the number is changed (typed, or stepped with − / +), it moves to the unit it reads best in, once the
 * admin pauses: 1024 GB becomes 1 TB, 1536 GB 1.5 TB, 0.5 TB 512 GB. A unit picked by hand is kept until the number
 * changes again. A value that comes from outside (another admin opened) is shown in its best unit at once.
 * Under it, the amount in the unit it reads best in when that is another one: 0.5 GB is 512 MB, 2048 TB is 2 PB.
 */
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import NumberStepper from '@/shared/components/NumberStepper.vue'
import { unitLabel } from '@/shared/utils/format-metrics'
import { bestTrafficUnit, GB_PER_TB, trafficReadout, type TrafficUnit } from '@/shared/utils/traffic-unit'

const props = defineProps<{
  /** In GB. */
  min?: number
  /** In GB. */
  max?: number
  placeholder?: string
  invalid?: boolean
  disabled?: boolean
  inputId?: string
  /** As NumberStepper's (off: a typed value outside min / max stays, and the form says why). */
  clampOnBlur?: boolean
}>()
const gb = defineModel<number | null>({ default: null })
const { t } = useI18n()

const UNITS: TrafficUnit[] = ['GB', 'TB']
/** How long after the last change the unit follows the number (so it never switches under a finger still typing). */
const SETTLE_MS = 800

const unit = ref<TrafficUnit>(bestTrafficUnit(gb.value))
const stepper = ref<InstanceType<typeof NumberStepper> | null>(null)
const factor = computed(() => (unit.value === 'TB' ? GB_PER_TB : 1))
const round = (value: number, digits: number) => Math.round(value * 10 ** digits) / 10 ** digits

/** The value this field last set (to tell its own changes from one that comes from outside). */
let mine: number | null | undefined
let settle = 0

/** What the stepper shows and edits: the GB value in the chosen unit. */
const shown = computed<number | null>({
  get: () => (gb.value === null ? null : round(gb.value / factor.value, unit.value === 'TB' ? 3 : 2)),
  set: (value) => {
    mine = value === null ? null : round(value * factor.value, 2)
    gb.value = mine
    window.clearTimeout(settle)
    settle = window.setTimeout(follow, SETTLE_MS)
  },
})

/** The unit follows the number (after a change of the number only). */
function follow() {
  const best = bestTrafficUnit(gb.value)
  if (gb.value === null || best === unit.value) return
  unit.value = best
  void nextTick(() => stepper.value?.sync())
}

/** A unit picked by hand: the same amount, shown in it (no smart switch back until the number changes). */
function choose(next: TrafficUnit) {
  if (props.disabled || next === unit.value) return
  window.clearTimeout(settle)
  unit.value = next
  void nextTick(() => stepper.value?.sync())
}

// A value from outside (the form filled for another admin): shown in its best unit
watch(gb, (value) => {
  if (value === mine) return
  mine = undefined
  window.clearTimeout(settle)
  unit.value = bestTrafficUnit(value)
  void nextTick(() => stepper.value?.sync())
})

onBeforeUnmount(() => window.clearTimeout(settle))

/** The amount in another unit when it reads better there (0.5 GB: 512 MB; 2048 TB: 2 PB); nothing when it is the same. */
const readout = computed(() => {
  if (gb.value === null || gb.value <= 0) return null
  const r = trafficReadout(gb.value)
  return r.unit === unit.value ? null : r.text
})
</script>

<template>
  <div class="ti">
  <NumberStepper
    ref="stepper"
    v-model="shown"
    :input-id="inputId"
    :min="min === undefined ? undefined : min / factor"
    :max="max === undefined ? undefined : max / factor"
    :step="unit === 'TB' ? 0.1 : 1"
    :fraction-digits="unit === 'TB' ? 3 : 2"
    :placeholder="placeholder"
    :invalid="invalid"
    :disabled="disabled"
    :clamp-on-blur="clampOnBlur"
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
  <small v-if="readout" class="ti__readout" dir="ltr">= {{ readout }}</small>
  </div>
</template>

<style scoped>
.ti {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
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

<script setup lang="ts">
/**
 * Asking before a heavy action (update, reinstall, restart) in the style of an iOS alert: a large vector glyph in the
 * action's colour that moves gently (the arrow drops from the cloud, the arrows turn, the power ring pulses), the title,
 * what will happen, how long it takes, then a wide button in the action's colour and Cancel under it.
 */
import { computed, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import Dialog from 'primevue/dialog'
import { ACTION_META, type ApplyAction } from '@/features/apply/api'

const action = defineModel<ApplyAction | null>('action', { required: true })
/** Another action running on the server right now (live): the yes waits, and a notice says why. */
const props = defineProps<{ busy?: ApplyAction | null }>()
const emit = defineEmits<{ confirm: [action: ApplyAction] }>()
const { t } = useI18n()

/** The last action asked about: it stays while the dialog fades out (the model is already null by then). */
const shown = ref<ApplyAction>(action.value ?? 'update')
watch(action, (key) => {
  if (key) shown.value = key
})
/** The running action the notice names, held while the dialog fades out: this page's own start begins as it closes,
 *  and must not flash the notice in (and grey the yes) on the way out. */
const waitFor = ref<ApplyAction | null>(null)
watch(
  [action, () => props.busy],
  ([key, busy]) => {
    if (key) waitFor.value = busy ?? null
  },
  { immediate: true },
)
/** The dialog has no PrimeVue header: its name and description are the title and the text below (and the notice). */
const titleId = useId()
const textId = useId()
const waitId = useId()
const visible = computed({
  get: () => !!action.value,
  set: (open) => {
    if (!open) action.value = null
  },
})

function confirm() {
  if (props.busy) return
  const key = action.value
  action.value = null
  if (key) emit('confirm', key)
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    dismissable-mask
    :draggable="false"
    :show-header="false"
    class="acd"
    :style="{ '--acd-tone': ACTION_META[shown].color, width: 'min(21rem, calc(100vw - 2.5rem))' }"
    :aria-labelledby="titleId"
    :aria-describedby="waitFor ? `${textId} ${waitId}` : textId"
  >
    <div class="acd__body">
      <!-- The action's glyph: an iOS-like tile in its colour, a soft halo around it -->
      <span class="acd__tile" aria-hidden="true">
        <svg viewBox="0 0 48 48">
          <g v-if="shown === 'update'">
            <path class="acd-soft" d="M14 33a8 8 0 0 1-.6-16 11 11 0 0 1 21.2 2.4A7 7 0 0 1 34 33z" />
            <g class="acd-drop">
              <path d="M24 20v13" />
              <path d="m18.5 27.5 5.5 5.5 5.5-5.5" />
            </g>
          </g>
          <g v-else-if="shown === 'install'" class="acd-turn">
            <path d="M35.5 19A12.5 12.5 0 0 0 13.4 16.6" />
            <path d="M12.5 29a12.5 12.5 0 0 0 22.1 2.4" />
            <path d="m13 10.5.4 6.1 6.1-.4" />
            <path d="m35 37.5-.4-6.1-6.1.4" />
          </g>
          <g v-else>
            <path class="acd-ring" d="M16.2 15.6a12 12 0 1 0 15.6 0" />
            <path d="M24 11v12" />
          </g>
        </svg>
      </span>

      <h2 :id="titleId" class="acd__title">{{ t(`apply.action.${shown}.title`) }}</h2>
      <p :id="textId" class="acd__text">{{ t(`apply.action.${shown}.confirm`) }}</p>
      <span class="acd__time" :title="t('apply.takes')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="13.5" r="7.5" /><path d="M12 9.5v4l2.5 1.5M10 3h4" /></svg>
        <span class="p-hidden-accessible">{{ t('apply.takes') }}:</span>
        {{ t('apply.minutes', { n: ACTION_META[shown].minutes }) }}
      </span>

      <!-- Another action is running: why the yes waits; it fades away by itself when that one ends. The live region is
           always there (one added together with its text is often not read out); only the notice inside comes and goes. -->
      <div class="acd__live" role="status" aria-live="polite">
        <Transition name="acd-wait">
          <div v-if="waitFor" :id="waitId" class="acd__wait">
            <svg class="acd__wait-glyph" viewBox="0 0 24 24" aria-hidden="true">
              <circle class="acd__wait-track" cx="12" cy="12" r="9" />
              <path class="acd__wait-arc" d="M12 3a9 9 0 0 1 9 9" />
              <path d="M12 8v4.2l2.6 1.6" />
            </svg>
            <span class="acd__wait-text">
              <b>{{ t('apply.busyTitle', { running: t(`apply.action.${waitFor}.title`) }) }}</b>
              <span>{{ t('apply.busyText', { action: t(`apply.action.${shown}.title`) }) }}</span>
            </span>
          </div>
        </Transition>
      </div>

      <!-- iOS alert buttons: the action, wide and filled, then Cancel. The waiting yes stays focusable (aria-disabled, not
           disabled): a focused button that turns disabled drops the keyboard focus out of the dialog. -->
      <div class="acd__actions">
        <button type="button" class="acd__btn acd__btn--go" :aria-disabled="!!waitFor" @click="confirm">{{ t(`apply.action.${shown}.button`) }}</button>
        <button type="button" class="acd__btn acd__btn--cancel" autofocus @click="visible = false">{{ t('common.cancel') }}</button>
      </div>
    </div>
  </Dialog>
</template>

<style scoped>
.acd__body {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 1.6rem 1.25rem 1.1rem;
}
/* The glyph tile: the action's colour, lit from the top like an iOS icon, with a soft halo */
.acd__tile {
  display: grid;
  place-items: center;
  width: 4.5rem;
  height: 4.5rem;
  margin-bottom: 1rem;
  border-radius: 1.3rem;
  color: #fff;
  background: linear-gradient(180deg, color-mix(in srgb, var(--acd-tone) 70%, #fff), var(--acd-tone));
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.4),
    0 0 0 8px color-mix(in srgb, var(--acd-tone) 12%, transparent),
    0 14px 30px -12px color-mix(in srgb, var(--acd-tone) 70%, transparent);
}
.acd__tile svg {
  width: 2.7rem;
  height: 2.7rem;
  overflow: visible;
  fill: none;
  stroke: currentColor;
  stroke-width: 3.2;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.acd__tile svg * {
  transform-box: fill-box;
  transform-origin: center;
}
.acd-soft {
  fill: rgba(255, 255, 255, 0.18);
}
/* Gentle loops: the arrow drops out of the cloud, the arrows turn, the power ring breathes */
.acd-drop {
  animation: acd-drop 1.8s cubic-bezier(0.45, 0, 0.25, 1) infinite;
}
@keyframes acd-drop {
  0%,
  100% {
    transform: translateY(-2px);
    opacity: 1;
  }
  55% {
    transform: translateY(4px);
    opacity: 0.85;
  }
}
/* .acd__tile in front: it must outweigh the fill-box rule on every glyph part above */
.acd__tile .acd-turn {
  transform-box: view-box;
  transform-origin: 24px 24px;
  animation: acd-turn 3.2s cubic-bezier(0.55, 0.1, 0.35, 1) infinite;
}
@keyframes acd-turn {
  to {
    transform: rotate(360deg);
  }
}
.acd-ring {
  animation: acd-breathe 2s ease-in-out infinite;
}
@keyframes acd-breathe {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.55;
  }
}
.acd__title {
  margin: 0 0 0.45rem;
  font-size: 1.15rem;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--p-text-color);
}
.acd__text {
  margin: 0;
  font-size: 0.9rem;
  line-height: 1.45;
  color: var(--p-text-muted-color);
}
/* How long it takes: a small tinted capsule */
.acd__time {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  margin-top: 0.85rem;
  padding: 0.28rem 0.7rem;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: color-mix(in srgb, var(--acd-tone) 85%, var(--p-text-color));
  background: color-mix(in srgb, var(--acd-tone) 12%, transparent);
}
.acd__time svg {
  width: 0.95rem;
  height: 0.95rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
}
.acd__actions {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  width: 100%;
  margin-top: 1.35rem;
}
.acd__btn {
  width: 100%;
  min-height: 2.9rem;
  border: 0;
  border-radius: 14px;
  font: inherit;
  font-size: 0.98rem;
  font-weight: 600;
  cursor: pointer;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
  transition:
    transform 0.12s ease,
    filter 0.15s ease,
    color 0.3s ease,
    box-shadow 0.3s ease,
    background 0.3s ease,
    background-color 0.3s ease;
}
.acd__btn:active {
  transform: scale(0.97);
}
.acd__btn--go {
  color: #fff;
  background: linear-gradient(180deg, color-mix(in srgb, var(--acd-tone) 88%, #fff), var(--acd-tone));
  box-shadow: 0 8px 18px -10px color-mix(in srgb, var(--acd-tone) 80%, transparent);
}
.acd__btn--go:hover:not([aria-disabled='true']) {
  filter: brightness(1.05);
}
/* Waiting for the other action: greyed, and it lights up again (the transition) when that one ends */
.acd__btn--go[aria-disabled='true'] {
  color: var(--p-text-muted-color);
  background: color-mix(in srgb, var(--p-text-color) 8%, transparent);
  box-shadow: none;
  cursor: not-allowed;
  transform: none;
}
/* Why the yes waits: a tinted card with a turning clock ring (in a live region that is always there) */
.acd__live {
  width: 100%;
}
.acd__wait {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
  width: 100%;
  margin-top: 1rem;
  padding: 0.75rem 0.85rem;
  border-radius: 16px;
  text-align: start;
  color: var(--p-text-color);
  background: color-mix(in srgb, #ff9f0a 13%, transparent);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, #ff9f0a 30%, transparent);
}
.acd__wait-glyph {
  flex-shrink: 0;
  width: 1.6rem;
  height: 1.6rem;
  margin-top: 0.05rem;
  fill: none;
  stroke: #ff9f0a;
  stroke-width: 2;
  stroke-linecap: round;
}
.acd__wait-track {
  stroke: color-mix(in srgb, #ff9f0a 30%, transparent);
}
.acd__wait-arc {
  transform-box: view-box;
  transform-origin: 12px 12px;
  animation: acd-turn 1.1s linear infinite;
}
.acd__wait-text {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  min-width: 0;
  font-size: 0.82rem;
  line-height: 1.4;
}
.acd__wait-text b {
  font-size: 0.88rem;
  font-weight: 700;
}
.acd__wait-text span {
  color: var(--p-text-muted-color);
}
.acd-wait-enter-active,
.acd-wait-leave-active {
  transition:
    opacity 0.35s ease,
    transform 0.35s ease,
    max-height 0.35s ease,
    margin 0.35s ease,
    padding 0.35s ease;
  max-height: 20rem;
  overflow: hidden;
}
.acd-wait-enter-from,
.acd-wait-leave-to {
  opacity: 0;
  transform: scale(0.96);
  max-height: 0;
  margin-top: 0;
  padding-top: 0;
  padding-bottom: 0;
}
.acd__btn--cancel {
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-text-color) 6%, transparent);
}
.acd__btn--cancel:hover {
  background: color-mix(in srgb, var(--p-text-color) 10%, transparent);
}
.acd__btn:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--acd-tone) 60%, transparent);
  outline-offset: 2px;
}
@media (prefers-reduced-motion: reduce) {
  .acd-drop,
  .acd__tile .acd-turn,
  .acd-ring,
  .acd__wait-arc {
    animation: none;
  }
}
</style>

<style>
/* The dialog itself (teleported): an iOS alert card, rounder, its content edge to edge */
.p-dialog.acd {
  border-radius: 28px;
  overflow: hidden;
}
.p-dialog.acd .p-dialog-content {
  padding: 0;
}
</style>

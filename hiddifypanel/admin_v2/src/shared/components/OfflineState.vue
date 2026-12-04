<script setup lang="ts">
/**
 * "No connection": shown in place of the content when the server gave no answer at all (most likely the device's
 * internet is off or weak), in the iOS empty-state style: a vector Wi-Fi glyph whose waves try to reach out, a title,
 * a plain line and a Try Again capsule. When the device's connection comes back (`online`), it retries by itself.
 */
import { onBeforeUnmount, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'

const props = defineProps<{ loading?: boolean }>()
const emit = defineEmits<{ retry: [] }>()
const { t } = useI18n()

function retry() {
  if (!props.loading) emit('retry')
}
onMounted(() => window.addEventListener('online', retry))
onBeforeUnmount(() => window.removeEventListener('online', retry))
</script>

<template>
  <div class="off" role="alert">
    <span class="off__tile" :class="{ 'off__tile--busy': loading }" aria-hidden="true">
      <svg viewBox="0 0 48 48">
        <path class="off__wave off__wave--3" d="M6 19.5a26 26 0 0 1 36 0" />
        <path class="off__wave off__wave--2" d="M12.5 26a17 17 0 0 1 23 0" />
        <path class="off__wave off__wave--1" d="M19 32.5a8 8 0 0 1 10 0" />
        <circle class="off__dot" cx="24" cy="38" r="2.6" />
        <!-- a gap in the tile's colour around the slash, so it cuts through the waves cleanly -->
        <path class="off__gap" d="M9 9l30 30" />
        <path class="off__slash" d="M9 9l30 30" />
      </svg>
    </span>
    <h3 class="off__title">{{ t('common.noAnswerTitle') }}</h3>
    <p class="off__text">{{ t('common.noAnswer') }}</p>
    <button type="button" class="off__btn" :disabled="loading" @click="retry">
      <i class="pi pi-refresh" :class="{ 'pi-spin': loading }" aria-hidden="true" />{{ t('common.retry') }}
    </button>
  </div>
</template>

<style scoped>
.off {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 0.55rem;
  padding: 2.2rem 1.2rem 2rem;
  border-radius: 18px;
  background: color-mix(in srgb, var(--p-text-color) 4%, transparent);
}
/* The glyph's tile: iOS gray, the slash in the system orange */
.off__tile {
  display: grid;
  place-items: center;
  width: 5rem;
  height: 5rem;
  margin-bottom: 0.4rem;
  border-radius: 1.4rem;
  color: #fff;
  background: linear-gradient(180deg, #a1a1a6, #8e8e93);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.35),
    0 10px 24px -12px rgba(60, 60, 67, 0.55);
}
html.app-dark .off__tile {
  background: linear-gradient(180deg, #7c7c80, #636366);
}
.off svg {
  width: 3rem;
  height: 3rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 3.4;
  stroke-linecap: round;
}
.off__dot {
  fill: currentColor;
  stroke: none;
}
/* The waves reach out one after another and fade: a signal that does not get through */
.off__wave {
  opacity: 0.25;
  animation: off-reach 2.4s ease-in-out infinite;
}
.off__wave--2 {
  animation-delay: 0.25s;
}
.off__wave--3 {
  animation-delay: 0.5s;
}
@keyframes off-reach {
  0%,
  60%,
  100% {
    opacity: 0.25;
  }
  25% {
    opacity: 1;
  }
}
.off__gap {
  stroke: #959599;
  stroke-width: 8;
}
html.app-dark .off__gap {
  stroke: #6f6f73;
}
.off__slash {
  stroke: #ff9f0a;
  stroke-width: 4;
}
/* While retrying: the waves go faster */
.off__tile--busy .off__wave {
  animation-duration: 1s;
}
.off__title {
  margin: 0;
  font-size: 1.1rem;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--p-text-color);
}
.off__text {
  margin: 0;
  max-width: 22rem;
  font-size: 0.9rem;
  line-height: 1.45;
  color: var(--p-text-muted-color);
}
/* An iOS capsule button in the accent colour */
.off__btn {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  margin-top: 0.6rem;
  padding: 0.6rem 1.3rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-weight: 600;
  color: var(--p-primary-contrast-color);
  background: var(--p-primary-color);
  cursor: pointer;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
  transition: transform 0.12s ease, opacity 0.15s ease;
}
.off__btn:active:not(:disabled) {
  transform: scale(0.96);
}
.off__btn:disabled {
  opacity: 0.7;
  cursor: default;
}
@media (prefers-reduced-motion: reduce) {
  .off__wave {
    animation: none;
    opacity: 0.6;
  }
}
</style>

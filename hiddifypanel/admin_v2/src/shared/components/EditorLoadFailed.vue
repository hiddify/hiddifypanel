<template>
  <!-- an editor whose record could not be loaded (deleted, no network): said plainly, with a way to try again -->
  <div class="elf" role="alert">
    <span class="elf__icon" aria-hidden="true"><i class="pi pi-exclamation-triangle" /></span>
    <span class="elf__text">{{ t('common.loadFailed') }}</span>
    <button type="button" class="elf__btn" @click="emit('retry')">
      <i class="pi pi-refresh" aria-hidden="true" />
      <span>{{ t('common.retry') }}</span>
    </button>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'

const emit = defineEmits<{ retry: [] }>()
const { t } = useI18n()
</script>

<style scoped>
.elf {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  padding: 1rem 1.1rem;
  border-radius: 14px;
  color: var(--p-text-color);
  background: color-mix(in srgb, #ff3b30 9%, transparent);
  border: 1px solid color-mix(in srgb, #ff3b30 22%, transparent);
}
.elf__icon {
  display: grid;
  place-items: center;
  width: 2rem;
  height: 2rem;
  border-radius: 50%;
  color: #ff3b30;
  background: color-mix(in srgb, #ff3b30 14%, transparent);
}
.elf__text {
  flex: 1;
  min-width: 10rem;
  font-weight: 600;
}
.elf__btn {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  height: 2.2rem;
  padding-inline: 0.95rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-size: 0.88rem;
  font-weight: 600;
  color: var(--p-primary-contrast-color);
  background: var(--p-primary-color);
  cursor: pointer;
}
.elf__btn:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
</style>

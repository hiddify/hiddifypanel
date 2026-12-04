<script setup lang="ts">
/**
 * "The file is ready": shown (once, for the whole panel: App.vue) in the app installed on an iPhone when a file took
 * too long for iOS to open the share sheet straight away (shared/utils/save-file.ts). Its button is a fresh tap, which
 * opens the sheet (Save to Files, Telegram...).
 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import { formatBytes } from '@/shared/utils/format-metrics'
import { pendingFile, sharePending } from '@/shared/utils/save-file'

const { t } = useI18n()
const file = computed(() => pendingFile.value?.file ?? null)
const visible = computed({
  get: () => !!pendingFile.value,
  set: (open) => {
    if (!open) pendingFile.value = null
  },
})
const size = computed(() => formatBytes(file.value?.size ?? 0))
</script>

<template>
  <Dialog v-model:visible="visible" modal :draggable="false" :header="pendingFile?.title" :style="{ width: 'min(22rem, calc(100vw - 2rem))' }">
    <div class="fr">
      <i class="pi pi-file fr__icon" aria-hidden="true" />
      <div class="fr__text">
        <code dir="ltr">{{ file?.name }}</code>
        <small>{{ size }}</small>
      </div>
    </div>
    <template #footer>
      <Button :label="t('donation.close')" severity="secondary" text @click="visible = false" />
      <Button :label="t('apply.log.download')" icon="pi pi-download" autofocus @click="sharePending" />
    </template>
  </Dialog>
</template>

<style scoped>
.fr {
  display: flex;
  align-items: center;
  gap: 0.8rem;
}
.fr__icon {
  font-size: 1.8rem;
  color: var(--p-primary-color);
}
.fr__text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 0.15rem;
}
.fr__text code {
  font-size: 0.85rem;
  overflow-wrap: anywhere;
}
.fr__text small {
  color: var(--p-text-muted-color);
}
</style>

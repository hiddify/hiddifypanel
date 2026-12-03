<script setup lang="ts">
/**
 * "The file is ready": shown in the app installed on an iPhone when a download took too long for iOS to open the share
 * sheet straight away (useFileSave). Its button is a fresh tap, which opens the sheet (Save to Files, Telegram...).
 */
import { computed } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'

const props = defineProps<{ file: File | null; title: string; saveLabel: string; closeLabel: string }>()
const emit = defineEmits<{ save: []; close: [] }>()

const visible = computed({
  get: () => !!props.file,
  set: (open) => {
    if (!open) emit('close')
  },
})
const size = computed(() => {
  const n = props.file?.size ?? 0
  return n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : n >= 1024 ? `${Math.round(n / 1024)} KB` : `${n} B`
})
</script>

<template>
  <Dialog v-model:visible="visible" modal :draggable="false" :header="title" :style="{ width: 'min(22rem, calc(100vw - 2rem))' }">
    <div class="fr">
      <i class="pi pi-file fr__icon" aria-hidden="true" />
      <div class="fr__text">
        <code dir="ltr">{{ file?.name }}</code>
        <small>{{ size }}</small>
      </div>
    </div>
    <template #footer>
      <Button :label="closeLabel" severity="secondary" text @click="emit('close')" />
      <Button :label="saveLabel" icon="pi pi-download" autofocus @click="emit('save')" />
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

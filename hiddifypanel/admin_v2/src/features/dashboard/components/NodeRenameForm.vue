<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'

/** The name field and its Save, for the rename popover (mouse) and the rename dialog (touch) of the node cards */
defineProps<{
  /** This server: an empty name takes it back to its default one */
  own: boolean
  saving: boolean
  /** In the dialog: it has the label as its title, and gives the focus to its [autofocus] field once open (else to its close button) */
  inDialog?: boolean
}>()
const name = defineModel<string>({ required: true })
const emit = defineEmits<{ save: []; cancel: [] }>()
const { t } = useI18n()

const input = ref<{ $el: HTMLInputElement } | null>(null)
defineExpose({
  focus() {
    input.value?.$el.focus({ preventScroll: true })
    input.value?.$el.select()
  },
})
</script>

<template>
  <form class="node-rename__form" :class="{ 'node-rename__form--dialog': inDialog }" @submit.prevent="emit('save')">
    <label v-if="!inDialog" class="node-rename__label" for="node-rename-input">{{ t('nodes.rename') }}</label>
    <div class="node-rename__row">
      <InputText
        id="node-rename-input"
        ref="input"
        v-model="name"
        :autofocus="inDialog || undefined"
        size="small"
        maxlength="100"
        :aria-label="inDialog ? t('nodes.rename') : undefined"
        :placeholder="own ? t('dashboard.thisServer') : ''"
        @keydown.esc="emit('cancel')"
      />
      <Button type="submit" icon="pi pi-check" size="small" :loading="saving" :disabled="!own && !name.trim()" :aria-label="t('common.save')" />
    </div>
    <small v-if="own" class="node-rename__hint">{{ t('dashboard.renameThisServerHint', { name: t('dashboard.thisServer') }) }}</small>
  </form>
</template>

<style scoped>
.node-rename__form {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
  width: min(15rem, 80vw);
}
.node-rename__form--dialog {
  width: 100%;
}
.node-rename__label {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
}
.node-rename__row {
  display: flex;
  gap: 0.4rem;
}
.node-rename__row :deep(input) {
  flex: 1;
  min-width: 0;
}
.node-rename__hint {
  color: var(--p-text-muted-color);
  font-size: 0.7rem;
  line-height: 1.35;
}
</style>

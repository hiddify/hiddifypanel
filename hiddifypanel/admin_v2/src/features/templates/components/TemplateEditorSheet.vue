<template>
  <EditorSheet
    ref="sheet"
    :open="open"
    :title="title"
    :dirty="Boolean(editor?.dirty)"
    :discard-message="t('template.discardMessage')"
    :saving="editor?.saving"
    :can-save="Boolean(editor?.loaded)"
    :reset-key="id"
    @close="emit('close')"
    @closed="emit('closed')"
    @save="editor?.save()"
  >
    <template #meta>
      <span v-if="editor?.form.core" class="es-chip" :style="{ '--es-chip': protoColor(editor.form.core) }">{{ coreName(editor.form.core) }}</span>
      <span v-if="editor?.form.category" class="es-chip" :style="{ '--es-chip': templateCategoryColor(editor.form.category) }">{{ categoryLabel(editor.form.category) }}</span>
      <SysBadge v-if="editor?.isBuiltin" :customized="editor?.form.builtin_override" icon-only class="es-sys" />
    </template>
    <template #actions>
      <button
        v-if="editor?.isBuiltin"
        type="button"
        class="es-btn"
        :disabled="editor?.duplicating"
        :title="t('common.duplicate')"
        @click="duplicate"
      >
        <i class="pi pi-copy" aria-hidden="true" />
        <span class="es-btn__label">{{ t('common.duplicate') }}</span>
      </button>
    </template>
    <template #default="{ entered }">
      <TemplateEditorForm ref="editor" :id="id" fill :editor-ready="entered" @open="(n: number, replace: boolean) => emit('open', n, replace)" @changed="emit('changed')" />
    </template>
  </EditorSheet>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { coreName, templateCategoryName } from '@/shared/utils/protocols'
import { protoColor, templateCategoryColor } from '@/shared/utils/proto-color'
import EditorSheet from '@/shared/components/EditorSheet.vue'
import SysBadge from '@/shared/components/SysBadge.vue'
import TemplateEditorForm from './TemplateEditorForm.vue'

/** A template opened from the Templates list, in the shared editor sheet over it. */
defineProps<{ id: string; open: boolean }>()
const emit = defineEmits<{
  /** The user asked to close (and confirmed when needed). */
  close: []
  /** The closing animation ended. */
  closed: []
  open: [id: number, replace: boolean]
  changed: []
}>()
const { t, te } = useI18n()

const sheet = ref<InstanceType<typeof EditorSheet> | null>(null)
const editor = ref<InstanceType<typeof TemplateEditorForm> | null>(null)

const title = computed(() => {
  if (!editor.value || editor.value.isNew) return t('template.new')
  return editor.value.form.description || editor.value.form.slug || t('template.editTitle')
})
function categoryLabel(c: string) {
  const key = `template.categories.${c}`
  return te(key) || te(key, 'en') ? t(key) : templateCategoryName(c)
}

/** A copy is made of the saved template: unsaved changes here would be lost, so the sheet asks first. */
async function duplicate() {
  if (await (sheet.value?.askDiscard() ?? Promise.resolve(true))) void editor.value?.duplicate()
}

defineExpose({
  askDiscard: () => sheet.value?.askDiscard() ?? Promise.resolve(true),
  isDirty: () => Boolean(editor.value?.dirty),
})
</script>

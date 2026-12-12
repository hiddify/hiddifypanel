<template>
  <EditorSheet
    ref="sheet"
    :open="open"
    :title="title"
    :dirty="Boolean(editor?.dirty)"
    :discard-message="t('baseConfig.discardMessage')"
    :saving="editor?.saving"
    :can-save="Boolean(editor?.loaded)"
    :reset-key="id"
    @close="emit('close')"
    @closed="emit('closed')"
    @save="editor?.save()"
  >
    <template #meta>
      <span v-if="editor?.loaded" class="es-chip">{{ sideLabel(editor.form.side) }}</span>
      <span v-if="editor?.loaded && editor.form.core" class="es-chip" :style="{ '--es-chip': protoColor(editor.form.core) }">{{ coreName(editor.form.core) }}</span>
      <SysBadge v-if="editor?.isBuiltin" :customized="editor?.form.builtin_override" icon-only class="es-sys" />
    </template>
    <template #actions="{ phone }">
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
      <template v-if="!phone">
        <button v-if="canImport" type="button" class="es-btn" :disabled="!editor?.loaded" :title="t('proxy.import')" @click="editor?.runImport()">
          <i class="pi pi-upload" aria-hidden="true" />
          <span class="es-btn__label">{{ t('proxy.import') }}</span>
        </button>
        <button type="button" class="es-btn" :disabled="!editor?.loaded" :title="t('proxy.export')" @click="editor?.openExport()">
          <i class="pi pi-download" aria-hidden="true" />
          <span class="es-btn__label">{{ t('proxy.export') }}</span>
        </button>
      </template>
      <button type="button" class="es-btn" :disabled="!editor?.loaded" :title="t('common.validate')" @click="editor?.runValidate()">
        <i class="pi pi-check-circle" aria-hidden="true" />
        <span class="es-btn__label">{{ t('common.validate') }}</span>
      </button>
      <!-- phones: Import / Export behind one "more" button, so the title keeps its room -->
      <template v-if="phone">
        <button
          type="button"
          class="es-btn"
          :disabled="!editor?.loaded"
          :title="t('baseConfig.more')"
          :aria-label="t('baseConfig.more')"
          aria-haspopup="menu"
          @click="moreMenu?.toggle($event)"
        >
          <i class="pi pi-ellipsis-h" aria-hidden="true" />
          <span class="es-btn__label">{{ t('baseConfig.more') }}</span>
        </button>
        <Menu ref="moreMenu" :model="moreItems" popup />
      </template>
    </template>
    <template #default="{ entered }">
      <BaseConfigEditorForm ref="editor" :id="id" fill :editor-ready="entered" @open="(n: number, replace: boolean) => emit('open', n, replace)" @changed="emit('changed')" />
    </template>
  </EditorSheet>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import Menu from 'primevue/menu'
import { coreName, sideName } from '@/shared/utils/protocols'
import { protoColor } from '@/shared/utils/proto-color'
import EditorSheet from '@/shared/components/EditorSheet.vue'
import SysBadge from '@/shared/components/SysBadge.vue'
import BaseConfigEditorForm from './BaseConfigEditorForm.vue'

/** A base config opened from the Base Configs list, in the shared editor sheet over it. */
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
const editor = ref<InstanceType<typeof BaseConfigEditorForm> | null>(null)
const moreMenu = ref<InstanceType<typeof Menu> | null>(null)

const title = computed(() => {
  if (!editor.value || editor.value.isNew) return t('baseConfig.new')
  if (!editor.value.loaded) return t('baseConfig.editTitle')
  return editor.value.form.name || t('baseConfig.editTitle')
})
const canImport = computed(() => Boolean(editor.value && (!editor.value.isBuiltin || editor.value.form.builtin_override)))
const moreItems = computed(() => [
  ...(canImport.value ? [{ label: t('proxy.import'), icon: 'pi pi-upload', command: () => editor.value?.runImport() }] : []),
  { label: t('proxy.export'), icon: 'pi pi-download', command: () => editor.value?.openExport() },
])

/** The side in the list's words (translated), the plain name for a side without its own text. */
function sideLabel(side: string) {
  const key = `baseConfig.sides.${side}`
  return te(key) || te(key, 'en') ? t(key) : sideName(side)
}
/** A copy is made of the saved base config: unsaved changes here would be lost, so the sheet asks first. */
async function duplicate() {
  if (await (sheet.value?.askDiscard() ?? Promise.resolve(true))) void editor.value?.duplicate()
}

defineExpose({
  askDiscard: () => sheet.value?.askDiscard() ?? Promise.resolve(true),
  isDirty: () => Boolean(editor.value?.dirty),
})
</script>

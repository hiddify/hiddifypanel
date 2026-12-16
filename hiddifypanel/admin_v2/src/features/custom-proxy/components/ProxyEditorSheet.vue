<template>
  <EditorSheet
    ref="sheet"
    :open="open"
    :title="title"
    :dirty="Boolean(editor?.dirty)"
    :discard-message="t('proxy.discardMessage')"
    :saving="editor?.saving"
    :can-save="Boolean(editor?.loaded)"
    :reset-key="id"
    @close="emit('close')"
    @closed="emit('closed')"
    @save="editor?.save()"
  >
    <template #meta>
      <template v-if="editor?.loaded">
        <span v-if="editor.form.proto && editor.form.mode !== 'no_inbound'" class="es-chip" :style="{ '--es-chip': protoColor(editor.form.proto) }">{{ protocolName(editor.form.proto) }}</span>
        <span v-if="editor.form.transport && editor.form.transport !== 'other'" class="es-chip" :style="{ '--es-chip': categoryColor(editor.form.transport) }">{{ transportName(editor.form.transport) }}</span>
        <span v-if="editor.form.server_core" class="es-chip" :style="{ '--es-chip': protoColor(editor.form.server_core) }">{{ coreName(editor.form.server_core) }}</span>
        <SysBadge v-if="editor.isBuiltin" :customized="editor.isCustomizedBuiltin" icon-only class="es-sys" />
      </template>
    </template>
    <template #actions="{ phone }">
      <button
        v-if="editor?.isBuiltin"
        type="button"
        class="es-btn"
        :disabled="editor?.duplicating"
        :title="t('common.duplicate')"
        @click="editor?.duplicate()"
      >
        <i class="pi pi-copy" aria-hidden="true" />
        <span class="es-btn__label">{{ t('common.duplicate') }}</span>
      </button>
      <template v-if="!phone">
        <button v-if="editor?.canImport" type="button" class="es-btn" :disabled="!editor?.loaded" :title="t('proxy.import')" @click="editor?.runImport()">
          <i class="pi pi-upload" aria-hidden="true" />
          <span class="es-btn__label">{{ t('proxy.import') }}</span>
        </button>
        <button type="button" class="es-btn" :disabled="!editor?.loaded" :title="t('proxy.export')" @click="editor?.openExport()">
          <i class="pi pi-download" aria-hidden="true" />
          <span class="es-btn__label">{{ t('proxy.export') }}</span>
        </button>
        <button v-if="editor?.recordId" type="button" class="es-btn" :disabled="!editor?.loaded" :title="t('proxy.generateExample')" @click="editor?.openExample()">
          <i class="pi pi-play" aria-hidden="true" />
          <span class="es-btn__label">{{ t('proxy.generateExample') }}</span>
        </button>
      </template>
      <button type="button" class="es-btn" :disabled="!editor?.loaded" :title="t('common.validate')" @click="editor?.runValidate()">
        <i class="pi pi-check-circle" aria-hidden="true" />
        <span class="es-btn__label">{{ t('common.validate') }}</span>
      </button>
      <!-- phones: Import / Export / Example behind one "more" button, so the title keeps its room -->
      <template v-if="phone">
        <button
          type="button"
          class="es-btn"
          :disabled="!editor?.loaded"
          :title="t('proxy.more')"
          :aria-label="t('proxy.more')"
          aria-haspopup="menu"
          @click="moreMenu?.toggle($event)"
        >
          <i class="pi pi-ellipsis-h" aria-hidden="true" />
          <span class="es-btn__label">{{ t('proxy.more') }}</span>
        </button>
        <Menu ref="moreMenu" :model="moreItems" popup />
      </template>
    </template>
    <template #default="{ entered }">
      <div class="pxs-body">
        <CustomProxyEditorView ref="editor" :id="id" embedded :editor-ready="entered" @open="(n: number, replace: boolean) => emit('open', n, replace)" @changed="emit('changed')" />
      </div>
    </template>
  </EditorSheet>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import Menu from 'primevue/menu'
import { coreName, protocolName } from '@/shared/utils/protocols'
import { categoryColor, protoColor } from '@/shared/utils/proto-color'
import EditorSheet from '@/shared/components/EditorSheet.vue'
import SysBadge from '@/shared/components/SysBadge.vue'
import CustomProxyEditorView from '../views/CustomProxyEditorView.vue'
import { useProxyLabels } from '../proxy-labels'

/** A proxy opened from the Proxies list, in the shared editor sheet over it (the same editor as its own page). */
defineProps<{ id: string; open: boolean }>()
const emit = defineEmits<{
  /** The user asked to close (and confirmed when needed). */
  close: []
  /** The closing animation ended. */
  closed: []
  open: [id: number, replace: boolean]
  changed: []
}>()
const { t } = useI18n()
const { transportName } = useProxyLabels()

const sheet = ref<InstanceType<typeof EditorSheet> | null>(null)
const editor = ref<InstanceType<typeof CustomProxyEditorView> | null>(null)
const moreMenu = ref<InstanceType<typeof Menu> | null>(null)

const title = computed(() => {
  if (!editor.value || editor.value.isNew) return t('proxy.new')
  if (!editor.value.loaded) return t('proxy.editTitle')
  return editor.value.form.name || t('proxy.editTitle')
})
const moreItems = computed(() => [
  ...(editor.value?.canImport ? [{ label: t('proxy.import'), icon: 'pi pi-upload', command: () => editor.value?.runImport() }] : []),
  { label: t('proxy.export'), icon: 'pi pi-download', command: () => editor.value?.openExport() },
  ...(editor.value?.recordId ? [{ label: t('proxy.generateExample'), icon: 'pi pi-play', command: () => editor.value?.openExample() }] : []),
])

defineExpose({
  askDiscard: () => sheet.value?.askDiscard() ?? Promise.resolve(true),
  isDirty: () => Boolean(editor.value?.dirty),
})
</script>

<style>
/*
 * The glass themes (Smart Caddy, Liquid Glass), the frosted sheet on phones: the editor's tabs and cards are light
 * glass on it, not the themes' dense page cards (the sheet already blurs what is behind: no second blur here).
 * Not scoped: the cards are PrimeVue's own parts.
 */
html.theme-glass .es-glass .pxs-body :is(.p-tabpanels, .p-tablist, .p-tablist-content, .p-tabs) {
  background: transparent;
}
html.theme-glass .es-glass .pxs-body .p-tablist {
  border-bottom: 1px solid color-mix(in srgb, var(--p-content-border-color) 70%, transparent);
}
html.theme-glass .es-glass .pxs-body :is(.p-panel, .pxs__card, .pxe-hero) {
  background: color-mix(in srgb, var(--p-surface-0, #fff) 38%, transparent);
  border-color: color-mix(in srgb, #fff 45%, transparent);
  -webkit-backdrop-filter: none;
  backdrop-filter: none;
  box-shadow: 0 1px 2px rgb(0 0 0 / 4%);
}
html.theme-glass.app-dark .es-glass .pxs-body :is(.p-panel, .pxs__card, .pxe-hero) {
  background: color-mix(in srgb, #fff 6%, transparent);
  border-color: color-mix(in srgb, #fff 10%, transparent);
}
html.theme-glass .es-glass .pxs-body :is(.p-panel-header, .p-panel-content) {
  background: transparent;
}
</style>

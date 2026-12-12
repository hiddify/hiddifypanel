<template>
  <div class="flex flex-col gap-3 mb-5">
    <div class="flex flex-wrap justify-between items-center gap-3">
      <div class="flex items-center gap-2 flex-wrap">
        <Button icon="pi pi-arrow-left" text :label="t('common.back')" @click="router.push({ name: 'base-config-list' })" />
        <h2 class="text-2xl font-semibold m-0">{{ !editor || editor.isNew ? t('baseConfig.new') : editor.form.name }}</h2>
        <SysBadge v-if="editor?.isBuiltin" :customized="editor?.form.builtin_override" />
      </div>
      <div class="flex flex-wrap gap-2">
        <Button
          v-if="editor?.isBuiltin"
          icon="pi pi-copy"
          :label="t('common.duplicate')"
          severity="secondary"
          :loading="editor?.duplicating"
          @click="editor?.duplicate()"
        />
        <Button
          v-if="editor && (!editor.isBuiltin || editor.form.builtin_override)"
          icon="pi pi-upload"
          :label="t('proxy.import')"
          severity="secondary"
          @click="editor?.runImport()"
        />
        <Button icon="pi pi-download" :label="t('proxy.export')" severity="secondary" @click="editor?.openExport()" />
        <Button icon="pi pi-check-circle" :label="t('common.validate')" severity="secondary" @click="editor?.runValidate()" />
        <Button icon="pi pi-save" :label="t('common.save')" :loading="editor?.saving" :disabled="!editor?.loaded" @click="editor?.save()" />
      </div>
    </div>
  </div>

  <BaseConfigEditorForm ref="editor" :id="id" @open="onOpen" />
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import Button from 'primevue/button'
import SysBadge from '@/shared/components/SysBadge.vue'
import BaseConfigEditorForm from '../components/BaseConfigEditorForm.vue'

/** A base config on its own page (`/base-configs/<id>`, `/base-configs/new`); the list opens it in a sheet instead. */
defineProps<{ id?: string }>()
const { t } = useI18n()
const router = useRouter()
const editor = ref<InstanceType<typeof BaseConfigEditorForm> | null>(null)

function onOpen(id: number, replace: boolean) {
  const to = { name: 'base-config-edit', params: { id: String(id) } }
  void (replace ? router.replace(to) : router.push(to))
}
</script>

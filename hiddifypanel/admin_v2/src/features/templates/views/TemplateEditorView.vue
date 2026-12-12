<template>
  <!-- the template on its own page (links from elsewhere in the panel); the Templates list opens it in a sheet -->
  <div class="tev-head">
    <RouterLink :to="{ name: 'template-list' }" class="tev-back">
      <i class="pi pi-chevron-left tev-back__icon" aria-hidden="true" />
      <span>{{ t('template.listTitle') }}</span>
    </RouterLink>
    <div class="tev-title-row">
      <h2 class="tev-title">{{ title }}</h2>
      <SysBadge v-if="editor?.isBuiltin" :customized="editor?.form.builtin_override" />
      <span v-if="editor?.dirty" class="tev-unsaved">{{ t('editorSheet.unsaved') }}</span>
      <span class="tev-spacer" />
      <button v-if="editor?.isBuiltin" type="button" class="tev-btn" :disabled="editor?.duplicating" @click="editor?.duplicate()">
        <i class="pi pi-copy" aria-hidden="true" />
        <span>{{ t('common.duplicate') }}</span>
      </button>
      <button type="button" class="tev-btn tev-btn--primary" :disabled="editor?.saving || !editor?.loaded" @click="editor?.save()">
        <i class="pi" :class="editor?.saving ? 'pi-spin pi-spinner' : 'pi-check'" aria-hidden="true" />
        <span>{{ t('common.save') }}</span>
      </button>
    </div>
  </div>
  <TemplateEditorForm ref="editor" :id="id" @open="onOpen" />
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import SysBadge from '@/shared/components/SysBadge.vue'
import TemplateEditorForm from '../components/TemplateEditorForm.vue'

const props = defineProps<{ id?: string }>()
const { t } = useI18n()
const router = useRouter()
const editor = ref<InstanceType<typeof TemplateEditorForm> | null>(null)

const title = computed(() => {
  if (!editor.value || editor.value.isNew) return t('template.new')
  return editor.value.form.description || editor.value.form.slug || t('template.editTitle')
})

/** After a duplicate or a first save: that template's page (a new one replaces the "new" page in the history). */
function onOpen(id: number, replace: boolean) {
  const to = { name: 'template-edit', params: { id: String(id) } }
  if (replace) void router.replace(to)
  else void router.push(to)
}
void props
</script>

<style scoped>
.tev-head {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  margin-bottom: 1.1rem;
}
.tev-back {
  align-self: flex-start;
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  font-size: 0.92rem;
  color: var(--p-primary-color);
  text-decoration: none;
}
.tev-back:hover {
  text-decoration: underline;
}
html[dir='rtl'] .tev-back__icon {
  transform: scaleX(-1);
}
.tev-title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 0.75rem;
}
.tev-title {
  margin: 0;
  min-width: 0;
  font-size: 1.6rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  overflow-wrap: anywhere;
}
.tev-unsaved {
  padding: 0.15rem 0.55rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
  color: #b25000;
  background: color-mix(in srgb, #ff9500 16%, transparent);
}
.app-dark .tev-unsaved {
  color: #ffb340;
}
.tev-spacer {
  flex: 1;
}
.tev-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  height: 2.3rem;
  padding-inline: 1rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-size: 0.9rem;
  font-weight: 600;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
  cursor: pointer;
  transition:
    transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1),
    filter 0.2s ease;
}
.tev-btn:active {
  transform: scale(0.95);
}
.tev-btn:disabled {
  opacity: 0.55;
  cursor: progress;
}
.tev-btn--primary {
  color: var(--p-primary-contrast-color);
  background: var(--p-primary-color);
  box-shadow: 0 6px 16px -8px color-mix(in srgb, var(--p-primary-color) 80%, transparent);
}
.tev-btn--primary:hover {
  filter: brightness(1.06);
}
</style>

<template>
  <div class="bcf">
    <!-- until the base config is here: a light placeholder of the same layout, no empty form flashing in -->
    <EditorLoadFailed v-if="loadFailed" @retry="load" />
    <div v-else-if="!loaded" class="bcf-skel-grid" aria-busy="true">
      <div class="bcf-skel-card">
        <span v-for="n in 5" :key="n" class="bcf-skel bcf-skel--row" />
      </div>
      <div class="bcf-skel-card bcf-skel-card--editor">
        <span v-for="n in 9" :key="n" class="bcf-skel bcf-skel--line" :style="{ width: `${[72, 55, 80, 40, 66, 90, 35, 60, 48][n - 1]}%` }" />
      </div>
    </div>

    <div v-else class="bcf-ready">
      <Message v-if="isBuiltin" severity="info" :closable="false" class="mb-3">
        {{ form.builtin_override ? t('baseConfig.builtinReadOnly') : t('baseConfig.builtinDefaultHint') }}
      </Message>

      <ValidationPanel v-if="validation" :result="validation" />

      <div class="grid grid-cols-1 gap-4 items-start" :class="fill ? 'bcf-cols' : 'xl:grid-cols-[minmax(0,1fr)_19rem]'">
        <div class="min-w-0 flex flex-col gap-4">
          <Panel :header="t('baseConfig.listTitle')">
            <HorizontalField :label="t('common.enabled')" input-id="bc-enable">
              <ToggleSwitch
                id="bc-enable"
                v-model="form.enable!"
                class="bcf-switch"
                :class="{ 'is-locked': isBuiltin }"
                :disabled="isBuiltin"
                :title="isBuiltin ? t('baseConfig.builtinAlwaysOn') : undefined"
              />
            </HorizontalField>
            <HorizontalField :label="t('baseConfig.name')" input-id="bc-name">
              <InputText id="bc-name" v-model="form.name" class="w-full" />
            </HorizontalField>
            <div :class="{ 'builtin-locked': structureLocked }">
              <HorizontalField :label="t('baseConfig.side')" input-id="bc-side">
                <Select id="bc-side" v-model="form.side" :options="meta?.sides ?? []" :option-label="sideLabel" class="w-full" :disabled="!isNew" @change="onSideChange" />
              </HorizontalField>
              <HorizontalField :label="t('baseConfig.core')" input-id="bc-core">
                <Select id="bc-core" v-model="form.core" :options="coreOptions" :option-label="coreName" class="w-full" :disabled="!isNew" />
              </HorizontalField>
              <HorizontalField :label="t('baseConfig.version')" input-id="bc-version">
                <InputGroup>
                  <InputGroupAddon>≥</InputGroupAddon>
                  <InputText id="bc-version" v-model="form.version" placeholder="1.0.0" class="w-full" />
                </InputGroup>
              </HorizontalField>
              <HorizontalField :label="t('baseConfig.description')" input-id="bc-desc">
                <InputText id="bc-desc" v-model="form.description" class="w-full" />
              </HorizontalField>
            </div>
          </Panel>

          <Panel :header="t('baseConfig.content')">
            <!-- until the host is ready for the heavy code editor (the sheet: after its opening glide), a light read-only view -->
            <div v-if="!editorReady" class="bcf-pre-wrap">
              <span class="bcf-pre-bar" aria-hidden="true" />
              <pre class="bcf-pre" dir="ltr" :style="{ height: usesJsonTemplate(form.core) ? '520px' : undefined }">{{ editorContent }}</pre>
            </div>
            <TemplatedEditor
              v-else
              class="bcf-editor-in"
              v-model="editorContent"
              :variant="usesJsonTemplate(form.core) ? 'json' : 'plain'"
              :height="usesJsonTemplate(form.core) ? '520px' : undefined"
              :rows="24"
              :core="form.core"
              :category="templateCategory"
              :explicit-slugs="referencedTemplateSlugs"
              :read-only="contentLocked"
              :show-override="isBuiltin"
              :overridden="Boolean(form.builtin_override)"
              override-field="base-config-content"
              show-preview
              :ua-presets="previewMeta?.example_user_agents ?? []"
              @insert-template="onInsertTemplate"
              @update:overridden="onOverrideToggle"
              @reset="onOverrideToggle(false)"
              @preview="onBasePreview"
            />
          </Panel>
        </div>

        <TemplateSidePanel
          v-if="form.core"
          :core="form.core"
          :category="templateCategory"
          list-scope="core"
          :template-text="effectiveTemplateText"
          :explicit-slugs="referencedTemplateSlugs"
          :section-label="`${sideLabel(form.side)} / ${coreName(form.core)}`"
          :allow-create="!structureLocked || form.builtin_override"
          :read-only="contentLocked"
          @insert="onInsertTemplate"
          @cloned="() => {}"
        />
      </div>
    </div>

    <BundleExportDialog v-model:visible="exportDialogVisible" @confirm="runExport" />
    <TemplatePreviewDialog v-model:visible="previewDialogVisible" :loading="previewLoading" :result="previewResult" />
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { coreName } from '@/shared/utils/protocols'
import { apiErrorMessage } from '@/core/api/client'
import { useDiscardConfirm } from '@/shared/composables/useDiscardConfirm'
import { useSideLabel } from '../side-label'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import Panel from 'primevue/panel'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import InputGroup from 'primevue/inputgroup'
import InputGroupAddon from 'primevue/inputgroupaddon'
import Message from 'primevue/message'
import ToggleSwitch from 'primevue/toggleswitch'
import HorizontalField from '@/shared/components/HorizontalField.vue'
import TemplatedEditor from '@/shared/components/TemplatedEditor.vue'
import ValidationPanel from '@/shared/components/ValidationPanel.vue'
import EditorLoadFailed from '@/shared/components/EditorLoadFailed.vue'
import TemplateSidePanel from '@/shared/components/TemplateSidePanel.vue'
import BundleExportDialog from '@/shared/components/BundleExportDialog.vue'
import TemplatePreviewDialog from '@/shared/components/TemplatePreviewDialog.vue'
import {
  buildIncludeSnippet,
  buildBuiltinContentPatch,
  effectiveTemplateContent,
  parseReferencedTemplateSlugs,
} from '@/shared/utils/template-slug'
import { usesJsonTemplate } from '@/shared/utils/core-template'
import { downloadJson, pickFile } from '@/shared/utils/custom-proxy-bundle'
import { validationToastDetail } from '@/shared/utils/validation-toast'
import {
  customProxiesApi,
  proxyBaseConfigsApi,
  type CustomProxyMeta,
  type ProxyBaseConfig,
  type ProxyBaseConfigMeta,
  type ProxyTemplate,
  type TemplatePreviewResult,
  type ValidationResult,
} from '@/core/api/generated'

/**
 * The base config editor's form, used by its own page (`/base-configs/<id>`) and by the sheet over the Base Configs
 * list. The host draws the title and the buttons (calling the exposed actions); this moves to another base config
 * when it asks to (`open`, after a duplicate or a first save).
 */
const props = withDefaults(
  defineProps<{
    /** A base config's id, or undefined / "new" for a new one. */
    id?: string
    /** Inside the sheet: the side panel goes under the form on a narrower window. */
    fill?: boolean
    /** False while the sheet still glides in: the code editor waits (a plain text view stands in). */
    editorReady?: boolean
  }>(),
  { id: undefined, fill: false, editorReady: true },
)
const emit = defineEmits<{
  /** Show another base config here (replace: instead of the current one in the history). */
  open: [id: number, replace: boolean]
  /** A base config was created, changed or duplicated (the list behind should reload). */
  changed: []
}>()
const { t } = useI18n()
const toast = useToast()
const discardConfirm = useDiscardConfirm()
const sideLabel = useSideLabel()

const isNew = computed(() => !props.id || props.id === 'new')
const loaded = ref(false)
/** The base config could not be loaded (deleted, no network): a notice with Try Again instead of the placeholder. */
const loadFailed = ref(false)
const saving = ref(false)
const duplicating = ref(false)
const validation = ref<ValidationResult | null>(null)
const exportDialogVisible = ref(false)
const previewDialogVisible = ref(false)
const previewLoading = ref(false)
const previewResult = ref<TemplatePreviewResult | null>(null)
const previewMeta = ref<CustomProxyMeta | null>(null)

const emptyForm = (): ProxyBaseConfig => ({
  side: 'client',
  core: 'xray',
  version: '',
  name: '',
  description: '',
  content: '{}',
  enable: true,
  builtin_override: false,
  builtin_content: '',
})
const form = reactive<ProxyBaseConfig>(emptyForm())

const isBuiltin = computed(() => Boolean(form.is_builtin) && !isNew.value)
const structureLocked = computed(() => isBuiltin.value)
const contentLocked = computed(() => isBuiltin.value && !form.builtin_override)
const meta = ref<ProxyBaseConfigMeta | null>(null)

const coreOptions = computed(() => meta.value?.cores_by_side[form.side] ?? [])
const templateCategory = computed(() => (form.side === 'server' ? 'server_inbound' : 'client_outbound'))
const contentFallback = computed(() => (usesJsonTemplate(form.core) ? '{}' : ''))
const effectiveTemplateText = computed(() => effectiveTemplateContent(form, contentFallback.value))
const referencedTemplateSlugs = computed(() => parseReferencedTemplateSlugs(effectiveTemplateText.value, []))

const editorContent = computed({
  get: () => effectiveTemplateText.value,
  set: (value: string) => {
    if (!contentLocked.value) form.content = value
  },
})

/* unsaved changes: the fields that are saved, as they were after the last load or save */
const snapshot = ref('')
const savedFields = () =>
  JSON.stringify([form.enable, form.name, form.side, form.core, form.version, form.description, form.builtin_override, form.builtin_override || !isBuiltin.value ? form.content : ''])
const dirty = computed(() => loaded.value && savedFields() !== snapshot.value)
function markClean() {
  snapshot.value = savedFields()
}

function onOverrideToggle(value: boolean) {
  // turning custom content on starts from the built-in text; turning it off goes back to it
  if (value !== Boolean(form.builtin_override) || !value) form.content = form.builtin_content || form.content || '{}'
  form.builtin_override = value
}

function onSideChange() {
  const cores = coreOptions.value
  if (cores.length && !cores.includes(form.core)) form.core = cores[0]
}

function onInsertTemplate(tpl: ProxyTemplate) {
  const snippet = buildIncludeSnippet(tpl.slug)
  const tplText = form.content ?? ''
  if (!tplText.includes(snippet)) form.content = (tplText.trim() ? `${tplText}\n` : '') + snippet
}

/** The lists and the record, asked for together; a newer load (another id) wins over a slower older one. */
let loadSeq = 0
async function load() {
  const seq = ++loadSeq
  loaded.value = false
  loadFailed.value = false
  validation.value = null
  let metaRes: ProxyBaseConfigMeta, previewRes: CustomProxyMeta | null, data: ProxyBaseConfig | null
  try {
    ;[metaRes, previewRes, data] = await Promise.all([
      proxyBaseConfigsApi.meta(),
      customProxiesApi.meta().catch(() => null),
      isNew.value ? Promise.resolve(null) : proxyBaseConfigsApi.get(Number(props.id)),
    ])
  } catch {
    // deleted meanwhile, or no network: a notice with Try Again, not a placeholder that never ends
    if (seq === loadSeq) loadFailed.value = true
    return
  }
  if (seq !== loadSeq) return
  meta.value = metaRes
  previewMeta.value = previewRes
  Object.assign(form, emptyForm(), data ?? {})
  if (form.enable === undefined) form.enable = true
  if (!form.content) form.content = '{}'
  if (data && !form.builtin_content && data.content) form.builtin_content = data.builtin_content ?? data.content
  if (isNew.value) onSideChange()
  markClean()
  loaded.value = true
}

async function duplicate() {
  if (!props.id || isNew.value || duplicating.value) return
  // the copy is made of the saved base config: unsaved changes here would be lost, so ask first
  if (dirty.value && !(await discardConfirm(t('baseConfig.discardMessage')))) return
  duplicating.value = true
  try {
    const dup = await proxyBaseConfigsApi.duplicate(Number(props.id))
    toast.add({ severity: 'success', summary: t('common.duplicate'), life: 3000 })
    emit('changed')
    emit('open', Number(dup.id), false)
  } catch {
    toast.add({ severity: 'error', summary: t('baseConfig.duplicateFailed'), life: 5000 })
  } finally {
    duplicating.value = false
  }
}

/** Checks the config; true when it is fine. A failed request says so (it does not pass as valid). */
async function runValidate(): Promise<boolean> {
  try {
    const result = await proxyBaseConfigsApi.validate(form)
    validation.value = { ok: result.ok, errors: result.errors, warnings: result.warnings }
    if (!result.ok) {
      toast.add({ severity: 'error', summary: t('common.validationFailed'), detail: validationToastDetail(validation.value), life: 8000 })
    }
    return result.ok
  } catch (err) {
    // the check itself failed: no result to show (an older one would read as this one's)
    validation.value = null
    toast.add({ severity: 'error', summary: t('common.validationFailed'), detail: apiErrorMessage(err), life: 6000 })
    return false
  }
}

async function onBasePreview(params: Record<string, unknown>) {
  previewDialogVisible.value = true
  previewLoading.value = true
  previewResult.value = null
  try {
    previewResult.value = await proxyBaseConfigsApi.preview({
      ...params,
      side: form.side,
      core: form.core,
      version: form.version,
      content: editorContent.value,
    })
  } catch {
    previewResult.value = { ok: false, rendered: '', error: t('editor.previewFailed') }
  } finally {
    previewLoading.value = false
  }
}

/** Saves; true when it worked. Busy from the first moment (the check included): a second Save or Ctrl+S waits. */
async function save(): Promise<boolean> {
  if (saving.value || !loaded.value) return false
  saving.value = true
  try {
    if ((!isBuiltin.value || form.builtin_override) && !(await runValidate())) return false
    const patch: Partial<ProxyBaseConfig> = isBuiltin.value
      ? { ...buildBuiltinContentPatch(form, editorContent.value), enable: form.enable }
      : form
    if (isNew.value) {
      const created = await proxyBaseConfigsApi.create(patch as ProxyBaseConfig)
      markClean()
      toast.add({ severity: 'success', summary: t('common.saved'), life: 3000 })
      emit('changed')
      emit('open', Number(created.id), true)
    } else {
      const updated = await proxyBaseConfigsApi.update(Number(props.id), patch)
      Object.assign(form, updated)
      markClean()
      toast.add({ severity: 'success', summary: t('common.saved'), life: 3000 })
      emit('changed')
    }
    return true
  } catch (err) {
    toast.add({ severity: 'error', summary: t('baseConfig.saveFailed'), detail: apiErrorMessage(err), life: 6000 })
    return false
  } finally {
    saving.value = false
  }
}

function openExport() {
  exportDialogVisible.value = true
}
async function runExport(excludeBuiltin: boolean) {
  try {
    const bundle = await proxyBaseConfigsApi.exportBundle({ ...form, exclude_builtin_templates: excludeBuiltin })
    const name = `${form.side}-${form.core}-${form.version || 'config'}`.replace(/[^a-z0-9_-]+/gi, '-')
    downloadJson(bundle, `${name}.json`)
  } catch {
    toast.add({ severity: 'error', summary: t('proxy.exportFailed'), life: 4000 })
  }
}

async function runImport() {
  // the file's content replaces this form's: unsaved changes here would be lost, so ask first
  if (dirty.value && !(await discardConfirm(t('baseConfig.discardMessage')))) return
  const file = await pickFile()
  if (!file) return
  let result: Awaited<ReturnType<typeof proxyBaseConfigsApi.importBundle>>
  try {
    result = await proxyBaseConfigsApi.importBundle(JSON.parse(await file.text()))
  } catch (err) {
    toast.add({ severity: 'error', summary: t('proxy.importFailed'), detail: err instanceof SyntaxError ? undefined : apiErrorMessage(err), life: 5000 })
    return
  }
  // the server adds the file's templates and hands the base config back unsaved: it fills this form, and Save keeps it
  const imported = result.base_config
  if (!isNew.value && ((imported.side && imported.side !== form.side) || (imported.core && imported.core !== form.core))) {
    // a saved config keeps its side and core: a file for another kind belongs in a new base config
    toast.add({
      severity: 'warn',
      summary: t('baseConfig.importOtherKind', { side: sideLabel(imported.side ?? ''), core: coreName(imported.core ?? '') }),
      life: 8000,
    })
    return
  }
  Object.assign(form, { ...imported, id: form.id, is_builtin: form.is_builtin })
  if (!form.content) form.content = '{}'
  validation.value = null
  toast.add({ severity: 'success', summary: t('proxy.importSuccess', { count: result.templates_imported }), life: 4000 })
}

watch(
  () => props.id,
  () => void load(),
  { immediate: true },
)

defineExpose({ form, isNew, isBuiltin, loaded, saving, duplicating, dirty, save, duplicate, runValidate, runImport, openExport })
</script>

<style scoped>
.builtin-locked {
  opacity: 0.72;
  pointer-events: none;
}
/* the on/off switch in the list's colours (its own PrimeVue colour variables, so every state follows): on is green;
   a built-in base is on and fixed, a paler green instead of PrimeVue's grey "disabled" */
.bcf-switch {
  --p-toggleswitch-checked-background: #34c759;
  --p-toggleswitch-checked-hover-background: #2fb551;
  --p-toggleswitch-checked-border-color: #34c759;
  --p-toggleswitch-checked-hover-border-color: #2fb551;
  --p-toggleswitch-handle-checked-background: #fff;
  --p-toggleswitch-handle-checked-hover-background: #fff;
}
.bcf-switch.is-locked.p-toggleswitch-checked {
  --p-toggleswitch-disabled-background: #34c759;
  --p-toggleswitch-handle-disabled-background: #fff;
  opacity: 0.6;
}
/* the sheet: form and side panel side by side only where both fit (the sheet is narrower than the window) */
.bcf-cols {
  grid-template-columns: minmax(0, 1fr);
}
@container (min-width: 1000px) {
  .bcf-cols {
    grid-template-columns: minmax(0, 1fr) 19rem;
  }
}

/*
 * The content as plain text until the code editor is built (Monaco's font, 19 px lines, its line-number gutter, the
 * toolbar's room above): the swap barely moves the page.
 */
.bcf-pre-wrap {
  display: flex;
  flex-direction: column;
}
.bcf-pre-bar {
  flex: none;
  height: 34px;
  margin-bottom: 4.6px;
}
.bcf-pre {
  margin: 0;
  min-height: calc(24 * 19px);
  overflow: hidden;
  padding: 0 14px 0 52px;
  font-family: 'Droid Sans Mono', 'monospace', monospace;
  font-size: 14px;
  line-height: 19px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  color: var(--p-text-color);
  text-align: left;
}
.bcf-editor-in,
.bcf-ready {
  animation: bcf-in 0.25s ease;
}
@keyframes bcf-in {
  from {
    opacity: 0;
  }
}

/* ---------- the placeholder while loading ---------- */
.bcf-skel-grid {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.bcf-skel-card {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
  padding: 1.1rem;
  border-radius: 14px;
  border: 1px solid color-mix(in srgb, var(--p-content-border-color) 70%, transparent);
}
.bcf-skel-card--editor {
  gap: 0.7rem;
  min-height: 18rem;
}
.bcf-skel {
  display: block;
  border-radius: 6px;
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 25%,
    color-mix(in srgb, var(--p-text-color) 11%, transparent) 50%,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 75%
  );
  background-size: 300% 100%;
  animation: bcf-shimmer 1.4s ease-in-out infinite;
}
.bcf-skel--row {
  height: 2.3rem;
  border-radius: 10px;
}
.bcf-skel--line {
  height: 0.75rem;
}
@keyframes bcf-shimmer {
  from {
    background-position: 100% 0;
  }
  to {
    background-position: 0 0;
  }
}
@media (prefers-reduced-motion: reduce) {
  .bcf-skel,
  .bcf-ready,
  .bcf-editor-in {
    animation: none;
  }
}
</style>

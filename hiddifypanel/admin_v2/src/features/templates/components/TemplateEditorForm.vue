<template>
  <div class="tef" :class="{ 'tef--fill': fill }">
    <!-- a built-in template: read-only until "Override" is on -->
    <div v-if="isBuiltin && loaded && !loadFailed" class="tef-notice">
      <span class="tef-notice__icon" aria-hidden="true"><i class="pi pi-lock" /></span>
      <span>{{ form.builtin_override ? t('template.builtinReadOnly') : t('template.builtinDefaultHint') }}</span>
    </div>

    <!-- until the template is here: a quiet placeholder (the editor and side panel are built for its own core) -->
    <EditorLoadFailed v-if="loadFailed" @retry="load" />
    <div v-else-if="!loaded" class="tef-grid" aria-busy="true">
      <section class="tef-content">
        <span class="tef-skel tef-skel--label" />
        <div class="tef-card tef-card--editor tef-skel-editor">
          <span v-for="n in 9" :key="n" class="tef-skel tef-skel--line" :style="{ width: `${[72, 55, 80, 40, 66, 90, 35, 60, 48][n - 1]}%` }" />
        </div>
      </section>
      <aside class="tef-aside">
        <span class="tef-skel tef-skel--label" />
        <div class="tef-card tef-fields">
          <div v-for="n in 4" :key="n" class="tef-field">
            <span class="tef-skel tef-skel--small" />
            <span class="tef-skel tef-skel--input" />
          </div>
        </div>
      </aside>
    </div>

    <div v-else class="tef-grid tef-grid--ready">
      <!-- the content: the big editor -->
      <section class="tef-content" :aria-label="t('template.content')">
        <h3 class="tef-label">{{ t('template.content') }}</h3>
        <div class="tef-card tef-card--editor">
          <!-- until the host is ready for the heavy code editor (the sheet: after its opening glide), a light read-only view -->
          <div v-if="!editorReady" class="tef-pre-wrap">
            <!-- the code editor's toolbar takes this much room: the text below starts where the editor's will -->
            <span class="tef-pre-bar" aria-hidden="true" />
            <pre class="tef-pre" dir="ltr" :style="{ minHeight: preMinHeight }">{{ effectiveTemplateText }}</pre>
          </div>
          <TemplatedEditor
            v-else
            class="tef-editor-in"
            v-model="editorContent"
            :variant="usesJsonTemplate(form.core) ? 'json' : 'plain'"
            :height="usesJsonTemplate(form.core) ? editorHeight : undefined"
            :rows="editorRows"
            :core="form.core"
            :category="form.category"
            :show-include="!contentLocked"
            :read-only="contentLocked"
            :show-override="isBuiltin"
            :overridden="Boolean(form.builtin_override)"
            override-field="template-content"
            list-scope="core"
            @insert-template="onInsertTemplate"
            @update:overridden="onOverrideToggle"
            @reset="onOverrideToggle(false)"
          />
        </div>
      </section>

      <!-- the details and the templates to include -->
      <aside class="tef-aside">
        <h3 class="tef-label">{{ t('template.details') }}</h3>
        <div class="tef-card tef-fields">
          <label class="tef-field" for="tpl-desc">
            <span class="tef-field__label">{{ t('template.description') }}</span>
            <InputText id="tpl-desc" v-model="form.description" class="w-full" @input="onDescriptionInput" />
          </label>
          <div class="tef-field" :class="{ 'is-locked': structureLocked }">
            <label class="tef-field__label" for="tpl-core">{{ t('template.core') }}</label>
            <Select
              input-id="tpl-core"
              v-model="form.core"
              :options="coreOptions"
              :option-label="coreName"
              :disabled="structureLocked"
              class="w-full"
              @change="onCoreCategoryChange"
            />
          </div>
          <div class="tef-field" :class="{ 'is-locked': structureLocked }">
            <label class="tef-field__label" for="tpl-cat">{{ t('template.category') }}</label>
            <Select
              input-id="tpl-cat"
              v-model="form.category"
              :options="categoryOptions"
              :option-label="categoryLabel"
              :disabled="structureLocked"
              class="w-full"
              @change="onCoreCategoryChange"
            />
          </div>
          <div class="tef-field">
            <label class="tef-field__label" for="tpl-slug">{{ t('template.slug') }}</label>
            <InputGroup>
              <InputGroupAddon class="tef-slug-prefix" dir="ltr">{{ slugPrefix }}</InputGroupAddon>
              <InputText id="tpl-slug" v-model="slugSuffix" :disabled="form.is_builtin" class="w-full font-mono" dir="ltr" @input="slugTouched = true" />
            </InputGroup>
            <span class="tef-field__hint">{{ t('template.slugHint') }}</span>
          </div>
        </div>

        <div v-if="form.core" class="tef-card tef-card--side">
          <TemplateSidePanel
            :core="form.core"
            :category="form.category"
            list-scope="core"
            :template-text="effectiveTemplateText"
            :section-label="form.slug"
            :allow-create="!contentLocked"
            :read-only="contentLocked"
            @insert="onInsertTemplate"
          />
        </div>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { coreName } from '@/shared/utils/protocols'
import { useDiscardConfirm } from '@/shared/composables/useDiscardConfirm'
import { useTemplateCategoryLabel } from '../category-label'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import InputGroup from 'primevue/inputgroup'
import InputGroupAddon from 'primevue/inputgroupaddon'
import TemplatedEditor from '@/shared/components/TemplatedEditor.vue'
import TemplateSidePanel from '@/shared/components/TemplateSidePanel.vue'
import EditorLoadFailed from '@/shared/components/EditorLoadFailed.vue'
import {
  buildIncludeSnippet,
  buildTemplateSlug,
  buildTemplateSlugFromSuffix,
  buildBuiltinContentPatch,
  effectiveTemplateContent,
  slugSuffixFromFullSlug,
  templateSlugPrefix,
} from '@/shared/utils/template-slug'
import { usesJsonTemplate } from '@/shared/utils/core-template'
import { proxyTemplatesApi, type ProxyTemplate } from '@/core/api/generated'
import { templateDetail, templateMeta } from '../meta-cache'

/**
 * A template's editor: its details (description, core, category, slug), its content and the templates it can
 * include. Shared by the Templates page's sheet and the /templates/:id page; the host draws the title bar and the
 * buttons, and moves to another template when this one asks to (`open`, after a duplicate or a first save).
 */
const props = withDefaults(
  defineProps<{
    /** The template's id; none for a new template. */
    id?: string
    /** Fill the host's height (the sheet): the editor grows instead of a fixed number of rows. */
    fill?: boolean
    /**
     * Build the code editor (Monaco: a quarter of a second of work). The sheet sets it once its opening glide ended,
     * so the glide stays smooth; until then the content shows as plain text.
     */
    editorReady?: boolean
  }>(),
  { id: undefined, fill: false, editorReady: true },
)
const emit = defineEmits<{
  /** Show this template instead (a new copy, or the template just created). `replace`: the old one is gone. */
  open: [id: number, replace: boolean]
  /** A template was created, changed or duplicated (the list behind should reload). */
  changed: []
}>()
const { t } = useI18n()
const toast = useToast()
const discardConfirm = useDiscardConfirm()
const categoryLabel = useTemplateCategoryLabel()

const isNew = computed(() => !props.id || props.id === 'new')
const isBuiltin = computed(() => Boolean(form.is_builtin) && !isNew.value)
const structureLocked = computed(() => isBuiltin.value)
const contentLocked = computed(() => isBuiltin.value && !form.builtin_override)
const saving = ref(false)
const loaded = ref(false)
/** The template could not be loaded (deleted, no network): a notice with Try Again instead of the placeholder. */
const loadFailed = ref(false)

const editorRows = computed(() => (props.fill ? 30 : 20))
const editorHeight = computed(() => (props.fill ? 'max(360px, calc(100cqh - 6rem))' : '480px'))
/** The plain-text view's minimum height: the same as the code editor that replaces it (JSON: its height; text: rows). */
const preMinHeight = computed(() => (usesJsonTemplate(form.core) ? editorHeight.value : `${Math.max(editorRows.value, 4) * 1.35}rem`))

const effectiveTemplateText = computed(() => effectiveTemplateContent(form, ''))

const editorContent = computed({
  get: () => effectiveTemplateText.value,
  set: (value: string) => {
    if (!contentLocked.value) form.content = value
  },
})
const slugTouched = ref(false)
const coreOptions = ref<string[]>([])
const categoryOptions = ref<string[]>([])

const form = reactive<ProxyTemplate>({
  name: '',
  slug: '',
  core: 'xray',
  category: 'server_inbound',
  description: '',
  content: '',
  builtin_override: false,
  builtin_content: '',
})

/* unsaved changes: the fields that are saved, as they were after the last load or save */
const snapshot = ref('')
const savedFields = () => JSON.stringify([form.description, form.core, form.category, form.slug, form.content, form.builtin_override])
const dirty = computed(() => loaded.value && savedFields() !== snapshot.value)
function markClean() {
  snapshot.value = savedFields()
}

const slugPrefix = computed(() => templateSlugPrefix(form.core, form.category))

const slugSuffix = computed({
  get: () => slugSuffixFromFullSlug(form.slug, slugPrefix.value),
  set: (value: string) => {
    form.slug = buildTemplateSlugFromSuffix(form.core, form.category, value)
  },
})

function onInsertTemplate(tpl: ProxyTemplate) {
  const snippet = buildIncludeSnippet(tpl.slug)
  const content = form.content ?? ''
  if (!content.includes(snippet)) {
    form.content = (content.trim() ? `${content}\n` : '') + snippet
  }
}

function onOverrideToggle(value: boolean) {
  if (value && !form.builtin_override) {
    form.content = form.builtin_content || form.content || ''
  } else if (!value) {
    form.content = form.builtin_content || form.content || ''
  }
  form.builtin_override = value
}

function syncSlugFromDescription() {
  if (!isNew.value || slugTouched.value || form.is_builtin) return
  if (!form.description?.trim()) return
  form.slug = buildTemplateSlug(form.core, form.category, form.description)
}

function onDescriptionInput() {
  syncSlugFromDescription()
}

function onCoreCategoryChange() {
  if (form.is_builtin) return
  const suffix = slugSuffix.value || form.description || 'template'
  form.slug = buildTemplateSlugFromSuffix(form.core, form.category, suffix)
  if (!slugTouched.value) syncSlugFromDescription()
}

function ensureSlugBeforeSave() {
  if (form.is_builtin) return
  const trimmed = (form.slug || '').trim()
  if (!trimmed || !trimmed.includes('/')) {
    form.slug = buildTemplateSlug(form.core, form.category, form.description || slugSuffix.value || 'template')
  }
}

function syncNameFromDescription() {
  form.name = (form.description || '').trim() || slugSuffix.value || 'template'
}

/** Each load gets a number: switching templates quickly never shows the older one's answer. */
let loadGen = 0
async function load() {
  const gen = ++loadGen
  loaded.value = false
  loadFailed.value = false
  try {
    // the options and the template at the same time
    const [meta, data] = await Promise.all([templateMeta(), !isNew.value && props.id ? templateDetail(Number(props.id)) : null])
    if (gen !== loadGen) return
    coreOptions.value = [...meta.server_cores, ...meta.client_cores].filter((v, i, a) => a.indexOf(v) === i)
    categoryOptions.value = meta.template_categories
    if (data) {
      slugTouched.value = true
      Object.assign(form, data)
      if (data.builtin_content) {
        form.builtin_content = data.builtin_content
      } else if (!form.builtin_override && data.content) {
        form.builtin_content = data.content
      }
    } else {
      Object.assign(form, { id: undefined, name: '', slug: '', description: '', content: '', is_builtin: false, builtin_override: false, builtin_content: '' })
      slugTouched.value = false
      syncSlugFromDescription()
    }
    markClean()
    loaded.value = true
  } catch {
    if (gen === loadGen) loadFailed.value = true
  }
}

const duplicating = ref(false)
async function duplicate() {
  if (!props.id || isNew.value || duplicating.value) return
  // the copy is made of the saved template: unsaved changes here would be lost, so ask first
  if (dirty.value && !(await discardConfirm(t('template.discardMessage')))) return
  duplicating.value = true
  try {
    const copy = await proxyTemplatesApi.duplicate(Number(props.id))
    toast.add({ severity: 'success', summary: t('common.duplicate'), life: 3000 })
    emit('changed')
    emit('open', Number(copy.id), false)
  } catch {
    toast.add({ severity: 'error', summary: t('template.duplicateFailed'), life: 5000 })
  } finally {
    duplicating.value = false
  }
}

function buildPatch(): Partial<ProxyTemplate> {
  syncNameFromDescription()
  if (isBuiltin.value) {
    return buildBuiltinContentPatch(form, editorContent.value)
  }
  ensureSlugBeforeSave()
  return {
    slug: form.slug,
    core: form.core,
    category: form.category,
    name: form.name,
    description: form.description,
    content: form.content,
  }
}

/** Saves; true when it worked. */
async function save(): Promise<boolean> {
  if (saving.value || !loaded.value) return false
  saving.value = true
  try {
    const patch = buildPatch()
    if (isNew.value) {
      const created = await proxyTemplatesApi.create(patch as ProxyTemplate)
      toast.add({ severity: 'success', summary: t('common.saved'), life: 3000 })
      markClean()
      emit('changed')
      emit('open', Number(created.id), true)
    } else {
      const updated = await proxyTemplatesApi.update(Number(props.id), patch)
      Object.assign(form, updated)
      if (!form.builtin_content && updated.builtin_content) {
        form.builtin_content = updated.builtin_content
      }
      markClean()
      toast.add({ severity: 'success', summary: t('common.saved'), life: 3000 })
      emit('changed')
    }
    return true
  } catch (err: unknown) {
    const status = (err as { response?: { status?: number } })?.response?.status
    if (status === 409) {
      toast.add({ severity: 'error', summary: t('template.slugDuplicate'), life: 5000 })
    } else {
      toast.add({ severity: 'error', summary: t('template.saveFailed'), life: 5000 })
    }
    return false
  } finally {
    saving.value = false
  }
}

watch(() => form.description, () => syncSlugFromDescription())

watch(
  () => props.id,
  () => {
    void load()
  },
  { immediate: true },
)

defineExpose({ form, isNew, isBuiltin, saving, duplicating, loaded, dirty, save, duplicate })
</script>

<style scoped>
.tef {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  min-height: 0;
}
.tef-notice {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.7rem 0.9rem;
  border-radius: 14px;
  font-size: 0.85rem;
  color: color-mix(in srgb, var(--p-primary-color) 80%, var(--p-text-color));
  background: color-mix(in srgb, var(--p-primary-color) 9%, transparent);
}
.tef-notice__icon {
  flex: none;
  display: grid;
  place-items: center;
  width: 1.6rem;
  height: 1.6rem;
  border-radius: 8px;
  font-size: 0.8rem;
  color: #fff;
  background: var(--p-primary-color);
}
.tef-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(17rem, 21rem);
  gap: 1rem;
  align-items: start;
  min-height: 0;
}
.tef-label {
  margin: 0 0 0.45rem;
  padding-inline: 0.35rem;
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.02em;
  text-transform: uppercase;
  color: var(--p-text-muted-color);
}
.tef-card {
  border-radius: 16px;
  background: var(--p-content-background);
  border: 1px solid color-mix(in srgb, var(--p-content-border-color) 75%, transparent);
  box-shadow:
    0 1px 2px rgb(0 0 0 / 3%),
    0 8px 24px -16px rgb(0 0 0 / 16%);
}
.tef-card--editor {
  padding: 0.6rem;
  min-width: 0;
}
.tef-aside {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  min-width: 0;
}
.tef-fields {
  display: flex;
  flex-direction: column;
}
.tef-field {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  padding: 0.7rem 0.85rem;
}
.tef-field + .tef-field {
  border-top: 1px solid color-mix(in srgb, var(--p-content-border-color) 70%, transparent);
}
.tef-field__label {
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
}
.tef-field__hint {
  font-size: 0.72rem;
  color: var(--p-text-muted-color);
}
.tef-field.is-locked {
  opacity: 0.75;
}
.tef-slug-prefix {
  font-family: ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.78rem;
  white-space: nowrap;
}
.tef-card--side {
  margin-top: 0.75rem;
  padding: 0.6rem;
  min-width: 0;
}
/*
 * The content as plain text until the code editor is built, set like it (Monaco's font, 19 px lines, its 52 px
 * line-number gutter, wrapped lines, the toolbar's room above): the swap does not change the page's height.
 */
.tef-pre-wrap {
  display: flex;
  flex-direction: column;
}
.tef-pre-bar {
  flex: none;
  height: 34px;
  margin-bottom: 4.6px;
}
.tef-pre {
  margin: 0;
  padding: 0 14px 0 52px;
  font-family: 'Droid Sans Mono', 'monospace', monospace;
  font-size: 14px;
  line-height: 19px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  color: var(--p-text-color);
  text-align: left;
}
.tef-editor-in {
  animation: tef-in 0.25s ease;
}

/* ---------- the placeholder while loading ---------- */
.tef-skel {
  display: block;
  border-radius: 6px;
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 25%,
    color-mix(in srgb, var(--p-text-color) 11%, transparent) 50%,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 75%
  );
  background-size: 300% 100%;
  animation: tef-shimmer 1.4s ease-in-out infinite;
}
.tef-skel--label {
  width: 5rem;
  height: 0.7rem;
  margin: 0.15rem 0.35rem 0.6rem;
}
.tef-skel-editor {
  display: flex;
  flex-direction: column;
  gap: 0.7rem;
  padding: 1rem;
  min-height: 18rem;
}
.tef--fill .tef-skel-editor {
  min-height: max(18rem, calc(100cqh - 6rem));
}
.tef-skel--line {
  height: 0.75rem;
}
.tef-skel--small {
  width: 35%;
  height: 0.65rem;
}
.tef-skel--input {
  width: 100%;
  height: 2.3rem;
  border-radius: 10px;
}
@keyframes tef-shimmer {
  from {
    background-position: 100% 0;
  }
  to {
    background-position: 0 0;
  }
}
/* the real content fades in over the placeholder's place */
.tef-grid--ready {
  animation: tef-in 0.28s cubic-bezier(0.2, 0.8, 0.2, 1);
}
@keyframes tef-in {
  from {
    opacity: 0;
  }
}
@media (prefers-reduced-motion: reduce) {
  .tef-skel,
  .tef-grid--ready,
  .tef-editor-in {
    animation: none;
  }
}

/* the sheet: the content column takes the height it is given */
.tef--fill .tef-grid {
  align-items: stretch;
}

/* narrower windows and phones: one column, the details first */
@media (max-width: 1023px) {
  .tef-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .tef-aside {
    order: -1;
  }
}
</style>

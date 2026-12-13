<template>
  <div class="json5-editor">
    <div v-if="loadState !== 'ready'" class="monaco-loading" :class="{ 'monaco-loading--error': loadState === 'error' }">
      <template v-if="loadState === 'error'"><i class="pi pi-exclamation-triangle" /> {{ t('editor.loadFailed') }}</template>
      <template v-else><i class="pi pi-spin pi-spinner" /> {{ t('editor.loading') }}</template>
    </div>
    <div ref="container" dir="ltr" :style="{ minHeight: height ?? '320px', width: '100%' }" />
    <p v-if="localError" class="text-red-500 text-sm mt-1 mb-0">{{ localError }}</p>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Monaco } from '@/shared/monaco/monaco'
import { JINJA_JSON_LANGUAGE, ensureMonaco } from '@/shared/monaco/setup'
import { fitEditorToContent } from '@/shared/monaco/fitContent'
import { validateJinjaJson } from '@/shared/utils/jinja-json'

const props = defineProps<{
  modelValue: string
  height?: string
  readOnly?: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string]
  focus: []
}>()

const { t } = useI18n()
const container = ref<HTMLElement | null>(null)
const localError = ref<string | null>(null)
/** Monaco loads on first use (see shared/monaco/monaco.ts). */
const loadState = ref<'loading' | 'ready' | 'error'>('loading')
let editor: Monaco.editor.IStandaloneCodeEditor | null = null
let monacoApi: typeof Monaco | null = null
let unmounted = false
let stopFitting: (() => void) | null = null
let themeObserver: MutationObserver | null = null

function syncEditorTheme() {
  const theme = editorTheme()
  monacoApi?.editor.setTheme(theme)
}

function editorTheme(): string {
  return document.documentElement.classList.contains('app-dark') ? 'vs-dark' : 'vs'
}

function validateLocal(text: string) {
  localError.value = validateJinjaJson(text)
}

function insertText(text: string) {
  if (!editor || !text) return
  const selection = editor.getSelection()
  if (!selection) return
  editor.executeEdits('insert', [{ range: selection, text, forceMoveMarkers: true }])
  editor.focus()
}

defineExpose({ insertText })

onMounted(async () => {
  // Validate right away: the text is known before the editor finishes loading.
  validateLocal(props.modelValue ?? '')
  let monaco: typeof Monaco
  try {
    monaco = await ensureMonaco()
    monacoApi = monaco
  } catch (err) {
    console.error(err)
    loadState.value = 'error'
    return
  }
  if (unmounted || !container.value) return
  loadState.value = 'ready'
  editor = monaco.editor.create(container.value, {
    value: props.modelValue ?? '',
    language: JINJA_JSON_LANGUAGE,
    theme: editorTheme(),
    readOnly: Boolean(props.readOnly),
    domReadOnly: Boolean(props.readOnly),
    minimap: { enabled: false },
    automaticLayout: true,
    scrollBeyondLastLine: false,
    // the editor grows to its whole text (fitEditorToContent): no GPU layer as tall as the text (on a phone that
    // layer, at 3x pixels, filled the GPU memory and made the page stutter while scrolling over the code)
    disableLayerHinting: true,
    wordWrap: 'on',
    lineNumbers: 'on',
    glyphMargin: false,
    folding: false,
    renderLineHighlight: 'none',
    overviewRulerLanes: 0,
    hideCursorInOverviewRuler: true,
    scrollbar: { vertical: 'auto', horizontal: 'auto', alwaysConsumeMouseWheel: false },
  })
  stopFitting = fitEditorToContent(editor, container.value)
  editor.onDidChangeModelContent(() => {
    const v = editor!.getValue()
    emit('update:modelValue', v)
    validateLocal(v)
  })
  editor.onDidFocusEditorWidget(() => {
    emit('focus')
  })
  themeObserver = new MutationObserver(() => syncEditorTheme())
  themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] })
})

watch(
  () => props.readOnly,
  (readOnly) => {
    editor?.updateOptions({ readOnly: Boolean(readOnly), domReadOnly: Boolean(readOnly) })
  },
)

watch(
  () => props.modelValue,
  (v) => {
    if (editor && v !== editor.getValue()) {
      editor.setValue(v ?? '')
      validateLocal(v ?? '')
    }
  },
)

onBeforeUnmount(() => {
  unmounted = true
  themeObserver?.disconnect()
  themeObserver = null
  stopFitting?.()
  editor?.dispose()
  monacoApi = null
})
</script>

<style scoped>
.json5-editor {
  overflow: hidden;
}
.monaco-loading {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 0.75rem;
  font-size: 0.85rem;
  color: var(--p-text-muted-color);
}
.monaco-loading--error {
  color: var(--p-red-500, #ef4444);
}
</style>


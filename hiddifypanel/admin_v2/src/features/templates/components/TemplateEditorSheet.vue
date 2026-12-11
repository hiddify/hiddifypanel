<template>
  <Teleport to="body">
    <Transition name="tes" appear @after-enter="entered = true" @after-leave="emit('closed')">
      <!-- data-no-menu-swipe: a swipe on the sheet or its backdrop never opens the menu behind it -->
      <div v-if="open" class="tes-root" :class="{ 'is-phone': phone }" data-no-menu-swipe data-own-edges>
        <div class="tes-backdrop" aria-hidden="true" @click="requestClose" />
        <section
          ref="panel"
          class="tes-panel"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="titleId"
          tabindex="-1"
        >
          <span v-if="phone" class="tes-grabber" aria-hidden="true" />
          <!-- the title bar, like an iOS navigation bar -->
          <header class="tes-bar">
            <button type="button" class="tes-bar__close" :aria-label="t('template.close')" @click="requestClose">
              <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false">
                <path d="M7 7l10 10M17 7 7 17" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" />
              </svg>
            </button>
            <div class="tes-bar__titles">
              <h2 :id="titleId" class="tes-bar__title">{{ title }}</h2>
              <div class="tes-bar__meta">
                <span v-if="editor?.form.core" class="tes-chip" :style="{ '--tes-chip': protoColor(editor.form.core) }">{{ coreName(editor.form.core) }}</span>
                <span v-if="editor?.form.category" class="tes-chip" :style="{ '--tes-chip': templateCategoryColor(editor.form.category) }">{{ categoryLabel(editor.form.category) }}</span>
                <SysBadge v-if="editor?.isBuiltin" :customized="editor?.form.builtin_override" icon-only class="tes-sys" />
                <Transition name="tes-fade">
                  <span v-if="editor?.dirty" class="tes-unsaved">{{ t('template.unsaved') }}</span>
                </Transition>
              </div>
            </div>
            <div class="tes-bar__actions">
              <button
                v-if="editor?.isBuiltin"
                type="button"
                class="tes-btn"
                :disabled="editor?.duplicating"
                :title="t('common.duplicate')"
                @click="editor?.duplicate()"
              >
                <i class="pi pi-copy" aria-hidden="true" />
                <span class="tes-btn__label">{{ t('common.duplicate') }}</span>
              </button>
              <button
                type="button"
                class="tes-btn tes-btn--primary"
                :disabled="editor?.saving || !editor?.loaded"
                :title="`${t('common.save')} (${saveKey})`"
                @click="editor?.save()"
              >
                <i class="pi" :class="editor?.saving ? 'pi-spin pi-spinner' : 'pi-check'" aria-hidden="true" />
                <span class="tes-btn__label">{{ t('common.save') }}</span>
              </button>
            </div>
          </header>

          <div ref="body" class="tes-body">
            <TemplateEditorForm ref="editor" :id="id" fill :editor-ready="entered" @open="(n: number, replace: boolean) => emit('open', n, replace)" @changed="emit('changed')" />
          </div>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { coreName, templateCategoryName } from '@/shared/utils/protocols'
import { protoColor, templateCategoryColor } from '@/shared/utils/proto-color'
import { useConfirm } from 'primevue/useconfirm'
import SysBadge from '@/shared/components/SysBadge.vue'
import TemplateEditorForm from './TemplateEditorForm.vue'
import { onBackStep } from '@/core/layout/sakai/composables/useBackOpensMenu'

/**
 * A template opened from the Templates list, in a sheet over it (the list stays where it was):
 * a large window on a desktop, a sheet rising from the bottom on a phone. Esc or the close button closes it (asking
 * first when there are unsaved changes), Ctrl/⌘+S saves, the keyboard stays inside while it is open.
 */
const props = defineProps<{ id: string; open: boolean }>()
const emit = defineEmits<{
  /** The user asked to close (and confirmed when needed). */
  close: []
  /** The closing animation ended. */
  closed: []
  open: [id: number, replace: boolean]
  changed: []
}>()
const { t, te } = useI18n()
const confirm = useConfirm()

const editor = ref<InstanceType<typeof TemplateEditorForm> | null>(null)
/** The opening glide ended: the heavy code editor may be built now (see TemplateEditorForm's editorReady). */
const entered = ref(false)
const panel = ref<HTMLElement | null>(null)
const body = ref<HTMLElement | null>(null)
const titleId = `tes-title-${Math.random().toString(36).slice(2, 8)}`
const saveKey = /Mac|iPhone|iPad/.test(navigator.platform) ? '⌘S' : 'Ctrl+S'

const phone = ref(window.matchMedia('(max-width: 767px)').matches)
const phoneQuery = window.matchMedia('(max-width: 767px)')
const onPhoneChange = () => (phone.value = phoneQuery.matches)

const title = computed(() => {
  if (!editor.value || editor.value.isNew) return t('template.new')
  return editor.value.form.description || editor.value.form.slug || t('template.editTitle')
})
function categoryLabel(c: string) {
  const key = `template.categories.${c}`
  return te(key) || te(key, 'en') ? t(key) : templateCategoryName(c)
}

/** True when the changes may go: nothing unsaved, or the user chose Discard (Keep Editing, Esc or a tap outside: no). */
function askDiscard(): Promise<boolean> {
  if (!editor.value?.dirty) return Promise.resolve(true)
  return new Promise((resolve) => {
    let answered = false
    const answer = (ok: boolean) => {
      if (answered) return
      answered = true
      resolve(ok)
    }
    confirm.require({
      header: t('template.discardTitle'),
      message: t('template.discardMessage'),
      icon: 'pi pi-exclamation-triangle',
      defaultFocus: 'reject',
      rejectProps: { label: t('template.keepEditing'), severity: 'secondary', outlined: true },
      acceptProps: { label: t('template.discard'), severity: 'danger' },
      accept: () => answer(true),
      reject: () => answer(false),
      onHide: () => answer(false),
    })
  })
}
/** Closes, asking first when there are unsaved changes. */
async function requestClose() {
  if (await askDiscard()) emit('close')
}
defineExpose({ askDiscard, isDirty: () => Boolean(editor.value?.dirty) })

/*
 * --- the keyboard: Esc, Ctrl/⌘+S, Tab kept inside ---
 * Listened to on the whole document while the sheet is open: the focused field can vanish (another template loads
 * into the sheet after a duplicate or a first save), and the keys must still work then.
 */
function focusables(): HTMLElement[] {
  return [...(panel.value?.querySelectorAll<HTMLElement>('a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"]), [contenteditable="true"]') ?? [])].filter(
    (el) => el.getClientRects().length,
  )
}
function onKey(event: KeyboardEvent) {
  if (!props.open) return
  // the focus fell out of the sheet (its field went away): back to the sheet first
  if (panel.value && !panel.value.contains(document.activeElement) && !document.activeElement?.closest('.p-confirmdialog, .p-select-overlay, .p-dialog, .p-toast')) {
    panel.value.focus({ preventScroll: true })
  }
  // a PrimeVue overlay (a Select's list, the confirm dialog) handles its own Esc
  // an Esc the code editor used (closing its suggestions, its find box) is not for the sheet
  if (event.key === 'Escape' && !event.defaultPrevented && !document.querySelector('.p-select-overlay, .p-confirmdialog, .p-dialog-mask')) {
    event.preventDefault()
    // this Esc must not reach the confirm dialog it may open (it would close it at once)
    event.stopImmediatePropagation()
    setTimeout(requestClose)
  } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
    event.preventDefault()
    void editor.value?.save()
  } else if (event.key === 'Tab') {
    const list = focusables()
    if (!list.length) return
    const first = list[0]
    const last = list[list.length - 1]
    if (event.shiftKey && (document.activeElement === first || document.activeElement === panel.value)) {
      event.preventDefault()
      last.focus()
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault()
      first.focus()
    }
  }
}

/* --- while open: the page behind does not scroll; focus goes in, and back where it was on close --- */
let lastFocus: HTMLElement | null = null
let lockedOverflow: string | null = null
function lockPage(lock: boolean) {
  const root = document.documentElement
  if (lock && lockedOverflow === null) {
    lockedOverflow = root.style.overflow
    root.style.overflow = 'hidden'
  } else if (!lock && lockedOverflow !== null) {
    root.style.overflow = lockedOverflow
    lockedOverflow = null
  }
}
/*
 * The installed app on a phone: its "back" (gesture or button) opens the menu on every page. While the sheet is open,
 * back closes the sheet instead (asking first when there are unsaved changes), and the menu's edge tab hides.
 */
let releaseBack: (() => void) | null = null
function holdBack(isOpen: boolean) {
  releaseBack?.()
  releaseBack = isOpen
    ? onBackStep(() => {
        // a dialog opened over the sheet (a template preview, a confirm) closes first, like its own Esc
        if (document.querySelector('.p-dialog-mask')) {
          document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', bubbles: true }))
          return true
        }
        void requestClose()
        return true
      })
    : null
  document.documentElement.classList.toggle('tes-sheet-open', isOpen)
}
watch(
  () => props.open,
  async (isOpen) => {
    lockPage(isOpen)
    holdBack(isOpen)
    if (!isOpen) entered.value = false
    else if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) entered.value = true
    if (isOpen) {
      lastFocus = document.activeElement as HTMLElement | null
      await nextTick()
      panel.value?.focus({ preventScroll: true })
    } else {
      lastFocus?.focus?.({ preventScroll: true })
    }
  },
  { immediate: true },
)
// another template in the same sheet: back to its top
watch(
  () => props.id,
  () => body.value?.scrollTo({ top: 0 }),
)
onMounted(() => {
  document.addEventListener('keydown', onKey)
  phoneQuery.addEventListener('change', onPhoneChange)
})
onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKey)
  phoneQuery.removeEventListener('change', onPhoneChange)
  lockPage(false)
  holdBack(false)
})
</script>

<style scoped>
.tes-root {
  --tes-ease: cubic-bezier(0.32, 0.72, 0, 1);
  position: fixed;
  inset: 0;
  z-index: 999;
  display: grid;
  place-items: center;
  padding: max(2.5vh, 1rem) max(2vw, 1rem);
}
.tes-backdrop {
  position: absolute;
  inset: 0;
  background: rgb(0 0 0 / 32%);
  -webkit-backdrop-filter: blur(6px) saturate(140%);
  backdrop-filter: blur(6px) saturate(140%);
}
.app-dark .tes-backdrop {
  background: rgb(0 0 0 / 55%);
}

/* desktop: a large window */
.tes-panel {
  position: relative;
  display: flex;
  flex-direction: column;
  width: min(1280px, 100%);
  height: min(92vh, 1100px);
  overflow: hidden;
  border-radius: 24px;
  background: color-mix(in srgb, var(--p-content-background) 88%, var(--surface-ground, #f2f2f7));
  border: 1px solid color-mix(in srgb, var(--p-content-border-color) 70%, transparent);
  box-shadow:
    0 2px 6px rgb(0 0 0 / 8%),
    0 30px 80px -20px rgb(0 0 0 / 40%);
  outline: none;
}

/* phones: a sheet from the bottom, with its grabber */
.tes-root.is-phone {
  place-items: end stretch;
  padding: 0;
  padding-top: calc(var(--safe-top, 0px) + 0.6rem);
}
/* phones: the sheet covers the screen, so blurring what is behind it only costs frames while scrolling */
.is-phone .tes-backdrop,
.is-phone .tes-bar {
  -webkit-backdrop-filter: none;
  backdrop-filter: none;
}
/* the default theme: a solid sheet in the cards' own colour; the title bar shows the sheet through it */
.is-phone .tes-panel {
  background: var(--p-content-background);
}
.is-phone .tes-bar {
  background: transparent;
}
/* the glass themes (Smart Caddy, Liquid Glass): frosted glass, one blur on the sheet itself (what is behind it does
   not move while the sheet scrolls), thick enough that the list behind only shows as soft colour */
html.theme-glass .is-phone .tes-panel {
  background: color-mix(in srgb, var(--lg-base) 74%, transparent);
  -webkit-backdrop-filter: blur(24px) saturate(170%);
  backdrop-filter: blur(24px) saturate(170%);
}
.is-phone .tes-panel {
  width: 100%;
  height: 100%;
  border-radius: 20px 20px 0 0;
  border-bottom: 0;
}
.tes-grabber {
  position: absolute;
  top: 6px;
  left: 50%;
  width: 2.3rem;
  height: 5px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--p-text-color) 25%, transparent);
  transform: translateX(-50%);
  z-index: 2;
}

/* the title bar */
.tes-bar {
  position: relative;
  z-index: 1;
  flex: none;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.85rem 1rem 0.8rem;
  background: color-mix(in srgb, var(--p-content-background) 80%, transparent);
  -webkit-backdrop-filter: saturate(180%) blur(20px);
  backdrop-filter: saturate(180%) blur(20px);
  border-bottom: 1px solid color-mix(in srgb, var(--p-content-border-color) 70%, transparent);
}
.is-phone .tes-bar {
  padding-top: 1.2rem;
}
.tes-bar__close {
  flex: none;
  display: grid;
  place-items: center;
  width: 2.1rem;
  height: 2.1rem;
  border: 0;
  border-radius: 50%;
  color: var(--p-text-muted-color);
  background: color-mix(in srgb, var(--p-text-color) 8%, transparent);
  cursor: pointer;
  transition:
    transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1),
    background-color 0.2s ease;
}
.tes-bar__close :deep(svg),
.tes-btn :deep(i) {
  pointer-events: none;
}
.tes-bar__close:hover {
  background: color-mix(in srgb, var(--p-text-color) 13%, transparent);
}
.tes-bar__close:active {
  transform: scale(0.9);
}
.tes-bar__close:focus-visible,
.tes-btn:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.tes-bar__titles {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}
.tes-bar__title {
  margin: 0;
  font-size: 1.1rem;
  font-weight: 700;
  letter-spacing: -0.015em;
  color: var(--p-text-color);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.tes-bar__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.3rem;
}
.tes-chip {
  --tes-chip: var(--p-primary-color);
  display: inline-flex;
  align-items: center;
  height: 1.3rem;
  padding-inline: 0.5rem;
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 600;
  white-space: nowrap;
  color: color-mix(in srgb, var(--tes-chip) 82%, var(--p-text-color));
  background: color-mix(in srgb, var(--tes-chip) 13%, transparent);
}
.tes-sys {
  font-size: 0.75rem;
}
.tes-unsaved {
  padding: 0.1rem 0.5rem;
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 600;
  color: #b25000;
  background: color-mix(in srgb, #ff9500 16%, transparent);
}
.app-dark .tes-unsaved {
  color: #ffb340;
}
.tes-bar__actions {
  flex: none;
  display: flex;
  align-items: center;
  gap: 0.45rem;
}
.tes-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  height: 2.2rem;
  padding-inline: 0.95rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-size: 0.88rem;
  font-weight: 600;
  white-space: nowrap;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
  cursor: pointer;
  transition:
    transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1),
    filter 0.2s ease;
}
.tes-btn:active {
  transform: scale(0.95);
}
.tes-btn:disabled {
  opacity: 0.55;
  cursor: progress;
}
.tes-btn--primary {
  color: var(--p-primary-contrast-color);
  background: var(--p-primary-color);
  box-shadow: 0 6px 16px -8px color-mix(in srgb, var(--p-primary-color) 80%, transparent);
}
.tes-btn--primary:hover {
  filter: brightness(1.06);
}
/* phones: round icon buttons */
.is-phone .tes-btn {
  width: 2.2rem;
  padding: 0;
  justify-content: center;
}
.is-phone .tes-btn__label {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}

.tes-body {
  /* a size container: the editor inside takes its height from it (100cqh), no script measuring it */
  container-type: size;
  flex: 1;
  min-height: 0;
  overflow: auto;
  overscroll-behavior: contain;
  padding: 1rem 1.1rem 1.4rem;
}
.is-phone .tes-body {
  padding: 0.85rem 0.75rem calc(1.2rem + env(safe-area-inset-bottom, 0px));
}

/* ---------- motion: the window rises and settles; the sheet slides up ---------- */
.tes-enter-active,
.tes-leave-active {
  transition: opacity 0.32s var(--tes-ease);
}
.tes-enter-active .tes-panel,
.tes-leave-active .tes-panel {
  transition:
    transform 0.45s var(--tes-ease),
    opacity 0.3s var(--tes-ease);
}
.tes-enter-active .tes-backdrop,
.tes-leave-active .tes-backdrop {
  transition: opacity 0.32s var(--tes-ease);
}
.tes-enter-from .tes-backdrop,
.tes-leave-to .tes-backdrop {
  opacity: 0;
}
.tes-enter-from .tes-panel,
.tes-leave-to .tes-panel {
  opacity: 0;
  transform: translateY(18px) scale(0.965);
}
.tes-enter-from.is-phone .tes-panel,
.tes-leave-to.is-phone .tes-panel {
  opacity: 1;
  transform: translateY(100%);
}
.tes-leave-active .tes-panel {
  transition-duration: 0.3s;
}
.tes-fade-enter-active,
.tes-fade-leave-active {
  transition: opacity 0.2s ease;
}
.tes-fade-enter-from,
.tes-fade-leave-to {
  opacity: 0;
}

@media (prefers-reduced-motion: reduce) {
  .tes-enter-active,
  .tes-leave-active,
  .tes-enter-active .tes-panel,
  .tes-leave-active .tes-panel,
  .tes-enter-active .tes-backdrop,
  .tes-leave-active .tes-backdrop,
  .tes-bar__close,
  .tes-btn {
    transition: none;
  }
}
</style>

<style>
/* the mobile menu's edge tab sits above everything: hidden while a template sheet is open */
html.tes-sheet-open .menu-tab {
  visibility: hidden;
}
</style>

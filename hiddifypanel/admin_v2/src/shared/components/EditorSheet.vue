<template>
  <Teleport to="body">
    <Transition name="es" appear @after-enter="entered = true" @after-leave="emit('closed')">
      <!-- data-no-menu-swipe: a swipe on the sheet or its backdrop never opens the menu behind it -->
      <div v-if="open" class="es-root" :class="{ 'is-phone': phone }" data-no-menu-swipe data-own-edges>
        <div class="es-backdrop" aria-hidden="true" @click="requestClose" />
        <section
          ref="panel"
          class="es-panel"
          :class="{ 'es-glass': phone }"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="titleId"
          tabindex="-1"
        >
          <span v-if="phone" class="es-grabber" aria-hidden="true" />
          <!-- the title bar, like an iOS navigation bar -->
          <header class="es-bar">
            <button type="button" class="es-bar__close" :aria-label="t('common.close')" @click="requestClose">
              <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false">
                <path d="M7 7l10 10M17 7 7 17" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" />
              </svg>
            </button>
            <div class="es-bar__titles">
              <h2 :id="titleId" class="es-bar__title">{{ title }}</h2>
              <div class="es-bar__meta">
                <slot name="meta" />
                <Transition name="es-fade">
                  <span v-if="dirty" class="es-unsaved">{{ t('editorSheet.unsaved') }}</span>
                </Transition>
              </div>
            </div>
            <div class="es-bar__actions">
              <slot name="actions" :phone="phone" />
              <button
                type="button"
                class="es-btn es-btn--primary"
                :disabled="saving || !canSave"
                :title="`${t('common.save')} (${saveKey})`"
                @click="emit('save')"
              >
                <i class="pi" :class="saving ? 'pi-spin pi-spinner' : 'pi-check'" aria-hidden="true" />
                <span class="es-btn__label">{{ t('common.save') }}</span>
              </button>
            </div>
          </header>

          <div ref="body" class="es-body">
            <slot :entered="entered" :phone="phone" />
          </div>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<script lang="ts">
/*
 * Shared by every sheet (module scope, not per instance): the browser's own focus(), taken before any sheet replaces
 * it, and how many open sheets hold the replacement. A sheet set up while another is open must not take the
 * replacement for the original (it would put it back for good on close).
 */
const nativeFocus = HTMLElement.prototype.focus
let focusHolds = 0
function focusWithoutScroll(this: HTMLElement, options?: FocusOptions) {
  nativeFocus.call(this, { ...options, preventScroll: true })
}
</script>

<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useDiscardConfirm } from '@/shared/composables/useDiscardConfirm'
import { onBackStep } from '@/core/layout/sakai/composables/useBackOpensMenu'

/**
 * An editor opened from a list, in a sheet over it (the list stays where it was): a large window on a desktop, a
 * sheet rising from the bottom on a phone. The shell only: the title bar (close, title, the slots "meta" and
 * "actions", Save) and the body (default slot). Esc, the close button and Back close it (asking first when `dirty`),
 * Ctrl/⌘+S emits save, the keyboard stays inside while it is open. Used by the Templates and Base Configs lists.
 */
const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    /** Unsaved changes: closing asks first. */
    dirty?: boolean
    /** The question's text when closing with unsaved changes. */
    discardMessage: string
    saving?: boolean
    /** False while the editor is still loading. */
    canSave?: boolean
    /** Another record shown in the same sheet: the body scrolls back to its top. */
    resetKey?: string | number
  }>(),
  { dirty: false, saving: false, canSave: true, resetKey: undefined },
)
const emit = defineEmits<{
  /** The user asked to close (and confirmed when needed). */
  close: []
  /** The closing animation ended. */
  closed: []
  /** The Save button or Ctrl/⌘+S. */
  save: []
}>()
const { t } = useI18n()
const discardConfirm = useDiscardConfirm()

/** The opening glide ended: a heavy code editor may be built now (the default slot gets it as `entered`). */
const entered = ref(false)
const panel = ref<HTMLElement | null>(null)
const body = ref<HTMLElement | null>(null)
const titleId = `es-title-${Math.random().toString(36).slice(2, 8)}`
const saveKey = /Mac|iPhone|iPad/.test(navigator.platform) ? '⌘S' : 'Ctrl+S'

const phoneQuery = window.matchMedia('(max-width: 767px)')
const phone = ref(phoneQuery.matches)
const onPhoneChange = () => (phone.value = phoneQuery.matches)

/** True when the changes may go: nothing unsaved, or the user chose Discard (Keep Editing, Esc or a tap outside: no). */
function askDiscard(): Promise<boolean> {
  return props.dirty ? discardConfirm(props.discardMessage) : Promise.resolve(true)
}
/** Closes, asking first when there are unsaved changes. */
async function requestClose() {
  if (await askDiscard()) emit('close')
}
defineExpose({ askDiscard, isDirty: () => props.dirty })

/*
 * --- the keyboard: Esc, Ctrl/⌘+S, Tab kept inside ---
 * Listened to on the whole document while the sheet is open: the focused field can vanish (another record loads
 * into the sheet after a duplicate or a first save), and the keys must still work then.
 */
const OVERLAYS = '.p-select-overlay, .p-confirmdialog, .p-dialog-mask, .p-menu-overlay, .p-popover'
/** What opens from the sheet onto the page's body and takes the focus there (a multi-select's filter or its own field) */
const FOCUS_OUTSIDE_OK =
  '.p-confirmdialog, .p-dialog, .p-toast, .p-menu-overlay, .p-popover, .p-select-overlay, .p-multiselect-overlay, .p-autocomplete-overlay, .p-treeselect-overlay, .p-cascadeselect-overlay, .p-datepicker-panel'
function focusables(): HTMLElement[] {
  return [...(panel.value?.querySelectorAll<HTMLElement>('a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"]), [contenteditable="true"]') ?? [])].filter(
    (el) => el.getClientRects().length,
  )
}
function onKey(event: KeyboardEvent) {
  if (!props.open) return
  // the focus fell out of the sheet (its field went away): back to the sheet first
  if (panel.value && !panel.value.contains(document.activeElement) && !document.activeElement?.closest(FOCUS_OUTSIDE_OK)) {
    panel.value.focus({ preventScroll: true })
  }
  // a PrimeVue overlay (a Select's list, a menu, the confirm dialog) handles its own Esc
  // an Esc the code editor used (closing its suggestions, its find box) is not for the sheet
  if (event.key === 'Escape' && !event.defaultPrevented && !document.querySelector(OVERLAYS)) {
    event.preventDefault()
    // this Esc must not reach the confirm dialog it may open (it would close it at once)
    event.stopImmediatePropagation()
    setTimeout(requestClose)
  } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
    event.preventDefault()
    if (!props.saving && props.canSave) emit('save')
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
/*
 * Safari on an iPhone ignores overflow: hidden when a field is focused from code (a select focuses its hidden input
 * on a tap, and again when its list closes): it scrolls the page behind to "show" the field, and the whole sheet
 * jumps down for a moment. While open, focus from code does not scroll, and a scroll of the page behind is undone.
 */
let lockedScroll: [number, number] | null = null
/** A field the user types into: Safari may move the page so it stays above the keyboard. */
function typingField(el: Element | null): boolean {
  if (!(el instanceof HTMLElement) || el.closest('.p-hidden-accessible')) return false
  if (el.isContentEditable || el instanceof HTMLTextAreaElement) return true
  return el instanceof HTMLInputElement && !['checkbox', 'radio', 'button', 'submit', 'range', 'color', 'file'].includes(el.type) && !el.readOnly
}
function holdScroll() {
  if (typingField(document.activeElement)) return
  if (lockedScroll && (window.scrollX !== lockedScroll[0] || window.scrollY !== lockedScroll[1])) window.scrollTo(lockedScroll[0], lockedScroll[1])
}
function lockPage(lock: boolean) {
  const root = document.documentElement
  if (lock && lockedOverflow === null) {
    lockedOverflow = root.style.overflow
    root.style.overflow = 'hidden'
    lockedScroll = [window.scrollX, window.scrollY]
    window.addEventListener('scroll', holdScroll, { passive: true })
    if (focusHolds++ === 0) HTMLElement.prototype.focus = focusWithoutScroll
  } else if (!lock && lockedOverflow !== null) {
    if (--focusHolds === 0) HTMLElement.prototype.focus = nativeFocus
    window.removeEventListener('scroll', holdScroll)
    lockedScroll = null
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
        // a dialog opened over the sheet (a preview, a confirm) closes first, like its own Esc
        if (document.querySelector('.p-dialog-mask')) {
          document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', bubbles: true }))
          return true
        }
        void requestClose()
        return true
      })
    : null
  document.documentElement.classList.toggle('editor-sheet-open', isOpen)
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
watch(
  () => props.resetKey,
  () => body.value?.scrollTo({ top: 0 }),
)

/*
 * The lists of the sheet's selects (Select, MultiSelect…) open against their field, fixed to the screen. PrimeVue puts
 * them on the page's body at the field's place plus the page's scroll; with the page behind locked and the sheet
 * scrolling on its own, Safari on an iPhone reported that scroll late or off and the list opened far from its field
 * (the first time). Here the list is placed from the field's place on the screen only: under it when it fits, else
 * right above it.
 */
const OVERLAYS_OF_FIELDS = '.p-select-overlay, .p-multiselect-overlay, .p-autocomplete-overlay, .p-treeselect-overlay, .p-cascadeselect-overlay'
const FIELDS = '.p-select, .p-multiselect, .p-autocomplete, .p-treeselect, .p-cascadeselect'
let overlayObserver: MutationObserver | null = null
/** One watcher per list that is open: PrimeVue placing it again (its style) is followed by pinning it again */
let listObserver: MutationObserver | null = null
let sizeObserver: ResizeObserver | null = null
const pinned = new WeakMap<HTMLElement, string>()
function pinOverlay(list: HTMLElement) {
  if (!list.isConnected) return
  // the open field's own expanded element: other expanded things (a client config card's header) come first in the sheet
  const field = [...(panel.value?.querySelectorAll<HTMLElement>('[aria-expanded="true"]') ?? [])]
    .map((el) => el.closest<HTMLElement>(FIELDS))
    .find((el): el is HTMLElement => Boolean(el))
  if (!field) return
  const r = field.getBoundingClientRect()
  const h = list.offsetHeight
  const vh = window.innerHeight
  const below = vh - r.bottom
  const top = below >= h + 8 || below >= r.top ? r.bottom + 2 : Math.max(8, r.top - h - 2)
  const left = Math.min(Math.max(8, r.left), Math.max(8, window.innerWidth - list.offsetWidth - 8))
  // Safari on an iPhone may not place a fixed list against the screen (a containing layer, a shifted viewport): a
  // probe at the screen's corner, beside the list, shows how far off "fixed" lands (the list itself is mid-animation)
  const probe = document.createElement('div')
  probe.style.cssText = 'position:fixed;top:0;left:0;width:0;height:0;visibility:hidden;pointer-events:none'
  list.parentElement?.appendChild(probe)
  const origin = probe.getBoundingClientRect()
  probe.remove()
  const y = Math.round(top - origin.top)
  const x = Math.round(left - origin.left)
  const place = `${y}:${x}:${Math.round(r.width)}`
  if (pinned.get(list) === place && list.style.position === 'fixed') return
  pinned.set(list, place)
  list.style.position = 'fixed'
  list.style.top = `${y}px`
  list.style.left = `${x}px`
  list.style.minWidth = `${r.width}px`
}
function watchOverlays(on: boolean) {
  overlayObserver?.disconnect()
  listObserver?.disconnect()
  sizeObserver?.disconnect()
  overlayObserver = listObserver = sizeObserver = null
  if (!on) return
  sizeObserver = new ResizeObserver((entries) => {
    for (const e of entries) if (e.target instanceof HTMLElement && e.target.isConnected) pinOverlay(e.target)
  })
  listObserver = new MutationObserver((records) => {
    for (const rec of records) if (rec.target instanceof HTMLElement) requestAnimationFrame(() => pinOverlay(rec.target as HTMLElement))
  })
  // only the body's own children: the lists are appended there
  overlayObserver = new MutationObserver((records) => {
    for (const rec of records) {
      for (const n of rec.addedNodes) {
        if (!(n instanceof HTMLElement)) continue
        const list = n.matches(OVERLAYS_OF_FIELDS) ? n : n.querySelector<HTMLElement>(OVERLAYS_OF_FIELDS)
        if (!list) continue
        listObserver?.observe(list, { attributes: true, attributeFilter: ['style'] })
        // the list grows after its first frame (options, the filter): place it again against its field
        sizeObserver?.observe(list)
        requestAnimationFrame(() => pinOverlay(list))
      }
    }
  })
  overlayObserver.observe(document.body, { childList: true })
}
watch(
  () => props.open,
  (isOpen) => watchOverlays(isOpen),
  { immediate: true },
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
  watchOverlays(false)
})
</script>

<style scoped>
.es-root {
  --es-ease: cubic-bezier(0.32, 0.72, 0, 1);
  position: fixed;
  inset: 0;
  z-index: 999;
  display: grid;
  place-items: center;
  padding: max(2.5vh, 1rem) max(2vw, 1rem);
}
.es-backdrop {
  position: absolute;
  inset: 0;
  background: rgb(0 0 0 / 32%);
  -webkit-backdrop-filter: blur(6px) saturate(140%);
  backdrop-filter: blur(6px) saturate(140%);
}
.app-dark .es-backdrop {
  background: rgb(0 0 0 / 55%);
}

/* desktop: a large window */
.es-panel {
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
.es-root.is-phone {
  place-items: end stretch;
  padding: 0;
  padding-top: calc(var(--safe-top, 0px) + 0.6rem);
}
/* phones: the sheet covers the screen, so blurring what is behind it only costs frames while scrolling */
.is-phone .es-backdrop,
.is-phone .es-bar {
  -webkit-backdrop-filter: none;
  backdrop-filter: none;
}
/* the default theme: a solid sheet in the cards' own colour; the title bar shows the sheet through it */
.is-phone .es-panel {
  background: var(--p-content-background);
}
.is-phone .es-bar {
  background: transparent;
}
/* the glass themes (Smart Caddy, Liquid Glass): frosted glass on phones, one blur on the sheet itself (what is behind
   it does not move while the sheet scrolls): the shared class es-glass (assets/sakai/layout/_utils.scss) */
.is-phone .es-panel {
  width: 100%;
  height: 100%;
  border-radius: 20px 20px 0 0;
  border-bottom: 0;
}
.es-grabber {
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
.es-bar {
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
.is-phone .es-bar {
  padding-top: 1.2rem;
}
.es-bar__close {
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
.es-bar__close :deep(svg) {
  pointer-events: none;
}
.es-bar__close:hover {
  background: color-mix(in srgb, var(--p-text-color) 13%, transparent);
}
.es-bar__close:active {
  transform: scale(0.9);
}
.es-bar__close:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.es-bar__titles {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}
.es-bar__title {
  margin: 0;
  font-size: 1.1rem;
  font-weight: 700;
  letter-spacing: -0.015em;
  color: var(--p-text-color);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.es-bar__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.3rem;
}

.es-body {
  /* a size container: the editor inside takes its height from it (100cqh), no script measuring it */
  container-type: size;
  flex: 1;
  min-height: 0;
  overflow: auto;
  overscroll-behavior: contain;
  padding: 1rem 1.1rem 1.4rem;
}
.is-phone .es-body {
  padding: 0.85rem 0.75rem calc(1.2rem + env(safe-area-inset-bottom, 0px));
}

/* ---------- motion: the window rises and settles; the sheet slides up ---------- */
.es-enter-active,
.es-leave-active {
  transition: opacity 0.32s var(--es-ease);
}
.es-enter-active .es-panel,
.es-leave-active .es-panel {
  transition:
    transform 0.45s var(--es-ease),
    opacity 0.3s var(--es-ease);
}
.es-enter-active .es-backdrop,
.es-leave-active .es-backdrop {
  transition: opacity 0.32s var(--es-ease);
}
.es-enter-from .es-backdrop,
.es-leave-to .es-backdrop {
  opacity: 0;
}
.es-enter-from .es-panel,
.es-leave-to .es-panel {
  opacity: 0;
  transform: translateY(18px) scale(0.965);
}
.es-enter-from.is-phone .es-panel,
.es-leave-to.is-phone .es-panel {
  opacity: 1;
  transform: translateY(100%);
}
.es-leave-active .es-panel {
  transition-duration: 0.3s;
}
.es-fade-enter-active,
.es-fade-leave-active {
  transition: opacity 0.2s ease;
}
.es-fade-enter-from,
.es-fade-leave-to {
  opacity: 0;
}

@media (prefers-reduced-motion: reduce) {
  .es-enter-active,
  .es-leave-active,
  .es-enter-active .es-panel,
  .es-leave-active .es-panel,
  .es-enter-active .es-backdrop,
  .es-leave-active .es-backdrop,
  .es-bar__close {
    transition: none;
  }
}
</style>

<style>
/* the mobile menu's edge tab sits above everything: hidden while an editor sheet is open */
html.editor-sheet-open .menu-tab {
  visibility: hidden;
}
/* the bar's parts given by each sheet (slots): plain class names, prefixed, so the slotted markup can use them */
.es-bar__actions {
  flex: none;
  display: flex;
  align-items: center;
  gap: 0.45rem;
}
.es-chip {
  --es-chip: var(--p-primary-color);
  display: inline-flex;
  align-items: center;
  height: 1.3rem;
  padding-inline: 0.5rem;
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 600;
  white-space: nowrap;
  color: color-mix(in srgb, var(--es-chip) 82%, var(--p-text-color));
  background: color-mix(in srgb, var(--es-chip) 13%, transparent);
}
.es-sys {
  font-size: 0.75rem;
}
.es-unsaved {
  padding: 0.1rem 0.5rem;
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 600;
  color: #b25000;
  background: color-mix(in srgb, #ff9500 16%, transparent);
}
.app-dark .es-unsaved {
  color: #ffb340;
}
.es-btn {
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
.es-btn i {
  pointer-events: none;
}
.es-btn:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.es-btn:active {
  transform: scale(0.95);
}
.es-btn:disabled {
  opacity: 0.55;
  cursor: progress;
}
.es-btn--primary {
  color: var(--p-primary-contrast-color);
  background: var(--p-primary-color);
  box-shadow: 0 6px 16px -8px color-mix(in srgb, var(--p-primary-color) 80%, transparent);
}
.es-btn--primary:hover {
  filter: brightness(1.06);
}
/* phones: round icon buttons */
.es-root.is-phone .es-btn {
  width: 2.2rem;
  padding: 0;
  justify-content: center;
}
.es-root.is-phone .es-btn__label {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}
@media (prefers-reduced-motion: reduce) {
  .es-btn {
    transition: none;
  }
}
</style>

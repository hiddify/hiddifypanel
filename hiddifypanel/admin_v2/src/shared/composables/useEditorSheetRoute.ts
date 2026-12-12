import { computed, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { backGuardActive } from '@/core/layout/sakai/composables/useBackOpensMenu'

/** What a list's editor sheet (TemplateEditorSheet, BaseConfigEditorSheet) exposes to the list. */
export interface EditorSheetHandle {
  /** True when the changes may go (nothing unsaved, or the user chose Discard). */
  askDiscard: () => Promise<boolean>
  isDirty: () => boolean
}

/**
 * A list whose rows open in the shared editor sheet (shared/components/EditorSheet.vue). The open record is in the
 * URL (?edit=<id>, or "new"): a refresh or a shared link opens it, and the browser's / phone's Back closes it.
 * Opening pushes one history entry; moving to another record inside the sheet (a duplicate, a first save) replaces
 * it, so one Back always returns to the list. Back or a link elsewhere with unsaved changes asks first.
 *
 * `reload` runs after the sheet closed when something was created or changed in it.
 */
export function useEditorSheetRoute(reload: () => unknown) {
  const route = useRoute()
  const router = useRouter()

  const sheetQueryId = computed(() => (typeof route.query.edit === 'string' && route.query.edit ? route.query.edit : null))
  /** The record in the sheet; kept while it glides out (sheetOpen false), then cleared. */
  const sheetShownId = ref<string | null>(null)
  const sheetOpen = ref(false)
  /** Something was created or changed in the sheet: the list reloads when it is closed. */
  const sheetChanged = ref(false)
  const sheetRef = ref<EditorSheetHandle | null>(null)
  let pushedSheet = false
  /** The sheet asked and the user agreed (or nothing was unsaved): the route change that follows may go. */
  let closingConfirmed = false

  watch(
    sheetQueryId,
    (id) => {
      if (id) {
        sheetShownId.value = id
        sheetOpen.value = true
      } else {
        sheetOpen.value = false
      }
    },
    { immediate: true },
  )

  const withEdit = (id: string | null) => {
    const query = { ...route.query }
    if (id) query.edit = id
    else delete query.edit
    // the lists keep their filters in the hash (written outside the router): keep them
    return { query, hash: window.location.hash }
  }
  function openSheet(id: number | 'new') {
    pushedSheet = true
    void router.push(withEdit(String(id)))
  }
  /** A plain click opens the sheet; Ctrl/⌘/Shift-click or a middle click keeps the link's own behaviour (a new tab). */
  function onLinkClick(event: MouseEvent, id: number | 'new' | undefined) {
    if (id === undefined || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    event.preventDefault()
    openSheet(id)
  }
  /** The sheet moves to another record (after a duplicate or a first save; it asked about unsaved changes itself). */
  function onSheetOpenOther(id: number) {
    closingConfirmed = true
    void router.replace(withEdit(String(id)))
  }
  async function mayLeaveSheet(): Promise<boolean> {
    if (closingConfirmed) {
      closingConfirmed = false
      return true
    }
    if (!sheetOpen.value || !sheetRef.value?.isDirty()) return true
    return sheetRef.value.askDiscard()
  }
  // "Keep Editing" cancels the move: the router puts the URL back, the sheet and its edits stay
  onBeforeRouteUpdate((to, from) => (from.query.edit && to.query.edit !== from.query.edit ? mayLeaveSheet() : true))
  onBeforeRouteLeave(() => mayLeaveSheet())

  /** The sheet's close (it already asked about unsaved changes). */
  function closeSheet() {
    closingConfirmed = true
    // the installed app on a phone keeps a guard entry on top of the history (back opens the menu): a step back would
    // only hit the guard, so the sheet closes by replacing the URL there
    if (pushedSheet && window.history.state?.back && !backGuardActive()) {
      pushedSheet = false
      router.back()
    } else {
      void router.replace(withEdit(null))
    }
  }
  function onSheetClosed() {
    sheetShownId.value = null
    if (sheetChanged.value) {
      sheetChanged.value = false
      void reload()
    }
  }

  /*
   * The sheet's code editor (Monaco) is large: fetch it while the list is idle, so the first record opened shows its
   * content at once. Not while a sheet is open: it loads Monaco itself, and this long task would land in the middle of
   * scrolling it.
   */
  onMounted(() => {
    const warm = () => {
      if (sheetShownId.value) return
      void import('@/shared/monaco/setup').then((m) => m.ensureMonaco()).catch(() => {})
    }
    const idle = (window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number }).requestIdleCallback
    if (idle) idle(warm, { timeout: 3000 })
    else setTimeout(warm, 1500)
  })

  return { sheetShownId, sheetOpen, sheetChanged, sheetRef, openSheet, onLinkClick, onSheetOpenOther, closeSheet, onSheetClosed }
}

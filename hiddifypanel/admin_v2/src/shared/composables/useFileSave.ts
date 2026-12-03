import { ref } from 'vue'
import { isIos, isStandalone } from '@/shared/composables/usePwaInstall'

/**
 * Saving a file the server sends (a download link).
 *
 * In the app installed on an iPhone / iPad (home-screen web app) a plain download opens iOS's file preview inside the
 * app itself, with no back or close button: the user is stuck there. A new window does not help either: it opens in a
 * Safari sheet that has none of the app's cookies, so the server answers 401. So there the file is fetched inside the
 * app (signed in) and handed to the iOS share sheet: Save to Files, Telegram, AirDrop... and the sheet closes back to
 * the app. iOS only opens the sheet straight after a tap: when the file took too long to come, `ready` holds it and the
 * page shows a small "ready" prompt whose button (a fresh tap) opens the sheet.
 *
 * Everywhere else (browsers, Android, desktop apps) `inIosApp` is false and the link downloads as usual.
 */
/** How a save went: `done` (shared, waiting in `ready`, cancelled, or a tap while one is on its way), `unsupported`
 *  (no share sheet for files: an old iOS, the caller downloads as usual) or `failed` (the file did not come: the caller
 *  shows an error; a plain download would leave the user stuck in iOS's preview, or on the server's error page). */
export type FileSaveResult = 'done' | 'unsupported' | 'failed'

export function useFileSave() {
  const inIosApp = isIosApp()
  /** A fetched file waiting for a tap to open the share sheet. */
  const ready = ref<File | null>(null)
  /** The file is on its way (a log can be megabytes on a phone network). */
  const busy = ref(false)

  async function save(url: string, filename: string): Promise<FileSaveResult> {
    // No share sheet for files at all: do not fetch the whole file only to throw it away
    if (typeof navigator.share !== 'function' || typeof navigator.canShare !== 'function') return 'unsupported'
    // A second tap while the first file is still coming: that one opens the sheet
    if (busy.value) return 'done'
    busy.value = true
    let file: File
    try {
      const res = await fetch(url, { credentials: 'same-origin' })
      if (!res.ok) return 'failed'
      const blob = await res.blob()
      file = new File([blob], filename, { type: blob.type || 'text/plain' })
    } catch {
      return 'failed'
    } finally {
      busy.value = false
    }
    if (!navigator.canShare({ files: [file] })) return 'unsupported'
    try {
      await navigator.share({ files: [file] })
    } catch (err) {
      // The tap is too far back (a slow download): one more tap opens the sheet. A cancel (AbortError) is fine.
      if ((err as DOMException)?.name === 'NotAllowedError') ready.value = file
    }
    return 'done'
  }

  /** The "ready" prompt's button. */
  async function shareReady() {
    const file = ready.value
    ready.value = null
    if (file) await navigator.share({ files: [file] }).catch(() => undefined)
  }

  return { inIosApp, save, ready, busy, shareReady }
}

/** The panel installed on the home screen of an iPhone / iPad. */
function isIosApp(): boolean {
  return isStandalone() && isIos()
}

import { ref } from 'vue'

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
export function useFileSave() {
  const inIosApp = isIosApp()
  /** A fetched file waiting for a tap to open the share sheet. */
  const ready = ref<File | null>(null)
  const busy = ref(false)

  /** Returns false when it failed (the caller shows its own error). */
  async function save(url: string, filename: string): Promise<boolean> {
    busy.value = true
    let file: File
    try {
      const res = await fetch(url, { credentials: 'same-origin' })
      if (!res.ok) return false
      const blob = await res.blob()
      file = new File([blob], filename, { type: blob.type || 'text/plain' })
    } catch {
      return false
    } finally {
      busy.value = false
    }
    if (!navigator.canShare?.({ files: [file] })) return false
    try {
      await navigator.share({ files: [file] })
    } catch (err) {
      // The tap is too far back (a slow download): one more tap opens the sheet. A cancel (AbortError) is fine.
      if ((err as DOMException)?.name === 'NotAllowedError') ready.value = file
    }
    return true
  }

  /** The "ready" prompt's button. */
  async function shareReady() {
    const file = ready.value
    ready.value = null
    if (file) await navigator.share({ files: [file] }).catch(() => undefined)
  }

  return { inIosApp, save, ready, busy, shareReady }
}

function isIosApp(): boolean {
  if (typeof window === 'undefined') return false
  const nav = navigator as Navigator & { standalone?: boolean }
  const installed = nav.standalone === true || window.matchMedia?.('(display-mode: standalone)').matches
  // iPadOS reports itself as a Mac: told apart by its touch screen
  const ios = /iPhone|iPad|iPod/.test(nav.userAgent) || (/Macintosh/.test(nav.userAgent) && nav.maxTouchPoints > 1)
  return Boolean(installed && ios)
}

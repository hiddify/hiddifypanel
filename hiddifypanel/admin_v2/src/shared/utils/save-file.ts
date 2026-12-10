import { ref } from 'vue'
import { isIos, isStandalone } from '@/shared/composables/usePwaInstall'
import { holdScroll } from '@/shared/utils/scroll-hold'

/**
 * Saving a file: every download in the panel goes through here.
 *
 * In the app installed on an iPhone / iPad (home-screen web app) a plain download (a link, or a blob made in the page)
 * opens iOS's file preview inside the app itself, with no back or close button: the user is stuck there. A new window
 * does not help either: it opens in a Safari sheet that has none of the app's cookies, so the server answers 401. So
 * there the file is handed to the iOS share sheet (Save to Files, Telegram, AirDrop...), which closes back to the app;
 * a server file is fetched inside the app first (signed in). iOS only opens the sheet straight after a tap: when the
 * file took too long to come, `pendingFile` holds it and `FileReadyHost` (in App.vue) shows a small "ready" prompt
 * whose button, a fresh tap, opens the sheet.
 *
 * Everywhere else (browsers, Android, desktop apps) a file downloads as usual.
 */

/** A file waiting for a tap to open the share sheet, with the title its "ready" prompt shows. */
export const pendingFile = ref<{ file: File; title: string } | null>(null)
/** A server file is on its way (a log can be megabytes on a phone network). */
export const savingFile = ref(false)
/** The server files on their way: a second tap on the same one is ignored, another file still starts. */
const inFlight = new Set<string>()

/** How a save went: `done`, or `failed` (the server file did not come: the caller shows an error; a plain download
 *  would leave the user stuck in iOS's preview, or on the server's error page). */
export type FileSaveResult = 'done' | 'failed'

/** The panel installed on the home screen of an iPhone / iPad. */
export function inIosApp(): boolean {
  return isStandalone() && isIos()
}

function canShareFiles(): boolean {
  return typeof navigator !== 'undefined' && typeof navigator.share === 'function' && typeof navigator.canShare === 'function'
}

/** Save a file made in the page (a QR image, a JSON bundle, a list of users...). */
export async function saveBlob(blob: Blob, filename: string, title = filename): Promise<void> {
  if (inIosApp() && canShareFiles()) {
    const file = shareable(blob, filename)
    if (file) return share(file, title)
  }
  const url = URL.createObjectURL(blob)
  click(url, filename)
  // Some browsers read the blob only after the click returns, Safari a large one for a while: keep it a minute
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

/** Save a file the server sends (a download link of the panel's API). */
export async function saveUrl(url: string, filename: string, title = filename): Promise<FileSaveResult> {
  // Not in the iOS app, or an old iOS with no share sheet for files: the plain download (nothing fetched for nothing)
  if (!inIosApp() || !canShareFiles()) {
    click(url, filename)
    return 'done'
  }
  // A second tap on the same file while it is still coming: that one opens the sheet
  if (inFlight.has(url)) return 'done'
  inFlight.add(url)
  savingFile.value = true
  let blob: Blob
  try {
    const res = await fetch(url, { credentials: 'same-origin' })
    if (!res.ok) return 'failed'
    blob = await res.blob()
  } catch {
    return 'failed'
  } finally {
    inFlight.delete(url)
    savingFile.value = inFlight.size > 0
  }
  const file = shareable(blob, filename)
  // Nothing iOS will share: say so (a plain download here is the preview the user gets stuck in)
  if (!file) return 'failed'
  await share(file, title)
  return 'done'
}

/** The file as iOS will share it: with its own type, else as a plain file. */
function shareable(blob: Blob, filename: string): File | null {
  for (const type of [blob.type, 'text/plain', 'application/octet-stream']) {
    if (!type) continue
    const file = new File([blob], filename, { type })
    if (navigator.canShare({ files: [file] })) return file
  }
  return null
}

/** The "ready" prompt's button. */
export async function sharePending(): Promise<void> {
  const pending = pendingFile.value
  pendingFile.value = null
  if (pending) await navigator.share({ files: [pending.file] }).catch(() => undefined)
}

async function share(file: File, title: string): Promise<void> {
  try {
    await navigator.share({ files: [file] })
  } catch (err) {
    // The tap is too far back (a slow download): one more tap opens the sheet. A cancel (AbortError) is fine.
    if ((err as DOMException)?.name === 'NotAllowedError') pendingFile.value = { file, title }
  }
}

/** A plain download through a link that is never seen and never moves the page: it is fixed in the corner (not added
 *  at the end of the page, where a browser may scroll to it), and the page is held where it is meanwhile. */
function click(href: string, filename: string) {
  holdScroll()
  const a = document.createElement('a')
  a.href = href
  a.download = filename
  a.tabIndex = -1
  a.style.cssText = 'position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;pointer-events:none'
  document.body.appendChild(a)
  a.click()
  a.remove()
}

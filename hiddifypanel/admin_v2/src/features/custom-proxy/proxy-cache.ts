import { customProxiesApi } from '@/core/api/generated'
import { templateMeta } from '@/features/templates/meta-cache'

/**
 * The cores, modes and domain modes (custom-proxies/meta), shared with the Templates pages for a few minutes: the
 * Proxies list asks for it fresh, its editor sheet then opens without asking again.
 */
export const proxyMeta = templateMeta

/**
 * One proxy, asked for as soon as a row is pressed, touched or focused (before the click ends): the sheet then finds
 * it ready. Kept a few seconds only, so the sheet never shows an old copy; older ones are dropped.
 */
type Detail = Awaited<ReturnType<typeof customProxiesApi.get>>
const details = new Map<number, { at: number; data: Promise<Detail> }>()
const DETAIL_MS = 8000

export function prefetchProxy(id: number | undefined) {
  if (id == null) return
  const now = Date.now()
  for (const [key, entry] of details) if (now - entry.at >= DETAIL_MS) details.delete(key)
  if (details.has(id)) return
  const data = customProxiesApi.get(id)
  details.set(id, { at: now, data })
  data.catch(() => details.delete(id))
}

/** The proxy: the prefetched answer when it is fresh (used once), else a new request. */
export function proxyDetail(id: number): Promise<Detail> {
  const hit = details.get(id)
  details.delete(id)
  if (hit && Date.now() - hit.at < DETAIL_MS) return hit.data
  return customProxiesApi.get(id)
}

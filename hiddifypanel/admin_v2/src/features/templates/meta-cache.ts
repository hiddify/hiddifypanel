import { customProxiesApi, proxyTemplatesApi } from '@/core/api/generated'

type Meta = Awaited<ReturnType<typeof customProxiesApi.meta>>

/**
 * The cores and categories (custom-proxies/meta), shared by the Templates list and its editor sheet for a few
 * minutes: the sheet then opens without asking the server again. `fresh` (the list's Reload) asks again.
 */
let cached: { at: number; meta: Promise<Meta> } | null = null
const KEEP_MS = 5 * 60 * 1000

export function templateMeta(fresh = false): Promise<Meta> {
  if (!fresh && cached && Date.now() - cached.at < KEEP_MS) return cached.meta
  const meta = customProxiesApi.meta()
  cached = { at: Date.now(), meta }
  // a failed request is not kept
  meta.catch(() => {
    if (cached?.meta === meta) cached = null
  })
  return meta
}

/**
 * One template, asked for as soon as a row is pressed, touched or focused (before the click ends): the sheet then
 * finds it ready. Kept a few seconds only, so the sheet never shows an old copy; older ones are dropped.
 */
type Detail = Awaited<ReturnType<typeof proxyTemplatesApi.get>>
const details = new Map<number, { at: number; data: Promise<Detail> }>()
const DETAIL_MS = 8000

export function prefetchTemplate(id: number) {
  const now = Date.now()
  for (const [key, entry] of details) if (now - entry.at >= DETAIL_MS) details.delete(key)
  const hit = details.get(id)
  if (hit && Date.now() - hit.at < DETAIL_MS) return
  const data = proxyTemplatesApi.get(id)
  details.set(id, { at: Date.now(), data })
  data.catch(() => details.delete(id))
}

/** The template: the prefetched answer when it is fresh (used once), else a new request. */
export function templateDetail(id: number): Promise<Detail> {
  const hit = details.get(id)
  details.delete(id)
  if (hit && Date.now() - hit.at < DETAIL_MS) return hit.data
  return proxyTemplatesApi.get(id)
}

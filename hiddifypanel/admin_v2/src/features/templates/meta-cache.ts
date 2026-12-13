import { customProxiesApi, proxyTemplatesApi } from '@/core/api/generated'
import { makeDetailCache } from '@/shared/utils/detail-cache'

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

/** One template, prefetched when its row is pressed (see makeDetailCache). */
const templates = makeDetailCache((id) => proxyTemplatesApi.get(id))
export const prefetchTemplate = templates.prefetch
export const templateDetail = templates.take

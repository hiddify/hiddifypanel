import { customProxiesApi } from '@/core/api/generated'
import { templateMeta } from '@/features/templates/meta-cache'
import { makeDetailCache } from '@/shared/utils/detail-cache'

/**
 * The cores, modes and domain modes (custom-proxies/meta), shared with the Templates pages for a few minutes: the
 * Proxies list asks for it fresh, its editor sheet then opens without asking again.
 */
export const proxyMeta = templateMeta

/** One proxy, prefetched when its row is pressed with the mouse; forgotten when the list changes it. */
const proxies = makeDetailCache((id) => customProxiesApi.get(id))
export const prefetchProxy = proxies.prefetch
export const proxyDetail = proxies.take
export const forgetProxy = proxies.forget

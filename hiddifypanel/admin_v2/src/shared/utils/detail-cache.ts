/**
 * A record asked for ahead of time (a list row pressed with the mouse, before the click ends): the editor sheet then
 * finds it ready. Kept a few seconds only and used once, so the sheet never shows an old copy; `forget` drops it at
 * once (the list changed that record). Shared by the Templates and Proxies lists.
 */
export function makeDetailCache<T>(fetchOne: (id: number) => Promise<T>, keepMs = 8000) {
  const entries = new Map<number, { at: number; data: Promise<T> }>()
  const fresh = (entry: { at: number } | undefined, now = Date.now()) => Boolean(entry && now - entry.at < keepMs)
  return {
    prefetch(id: number | undefined) {
      if (id == null) return
      const now = Date.now()
      for (const [key, entry] of entries) if (!fresh(entry, now)) entries.delete(key)
      if (entries.has(id)) return
      const data = fetchOne(id)
      entries.set(id, { at: now, data })
      data.catch(() => entries.delete(id))
    },
    /** The record: the prefetched answer when it is fresh (used once), else a new request. */
    take(id: number): Promise<T> {
      const hit = entries.get(id)
      entries.delete(id)
      return hit && fresh(hit) ? hit.data : fetchOne(id)
    },
    forget(id: number | undefined) {
      if (id != null) entries.delete(id)
    },
  }
}

import { ref } from 'vue'
import { getHttp } from '@/core/api/client'

/** A change to the signed-in agent's own quota, made by an admin above it (the bell shows it; never its sub-agents'). */
export interface QuotaNotice {
  id: number
  /** Who changed it (its name then) */
  by: string
  key: 'max_users' | 'max_active_users' | 'max_total_usage_GB'
  /** Before and after (traffic in GB; null: no limit) */
  old: number | null
  new: number | null
  /** ISO time */
  at: string
}

export const quotaNotices = ref<QuotaNotice[]>([])

export async function loadQuotaNotices(): Promise<void> {
  try {
    quotaNotices.value = (await getHttp().get<{ notices: QuotaNotice[] }>('admins/me/quota-notices/')).data.notices ?? []
  } catch {
    /* offline or an older panel: the list stays as it was */
  }
}

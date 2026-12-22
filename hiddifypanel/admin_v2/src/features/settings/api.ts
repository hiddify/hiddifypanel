import { getHttp } from '@/core/api/client'
import type { RestartMode } from '@/shared/utils/restart-mode'

export type SettingType = 'bool' | 'select' | 'text' | 'textarea' | 'html'
export type SettingValue = string | boolean

export interface SettingField {
  key: string
  label: string
  /** Sanitized HTML from the server. */
  description: string
  type: SettingType
  value: SettingValue
  apply_mode: 'nothing' | 'apply_config' | 'reinstall'
  /** Shown without "advanced" mode. */
  essential: boolean
  /** Also on the Protocols page. */
  protocol_switch: boolean
  required: boolean
  choices?: { value: string; label: string }[]
  pattern?: string
  pattern_message?: string
  maxlength?: number
  /** Edited inside that field's editor (the support box's title and button), not as a row of its own. */
  companion_of?: string
}

export interface SettingCategory {
  id: string
  label: string
  description: string
  fields: SettingField[]
}

export interface SettingsSaveOut {
  categories: SettingCategory[]
  /** False: nothing was saved (only settings that are not in this panel's form any more were sent). */
  saved: boolean
  /** Settings sent but not saved: not in this panel's form (any more). */
  skipped: string[]
  restart_mode: RestartMode
  warnings: string[]
  changed: string[]
  reload: boolean
  new_admin_path: string | null
  /** Set when the Telegram bot token changed: whether the bot connected. */
  telegram: { ok: boolean; username: string; error: string } | null
  /** Whether an admin has accepted Cloudflare's WARP terms. */
  warp_tos_accepted?: boolean
  /** A node only: whether its WARP follows the parent's (false: the node's own). Absent on a parent panel. */
  warp_follows_parent?: boolean
}

export interface SettingsList {
  categories: SettingCategory[]
  warp_tos_accepted?: boolean
  warp_follows_parent?: boolean
}

/** A node's WARP handed back to the parent: the settings as they are now. */
export interface SettingsWarpFollowOut {
  categories: SettingCategory[]
  restart_mode: RestartMode
  /** It followed the parent's WARP already (another tab, a second click): nothing was done. */
  already?: boolean
  warp_tos_accepted?: boolean
  warp_follows_parent?: boolean
}

/** 400/422 body: form-level messages and per-setting messages. */
export interface SettingsErrorBody {
  errors?: string[]
  field_errors?: Record<string, string[]>
  /** Settings sent but not saved: not in this panel's form (any more). */
  skipped?: string[]
}

export const settingsApi = {
  async list(): Promise<SettingsList> {
    const { data } = await getHttp().get<SettingsList>('settings/')
    return data
  },
  async update(values: Record<string, SettingValue>): Promise<SettingsSaveOut> {
    const { data } = await getHttp().put<SettingsSaveOut>('settings/', { values })
    return data
  },
  /** A node: its WARP follows the parent panel's again (only WARP). */
  async followParentWarp(): Promise<SettingsWarpFollowOut> {
    const { data } = await getHttp().post<SettingsWarpFollowOut>('settings/warp-follow-parent/', {}, { timeout: 180_000 })
    return data
  },
}

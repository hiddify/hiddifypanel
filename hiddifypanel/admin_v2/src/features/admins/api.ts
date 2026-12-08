import { getHttp } from '@/core/api/client'
import { i18n } from '@/core/i18n'
import type { AdditionalConfig } from '@/shared/utils/additional-configs'
import type { UserMode } from '@/features/users/api'

/** Two roles: the panel's one Super Admin (its owner) and agents, whose permissions are their capabilities. */
export type AdminMode = 'super_admin' | 'agent'

/** Grantable actions (see hiddifypanel.admin_capabilities). */
export type AdminCapability =
  | 'add_sub_admins'
  | 'override_preferred_outbound'
  | 'add_extra_sublinks'
  | 'modify_user_extra'
  | 'modify_domains'
  | 'modify_outbounds'
  | 'modify_free_package'

export const ADMIN_CAPABILITIES: AdminCapability[] = [
  'add_sub_admins',
  'override_preferred_outbound',
  'add_extra_sublinks',
  'modify_user_extra',
  'modify_domains',
  'modify_outbounds',
  'modify_free_package',
]

export type AdminCapabilities = Record<AdminCapability, boolean>

/** PrimeIcons class (without `pi `) of each permission, wherever permissions are shown. */
export const CAPABILITY_ICON: Record<AdminCapability, string> = {
  add_sub_admins: 'pi-user-plus',
  override_preferred_outbound: 'pi-directions',
  add_extra_sublinks: 'pi-paperclip',
  modify_user_extra: 'pi-palette',
  modify_domains: 'pi-link',
  modify_outbounds: 'pi-share-alt',
  modify_free_package: 'pi-gift',
}

/** One colour per permission: its icon is grey while the permission is off and turns this colour when it is on. */
export const CAPABILITY_COLOR: Record<AdminCapability, string> = {
  add_sub_admins: '#6366f1',
  override_preferred_outbound: '#0ea5e9',
  add_extra_sublinks: '#f59e0b',
  modify_user_extra: '#ec4899',
  modify_domains: '#10b981',
  modify_outbounds: '#8b5cf6',
}

/** Limits of one admin; they count its users and all its sub-admins' users. Null fields: no limit. */
export interface AdminLimits {
  max_users: number
  max_active_users: number
  max_online_users: number | null
  /** Traffic all these users may use together. */
  max_total_usage_GB: number | null
  /** No traffic limit of its own as the super admin's gift: its parent pays only its share (GB). */
  unlimited_gift?: boolean
  unlimited_share_GB?: number | null
  /** Of each limit, what the super admin gave it (not out of its parent's quota). */
  gifts?: Record<QuotaKey, number>
}

/** Users of an admin and its sub-admins. Online = seen in the last 24 hours. */
export interface AdminStats {
  total: number
  active: number
  online: number
  /** The admin's own traffic counter: its users' and its sub-admins' users' traffic since its last reset. */
  usage_GB: number
  /** Of its quotas: what it used (its own users, what it spent, and the quotas it gave its sub-admins). */
  quota_used?: Record<QuotaKey, number>
  /** What it has left of each quota (null: no limit of its own). */
  quota_left?: Record<QuotaKey, number | null>
  /** quota_used in two parts: its own (its users, what it spent) and what it gave its sub-admins. */
  quota_own?: Record<QuotaKey, number>
  quota_given?: Record<QuotaKey, number>
  /** With no limit of its own: the agent above whose quota it spends (quota_left is what is left there). */
  quota_shared_from?: Partial<Record<QuotaKey, string>>
  /** quota_given, by sub-admin: what each took (its limit; its use where it has none: by_use). */
  quota_given_to?: (Record<QuotaKey, number | null> & { name: string; by_use: Record<QuotaKey, boolean>; gift?: boolean })[]
  /** The super admin's: an agent right under it was given no limit (its given amount is the rest, `+ ∞`). */
  quota_given_unlimited?: Record<QuotaKey, boolean>
  /** A quota it shares (no limit of its own): whose it is, its limit and use, and all who spend it (what each used). */
  quota_shared?: Partial<Record<QuotaKey, { holder: string | null; unlimited?: boolean; limit: number | null; used: number | null; sharers: { name: string; used: number; self: boolean }[]; more?: number }>>
  /** Its own users online (online: also its sub-admins' users). */
  online_own?: number
}

/** Quotas: a sub-admin's leave its parent's at once. */
export type QuotaKey = 'max_users' | 'max_active_users' | 'max_total_usage_GB'

/** When the admin's traffic counter goes back to zero (as for users). */
export interface AdminUsagePeriod {
  usage_mode: UserMode
  /** Null without a reset period. */
  days_to_reset: number | null
}

/** A domain an admin link can use; the link is `${base}${uuid}/`. */
export interface LinkDomain {
  domain: string
  label: string
  /** `current`: the address this panel is open on. */
  kind: 'current' | 'direct' | 'cdn' | 'auto'
  base: string
}

export interface AdminRow extends AdminUsagePeriod {
  id: number
  uuid: string
  name: string
  comment: string
  telegram_id: number | null
  mode: AdminMode
  can_add_admin: boolean
  capabilities: AdminCapabilities
  /** Null for the tree root (the signed-in admin). */
  parent_uuid: string | null
  parent_name: string | null
  is_me: boolean
  has_password: boolean
  /** Sign-in username instead of the UUID ("" when not set). */
  alias: string
  admin_link: string
  /** Null for a super admin: no limits. */
  limits: AdminLimits | null
  stats: AdminStats
  sub_admins: number
  /** Added to the subscription of every user of this admin and its sub-admins. */
  additional_configs: AdditionalConfig[]
  /** Outbound id this admin's users leave through unless they choose another (null: automatic). */
  default_outbound: number | null
  /** What it gets from the admins above (null: automatic). */
  inherited_outbound: number | null
  can_edit: boolean
  can_delete: boolean
}

export interface OutboundOption {
  id: number
  name: string
  mode: string
  enabled: boolean
}

export interface AdminsTree {
  me_uuid: string
  can_create: boolean
  /** A node: admins come from the parent panel and cannot be changed here. */
  read_only?: boolean
  my_limits: AdminLimits | null
  my_capabilities: AdminCapabilities
  link_domains: LinkDomain[]
  outbounds: OutboundOption[]
  admins: AdminRow[]
}

export interface AdminPayload {
  name?: string
  comment?: string
  /** Null clears it. */
  telegram_id?: number | null
  uuid?: string
  can_add_admin?: boolean
  capabilities?: Partial<AdminCapabilities>
  parent_uuid?: string
  max_users?: number
  max_active_users?: number
  /** 0 or null: no limit. */
  max_online_users?: number | null
  max_total_usage_GB?: number | null
  usage_mode?: UserMode
  /** Sets the admin's used traffic back to zero (edit only). */
  reset_usage?: boolean
  additional_configs?: AdditionalConfig[]
  /** Null: automatic. */
  default_outbound?: number | null
  /** "" clears it. */
  alias?: string
}

export interface AdminCredentials {
  password: string
  /** With an alias: the sign-in page (no UUID); else the UUID link. */
  admin_link: string
  alias?: string
}

/** The user page's customization an admin sets for its users (and its sub-admins' users): hconfig key -> value. */
export type OverrideKey = 'branding_title' | 'branding_site' | 'branding_freetext' | 'lang' | 'user_page_url'
export type OverrideSettings = Partial<Record<OverrideKey, string>>
export interface OverrideInfo {
  /** Mine; a key left out: from the admins above, else the panel's setting. */
  override_settings: OverrideSettings
  /** What my users see where I set nothing. */
  override_defaults: OverrideSettings
}

export interface MyAccount extends OverrideInfo, AdminUsagePeriod {
  uuid: string
  name: string
  mode: AdminMode
  can_add_admin: boolean
  capabilities: AdminCapabilities
  parent_name: string | null
  has_password: boolean
  /** Strong enough for an alias (and required for any new password). */
  strong_password: boolean
  alias: string
  /** My interface language; empty: the panel's default admin language. */
  lang: string
  default_lang: string
  languages: string[]
  /** False for super admins: they sign in with their link only. */
  can_alias: boolean
  /** With an alias: the sign-in page; else the UUID link. */
  login_link: string
  admin_link: string
  limits: AdminLimits | null
  stats: AdminStats
  sub_admins: number
  /** Mine: for all my users and my sub-admins' users. */
  additional_configs: AdditionalConfig[]
  /** From the admins above me: my users get them too. */
  inherited_configs: number
  default_outbound: number | null
  inherited_outbound: number | null
  outbounds: OutboundOption[]
  /** Linked to the panel's Telegram bot. */
  telegram_connected: boolean
}

export const adminsApi = {
  async tree(): Promise<AdminsTree> {
    const { data } = await getHttp().get<AdminsTree>('admins/')
    return data
  },
  async create(payload: AdminPayload): Promise<AdminCredentials & { uuid: string; name: string }> {
    const { data } = await getHttp().post<AdminCredentials & { uuid: string; name: string }>('admins/', payload)
    return data
  },
  async update(uuid: string, payload: AdminPayload): Promise<void> {
    await getHttp().patch(`admins/${uuid}/`, payload)
  },
  async remove(uuid: string): Promise<void> {
    await getHttp().delete(`admins/${uuid}/`)
  },
  async resetPassword(uuid: string): Promise<AdminCredentials> {
    const { data } = await getHttp().post<AdminCredentials>(`admins/${uuid}/reset-password/`)
    return data
  },
  async me(): Promise<MyAccount> {
    const { data } = await getHttp().get<MyAccount>('admins/me/')
    return data
  },
  async setMyAlias(alias: string): Promise<{ alias: string; login_link: string }> {
    const { data } = await getHttp().put<{ alias: string; login_link: string }>('admins/me/alias/', { alias })
    return data
  },
  async setMyLanguage(lang: string): Promise<void> {
    await getHttp().put('admins/me/language/', { lang })
  },
  async setMyOutbound(id: number | null): Promise<void> {
    await getHttp().put('admins/me/default-outbound/', { default_outbound: id })
  },
  async saveMyConfigs(rows: AdditionalConfig[]): Promise<AdditionalConfig[]> {
    const { data } = await getHttp().put<{ additional_configs: AdditionalConfig[] }>('admins/me/additional-configs/', { additional_configs: rows })
    return data.additional_configs
  },
  async saveMyOverrides(values: OverrideSettings): Promise<OverrideInfo> {
    const { data } = await getHttp().put<OverrideInfo>('admins/me/override-settings/', { override_settings: values })
    return data
  },
  async changeMyPassword(currentPassword: string, newPassword: string): Promise<void> {
    await getHttp().put('admins/me/password/', { current_password: currentPassword, new_password: newPassword })
  },
  async myPasskeys(): Promise<MyPasskeys> {
    const { data } = await getHttp().get<MyPasskeys>('admins/me/passkeys/')
    return data
  },
  /** Start adding a passkey for this domain: the browser's options. */
  async passkeyOptions(): Promise<Record<string, unknown>> {
    const { data } = await getHttp().post<{ options: Record<string, unknown> }>('admins/me/passkeys/options/', {})
    return data.options
  },
  /** One step page per other domain without my passkey, shown in a frame one after the other. */
  async passkeyTour(): Promise<PasskeyStep[]> {
    // The step pages speak the dashboard's language.
    const lang = (i18n.global.locale as unknown as { value: string }).value
    const { data } = await getHttp().post<{ steps: PasskeyStep[] }>('admins/me/passkeys/tour/', { lang })
    return data.steps
  },
  async addPasskey(name: string, credential: unknown): Promise<Passkey> {
    const { data } = await getHttp().post<Passkey>('admins/me/passkeys/', { name, credential })
    return data
  },
  async removePasskey(id: number): Promise<void> {
    await getHttp().delete(`admins/me/passkeys/${id}/`)
  },
}

export interface Passkey {
  id: number
  name: string
  /** The domain the passkey belongs to. */
  domain: string
  created_at: string | null
  last_used_at: string | null
}

/** Another domain's page that adds my passkey there (it tells this page, from `origin`, when it is done). */
export interface PasskeyStep {
  domain: string
  url: string
  origin: string
}

export interface MyPasskeys {
  /** All my passkeys; each one signs in on its own domain. */
  passkeys: Passkey[]
  /** The domain a passkey added from this page is for (null on an IP: passkeys need a domain). */
  domain: string | null
  /** The panel's domains (this one first) where I have no passkey yet. */
  missing: string[]
  /** All of the panel's domains (this one first). */
  domains?: string[]
}

export type MeterTone = 'ok' | 'warn' | 'danger' | 'none'

/** Color of a meter: green up to 50% of the limit, yellow above it, red from 80%; `none` without a limit. */
export function meterTone(used: number, max: number | null | undefined): MeterTone {
  if (!max) return 'none'
  const ratio = used / max
  return ratio >= 0.8 ? 'danger' : ratio > 0.5 ? 'warn' : 'ok'
}

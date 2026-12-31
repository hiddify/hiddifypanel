import { computed, ref } from 'vue'
import { setLocale } from '@/core/i18n'
import { syncAppIcon, type AppIconInfo } from '@/shared/composables/useAppIcon'

export interface AdminMenuItem {
  label: string
  icon?: string
  to?: string
  url?: string
  target?: string
  badge?: string
  /** `post`: the URL only accepts POST (system actions); submitted as a form after `confirm`. */
  method?: 'get' | 'post'
  confirm?: string
  /** Opens a shell dialog instead of navigating (e.g. `donation`). */
  action?: 'donation' | string
  /** Sanitized HTML body for `action` dialogs. */
  dialog_html?: string
  /** `donation`: the project's wallets (hutils/donation.py), shown where the text has `.donation-wallets`. */
  dialog_wallets?: DonationWallet[]
  items?: AdminMenuItem[]
}

export interface DonationWallet {
  /** Picks the coin icon: `bitcoin`, `usdt-bep20`, `tron`, `litecoin`, `ton`. */
  id: string
  name: string
  /** The coin / chain to send on (e.g. `BEP20`): a transfer on another network is lost. */
  network: string
  address: string
}

/** Dialog opened from a menu `action` item; null when closed. */
export const shellDialog = ref<{ action: string; title: string; html: string; wallets: DonationWallet[] } | null>(null)

/** Navigate to `url` with a POST form submit (full page load, like the classic admin's `form_post`). */
export function submitPostForm(url: string, target = '_self'): void {
  const form = document.createElement('form')
  form.method = 'post'
  form.action = url
  form.target = target
  form.style.display = 'none'
  document.body.appendChild(form)
  form.submit()
  form.remove()
}

/** A classic system action (status, logs, apply, update, …) shown in a dialog with an iframe. */
export interface LegacyAction {
  title: string
  url: string
  /** `post` actions are submitted into the frame (they only accept POST). */
  method: 'get' | 'post'
  /** Runs once when the action's log reports it finished (classic result page). */
  onFinish?: () => void
  /** Runs when the dialog is closed, whether or not the action finished. */
  onClose?: () => void
}

export const legacyActionDialog = ref<LegacyAction | null>(null)

export function openLegacyAction(action: LegacyAction): void {
  legacyActionDialog.value = { ...action }
}

export interface AdminMenuGroup {
  /** `manager` | `settings` | `help` (server menu, v2_menu.py). */
  id?: string
  label: string
  items: AdminMenuItem[]
}

export interface PanelNotice {
  /** ``update``: a newer panel release (a green notice, and a green dot on the bell) */
  severity: 'success' | 'info' | 'warn' | 'error' | 'update'
  summary: string
  detail?: string
  toast?: boolean
  id?: string
  /** An ``update`` notice's versions */
  version?: { latest: string; current: string }
  /** A domain gone from DNS (or pointing elsewhere), or one that works again: a card of its own */
  domain?: { name: string; icon: string; state: string; when: string; why: string; now: string[]; should: string[]; steps: string[]; after: string }
}

/** `panel_mode` hconfig: `standalone` | `parent` | `child`. */
export const panelMode = ref<string>(window.__PANEL_MODE__ ?? '')
/** A node only manages its domains/proxies/server; dashboard and users live on the parent. */
export const isChildPanel = computed(() => panelMode.value === 'child')

export interface NodeInfo {
  node_name: string
  parent_host: string
  /** The parent's dashboard for the signed-in admin ("" when unknown). */
  parent_dashboard_url: string
}

/** Set only on node (child) panels. */
export const nodeInfo = ref<NodeInfo | null>(window.__NODE_INFO__ ?? null)

/** Signed-in admin's mode: `super_admin` | `admin` | `agent`. */
export const accountMode = ref<string>(window.__ACCOUNT_MODE__ ?? '')
export const isSuperAdmin = computed(() => accountMode.value === 'super_admin')
/** Agents only manage users and their own sub-admins: no server or proxy settings. */
export const isAgent = computed(() => accountMode.value === 'agent')

/** Grantable actions for the signed-in admin (see hiddifypanel.admin_capabilities). */
export type AdminCapabilities = {
  add_sub_admins: boolean
  override_preferred_outbound: boolean
  add_extra_sublinks: boolean
  modify_user_extra: boolean
  modify_domains: boolean
  modify_outbounds: boolean
  modify_free_package: boolean
}
const EMPTY_CAPS: AdminCapabilities = {
  add_sub_admins: false,
  override_preferred_outbound: false,
  add_extra_sublinks: false,
  modify_user_extra: false,
  modify_domains: false,
  modify_outbounds: false,
  modify_free_package: false,
}
export const accountCapabilities = ref<AdminCapabilities>({ ...EMPTY_CAPS, ...(window.__CAPABILITIES__ ?? {}) })
export function hasCapability(key: keyof AdminCapabilities): boolean {
  return Boolean(accountCapabilities.value[key])
}

/** First setup still pending (super admins only): the dashboard opens the quick setup instead. */
export const needsQuickSetup = ref<boolean>(Boolean(window.__NEEDS_QUICK_SETUP__))

/** The panel's Telegram bot (null when none is set up) and how this admin connects to it. */
export interface TelegramInfo {
  bot_username: string
  /** Opens the bot in the Telegram app with this admin's start code. */
  connect_url: string
  /** Same, through t.me (works where tg:// links do not). */
  web_url: string
  /** This admin's Telegram account is linked. */
  connected: boolean
}
export const telegramInfo = ref<TelegramInfo | null>(window.__TELEGRAM__ ?? null)

/** Right after a password sign-in, when I have no passkey yet on some of the panel's domains (null: do not offer one). */
export interface PasskeySuggestion {
  /** This page's domain (null on an IP). */
  domain: string | null
  missing: string[]
}
export const passkeySuggestion = ref<PasskeySuggestion | null>(window.__PASSKEY_SUGGESTION__ ?? null)

export const legacyMenu = ref<AdminMenuGroup[]>(window.__ADMIN_MENU__ ?? [])
export const panelNotices = ref<PanelNotice[]>(window.__ADMIN_NOTICES__ ?? [])

export function applyBootstrapShell(data: {
  menu?: AdminMenuGroup[]
  notices?: PanelNotice[]
  panel_mode?: string
  node_info?: NodeInfo | null
  account_mode?: string
  capabilities?: Partial<AdminCapabilities> | null
  needs_quick_setup?: boolean
  telegram?: TelegramInfo | null
  passkey_suggestion?: PasskeySuggestion | null
  locale?: string
  panel_version?: string
  panel_logo_url?: string
  pwa_manifest_url?: string
  pwa_icon_url?: string
  app_icon_url?: string
  app_icon?: AppIconInfo | null
}) {
  if (data.menu?.length) {
    legacyMenu.value = data.menu
    window.__ADMIN_MENU__ = data.menu
  }
  if (data.notices) {
    panelNotices.value = data.notices
    window.__ADMIN_NOTICES__ = data.notices
  }
  if (data.panel_mode !== undefined) {
    panelMode.value = data.panel_mode
    window.__PANEL_MODE__ = data.panel_mode
  }
  if (data.node_info !== undefined) {
    nodeInfo.value = data.node_info
    window.__NODE_INFO__ = data.node_info
  }
  if (data.needs_quick_setup !== undefined) {
    needsQuickSetup.value = Boolean(data.needs_quick_setup)
    window.__NEEDS_QUICK_SETUP__ = data.needs_quick_setup
  }
  if (data.telegram !== undefined) {
    telegramInfo.value = data.telegram
    window.__TELEGRAM__ = data.telegram
  }
  if (data.passkey_suggestion !== undefined) {
    passkeySuggestion.value = data.passkey_suggestion
    window.__PASSKEY_SUGGESTION__ = data.passkey_suggestion
  }
  if (data.account_mode !== undefined) {
    accountMode.value = data.account_mode
    window.__ACCOUNT_MODE__ = data.account_mode
  }
  if (data.capabilities !== undefined) {
    accountCapabilities.value = { ...EMPTY_CAPS, ...(data.capabilities ?? {}) }
    window.__CAPABILITIES__ = accountCapabilities.value
  }
  if (data.locale) {
    window.__LOCALE__ = data.locale
    setLocale(data.locale)
  }
  if (data.panel_version) {
    window.__PANEL_VERSION__ = data.panel_version
  }
  if (data.panel_logo_url) {
    window.__PANEL_LOGO_URL__ = data.panel_logo_url
  }
  ensureHeadLink('manifest', data.pwa_manifest_url)
  ensureHeadLink('apple-touch-icon', data.pwa_icon_url)
  ensureHeadLink('icon', data.app_icon_url, '256x256')
  if (data.app_icon !== undefined) {
    window.__APP_ICON__ = data.app_icon
    syncAppIcon()
  }
}

/** Add `<link rel=…>` when the page has none (the production template has them; the Vite dev page does not). */
function ensureHeadLink(rel: string, href: string | undefined, sizes?: string) {
  const own = `link[rel="${rel}"]` + (sizes ? `[sizes="${sizes}"]` : '')
  if (!href || typeof document === 'undefined' || document.head.querySelector(own)) return
  const link = document.createElement('link')
  link.rel = rel
  if (sizes) link.setAttribute('sizes', sizes)
  link.href = href
  document.head.appendChild(link)
}

export function applyBootstrapResponse(data: Record<string, unknown>) {
  applyBootstrapShell({
    menu: data.menu as AdminMenuGroup[] | undefined,
    notices: data.notices as PanelNotice[] | undefined,
    panel_mode: data.panel_mode as string | undefined,
    node_info: data.node_info as NodeInfo | null | undefined,
    account_mode: data.account_mode as string | undefined,
    needs_quick_setup: data.needs_quick_setup as boolean | undefined,
    pwa_manifest_url: data.pwa_manifest_url as string | undefined,
    pwa_icon_url: data.pwa_icon_url as string | undefined,
    app_icon_url: data.app_icon_url as string | undefined,
    app_icon: data.app_icon as AppIconInfo | null | undefined,
    telegram: data.telegram as TelegramInfo | null | undefined,
    passkey_suggestion: data.passkey_suggestion as PasskeySuggestion | null | undefined,
    locale: data.locale as string | undefined,
    panel_version: data.panel_version as string | undefined,
    panel_logo_url: data.panel_logo_url as string | undefined,
  })
}

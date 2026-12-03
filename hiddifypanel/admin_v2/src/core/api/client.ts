import axios, { type AxiosInstance, type InternalAxiosRequestConfig } from 'axios'
import { applyBootstrapResponse, legacyMenu } from '@/core/panelShell'
import { stripEmoji } from '@/shared/utils/emoji-icons'
import { i18n } from '@/core/i18n'

declare module 'axios' {
  interface AxiosRequestConfig {
    /** A 401 is handed to the caller, which shows it, instead of leaving the page for the sign-in page. */
    skipAuthRedirect?: boolean
    /** A GET that gets no answer is not sent once more (see the response interceptor). */
    noRetry?: boolean
  }
}

declare global {
  interface Window {
    __API_BASE__?: string
    __ROUTER_BASE__?: string
    __LOCALE__?: string
    __PROXY_PATH__?: string
    __PANEL_VERSION__?: string
    __PANEL_LOGO_URL__?: string
    __MONACO_BASE__?: string
  }
}

const BOOTSTRAP_PATH = '/__admin_v2_bootstrap'
const STORAGE_KEY = 'hiddify_admin_proxy_path'

function resolveProxyPathForBootstrap(): string | null {
  return (
    devProxyPath() ||
    normalizeProxyPath(window.__PROXY_PATH__) ||
    normalizeProxyPath(sessionStorage.getItem(STORAGE_KEY))
  )
}

function bootstrapPath(): string {
  const proxyPath = resolveProxyPathForBootstrap()
  return proxyPath ? `/${proxyPath}/__admin_v2_bootstrap` : BOOTSTRAP_PATH
}

function normalizeProxyPath(value: string | null | undefined): string | null {
  if (!value) return null
  const trimmed = value.replace(/^\/+|\/+$/g, '')
  return trimmed || null
}

function apiBaseFromProxyPath(proxyPath: string): string {
  return `/${proxyPath}/api/v2/admin/`
}

function routerBaseFromProxyPath(proxyPath: string): string {
  return `/${proxyPath}/admin/v2/`
}

function proxyPathFromQuery(): string | null {
  const params = new URLSearchParams(window.location.search)
  return normalizeProxyPath(params.get('proxy_path') || params.get('pp'))
}

function proxyPathFromBaseUrl(): string | null {
  const match = import.meta.env.BASE_URL.match(/^\/([^/]+)\/admin\/v2\/?$/)
  return match ? match[1] : null
}

function devProxyPath(): string | null {
  return (
    normalizeProxyPath(window.__PROXY_PATH__) ||
    proxyPathFromQuery() ||
    normalizeProxyPath(sessionStorage.getItem(STORAGE_KEY)) ||
    proxyPathFromBaseUrl() ||
    normalizeProxyPath(import.meta.env.VITE_PROXY_PATH)
  )
}

function bootstrapFromProxyPath(proxyPath: string) {
  return {
    apiBase: apiBaseFromProxyPath(proxyPath),
    routerBase: routerBaseFromProxyPath(proxyPath),
  }
}

async function tryFetchBootstrapExtras(): Promise<boolean> {
  try {
    const res = await fetch(bootstrapPath(), { credentials: 'include' })
    if (!res.ok) return false
    const boot = await res.json()
    applyBootstrapResponse(boot)
    return true
  } catch {
    return false
  }
}

function applyBootstrapPayload(boot: Awaited<ReturnType<typeof fetchBootstrap>>) {
  applyBootstrapResponse(boot)
}

async function fetchBootstrap(): Promise<{
  proxy_path: string
  api_base: string
  router_base: string
  locale?: string
  panel_version?: string
  panel_logo_url?: string
  menu?: unknown[]
  notices?: unknown[]
}> {
  const res = await fetch(bootstrapPath(), { credentials: 'include' })
  const knownPath = resolveProxyPathForBootstrap()
  // Signed out shows as a 401, or as a redirect to the sign-in page (HTML instead of JSON).
  const signedOut = res.status === 401 || res.redirected || (res.ok && !(res.headers.get('content-type') || '').includes('json'))
  if (signedOut && knownPath) {
    // Signed out before the dashboard even started: sign in, then come back.
    const next = window.location.pathname + window.location.search + window.location.hash
    window.location.href = `/${knownPath}/?next=${encodeURIComponent(next)}`
    await new Promise(() => {}) // the page is leaving; do not show the error below meanwhile
  }
  if (!res.ok) {
    throw new Error(
      'Could not resolve proxy_path. Start the Flask panel and open Admin V2 from the panel, or use ?proxy_path=YOUR_PATH in the URL.',
    )
  }
  return res.json()
}

function rememberProxyPath(proxyPath: string, routerBase?: string) {
  sessionStorage.setItem(STORAGE_KEY, proxyPath)
  window.__PROXY_PATH__ = proxyPath
  if (routerBase) {
    window.__ROUTER_BASE__ = routerBase
  }
}

async function resolveBootstrap(): Promise<{ apiBase: string; routerBase: string }> {
  let result: { apiBase: string; routerBase: string }

  if (import.meta.env.VITE_API_BASE) {
    const pp =
      devProxyPath() ||
      normalizeProxyPath(window.__PROXY_PATH__ || sessionStorage.getItem(STORAGE_KEY))
    result = {
      apiBase: import.meta.env.VITE_API_BASE,
      routerBase: pp ? routerBaseFromProxyPath(pp) : import.meta.env.BASE_URL,
    }
  } else if (!import.meta.env.DEV) {
    result = {
      apiBase: window.__API_BASE__ ?? '../api/v2/admin/',
      routerBase: window.__ROUTER_BASE__ ?? import.meta.env.BASE_URL,
    }
  } else {
    const proxyPath = devProxyPath()
    if (proxyPath) {
      rememberProxyPath(proxyPath, routerBaseFromProxyPath(proxyPath))
      result = bootstrapFromProxyPath(proxyPath)
    } else {
      const boot = await fetchBootstrap()
      rememberProxyPath(boot.proxy_path, boot.router_base || routerBaseFromProxyPath(boot.proxy_path))
      applyBootstrapPayload(boot)
      return {
        apiBase: boot.api_base || apiBaseFromProxyPath(boot.proxy_path),
        routerBase: boot.router_base || routerBaseFromProxyPath(boot.proxy_path),
      }
    }
  }

  if (import.meta.env.DEV && !legacyMenuHasItems()) {
    await tryFetchBootstrapExtras()
  }

  return result
}

function legacyMenuHasItems(): boolean {
  return legacyMenu.value.length > 0
}

let httpClient: AxiosInstance | null = null
/** The retried read's least time; a read whose own timeout is longer than this is not retried after a timeout. */
const RETRY_TIMEOUT_MS = 15_000
let apiBaseValue = ''
let routerBaseValue = ''

export async function initApiClient(): Promise<void> {
  const { apiBase, routerBase } = await resolveBootstrap()
  apiBaseValue = apiBase
  routerBaseValue = routerBase
  window.__ROUTER_BASE__ = routerBase
  httpClient = axios.create({
    baseURL: apiBaseValue,
    withCredentials: true,
    headers: { 'Content-Type': 'application/json' },
  })
  const client = httpClient
  httpClient.interceptors.response.use(
    (response) => response,
    (error) => {
      // No answer at all (timed out, or the network dropped it) to a read: send it once more, with more time. On iOS
      // an installed app coming back from the background keeps its dead connection, and the first request on it hangs
      // until its timeout; mobile networks also drop a request now and then. A GET is safe to send again.
      // Not for a slow read that ran out of its own long time (node checks, specs, a backup): the server is working on
      // it, and sending it again with double the time would only make the user wait minutes for the same error.
      const cfg = error?.config as (InternalAxiosRequestConfig & { retried?: boolean }) | undefined
      const slowTimeout = (error?.code === 'ECONNABORTED' || error?.code === 'ETIMEDOUT') && (cfg?.timeout ?? 0) > RETRY_TIMEOUT_MS
      if (cfg && !error.response && !cfg.retried && !cfg.noRetry && !slowTimeout && (cfg.method ?? 'get').toLowerCase() === 'get' && !axios.isCancel(error) && !cfg.signal?.aborted) {
        cfg.retried = true
        if (cfg.timeout) cfg.timeout = Math.max(cfg.timeout * 2, RETRY_TIMEOUT_MS)
        return client.request(cfg)
      }
      const status = error?.response?.status
      // Not signed in (or the session ended): to the sign-in page, then back here.
      // (The Vite dev server forwards /<proxy_path>/ to the panel, so this works in development too.)
      if (status === 401) {
        if (!error?.config?.skipAuthRedirect) goToLogin()
      } else if (status === 401 || status === 403) {
        console.error('Admin V2 API auth failed — log in via the panel first, then reload this page.')
      }
      return Promise.reject(error)
    },
  )
}

function flattenErrorDetail(detail: unknown, prefix = ''): string[] {
  if (Array.isArray(detail)) return [`${prefix}${detail.map(String).join(', ')}`]
  if (detail && typeof detail === 'object') {
    return Object.entries(detail as Record<string, unknown>).flatMap(([key, value]) =>
      // apiflask nests field errors under the request location ("json", "query")
      flattenErrorDetail(value, key === 'json' || key === 'query' ? prefix : `${prefix}${key}: `),
    )
  }
  return detail ? [`${prefix}${String(detail)}`] : []
}

/** Server-provided error text (``{message|msg, detail}``), else the generic axios message. */
export function apiErrorMessage(error: unknown): string {
  const data = (error as { response?: { data?: unknown } })?.response?.data
  if (data && typeof data === 'object') {
    const body = data as { message?: unknown; msg?: unknown; detail?: unknown }
    const message = [body.message, body.msg].find((m) => typeof m === 'string' && m.trim()) as string | undefined
    const details = flattenErrorDetail(body.detail)
    // Server messages may start with a legacy emoji ("⚠️ …"); the toast or card shows its own icon
    if (message || details.length) return stripEmoji([message, ...details].filter(Boolean).join('\n'))
  }
  if (typeof data === 'string' && data.trim() && data.length < 500) return stripEmoji(data)
  // No answer at all (even after the retry): a readable, translated line instead of axios's "timeout of 8000ms
  // exceeded" / "Network Error"
  if (axios.isAxiosError(error) && !error.response && !axios.isCancel(error)) return i18n.global.t('common.noAnswer')
  return error instanceof Error ? error.message : String(error ?? '')
}

let redirecting = false

/** The panel's sign-in page (`/<proxy_path>/`), returning to the current page afterwards. */
export function goToLogin(): void {
  if (redirecting) return
  redirecting = true
  const base = getRouterBase().replace(/admin\/v2\/?$/, '')
  const next = window.location.pathname + window.location.search + window.location.hash
  window.location.href = `${base}?next=${encodeURIComponent(next)}`
}

export function getHttp(): AxiosInstance {
  if (!httpClient) {
    throw new Error('API client not initialized. Call initApiClient() first.')
  }
  return httpClient
}

export function getApiBase(): string {
  return apiBaseValue
}

export function getRouterBase(): string {
  return routerBaseValue || window.__ROUTER_BASE__ || import.meta.env.BASE_URL
}

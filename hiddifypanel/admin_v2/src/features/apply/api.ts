import { getHttp } from '@/core/api/client'

export type ApplyAction = 'apply' | 'install' | 'update' | 'restart' | 'status'

export interface LastRun {
  /** Unix seconds the log was last written. */
  mtime: number
  /** It ended with "Finished!". */
  finished: boolean
}

export interface LogFile {
  name: string
  size: number
  mtime: number
  /** Real error lines near its end (the server reads them): how many, how many in the last 24 hours, the last one's time. */
  issues?: { errors: number; recent: number; last: number | null }
}

/** One admin panel URL after apply/install: HTTPS only when the domain has a real certificate. */
export interface AdminLink {
  url: string
  host: string
  /** Real CA-signed cert (Let's Encrypt / ZeroSSL). Self-signed / missing → false (HTTP link). */
  secure: boolean
}

/** How to keep reading a log while the admin path or a domain changes under a run. */
export interface LogSources {
  /** API paths, newest admin path first. */
  api_bases: string[]
  /** Every domain of the panel (tried after the relative paths). */
  domains: string[]
  /** The login for requests to another domain (no cookies there). */
  api_key: string
  /** The admin link on each domain (new addresses after a domain or path change). */
  admin_links: AdminLink[]
}

export interface ApplyState extends LogSources {
  /** Actions running right now. */
  running: ApplyAction[]
  last: Partial<Record<ApplyAction, LastRun>>
  files: LogFile[]
  /** This panel is a node. */
  node: boolean
  /** The panel has a Telegram bot / my account is connected to it (a log can be sent to me). */
  telegram: { bot: boolean; connected: boolean }
  now: number
}

export interface StartedRun extends ApplyState {
  action: ApplyAction
  log: string
  /** Server time the run was started: older log contents belong to a previous run. */
  started: number
}

export interface LogChunk {
  text: string
  offset: number
  size: number
  mtime: number
  /** False while the log is still the previous run's. */
  started: boolean
  progress: { percent: number; title: string; text: string } | null
  finished: boolean
  /** The file was truncated (a new run began): start the view over. */
  reset: boolean
}

export const applyApi = {
  async state(): Promise<ApplyState> {
    const { data } = await getHttp().get<ApplyState>('apply/')
    return data
  },
  async start(action: ApplyAction): Promise<StartedRun> {
    const { data } = await getHttp().post<StartedRun>(`apply/${action}/`, {}, { timeout: 60_000 })
    return data
  },
  /** One read of the current panel's log (viewer). */
  async tail(file: string): Promise<LogChunk> {
    const { data } = await getHttp().get<LogChunk>('apply/log/', { params: { file, tail: 1 }, timeout: 8000 })
    return data
  },
  /** Empty one log; returns the files that are left. */
  async clear(name: string): Promise<LogFile[]> {
    const { data } = await getHttp().delete<{ files: LogFile[] }>(`apply/logs/${encodeURIComponent(name)}/`)
    return data.files
  },
  async clearAll(): Promise<{ cleared: number; failed: string[]; skipped: string[]; files: LogFile[] }> {
    const { data } = await getHttp().post<{ cleared: number; failed: string[]; skipped: string[]; files: LogFile[] }>('apply/logs/clear/', {})
    return data
  },
  /** Send a whole log to my Telegram, through the panel's bot. */
  async sendToTelegram(name: string): Promise<void> {
    await getHttp().post(`apply/logs/${encodeURIComponent(name)}/telegram/`, {})
  },
  downloadUrl(name: string): string {
    return `${getHttp().defaults.baseURL ?? ''}apply/logs/${encodeURIComponent(name)}/download/`
  },
}

/**
 * Reads a run's log through whatever still answers. After an admin-path or domain change only some URLs work,
 * and which ones changes while the run progresses (nginx is regenerated, then the panel restarts): the relative
 * paths first, then every domain, starting at the last URL that worked.
 */
export class LogReader {
  private urls: string[]
  private good = 0

  constructor(
    private file: string,
    private sources: Pick<LogSources, 'api_bases' | 'domains' | 'api_key'>,
  ) {
    const paths = sources.api_bases.length ? sources.api_bases : [`${getHttp().defaults.baseURL ?? '/'}`]
    this.urls = [...paths, ...sources.domains.flatMap((d) => paths.map((p) => `https://${d}${p}`))].map((base) => `${base}apply/log/`)
  }

  private async fetchOne(url: string, params: { offset: number; since: number }): Promise<LogChunk> {
    const query = new URLSearchParams({ file: this.file, offset: String(params.offset), random: String(Math.random()) })
    if (params.since) query.set('since', String(params.since))
    const ctl = new AbortController()
    const timer = window.setTimeout(() => ctl.abort(), 8000)
    try {
      const res = await fetch(`${url}?${query}`, { headers: { 'Hiddify-API-Key': this.sources.api_key }, signal: ctl.signal, cache: 'no-store' })
      const data = (await res.json()) as LogChunk
      // The login page or an error page is not the log.
      if (!res.ok || typeof data !== 'object' || data === null || typeof data.offset !== 'number') throw new Error('not the log')
      return data
    } finally {
      window.clearTimeout(timer)
    }
  }

  async read(params: { offset: number; since: number }): Promise<LogChunk> {
    let lastError: unknown
    for (let attempt = 0; attempt < this.urls.length; attempt++) {
      const index = (this.good + attempt) % this.urls.length
      try {
        const chunk = await this.fetchOne(this.urls[index]!, params)
        this.good = index
        return chunk
      } catch (err) {
        lastError = err
      }
    }
    throw lastError
  }
}

export const ACTIONS: ApplyAction[] = ['apply', 'install', 'update', 'restart', 'status']

export const ACTION_META: Record<ApplyAction, { icon: string; color: string; danger: boolean; minutes: string; confirm: boolean }> = {
  apply: { icon: 'pi pi-bolt', color: 'var(--p-primary-color)', danger: false, minutes: '1-2', confirm: false },
  install: { icon: 'pi pi-refresh', color: 'var(--p-orange-500, #f97316)', danger: true, minutes: '3-8', confirm: true },
  update: { icon: 'pi pi-cloud-download', color: 'var(--p-violet-500, #8b5cf6)', danger: true, minutes: '5-10', confirm: true },
  restart: { icon: 'pi pi-power-off', color: 'var(--p-red-500, #ef4444)', danger: true, minutes: '1', confirm: true },
  status: { icon: 'pi pi-heart-fill', color: 'var(--p-green-500, #22c55e)', danger: false, minutes: '<1', confirm: false },
}

/** The log each action writes (for the "last run" line). */
export const ACTION_LOG: Record<ApplyAction, string> = {
  apply: '0-install.log',
  install: '0-install.log',
  update: 'update.log',
  restart: 'restart.log',
  status: 'status.log',
}

/** Friendly names for the log files the scripts write. */
/** The tile of a log in the Logs list (an iOS Settings-like coloured square): its glyph and colour. */
export type LogTone = 'red' | 'orange' | 'yellow' | 'green' | 'teal' | 'blue' | 'indigo' | 'purple' | 'pink' | 'gray'
/** The vector glyphs of LogTile (each with its own motion). */
export type LogGlyph = 'gear' | 'heart' | 'cloud-down' | 'power' | 'box' | 'database' | 'users' | 'server' | 'cloud' | 'calendar' | 'save' | 'shield' | 'bolt' | 'inbox' | 'file'
export interface LogLook {
  glyph: LogGlyph
  tone: LogTone
}

const LOG_LOOKS: [RegExp, LogLook][] = [
  [/^0-install/, { glyph: 'box', tone: 'indigo' }],
  [/^update/, { glyph: 'cloud-down', tone: 'green' }],
  [/^restart/, { glyph: 'power', tone: 'gray' }],
  [/^status/, { glyph: 'heart', tone: 'pink' }],
  [/^backup/, { glyph: 'save', tone: 'teal' }],
  [/^acme/, { glyph: 'shield', tone: 'green' }],
  [/^warp/, { glyph: 'cloud', tone: 'orange' }],
  [/^redis/, { glyph: 'database', tone: 'red' }],
  [/^apply-users/, { glyph: 'users', tone: 'purple' }],
  [/^daily/, { glyph: 'calendar', tone: 'yellow' }],
  [/^hiddify-core/, { glyph: 'gear', tone: 'teal' }],
  [/^xray|^singbox/, { glyph: 'bolt', tone: 'teal' }],
  [/panel/, { glyph: 'server', tone: 'blue' }],
]

/** Display names of the known logs (proper names: not translated). */
const LOG_TITLES: Record<string, string> = {
  '0-install': 'Install',
  install: 'Install',
  update: 'Update',
  restart: 'Restart',
  status: 'Status',
  backup: 'Backup',
  acme: 'Certificates',
  warp: 'WARP',
  panel: 'Panel',
  hiddify_panel: 'Hiddify Panel',
  'hiddify-panel': 'Hiddify Panel',
  'hiddify-core': 'Hiddify Core',
  'redis-server': 'Redis Server',
  'apply-users': 'Apply Users',
  daily_actions: 'Daily Actions',
  xray: 'Xray',
  singbox: 'Sing-box',
  haproxy: 'HAProxy',
}

const LOG_ACRONYMS = new Set(['dns', 'ssh', 'api', 'ssl', 'tls', 'vpn', 'cdn', 'db', 'ip', 'udp', 'tcp', 'ws', 'ui'])

/** A log's name for people: "redis-server.log" -> "Redis Server", and whether it is the errors or the output part
 *  of a pair (name.err.log / name.out.log). Unknown names are tidied the same way. */
export function logTitle(name: string): { title: string; part: 'err' | 'out' | null } {
  const m = /^(.*?)(?:\.(err|out))?\.log$/.exec(name)
  const base = m ? m[1] : name
  const part = (m?.[2] as 'err' | 'out' | undefined) ?? null
  const known = LOG_TITLES[base]
  if (known) return { title: known, part }
  const words = base.replace(/^\d+[-_]/, '').split(/[-_.\s]+/).filter(Boolean)
  const title = words.map((w) => (LOG_ACRONYMS.has(w.toLowerCase()) ? w.toUpperCase() : w[0].toUpperCase() + w.slice(1))).join(' ')
  return { title: title || name, part }
}

/** A log's readable name in one line for messages: "WARP error log", "Redis Server". `named` gives the translated name
 *  of a pair's part with its title (a log file, not a status). */
export function logLabel(name: string, named: (part: 'err' | 'out', title: string) => string): string {
  const { title, part } = logTitle(name)
  return part ? named(part, title) : title
}

/**
 * How a log looks in the list: by what it is (the service's own colour), never red just for being a service's
 * ".err.log" (its stderr, where warnings and ordinary messages go too): real recent errors turn the title's "Error" red.
 */
export function logLook(file: Pick<LogFile, 'name'>): LogLook {
  return LOG_LOOKS.find(([re]) => re.test(file.name))?.[1] ?? { glyph: 'file' as LogGlyph, tone: 'gray' as LogTone }
}

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

/** Prefer a real domain over an IP or sslip.io when choosing where to send the admin after a domain change. */
function adminLinkHostScore(host: string): number {
  if (/\.sslip\.io$/i.test(host) || /\.nip\.io$/i.test(host)) return 0
  if (/^\d{1,3}(?:\.\d{1,3}){3}$/.test(host) || host.includes(':')) return 1
  return 2
}

function linkHost(link: AdminLink): string {
  try {
    return new URL(link.url).host
  } catch {
    return link.host
  }
}

/** True when any admin link is on a different host than the page (domains changed under the run). */
export function adminDomainChanged(links: AdminLink[], currentHost: string = window.location.host): boolean {
  return links.some((l) => linkHost(l) !== currentHost)
}

/**
 * After apply/install/status, Close may leave this origin for another admin link — but only when this one is no longer
 * usable: the current host is missing from ``links``, or it is there without a real certificate (``secure: false``).
 * Never redirect just because a nicer domain also exists. Only HTTPS + real cert destinations.
 */
export function preferredAdminRedirect(links: AdminLink[], currentHost: string = window.location.host): string | null {
  const current = links.find((l) => linkHost(l) === currentHost)
  // Still here with a valid cert: stay (do not jump to another domain).
  if (current?.secure) return null
  const others = links
    .filter((l) => l.secure && linkHost(l) !== currentHost)
    .map((l) => ({ url: l.url, score: adminLinkHostScore(linkHost(l)) }))
  if (!others.length) return null
  others.sort((a, b) => b.score - a.score)
  return others[0]?.url ?? null
}

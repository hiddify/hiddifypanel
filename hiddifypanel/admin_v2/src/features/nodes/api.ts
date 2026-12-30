import { getHttp } from '@/core/api/client'
import { liveStream } from '@/core/live/live'
import type { NodeSyncStatus } from '@/features/node-home/api'

export type NodeStatus = 'online' | 'late' | 'offline' | 'never'
/** On the page also `relink`: the node reports here, but refuses this panel's key (it follows another panel ID). */
export type ShownNodeStatus = NodeStatus | 'relink'

export interface NodeDetails {
  /** Last usage report the node sent (null before the first one). */
  last_usage_report: { time: string; users: number; bytes: number } | null
  today_usage: number
  today_online: number
  last_from_node: string | null
  last_to_node: string | null
}

export interface PanelNode {
  id: number
  name: string
  host: string
  /** The country of the node's address (ISO code, e.g. "DE"); "" when unknown. */
  country: string
  /** Opens the node's admin panel as the signed-in admin. */
  admin_url: string
  last_seen: string | null
  status: NodeStatus
  domains: string[]
  details: NodeDetails
}

/** GET nodes/<id>/sync-status/: the node's own sync report, asked by this panel. */
export interface NodeSyncReportOut {
  /** null when the node could not be asked (offline, or too old for this call): see `error`. */
  report: NodeSyncStatus | null
  /** Why not (auth, timeout, refused, ...): the page explains it; `error` is the technical text */
  error_code?: string
  error: string
  /** This panel's side of the link. */
  websocket_connected: boolean
  last_seen: string | null
}

/** The node server's operating system (os_id: /etc/os-release ID, for its logo); empty fields when not known. */
export interface NodeOs {
  os_id: string
  os_name: string
  os_version: string
  os_pretty: string
  kernel: string
  arch: string
}

export interface NodePing {
  online: boolean
  version: string
  /** Technical text, without the node's secret path */
  error: string
  /** Why it is not reachable (auth, timeout, refused, dns, tls, not_found, gateway, not_panel, server_error, no_url, unknown) */
  error_code?: string
}

export interface NodeIcmpPing {
  ip: string
  ok: boolean
  /** round trip in milliseconds; null when it got no answer */
  ms: number | null
  method: 'icmp' | 'tcp' | ''
  error: string
}

/** 400 body of a failed registration: `code` is translated by the UI. */
export interface NodeRegisterError {
  code?: 'invalid_link' | 'self' | 'unreachable' | 'rejected' | string
  message?: string
  /** Where it went wrong: this panel, the node, or the way between them. */
  side?: 'parent' | 'node' | 'between' | ''
  /** The id the log lines of both panels have for this registration. */
  reg?: string
}

/** How long the page waits for a registration (the node waits for this panel, which stores the node's data). */
const REGISTER_WAIT_MS = 16 * 60_000

interface NodeJobState {
  state: 'running' | 'done' | 'failed'
  result?: { ok: boolean; node?: PanelNode | null; error?: NodeRegisterError }
  error?: { status: number; message: string }
}

/** Shaped like a failed axios request, so the dialog reads it the way it reads a 400 of the panel. */
class RegisterFailure extends Error {
  response: { data: NodeRegisterError }
  constructor(data: NodeRegisterError) {
    super(data.message ?? data.code ?? 'registration failed')
    this.response = { data }
  }
}

function registerFailure(data: NodeRegisterError): RegisterFailure {
  return new RegisterFailure(data)
}

/** One IP address of a server, from open sources (GeoLite2, RDAP, Tor Project, bad-asn-list, …), kept 7 days */
export interface IpContact {
  name?: string
  email?: string
  phone?: string
  address?: string
}
export interface IpDetails {
  ip: string
  version: 4 | 6
  ptr: string
  geo: {
    city: string
    region: string
    region_code: string
    country_name: string
    country_code: string
    continent_code: string
    latitude: number | null
    longitude: number | null
    timezone: string
    utc_offset: string
    currency: string
    currency_name: string
    languages: string
    asn: string
    org: string
  }
  network: {
    netname?: string
    handle?: string
    range?: string
    cidr?: string
    type?: string
    country?: string
    rir?: string
    registered?: string
    updated?: string
    owner?: IpContact
    abuse?: IpContact
  }
  asn: { asn?: string; org?: string; name?: string; country?: string; registered?: string; updated?: string }
  company: { name: string; domain: string; logo: string }
  detect: { datacenter: boolean; datacenter_listed: boolean; vpn_likely: boolean; tor: boolean; mobile: boolean; residential: boolean; bogon: boolean }
  /** The Complete IP Info section: each flag true / false, or null when it could not be checked */
  complete?: {
    flags: Record<string, boolean | null>
    certificates: { name: string; not_after: string; expired: boolean }[]
    tor_relay: { nickname?: string; running?: boolean; exit?: boolean }
    crawler: string
  }
  fetched_at: number
}
/** One line of the Server tab: its label is translated from `key` (disks and network cards carry their own `label`). */
export interface ServerSpecRow {
  key: string
  value: string
  mono?: boolean
  label?: string
}
export interface ServerSpecs {
  node_id: number
  ok: boolean
  error?: string
  error_code?: string
  summary?: {
    name: string
    vendor: string
    microarch: string
    generation: string
    virtual: boolean
    cores: number
    threads: number
    sockets: number
    max_clock: string
    ram: string
    disk: string
    uptime: string
  }
  features?: string[]
  sections?: { key: string; rows: ServerSpecRow[] }[]
  collected_at?: number
}
export interface NodeIpInfo {
  node_id: number
  ips: IpDetails[]
  domains: string[]
  /** Each domain's mode (direct, cdn, ...): its colour and icon in the list, as in Domains. (Older panels: missing.) */
  domain_modes?: Record<string, string>
  /** Each domain's TLS mode (valid, fake, reality...): a direct domain on fake TLS or Reality gets its own colour. */
  domain_tls?: Record<string, string>
  /** Seconds until the panel looks the addresses up again */
  refresh_in: number
  ttl: number
}

export const nodesApi = {
  async list(): Promise<{ nodes: PanelNode[]; panel_version: string }> {
    const { data } = await getHttp().get<{ nodes: PanelNode[]; panel_version: string }>('nodes/')
    return data
  },
  /**
   * Registers a node. It is a job on the panel (the node and this panel talk to each other for a while, longer than a web
   * server or CDN waits for one request): this starts it, and its result is pushed over the live channel when it is there
   * (asked over HTTP every few seconds while the live channel is down).
   * A failure throws an error shaped like a failed request, with the {@link NodeRegisterError} as `response.data`.
   */
  async register(adminLink: string, name: string): Promise<PanelNode | null> {
    const http = getHttp()
    const { data: started } = await http.post<{ job: string }>('nodes/', { admin_link: adminLink, name }, { headers: { 'X-Async-Job': '1' }, timeout: 30_000 })
    const state = await new Promise<NodeJobState>((resolve, reject) => {
      let failures = 0
      let over = false
      const finish = (result: NodeJobState | null, error?: unknown) => {
        if (over) return
        over = true
        window.clearTimeout(deadline)
        feed.stop()
        if (result) resolve(result)
        else reject(error)
      }
      const deadline = window.setTimeout(() => finish(null, registerFailure({ code: 'timeout', message: '' })), REGISTER_WAIT_MS)
      const feed = liveStream<NodeJobState>('node.job', () => ({ job: started.job }), {
        onData: (s) => {
          failures = 0
          if (s.state !== 'running') finish(s)
        },
        onError: (e) => {
          if (e.status === 401 || e.status === 403 || e.status === 404) return finish(null, registerFailure({ code: 'rejected', message: e.message }))
          // A request that did not get through (the panel is busy or restarting): the registration goes on, ask again.
          if (e.fallback && ++failures >= 20) finish(null, registerFailure({ code: 'rejected', message: e.message }))
        },
        pauseWhenHidden: false,
        fallbackMs: 1500,
        fallback: async () => (await http.get<NodeJobState>(`nodes/jobs/${started.job}/`, { timeout: 30_000 })).data,
      })
    })
    if (state.state === 'failed') throw registerFailure({ code: 'rejected', message: state.error?.message ?? '' })
    if (state.result?.ok) return state.result.node ?? null
    throw registerFailure(state.result?.error ?? { code: 'rejected', message: '' })
  },
  /** What is known about the IP addresses of this server (0) or a node; the panel keeps it 72 hours */
  /** The server's full specs (this server: 0, else a node, asked through this panel). */
  async serverSpecs(id: number): Promise<ServerSpecs> {
    const { data } = await getHttp().get<ServerSpecs>('dashboard/specs/', { params: id ? { child_id: id } : undefined, timeout: 45_000 })
    return data
  },
  async ipInfo(id: number, refresh = false): Promise<NodeIpInfo> {
    const { data } = await getHttp().get<NodeIpInfo>(`nodes/${id}/ip-info/`, { params: refresh ? { refresh: 1 } : undefined, timeout: 60_000, noRetry: refresh })
    return data
  },
  async rename(id: number, name: string): Promise<{ node: PanelNode; synced_to_node: boolean }> {
    const { data } = await getHttp().patch<{ node: PanelNode; synced_to_node: boolean }>(`nodes/${id}/`, { name }, { timeout: 30_000 })
    return data
  },
  /** Resolves to whether the node confirmed it left (false: it was offline or too old). */
  async remove(id: number): Promise<boolean> {
    const { data } = await getHttp().delete<{ node_unlinked?: boolean }>(`nodes/${id}/`, { timeout: 30_000 })
    return data.node_unlinked !== false
  },
  async os(id: number): Promise<NodeOs> {
    const { data } = await getHttp().get<NodeOs>(`nodes/${id}/os/`, { timeout: 20_000 })
    return data
  },
  async ping(id: number): Promise<NodePing> {
    const { data } = await getHttp().get<NodePing>(`nodes/${id}/ping/`, { timeout: 30_000 })
    return data
  },
  /** One ping of the node's server from this panel (ICMP, or a TCP connect when ICMP is not possible). */
  async icmp(id: number): Promise<NodeIcmpPing> {
    const { data } = await getHttp().get<NodeIcmpPing>(`nodes/${id}/icmp/`, { timeout: 10_000 })
    return data
  },
  async syncReport(id: number): Promise<NodeSyncReportOut> {
    const { data } = await getHttp().get<NodeSyncReportOut>(`nodes/${id}/sync-status/`, { timeout: 30_000 })
    return data
  },
  async sync(id: number): Promise<void> {
    await getHttp().post(`nodes/${id}/sync/`, null, { timeout: 60_000 })
  },
}

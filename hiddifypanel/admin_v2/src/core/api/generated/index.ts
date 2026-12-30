import { getHttp } from '../client'

export type CustomProxyMode =
  | 'domains_l7_gateway'
  | 'domains_sni_gateway'
  | 'domains_dns_gateway'
  | 'domains_auto_public_ports'
  | 'domains_single_public_port'
  | 'ip'
  | 'no_inbound'

export type InboundTcpUdp = 'tcp' | 'udp' | 'both'

export interface ServerConfig {
  core?: string
  inbound_tcp_ports?: number[]
  inbound_udp_ports?: number[]
  inbound_port?: number | null
  tcp_udp?: InboundTcpUdp
  download_tcp_udp?: InboundTcpUdp | null
  tag?: string
  direct_port_access?: boolean
  template_slugs?: string[]
  inbound_template?: string
}

export interface ClientCoreConfig {
  core: string
  version?: string | null
  min_version?: string | null
  max_version?: string | null
  slug?: string | null
  is_builtin?: boolean
  outbounds_template?: string
  override?: boolean
}

export interface ClientConfig {
  sublink?: {
    core?: string
    version?: string | null
    do_base64_after?: boolean
    outbounds_template?: string
  }
  core_configs?: ClientCoreConfig[]
}

export type L7Proto = 'h1' | 'h2' | 'h3'

export type ProxyProto =
  | 'vless'
  | 'trojan'
  | 'vmess'
  | 'shadowsocks'
  | 'socks'
  | 'v2ray'
  | 'ssr'
  | 'ssh'
  | 'tuic'
  | 'hysteria'
  | 'hysteria2'
  | 'wireguard'
  | 'openvpn'
  | 'sstp'
  | 'ikev2'
  | 'masque'
  | 'naive'
  | 'mieru'
  | 'anytls'
  | 'dnstt'
  | 'snell'

export type ProxyTransport = 'tcp' | 'http' | 'ws' | 'httpupgrade' | 'grpc' | 'xhttp' | 'other'

export type TlsLayer = 'http' | 'tls_h1' | 'tls_h2' | 'tls' | 'quic_tls' | 'quic_tcp_tls'

export interface ParentEnableBlock {
  key: string
  label: string
}

export interface CustomProxy {
  id?: number
  name: string
  slug?: string
  enable?: boolean
  effective_enable?: boolean
  blocked_by?: ParentEnableBlock[]
  mode: CustomProxyMode
  proto?: ProxyProto
  transport?: ProxyTransport
  tls_layer?: TlsLayer | null
  l7_reverse_proto?: L7Proto | null
  download_tls_layer?: TlsLayer | null
  download_domain_modes?: string[]
  categories?: string[]
  domain_modes?: string[]
  custom_path?: string
  domain_ids?: number[]
  server_config?: ServerConfig
  client_config?: ClientConfig
  sort_order?: number
  client_cores?: string[]
  server_core?: string
  is_builtin?: boolean
  is_common_proxy?: boolean
  server_override?: boolean
  client_override?: boolean
  builtin?: Record<string, unknown>
  builtin_overrides?: Record<string, boolean>
  builtin_server_config?: string
  builtin_client_config?: ClientConfig
}

export interface ProxyTemplate {
  id?: number
  slug: string
  core: string
  category: string
  name: string
  description?: string
  content?: string
  is_builtin?: boolean
  builtin_override?: boolean
  builtin_content?: string
}

export interface DomainOption {
  id: number
  domain: string
  alias?: string
  mode?: string
}

export interface RenderErrorDetail {
  phase?: string | null
  line?: number | null
  column?: number | null
  message?: string | null
  source?: string | null
  excerpt?: string | null
  template_source?: string | null
  template_excerpt?: string | null
  label?: string | null
}

export interface ValidationIssue {
  code: string
  message: string
  detail?: RenderErrorDetail | null
}

export interface ValidationResult {
  ok: boolean
  errors: ValidationIssue[]
  warnings: ValidationIssue[]
  compiled_preview?: string
  compiled_json?: unknown
}

export interface TemplatePreviewResult {
  ok: boolean
  rendered: string
  parsed?: unknown
  skipped?: boolean
  error?: string | null
  error_detail?: RenderErrorDetail | null
  warnings?: ValidationIssue[]
}

export interface GeneratedSection {
  core: string
  version?: string | null
  label?: string | null
  index?: number | null
  rendered: string
  parsed?: unknown
  skipped: boolean
  error?: string | null
  error_detail?: RenderErrorDetail | null
  auto?: boolean
  variant_label?: string | null
  configs?: GeneratedSection[] | null
  sublink_formats?: SublinkFormats | null
  clash_yaml?: string | null
  config_yaml?: string | null
}

export interface SublinkFormats {
  raw: string
  vless_json?: Record<string, unknown> | null
  vless_uri?: string | null
  vmess_json?: Record<string, unknown> | null
  vmess_uri?: string | null
  parse_error?: string | null
}

export interface GenerateExampleResult {
  ok: boolean
  errors: ValidationIssue[]
  warnings: ValidationIssue[]
  context: Record<string, unknown>
  server?: GeneratedSection | null
  clients: GeneratedSection[]
  auto_client_cores?: string[]
  auto_client_core?: string | null
  default_client_core?: string | null
}

export interface GenerateExampleInput {
  custom_proxy_id: number
  domain?: string
  domain_id?: number
  user_id?: number
  user_uuid?: string
  ip?: string
  user_agent?: string
  ignore_skip?: boolean
}

export interface CustomProxyPreviewInput extends Partial<GenerateExampleInput> {
  proxy: Partial<CustomProxy>
  proxy_id?: number
  side: string
  core: string
  template: string
  require_user?: boolean
}

export interface BaseConfigPreviewInput extends Partial<GenerateExampleInput> {
  side: string
  core: string
  version?: string
  content: string
}

/** What a new custom proxy starts from: the built-in proxy with the same protocol, transport and TLS. */
export interface CustomProxyStarterInput {
  proto: string
  transport?: string | null
  tls_layer?: string | null
  server_core?: string | null
  mode?: string | null
  /** what may differ without an exact combination: '' nothing, 'tls' (a transport was picked), 'any' (a protocol) */
  loose?: '' | 'tls' | 'any'
}

export interface CustomProxyStarterResult {
  found: boolean
  exact: boolean
  source_name: string | null
  fields: Partial<CustomProxy> | null
  available: { transport: string; tls_layer: string; core: string }[]
}

export interface GenerateBundleInput {
  domain?: string
  domain_id?: number
  user_id?: number
  user_uuid?: string
  ip?: string
  user_agent?: string
}

export interface GenerateBundleResult {
  ok: boolean
  errors: ValidationIssue[]
  warnings: ValidationIssue[]
  context: Record<string, unknown>
  servers: GeneratedSection[]
  clients: GeneratedSection[]
}

export interface PanelUserOption {
  id?: number
  uuid?: string
  name?: string
}

export interface CustomProxyMeta {
  modes: string[]
  protos: string[]
  transports: string[]
  tls_layers: string[]
  l7_reverse_protos: string[]
  domain_modes: string[]
  server_cores: string[]
  client_cores: string[]
  template_categories: string[]
  suggested_categories?: string[]
  default_sublink_link?: string
  example_user_agents?: Array<{ id: string; label: string; value: string }>
  tcp_udp_options?: InboundTcpUdp[]
  parent_enable_settings_url?: string
}

export const customProxiesApi = {
  list: () => getHttp().get<CustomProxy[]>('/custom-proxies/').then((r) => r.data),
  get: (id: number) => getHttp().get<CustomProxy>(`/custom-proxies/${id}/`).then((r) => r.data),
  create: (data: CustomProxy) => getHttp().post<CustomProxy>('/custom-proxies/', data).then((r) => r.data),
  update: (id: number, data: Partial<CustomProxy>) =>
    getHttp().patch<CustomProxy>(`/custom-proxies/${id}/`, data).then((r) => r.data),
  delete: (id: number) => getHttp().delete(`/custom-proxies/${id}/`),
  enable: (id: number, enable: boolean) =>
    getHttp().patch<CustomProxy>(`/custom-proxies/${id}/enable/`, { enable }).then((r) => r.data),
  duplicate: (id: number) => getHttp().post<CustomProxy>(`/custom-proxies/${id}/duplicate/`).then((r) => r.data),
  validate: (data: Partial<CustomProxy> & { sections?: string[] }) =>
    getHttp().post<ValidationResult>('/custom-proxies/validate/', data).then((r) => r.data),
  validateById: (id: number, data?: Partial<CustomProxy> & { sections?: string[] }) =>
    getHttp().post<ValidationResult>(`/custom-proxies/${id}/validate/`, data ?? {}).then((r) => r.data),
  preview: (data: CustomProxyPreviewInput) =>
    getHttp().post<TemplatePreviewResult>('/custom-proxies/preview/', data).then((r) => r.data),
  generateExample: (data: GenerateExampleInput) =>
    getHttp().post<GenerateExampleResult>('/custom-proxies/generate-example/', data).then((r) => r.data),
  generateExampleById: (id: number, data?: GenerateExampleInput) =>
    getHttp()
      .post<GenerateExampleResult>(`/custom-proxies/${id}/generate-example/`, data ?? {})
      .then((r) => r.data),
  starter: (data: CustomProxyStarterInput) =>
    getHttp().post<CustomProxyStarterResult>('/custom-proxies/starter/', data).then((r) => r.data),
  generateBundle: (data?: GenerateBundleInput) =>
    getHttp().post<GenerateBundleResult>('/custom-proxies/generate-bundle/', data ?? {}).then((r) => r.data),
  listUsers: () => getHttp().get<PanelUserOption[]>('/user/').then((r) => r.data),
  resetAll: () => getHttp().post<{ reset: number }>('/custom-proxies/reset-all/').then((r) => r.data),
  meta: () => getHttp().get<CustomProxyMeta>('/custom-proxies/meta/').then((r) => r.data),
  exportBundle: (data: Partial<CustomProxy> & { exclude_builtin_templates?: boolean }) =>
    getHttp().post<CustomProxyBundle>('/custom-proxies/export/', data).then((r) => r.data),
  importBundle: (data: CustomProxyBundle) =>
    getHttp()
      .post<{ proxy: Partial<CustomProxy>; slug_map: Record<string, string>; templates_imported: number }>(
        '/custom-proxies/import/',
        data,
      )
      .then((r) => r.data),
}

export interface CustomProxyBundle {
  version: number
  proxy: Partial<CustomProxy>
  templates: Array<{
    slug: string
    core: string
    category: string
    name: string
    description?: string
    content?: string
  }>
}

export const proxyTemplatesApi = {
  list: (params?: { core?: string; category?: string }) =>
    getHttp().get<ProxyTemplate[]>('/proxy-templates/', { params }).then((r) => r.data),
  get: (id: number) => getHttp().get<ProxyTemplate>(`/proxy-templates/${id}/`).then((r) => r.data),
  create: (data: ProxyTemplate) => getHttp().post<ProxyTemplate>('/proxy-templates/', data).then((r) => r.data),
  update: (id: number, data: Partial<ProxyTemplate>) =>
    getHttp().patch<ProxyTemplate>(`/proxy-templates/${id}/`, data).then((r) => r.data),
  delete: (id: number) => getHttp().delete(`/proxy-templates/${id}/`),
  duplicate: (id: number) => getHttp().post<ProxyTemplate>(`/proxy-templates/${id}/duplicate/`).then((r) => r.data),
}

export const domainsApi = {
  options: (params?: { modes?: string[] }) => {
    const modes = params?.modes?.filter(Boolean).join(',')
    return getHttp()
      .get<DomainOption[]>('/domains/options/', { params: modes ? { modes } : undefined })
      .then((r) => r.data)
  },
  create: (data: { domain: string; alias?: string; mode?: string }) =>
    getHttp().post<DomainOption>('/domains/', data).then((r) => r.data),
}

export interface ProxyBaseConfig {
  id?: number
  side: string
  core: string
  version?: string
  name: string
  description?: string
  content?: string
  is_builtin?: boolean
  enable?: boolean
  builtin_override?: boolean
  builtin_content?: string
}

export interface ProxyBaseConfigMeta {
  sides: string[]
  cores_by_side: Record<string, string[]>
  template_category: string
}

export interface BaseConfigValidationResult {
  ok: boolean
  errors: ValidationIssue[]
  warnings: ValidationIssue[]
}

export interface ProxyBaseConfigBundle {
  version: number
  base_config: Partial<ProxyBaseConfig>
  templates: CustomProxyBundle['templates']
}

export const proxyBaseConfigsApi = {
  list: (params?: { side?: string; core?: string }) =>
    getHttp().get<ProxyBaseConfig[]>('/proxy-base-configs/', { params }).then((r) => r.data),
  get: (id: number) => getHttp().get<ProxyBaseConfig>(`/proxy-base-configs/${id}/`).then((r) => r.data),
  create: (data: ProxyBaseConfig) =>
    getHttp().post<ProxyBaseConfig>('/proxy-base-configs/', data).then((r) => r.data),
  update: (id: number, data: Partial<ProxyBaseConfig>) =>
    getHttp().patch<ProxyBaseConfig>(`/proxy-base-configs/${id}/`, data).then((r) => r.data),
  enable: (id: number, enable: boolean) =>
    getHttp().patch<ProxyBaseConfig>(`/proxy-base-configs/${id}/`, { enable }).then((r) => r.data),
  delete: (id: number) => getHttp().delete(`/proxy-base-configs/${id}/`),
  duplicate: (id: number) =>
    getHttp().post<ProxyBaseConfig>(`/proxy-base-configs/${id}/duplicate/`).then((r) => r.data),
  meta: () => getHttp().get<ProxyBaseConfigMeta>('/proxy-base-configs/meta/').then((r) => r.data),
  validate: (data: Partial<ProxyBaseConfig>) =>
    getHttp().post<BaseConfigValidationResult>('/proxy-base-configs/validate/', data).then((r) => r.data),
  preview: (data: BaseConfigPreviewInput) =>
    getHttp().post<TemplatePreviewResult>('/proxy-base-configs/preview/', data).then((r) => r.data),
  exportBundle: (data: Partial<ProxyBaseConfig> & { exclude_builtin_templates?: boolean }) =>
    getHttp().post<ProxyBaseConfigBundle>('/proxy-base-configs/export/', data).then((r) => r.data),
  importBundle: (data: ProxyBaseConfigBundle) =>
    getHttp()
      .post<{ base_config: Partial<ProxyBaseConfig>; slug_map: Record<string, string>; templates_imported: number }>(
        '/proxy-base-configs/import/',
        data,
      )
      .then((r) => r.data),
}

export interface TemplateVariable {
  category?: string
  category_label?: string
  name: string
  access: string
  access_bracket?: string
  value?: unknown
  label: string
  description: string
}

export interface TemplateVariableGroup {
  id: string
  label: string
  variables: TemplateVariable[]
}

export interface TemplateVariablesResponse {
  groups: TemplateVariableGroup[]
  variables?: TemplateVariable[]
}

export const templateVariablesApi = {
  list: (params?: { values?: boolean }) =>
    getHttp()
      .get<TemplateVariablesResponse>('/template-variables/', {
        params: params?.values ? { values: 1 } : undefined,
      })
      .then((r) => r.data),
}

export const adminApi = {
  me: () => getHttp().get<{ lang?: string }>('/me/').then((r) => r.data),
}

export interface ChildUsagePoint {
  usage: number
  online: number
}

export interface DashboardDailyPoint {
  date: string
  /** bytes */
  usage: number
  /** distinct users online that day */
  online: number
  /** per-node breakdown when viewing all nodes */
  by_child?: Record<string, ChildUsagePoint>
}

export interface DashboardNode {
  id: number
  name: string
  mode: string
}

export interface DashboardNodeStats {
  id: number
  name: string
  mode: string
  panel_url?: string | null
  /** The server's country (ISO code) from its address; '' when unknown. */
  country?: string
  ok: boolean
  error?: string | null
  error_code?: string | null
  cpu?: DashboardCpu
  memory?: DashboardMemory
  disk?: DashboardDisk
  network?: DashboardNetwork
  host?: DashboardHost
  processes?: DashboardProcesses
}

export interface DashboardUsage {
  totals: { today: number; yesterday: number; week: number; month: number; total: number }
  averages: { daily_week: number; daily_month: number }
  previous: { week: number; month: number }
  /** percent change vs the previous period, null when there is no baseline */
  trends: { day: number | null; week: number | null; month: number | null }
  peak: { date: string; usage: number } | null
}

export interface DashboardUsers {
  total: number
  enabled: number
  /** Can connect now: enabled, not expired, not out of data. */
  active: number
  online: { m5: number; h24: number; today: number; yesterday: number; week: number; month: number }
  averages: { daily_week: number; daily_month: number }
}

export interface DashboardCpu {
  percent: number
  per_core: number[]
  cores: number
  load_avg: number[]
  load_percent: number[]
}

export interface DashboardMemory {
  used_gb: number
  total_gb: number
  available_gb: number
  cached_gb: number
  percent: number
  swap_used_gb: number
  swap_total_gb: number
  swap_percent: number
}

export interface DashboardDisk {
  used_gb: number
  total_gb: number
  free_gb: number
  percent: number
  hiddify_gb: number | null
}

export interface DashboardNetwork {
  bytes_sent: number
  bytes_recv: number
  sent_gb: number
  recv_gb: number
  total_gb: number
  /** unix seconds, used to derive throughput between two snapshots */
  sampled_at: number
  connections: number
  unique_ips: number
}

export interface DashboardHost {
  hostname: string
  boot_time: number
  uptime_s: number
  panel_version?: string
}

export interface DashboardProcess {
  name: string
  percent: number
  memory_gb?: number
  cpu_percent?: number
  path?: string | null
}

export interface DashboardProcesses {
  count: number
  cpu: DashboardProcess[]
  memory: DashboardProcess[]
}

export interface DashboardSystem {
  cpu: DashboardCpu
  memory: DashboardMemory
  disk: DashboardDisk
  network: DashboardNetwork
  host: DashboardHost
}

export interface DashboardSnapshot {
  generated_at: string
  range_days: number
  series: DashboardDailyPoint[]
  usage: DashboardUsage
  users: DashboardUsers
  system: DashboardSystem
  processes: DashboardProcesses
  nodes?: DashboardNode[]
  node_stats?: DashboardNodeStats[]
  child_id?: number | null
}

export interface DiskFolderUsage {
  name: string
  path: string
  size_gb: number
}

export interface DashboardDiskDetail {
  node_id: number
  disk: DashboardDisk
  top_folders: DiskFolderUsage[]
  error?: string | null
  error_code?: string | null
}

export const dashboardApi = {
  /** `include: 'system'` skips the usage aggregation and returns live metrics only. */
  get: (params?: {
    days?: number
    processes?: number
    admin_id?: number
    child_id?: number
    include?: 'system'
    /** Adds three copies of this server as fake nodes to simulate a multi-node panel. */
    debug_node?: 1
  }) => getHttp().get<DashboardSnapshot>('/dashboard/', { params }).then((r) => r.data),
  /** Disk usage + largest top-level folders for one node — fetched on demand (a popup). */
  disk: (params?: { child_id?: number }) => getHttp().get<DashboardDiskDetail>('/dashboard/disk/', { params }).then((r) => r.data),
}

/**
 * Protocol names as the panel writes them (the server's ProxyProto values → their own spelling), e.g. "vless" →
 * "VLess", "hysteria2" → "Hysteria 2". Used wherever a protocol is shown; an unknown one is shown as it comes.
 */
export const PROTOCOL_NAMES: Record<string, string> = {
  vless: 'VLess',
  trojan: 'Trojan',
  vmess: 'VMess',
  shadowsocks: 'Shadowsocks',
  socks: 'Socks',
  v2ray: 'V2Ray',
  ssr: 'SSR',
  ssh: 'SSH',
  tuic: 'TUIC',
  hysteria: 'Hysteria',
  hysteria2: 'Hysteria 2',
  wireguard: 'WireGuard',
  openvpn: 'OpenVPN',
  naive: 'Naive',
  mieru: 'Mieru',
  anytls: 'AnyTLS',
  dnstt: 'DNSTT',
  slipstream: 'Slipstream',
  masterdns: 'MasterDNS',
  snell: 'Snell',
  telegram: 'Telegram',
}

export function protocolName(proto: string | null | undefined): string {
  if (!proto) return '—'
  return PROTOCOL_NAMES[proto.toLowerCase()] ?? proto
}

/** A share link's scheme ("ss", "hy2", "wg", "socks5", "naive+https"…) → the protocol's name; the scheme when unknown. */
const SCHEME_PROTOCOL: Record<string, string> = {
  ss: 'shadowsocks',
  hy2: 'hysteria2',
  wg: 'wireguard',
  socks5: 'socks',
  socks4: 'socks',
  'naive+https': 'naive',
  'naive+quic': 'naive',
}
export function schemeName(scheme: string): string {
  const s = scheme.toLowerCase()
  return PROTOCOL_NAMES[SCHEME_PROTOCOL[s] ?? s] ?? s
}

/**
 * Proxy categories (tags) as the panel writes them: the built-in ones by name ("down:tls_h1" → "Down:TLS_H1",
 * "node_configs" → "Node Configs"); one an admin typed is shown as written. The stored value does not change.
 */
export const CATEGORY_NAMES: Record<string, string> = {
  additional_config: 'Additional Config',
  anytls: 'AnyTLS',
  custom: 'Custom',
  dnstt: 'DNSTT',
  'down:http': 'Down:HTTP',
  'down:quic': 'Down:QUIC',
  'down:tls_h1': 'Down:TLS_H1',
  'down:tls_h2': 'Down:TLS_H2',
  faketls: 'FakeTLS',
  grpc: 'gRPC',
  http: 'HTTP',
  httpupgrade: 'HTTPUpgrade',
  hysteria: 'Hysteria',
  hysteria2: 'Hysteria 2',
  masterdns: 'MasterDNS',
  mieru: 'Mieru',
  naive: 'Naive',
  node_configs: 'Node Configs',
  quic: 'QUIC',
  reality: 'Reality',
  shadowsocks: 'Shadowsocks',
  shadowtls: 'ShadowTLS',
  slipstream: 'Slipstream',
  snell: 'Snell',
  sni: 'SNI',
  ss: 'SS',
  ssh: 'SSH',
  tcp: 'TCP',
  telegram: 'Telegram',
  telegram_faketls: 'Telegram FakeTLS',
  telegram_web: 'Telegram Web',
  tls: 'TLS',
  trojan: 'Trojan',
  tuic: 'TUIC',
  udp: 'UDP',
  'up:http': 'UP:HTTP',
  'up:quic': 'UP:QUIC',
  'up:tls_h1': 'UP:TLS H1',
  'up:tls_h2': 'UP:TLS H2',
  user_configs: 'User Configs',
  v2ray: 'V2Ray',
  vless: 'VLess',
  vmess: 'VMess',
  wireguard: 'WireGuard',
  ws: 'WS',
  xhttp: 'XHTTP',
}

/** Transports (streams) by their names: "xhttp" → "xHTTP", "httpupgrade" → "HTTPUpgrade", "grpc" → "gRPC". */
export const TRANSPORT_NAMES: Record<string, string> = {
  grpc: 'gRPC',
  http: 'HTTP',
  httpupgrade: 'HTTPUpgrade',
  kcp: 'mKCP',
  quic: 'QUIC',
  tcp: 'TCP',
  ws: 'WebSocket',
  xhttp: 'xHTTP',
}

/**
 * A catalog template's title, whose value is written as it comes ("Protocol: TROJAN", "Stream: httpupgrade",
 * "TLS: tls"): the value by its name ("Protocol: Trojan", "Stream: HTTPUpgrade", "TLS: TLS"); other titles as they are.
 */
export function prettyTemplateTitle(title: string): string {
  const m = /^([^:]{1,24}):\s*([A-Za-z0-9_+.-]+)$/.exec(title.trim())
  if (!m) return title
  const [, label, raw] = m
  const key = raw.toLowerCase()
  const kind = label.trim().toLowerCase()
  const name =
    kind === 'stream' || kind === 'transport'
      ? TRANSPORT_NAMES[key]
      : kind === 'protocol'
        ? PROTOCOL_NAMES[key]
        : (CATEGORY_NAMES[key] ?? PROTOCOL_NAMES[key] ?? TRANSPORT_NAMES[key])
  return name ? `${label}: ${name}` : title
}

export function categoryName(category: string): string {
  return CATEGORY_NAMES[category.toLowerCase()] ?? PROTOCOL_NAMES[category.toLowerCase()] ?? category
}

/** Cores as the panel writes them ("hiddify-core" → "Hiddify Core", "xray" → "XRay"); another core as it comes. */
export const CORE_NAMES: Record<string, string> = {
  clash: 'Clash',
  dns_proxy: 'DNS Proxy',
  firewall: 'Firewall',
  haproxy: 'HAProxy',
  'hiddify-core': 'Hiddify Core',
  ip_scanner: 'IP Scanner',
  'rust-rpxy-l4': 'Rust-rpxy-L4',
  singbox: 'SingBox',
  sni_scanner: 'SNI Scanner',
  sublink: 'SubLink',
  telegram: 'Telegram',
  openvpn: 'OpenVPN',
  telemt: 'Telemt',
  wireguard: 'WireGuard',
  xray: 'XRay',
}

export function coreName(core: string | null | undefined): string {
  if (!core) return ''
  return CORE_NAMES[core.toLowerCase()] ?? core
}

/** Template categories as names ("server_inbound" → "Server Inbound"); another one as it comes. */
export const TEMPLATE_CATEGORY_NAMES: Record<string, string> = {
  base_config: 'Base Config',
  client_outbound: 'Client Outbound',
  server_inbound: 'Server Inbound',
}

export function templateCategoryName(category: string | null | undefined): string {
  if (!category) return ''
  return TEMPLATE_CATEGORY_NAMES[category.toLowerCase()] ?? category
}

/** A base config's side as a name ("server" → "Server"). */
export function sideName(side: string | null | undefined): string {
  if (!side) return ''
  return side.charAt(0).toUpperCase() + side.slice(1)
}

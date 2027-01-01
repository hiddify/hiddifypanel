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
  sstp: 'SSTP',
  ikev2: 'IKEv2',
  masque: 'MASQUE',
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
  webrtc: 'WebRTC',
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

/** The words of a security / TLS value ("tls_http", "tls_h1", "reality"), by their names. */
const SECURITY_WORDS: Record<string, string> = {
  tls: 'TLS',
  http: 'HTTP',
  h1: 'H1',
  h2: 'H2',
  h3: 'H3',
  quic: 'QUIC',
  reality: 'Reality',
  xtls: 'XTLS',
  vision: 'Vision',
  none: 'None',
  tcp: 'TCP',
  udp: 'UDP',
}
function securityName(raw: string): string | undefined {
  const words = raw.toLowerCase().split(/[_+-]/).filter(Boolean)
  if (!words.length || !words.every((w) => SECURITY_WORDS[w])) return undefined
  // "tls_h1" → "TLS H1" (a version of the one before); "tls_http" → "TLS + HTTP" (two layers)
  return words.reduce((out, w, i) => (i === 0 ? SECURITY_WORDS[w] : /^h\d$/.test(w) ? `${out} ${SECURITY_WORDS[w]}` : `${out} + ${SECURITY_WORDS[w]}`), '')
}

/** One word by its name, from the transports, protocols, categories and cores (in that order). */
function termName(raw: string): string | undefined {
  const key = raw.toLowerCase()
  return TRANSPORT_NAMES[key] ?? PROTOCOL_NAMES[key] ?? CATEGORY_NAMES[key] ?? CORE_NAMES[key] ?? EXTRA_WORDS[key]
}
const EXTRA_WORDS: Record<string, string> = { ss: 'SS', none: 'None', dns: 'DNS', ip: 'IP', udp: 'UDP', cdn: 'CDN', api: 'API', id: 'ID', url: 'URL', mtu: 'MTU' }
/** A value made of known words ("ss_faketls" → "SS FakeTLS", "ss_v2ray" → "SS V2Ray"); undefined when one is unknown. */
function wordsName(raw: string): string | undefined {
  const parts = raw.split(/[_+]/).filter(Boolean)
  if (parts.length < 2) return undefined
  const names = parts.map(termName)
  return names.every(Boolean) ? names.join(' ') : undefined
}

/** A snake-case name read as words ("stream_sockopt" → "Stream Sockopt", "builtin_inbounds" → "Builtin Inbounds"),
 * the known ones by their names ("dns" → "DNS", "shared_cert_tls" → "Shared Cert TLS"). */
function readableName(raw: string): string {
  return raw
    .split(/[_-]/)
    .filter(Boolean)
    .map((w) => termName(w) ?? w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ')
}

/**
 * A catalog template's title, written as it comes: one word ("Httpupgrade", "Ws", "Vless", "Wireguard") or
 * "Label: value" ("Protocol: TROJAN", "Stream: httpupgrade", "Security: tls_http"). The words by their names
 * ("HTTPUpgrade", "WebSocket", "VLess", "WireGuard", "Protocol: Trojan", "Security: TLS + HTTP"); any other title as
 * it is.
 */
export function prettyTemplateTitle(title: string): string {
  const text = title.trim()
  // one word
  if (/^[A-Za-z0-9_+.-]+$/.test(text)) return termName(text) ?? title
  // a few words, no label ("Telegram Faketls" → "Telegram FakeTLS"): each known word by its name, the others as they are
  if (/^[A-Za-z0-9_+.-]+( [A-Za-z0-9_+.-]+){1,3}$/.test(text)) return text.split(' ').map((w) => termName(w) ?? w).join(' ')
  const m = /^([^:]{1,24}):\s*([A-Za-z0-9_+.-]+)$/.exec(text)
  if (!m) return title
  const [, label, raw] = m
  const key = raw.toLowerCase()
  const kind = label.trim().toLowerCase()
  const name =
    kind === 'stream' || kind === 'transport'
      ? (TRANSPORT_NAMES[key] ?? EXTRA_WORDS[key])
      : kind === 'protocol'
        ? (PROTOCOL_NAMES[key] ?? termName(key) ?? wordsName(raw))
        : kind === 'security' || kind === 'tls'
          ? (securityName(raw) ?? readableName(raw))
          : (termName(raw) ?? readableName(raw))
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

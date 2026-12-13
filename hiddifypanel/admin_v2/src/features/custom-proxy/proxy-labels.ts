/** Short names for a proxy's transport, mode family and TLS layer, as the Proxies list and its sheet show them. */

const TRANSPORTS: Record<string, string> = {
  xhttp: 'XHTTP',
  ws: 'WebSocket',
  httpupgrade: 'HTTPUpgrade',
  tcp: 'RAW',
  http: 'RawHTTP',
  grpc: 'gRPC',
}
export function transportName(transport: string | null | undefined): string {
  if (!transport || transport === 'other') return ''
  return TRANSPORTS[transport] ?? transport
}

const TLS_SHORT: Record<string, string> = {
  http: 'HTTP',
  tls_h1: 'TLS H1',
  tls_h2: 'TLS H2',
  tls: 'TLS H2 H1',
  quic_tls: 'QUIC',
  quic_tcp_tls: 'QUIC+TLS',
}
export function tlsShort(layer: string | null | undefined): string {
  if (!layer) return ''
  return TLS_SHORT[layer] ?? layer
}

/** The glyph of a proxy's mode (PxGlyph names). */
export function modeGlyph(mode: string | null | undefined): string {
  switch (mode) {
    case 'domains_l7_gateway':
      return 'mode_l7'
    case 'domains_sni_gateway':
      return 'mode_sni'
    case 'domains_dns_gateway':
      return 'mode_dns'
    case 'ip':
      return 'mode_ip'
    case 'no_inbound':
      return 'mode_out'
    case 'domains_auto_public_ports':
    case 'domains_single_public_port':
      return 'mode_ports'
    default:
      return 'mode_l7'
  }
}

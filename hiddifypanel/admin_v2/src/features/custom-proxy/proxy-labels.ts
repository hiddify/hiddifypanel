import { useI18n } from 'vue-i18n'

/**
 * A proxy's transport and TLS layer as the editor names them (proxy.transportLabels / proxy.tlsLayerLabels), for the
 * Proxies list and its sheet; plain HTTP (no TLS) reads "HTTP" in a row instead of the editor's "-".
 */
export function useProxyLabels() {
  const { t, te } = useI18n()
  const label = (key: string, fallback: string) => (te(key) || te(key, 'en') ? t(key) : fallback)
  return {
    transportName: (transport: string | null | undefined) => (!transport || transport === 'other' ? '' : label(`proxy.transportLabels.${transport}`, transport)),
    tlsShort: (layer: string | null | undefined) => (!layer ? '' : layer === 'http' ? 'HTTP' : label(`proxy.tlsLayerLabels.${layer}`, layer.toUpperCase())),
  }
}

/** The glyph of a proxy's mode (PxGlyph names). */
export function modeGlyph(mode: string | null | undefined): string {
  switch (mode) {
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

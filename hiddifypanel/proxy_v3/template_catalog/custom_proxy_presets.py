from __future__ import annotations

import zlib
from dataclasses import replace

from hiddifypanel import hutils
from hiddifypanel.models import ConfigEnum, hconfig
from hiddifypanel.models.custom_proxy import (
    CustomProxyMode,
    InboundTcpUdp,
    _parse_transport,
    normalize_custom_path,
    proxy_slug,
    xhttp_alpn_is_quic,
)
from hiddifypanel.proxy_v3.builtin_proxy_sync.types import (
    CustomProxyPreset,
    PresetClientCore,
    PresetServerConfig,
)
from hiddifypanel.proxy_v3.domain_mode_filter import (
    CDN_CAPABLE_TRANSPORTS,
    DNS_DIRECT_DOMAIN_MODES,
    DOMAIN_MODE_CDN,
    REALITY_DIRECT_RELAY_DOMAIN_MODES,
    V2RAY_ALL_DOMAIN_MODES,
    VALID_DIRECT_RELAY_DOMAIN_MODES,
    VALID_FAKE_DIRECT_RELAY_DOMAIN_MODES,
    filter_domain_modes_without_reality,
    transport_tls_supports_reality,
)

from ..alpn_helpers import alpn_tag_to_category
from .client_builder import build_all_client_configs
from .fragment_loader import load_template_slug
from .inbound_builder import (
    _path_keys,
    _raw_transport,
    build_hiddify_inbound_template,
    build_xray_inbound_template,
    supports_hiddify_preset,
    supports_xray_preset,
)
from .preset_slots import H3_PROTOS, PresetSlot, iter_grouped_preset_slots, preset_display_name, preset_slug_name, preset_tag_name, tls_layer_for_xhttp_alpn
from .proxy_matrix import VPN_ENDPOINT_PROTOS, VPN_SNI_L3, is_hysteria2_webrtc, is_wireguard_endpoint

V2RAY_GATEWAY_PROTOS = frozenset({"vless", "vmess", "trojan"})

SNI_GATEWAY_PROTOS = frozenset({"anytls"})
DNS_GATEWAY_PROTOS = frozenset({"dnstt", "slipstream", "masterdns"})
# Direct UDP listeners with a single public port (IP-based).
IP_BASED_UDP_PROTOS = frozenset({"tuic", "hysteria", "hysteria2"})
DIRECT_RELAY_DOMAIN_MODES = VALID_DIRECT_RELAY_DOMAIN_MODES
DIRECT_DNS_DOMAIN_MODES = DNS_DIRECT_DOMAIN_MODES
UDP_ONLY_PROTOS = frozenset({"tuic", "hysteria", "hysteria2", "wireguard", "dnstt", "slipstream", "masterdns"})
TCP_ONLY_PROTOS = frozenset({"ssh", "anytls", "sstp"})
TCP_ONLY_TRANSPORTS = frozenset({"grpc", "http", "httpupgrade", "tcp", "ws"})
BOTH_PROTOS = frozenset({"mieru", "socks", "shadowsocks", "ss", "masque", "ikev2"})
#: The standard ports, IKE and NAT traversal: the systems' own IKEv2 clients know no others.
IKEV2_PORTS = (500, 4500)
#: IKEv2 inside TCP (RFC 9329): the Hiddify app falls back to it where UDP is blocked.
IKEV2_TCP_PORT = 4500
REALITY_TERMINATION_TEMPLATE_SLUG = "xray/server/presets/reality_termination"
REALITY_TERMINATION_TAG = "reality-termination"
ADDITIONAL_CONFIG_SLUG = "additional-config"
ADDITIONAL_CONFIG_SERVER_SLUG = "hiddify-core/server/additional_config"
ADDITIONAL_CONFIG_CLIENT_SLUGS = {
    "hiddify-core": "hiddify-core/client/additional_config",
    "xray": "xray/client/additional_config",
    "clash": "clash/client/additional_config",
    "sublink": "sublink/additional_config",
}
USER_CONFIGS_SLUG = "user-configs"
TELEGRAM_WEB_SLUG = "telegram-web"
TELEGRAM_WEB_SERVER_SLUG = "telemt/server/telegram_web"
TELEGRAM_WEB_CLIENT_SLUG = "sublink/telegram_web"
TELEGRAM_FAKETLS_SLUG = "telegram-faketls"
TELEGRAM_FAKETLS_SERVER_SLUG = "telemt/server/telegram_faketls"
TELEGRAM_FAKETLS_CLIENT_SLUG = "sublink/telegram_faketls"
USER_CONFIGS_SERVER_SLUG = "hiddify-core/server/user_configs"
USER_CONFIGS_CLIENT_SLUGS = {
    "hiddify-core": "hiddify-core/client/user_configs",
    "xray": "xray/client/user_configs",
    "clash": "clash/client/user_configs",
    "sublink": "sublink/user_configs",
}
NODE_CONFIGS_SLUG = "node-configs"
NODE_CONFIGS_SERVER_SLUG = "hiddify-core/server/node_configs"
NODE_CONFIGS_CLIENT_SLUGS = {
    "hiddify-core": "hiddify-core/client/node_configs",
    "xray": "xray/client/node_configs",
    "clash": "clash/client/node_configs",
    "sublink": "sublink/node_configs",
}


def build_reality_termination_preset(child_id: int = 0) -> CustomProxyPreset:
    inbound_template = load_template_slug(REALITY_TERMINATION_TEMPLATE_SLUG)
    display_name = "REALITY Termination"
    return CustomProxyPreset(
        name=display_name,
        slug=proxy_slug(f"xray-{display_name}"),
        enable=True,
        mode=CustomProxyMode.domains_sni_gateway,
        proto="vless",
        transport="tcp",
        tls_layer="tls",
        l7_reverse_proto=None,
        categories=("vless", "tcp", "reality", "sni"),
        domain_modes=REALITY_DIRECT_RELAY_DOMAIN_MODES,
        custom_path="",
        server_config=PresetServerConfig(
            core="xray",
            inbound_template=inbound_template,
            template_slugs=(REALITY_TERMINATION_TEMPLATE_SLUG,),
            tag=REALITY_TERMINATION_TAG,
        ),
        client_cores=(),
        tcp_udp=InboundTcpUdp.tcp,
        is_common_proxy=False,
    )


# Raw VLESS over REALITY needs no inbound of its own: the REALITY termination inbound is a
# VLESS inbound and serves it directly. Trojan over REALITY uses the terminator's fallbacks
# into HAProxy (same REALITY domains); both are client-only presets here.
RAW_VLESS_REALITY_SERVER_TEMPLATE = "{# raw VLESS/Trojan over REALITY is served by the REALITY termination proxy #}"


def is_raw_reality_slot(slot: PresetSlot) -> bool:
    """TCP REALITY client-only slot for VLESS (direct auth) or Trojan (fallback to gateway)."""
    primary = slot.primary
    return primary.proto.lower() in ("vless", "trojan") and _raw_transport(primary.transport) == "tcp" and str(primary.l3).lower() == "reality"


def is_raw_vless_reality_slot(slot: PresetSlot) -> bool:
    """Deprecated alias; use is_raw_reality_slot."""
    return is_raw_reality_slot(slot) and slot.primary.proto.lower() == "vless"


def build_raw_vless_reality_preset(slot: PresetSlot, child_id: int = 0) -> CustomProxyPreset:
    """Client-only L7-gateway proxy on REALITY domains (direct/relay); the termination serves it.

    Used for both VLESS TCP REALITY and Trojan TCP REALITY (display name comes from the slot).
    """
    # Clients use the TLS templates: on a REALITY domain they switch to REALITY themselves.
    client_combo = replace(slot.primary, l3="tls")
    built = _build_preset(replace(slot, primary=client_combo, related=(client_combo,), tls_layer="tls"), "xray", RAW_VLESS_REALITY_SERVER_TEMPLATE, [], child_id)
    return replace(
        built,
        name=preset_display_name(slot),
        slug=proxy_slug(f"xray-{preset_slug_name(slot)}"),
        mode=CustomProxyMode.domains_l7_gateway,
        tls_layer="tls",
        l7_reverse_proto=None,
        categories=_build_categories(slot),
        domain_modes=REALITY_DIRECT_RELAY_DOMAIN_MODES,
        server_config=replace(built.server_config, inbound_tcp_ports=(), inbound_udp_ports=()),
        tcp_udp=InboundTcpUdp.tcp,
        is_common_proxy=False,
    )


def build_additional_config_preset(child_id: int = 0) -> CustomProxyPreset:
    """Client-only proxy that merges remote configs via Jinja ``download()``. Disabled by default."""
    del child_id  # presets are child-agnostic; sync applies child_id
    server_template = load_template_slug(ADDITIONAL_CONFIG_SERVER_SLUG)
    client_cores = (
        PresetClientCore(
            core="hiddify-core",
            version="",
            slug="client-hiddify-core",
            outbounds_template=load_template_slug(ADDITIONAL_CONFIG_CLIENT_SLUGS["hiddify-core"]),
        ),
        PresetClientCore(
            core="singbox",
            version="",
            slug="client-singbox",
            # Reuse hiddify-core client template (avoids a second download pass).
            outbounds_template="{# use_hiddify_core() #}",
        ),
        PresetClientCore(
            core="xray",
            version="",
            slug="client-xray",
            outbounds_template=load_template_slug(ADDITIONAL_CONFIG_CLIENT_SLUGS["xray"]),
        ),
        PresetClientCore(
            core="clash",
            version="",
            slug="client-clash",
            outbounds_template=load_template_slug(ADDITIONAL_CONFIG_CLIENT_SLUGS["clash"]),
        ),
        PresetClientCore(
            core="sublink",
            version="",
            slug="client-sublink",
            outbounds_template=load_template_slug(ADDITIONAL_CONFIG_CLIENT_SLUGS["sublink"]),
        ),
    )
    return CustomProxyPreset(
        name="Additional Config",
        slug=ADDITIONAL_CONFIG_SLUG,
        enable=False,
        mode=CustomProxyMode.no_inbound,
        proto="vless",
        transport="other",
        # no_inbound: not gated by http_proxy_enable (same as user-configs / node-configs).
        tls_layer="tls",
        l7_reverse_proto=None,
        categories=("additional_config",),
        domain_modes=(),
        custom_path="",
        server_config=PresetServerConfig(
            core="hiddify-core",
            inbound_template=server_template,
            template_slugs=(ADDITIONAL_CONFIG_SERVER_SLUG,),
            tag="additional-config",
        ),
        client_cores=client_cores,
        tcp_udp=InboundTcpUdp.both,
    )


def build_node_configs_preset(child_id: int = 0) -> CustomProxyPreset:
    """Client-only proxy that merges child-node configs via Jinja ``get_nodes_configs()``. Enabled by default."""
    del child_id  # presets are child-agnostic; sync applies child_id
    server_template = load_template_slug(NODE_CONFIGS_SERVER_SLUG)
    client_cores = (
        PresetClientCore(
            core="hiddify-core",
            version="",
            slug="client-hiddify-core",
            outbounds_template=load_template_slug(NODE_CONFIGS_CLIENT_SLUGS["hiddify-core"]),
        ),
        PresetClientCore(
            core="singbox",
            version="",
            slug="client-singbox",
            # Reuse hiddify-core client template (same JSON shape).
            outbounds_template="{# use_hiddify_core() #}",
        ),
        PresetClientCore(
            core="xray",
            version="",
            slug="client-xray",
            outbounds_template=load_template_slug(NODE_CONFIGS_CLIENT_SLUGS["xray"]),
        ),
        PresetClientCore(
            core="clash",
            version="",
            slug="client-clash",
            outbounds_template=load_template_slug(NODE_CONFIGS_CLIENT_SLUGS["clash"]),
        ),
        PresetClientCore(
            core="sublink",
            version="",
            slug="client-sublink",
            outbounds_template=load_template_slug(NODE_CONFIGS_CLIENT_SLUGS["sublink"]),
        ),
    )
    return CustomProxyPreset(
        name="Node Configs",
        slug=NODE_CONFIGS_SLUG,
        enable=True,
        mode=CustomProxyMode.no_inbound,
        proto="vless",
        transport="other",
        # Client-only merge of child configs: must not follow http_proxy_enable.
        tls_layer="tls",
        l7_reverse_proto=None,
        categories=("node_configs",),
        domain_modes=(),
        custom_path="",
        server_config=PresetServerConfig(
            core="hiddify-core",
            inbound_template=server_template,
            template_slugs=(NODE_CONFIGS_SERVER_SLUG,),
            tag="node-configs",
        ),
        client_cores=client_cores,
        tcp_udp=InboundTcpUdp.both,
    )


def build_user_configs_preset(child_id: int = 0) -> CustomProxyPreset:
    """Client-only proxy adding each user's own additional configs (extra params). Enabled by default."""
    del child_id  # presets are child-agnostic; sync applies child_id
    client_cores = (
        PresetClientCore(core="hiddify-core", version="", slug="client-hiddify-core", outbounds_template=load_template_slug(USER_CONFIGS_CLIENT_SLUGS["hiddify-core"])),
        # Same JSON shape as hiddify-core.
        PresetClientCore(core="singbox", version="", slug="client-singbox", outbounds_template="{# use_hiddify_core() #}"),
        PresetClientCore(core="xray", version="", slug="client-xray", outbounds_template=load_template_slug(USER_CONFIGS_CLIENT_SLUGS["xray"])),
        PresetClientCore(core="clash", version="", slug="client-clash", outbounds_template=load_template_slug(USER_CONFIGS_CLIENT_SLUGS["clash"])),
        PresetClientCore(core="sublink", version="", slug="client-sublink", outbounds_template=load_template_slug(USER_CONFIGS_CLIENT_SLUGS["sublink"])),
    )
    return CustomProxyPreset(
        name="User Configs",
        slug=USER_CONFIGS_SLUG,
        enable=True,
        mode=CustomProxyMode.no_inbound,
        proto="vless",
        transport="other",
        # Not gated by http_proxy_enable: this proxy has no inbound and carries no plain-HTTP traffic (#5622).
        tls_layer="tls",
        l7_reverse_proto=None,
        categories=("user_configs",),
        domain_modes=(),
        custom_path="",
        server_config=PresetServerConfig(
            core="hiddify-core",
            inbound_template=load_template_slug(USER_CONFIGS_SERVER_SLUG),
            template_slugs=(USER_CONFIGS_SERVER_SLUG,),
            tag="user-configs",
        ),
        client_cores=client_cores,
        tcp_udp=InboundTcpUdp.both,
    )


def _telegram_preset(
    name: str,
    slug: str,
    server_slug: str,
    client_slug: str,
    tag: str,
    category: str,
    *,
    mode: CustomProxyMode = CustomProxyMode.no_inbound,
    domain_modes: tuple[str, ...] = (),
) -> CustomProxyPreset:
    """Client-only Telegram proxy: no server inbound (telemt serves it, telemt/server/base.j2); only the sublink client,
    whose links open in Telegram. Links come from its sublink template."""
    return CustomProxyPreset(
        name=name,
        slug=slug,
        enable=True,
        mode=mode,
        proto="telegram",
        transport="other",
        tls_layer="tls",  # HTTPS (web proxy via HAProxy TLS, FakeTLS); "http" ties it to http_proxy_enable
        l7_reverse_proto=None,
        categories=("telegram", category),  # the category picks its switch (category_config_map)
        domain_modes=domain_modes,
        custom_path="",
        server_config=PresetServerConfig(core="telegram", inbound_template=load_template_slug(server_slug), template_slugs=(server_slug,), tag=tag),
        client_cores=(PresetClientCore(core="sublink", version="", slug="client-sublink", outbounds_template=load_template_slug(client_slug)),),
        tcp_udp=InboundTcpUdp.tcp,
    )


def build_telegram_web_preset(child_id: int = 0) -> CustomProxyPreset:
    """tg://webproxy links on every domain with fake_mode valid (HAProxy -> telemt web listener)."""
    del child_id  # presets are child-agnostic; sync applies child_id
    return _telegram_preset("Telegram Web Proxy", TELEGRAM_WEB_SLUG, TELEGRAM_WEB_SERVER_SLUG, TELEGRAM_WEB_CLIENT_SLUG, "telegram-web", "telegram_web")


def build_telegram_faketls_preset(child_id: int = 0) -> CustomProxyPreset:
    """tg://proxy FakeTLS links: an SNI proxy, like ShadowTLS / SS FakeTLS. The domains assigned to it are its FakeTLS
    names (telemt's tls_domains); rust-rpxy routes their SNI to telemt's mtproxy listener."""
    del child_id  # presets are child-agnostic; sync applies child_id
    return _telegram_preset(
        "Telegram FakeTLS",
        TELEGRAM_FAKETLS_SLUG,
        TELEGRAM_FAKETLS_SERVER_SLUG,
        TELEGRAM_FAKETLS_CLIENT_SLUG,
        "telegram-faketls",
        "telegram_faketls",
        mode=CustomProxyMode.domains_sni_gateway,
        domain_modes=tuple(VALID_FAKE_DIRECT_RELAY_DOMAIN_MODES),
    )


def _preset_l7_reverse_proto(
    transport: str,
    mode: CustomProxyMode,
    slot_l7: str | None,
    *,
    proto: str | None = None,
) -> str | None:
    if mode != CustomProxyMode.domains_l7_gateway:
        return None
    if slot_l7:
        return slot_l7
    if str(proto or "").lower() == "naive":
        return "h2"
    if str(proto or "").lower() == "masque":
        return "h1"  # HAProxy turns the client's HTTP/2 CONNECT into an Upgrade; over HTTP/2 the core refuses it
    if str(proto or "").lower() == "sstp":
        return "h1"
    if transport == "xhttp":
        return "h2"
    if transport in ("ws", "httpupgrade", "http"):
        return "h1"
    if transport == "grpc":
        return "h2"
    return "h2"


def _v2ray_domain_modes(tls_layer: str, transport: str = "", *, download: bool = False) -> tuple[str, ...]:
    modes = list(V2RAY_ALL_DOMAIN_MODES)
    if not transport_tls_supports_reality(transport, tls_layer):
        modes = filter_domain_modes_without_reality(modes)
    if str(transport or "").lower() in CDN_CAPABLE_TRANSPORTS and DOMAIN_MODE_CDN not in modes:
        modes.append(DOMAIN_MODE_CDN)
    return tuple(modes)


def _group_domain_modes(combos) -> list[str]:
    if any(str(combo.l3).lower() == "reality" for combo in combos):
        return list(REALITY_DIRECT_RELAY_DOMAIN_MODES)
    return list(VALID_DIRECT_RELAY_DOMAIN_MODES)


def _download_domain_modes_for_combo(combo) -> list[str]:
    if str(combo.l3).lower() == "reality":
        return list(REALITY_DIRECT_RELAY_DOMAIN_MODES)
    return list(VALID_DIRECT_RELAY_DOMAIN_MODES)


def _tls_layer_for_alpn(alpn: str | None, combo=None) -> str:
    reality = combo is not None and str(combo.l3).lower() == "reality"
    return tls_layer_for_xhttp_alpn(alpn, reality=reality)


def _download_tls_layer_for_alpn(alpn: str | None, combo=None) -> str:
    return _tls_layer_for_alpn(alpn, combo)


def _preset_tcp_udp(
    proto: str,
    *,
    transport: str,
    l3: str,
) -> InboundTcpUdp:
    proto_key = (proto or "").lower()
    transport_key = str(transport or "").lower()

    if str(l3).lower() == "reality":
        return InboundTcpUdp.tcp
    if str(l3).lower() == "h3_quic":
        return InboundTcpUdp.udp
    if proto_key in ("mieru", "openvpn"):
        # "Mieru TCP" / "OpenVPN TCP" listen (and are opened) on TCP only, the UDP ones on UDP only.
        return InboundTcpUdp.udp if transport_key == "udp" else InboundTcpUdp.tcp
    if proto_key in BOTH_PROTOS:
        return InboundTcpUdp.both
    if proto_key in UDP_ONLY_PROTOS:
        return InboundTcpUdp.udp
    if proto_key in TCP_ONLY_PROTOS:
        return InboundTcpUdp.tcp
    if transport_key in TCP_ONLY_TRANSPORTS:
        return InboundTcpUdp.tcp
    return InboundTcpUdp.both


def _is_vpn_by_path(combo) -> bool:
    """MASQUE H2 and SSTP Safe: behind HAProxy, which finds them by their path."""
    return (combo.proto, combo.l3) in (("masque", "tls_h2"), ("sstp", "tls_h1"))


def _preset_protocol(combo) -> CustomProxyMode:
    proto = (combo.proto or "").lower()
    raw_transport = _raw_transport(combo.transport)
    l3 = str(combo.l3 or "").lower()
    if _is_vpn_by_path(combo):
        return CustomProxyMode.domains_l7_gateway
    if proto in SNI_GATEWAY_PROTOS or raw_transport in ("shadowtls", "faketls") or l3 == VPN_SNI_L3:
        return CustomProxyMode.domains_sni_gateway
    # Naive QUIC is SNI-routed; Naive H2 stays on the L7 gateway.
    if proto == "naive" and l3 == "h3_quic":
        return CustomProxyMode.domains_sni_gateway
    if proto in DNS_GATEWAY_PROTOS:
        return CustomProxyMode.domains_dns_gateway
    if proto in IP_BASED_UDP_PROTOS or proto in VPN_ENDPOINT_PROTOS or proto in ("shadowsocks", "ss", "socks", "wireguard", "ssh", "mieru", "snell") or raw_transport == "tcp":
        return CustomProxyMode.ip
    return CustomProxyMode.domains_l7_gateway


def _stable_public_port(slug: str) -> int:
    """Deterministic public port in [10000, 50000] from the builtin slug."""
    mixed = zlib.crc32(slug.encode("utf-8")) % 40_001
    return 10_000 + mixed


def ip_mode_public_port(proto: str, raw_transport: str, *, wireguard_endpoint: bool, slug: str, child_id: int) -> int:
    """The public port of an IP-mode preset.

    WireGuard and Shadowsocks 2022 already had a port setting in v12. The preset keeps that port, so an upgrade
    does not move the service and leave the old port reserved. Anything else gets a stable port from its slug.
    """
    if proto == "wireguard" and not wireguard_endpoint:
        return _hconfig_port(ConfigEnum.wireguard_port, child_id, fallback_slug=slug)
    if proto in ("shadowsocks", "ss") and raw_transport not in ("shadowtls", "faketls"):
        return _hconfig_port(ConfigEnum.shadowsocks2022_port, child_id, fallback_slug=slug)
    return _stable_public_port(slug)


def shadowsocks_ports_from_v12(
    tcp_ports: list[int],
    udp_ports: list[int],
    *,
    generated: int,
    legacy: int,
    overridden: bool,
) -> tuple[list[int], list[int]] | None:
    """Ports to store on an upgraded Shadowsocks row, or None when the row already has the right ones.

    The generated slug port is replaced by the v12 setting. A port an admin chose, or a row already on that
    setting, is left alone.
    """
    if overridden or not 1 <= legacy <= 65535:
        return None
    tcp = [port for port in tcp_ports if port]
    udp = [port for port in udp_ports if port]
    if tcp not in ([], [generated]) or udp not in ([], [generated]):
        return None
    if tcp == [legacy] and udp == [legacy]:
        return None
    return [legacy], [legacy]


def _hconfig_port(key: ConfigEnum, child_id: int = 0, *, fallback_slug: str) -> int:
    """Port owned by an external service (WireGuard manager, SSH daemon, …).

    IP-mode presets must advertise that listening port — not a CRC32 slug port —
    otherwise clients connect to a closed endpoint while the real service stays
    on the hconfig value that firewall / wg-quick already use.
    """
    try:
        raw = hconfig(key, child_id)
        port = int(raw) if raw not in (None, "", "None") else 0
    except Exception:
        port = 0
    if 1 <= port <= 65535:
        return port
    return _stable_public_port(fallback_slug)


used_paths = set()


def _preset_custom_path(combo, child_id: int = 0) -> str:
    proto_key, transport_key = _path_keys(combo.proto, combo.transport)

    def cfg_path(suffix: str) -> str:
        key = getattr(ConfigEnum, f"path_{suffix}", None)
        path = ""
        try:
            if key is not None:
                path = str(hconfig(key, child_id) or "")
        except Exception:
            pass

        if not path or path in used_paths:
            path = hutils.random.get_random_string(7, 15)
        used_paths.add(path)
        return path

    return normalize_custom_path(f"{cfg_path(proto_key)}{cfg_path(transport_key)}")


def _backend_tag(combo, core: str) -> str:
    proto = combo.proto.lower()
    transport = str(combo.transport).lower()
    if core == "xray" and proto in ("vless", "vmess", "trojan") and transport in ("ws", "grpc", "tcp", "http", "httpupgrade", "xhttp"):
        idx = {"vless": 0, "vmess": 1, "trojan": 2}[proto]
        tidx = {"ws": 0, "grpc": 1, "tcp": 2, "http": 5, "httpupgrade": 3, "xhttp": 4}[transport]
        return f"v10-{proto}-{transport}"
    if transport == "custom" or proto == transport:
        return proto
    return f"{proto}-{transport}"


def _build_categories(slot: PresetSlot) -> tuple[str, ...]:
    primary = slot.primary
    proto = str(primary.proto).lower()
    transport = str(primary.transport).lower()
    categories: list[str] = [proto, transport]
    # The slot also serves REALITY domains (gRPC / xHTTP h2 / raw HTTP over TLS).
    carries_reality = any(str(c.l3).lower() == "reality" for c in slot.related) and transport_tls_supports_reality(
        _parse_transport(primary.transport).value, slot.tls_layer
    )

    if slot.upload_alpn or slot.download_alpn:
        for alpn in (slot.upload_alpn, slot.download_alpn):
            if not alpn:
                continue
            cat = alpn_tag_to_category(alpn)
            if cat in ("quic", "http") and cat not in categories:
                categories.append(cat)
        if slot.upload_alpn:
            categories.append(f"up:{alpn_tag_to_category(slot.upload_alpn)}")
        if slot.download_alpn:
            categories.append(f"down:{alpn_tag_to_category(slot.download_alpn)}")
        if slot.tls_layer == "http":
            if "http" not in categories:
                categories.append("http")
        elif "quic" not in categories and "http" not in categories:
            categories.append("tls")
    else:
        l3 = str(primary.l3).lower()
        if l3 == "reality":
            categories.append("reality")
        elif l3 == "http":
            categories.append("http")
        elif l3 == "h3_quic" or proto in H3_PROTOS:
            categories.append("quic")
        elif l3 in ("tls", "tls_h2", "tls_h2_h1", VPN_SNI_L3):
            categories.append("tls")

    if carries_reality:
        categories.append("reality")
    if is_hysteria2_webrtc(primary):
        categories.append("webrtc")
    return tuple(dict.fromkeys(str(t) for t in categories if t))


def _build_preset(
    slot: PresetSlot,
    core: str,
    inbound_template: str,
    template_slugs: list[str],
    child_id: int = 0,
    *,
    is_common_proxy: bool = False,
) -> CustomProxyPreset:
    primary = slot.primary
    display_name = preset_display_name(slot)
    legacy_slug = proxy_slug(f"{core}-{preset_slug_name(slot)}")
    slug = legacy_slug
    if core == "hiddify-core":
        display_name = f"{display_name} HC"
        # "snell HC" (not "hiddify-core-custom-snell"): the slug is the name's, in its original spelling.
        slug = proxy_slug(f"{preset_tag_name(slot)} HC")
    mode = _preset_protocol(primary)
    custom_path = _preset_custom_path(primary, child_id)
    domain_modes = _group_domain_modes(slot.related)
    proto = primary.proto.lower()
    raw_transport = _raw_transport(primary.transport)
    transport_value = _parse_transport(primary.transport).value
    tls_layer = slot.tls_layer
    if proto in UDP_ONLY_PROTOS or str(primary.l3).lower() == "h3_quic":
        tls_layer = "quic_tls"
    if proto in ("shadowsocks", "ss", "socks", "mieru", "openvpn") and raw_transport not in ("shadowtls", "faketls"):
        tls_layer = "http"
    if proto == "sstp" and _is_vpn_by_path(primary):
        tls_layer = "tls_h1"  # SSTP is HTTP/1.1 only: the client must not offer HTTP/2 to HAProxy
    if proto in V2RAY_GATEWAY_PROTOS:
        domain_modes = list(_v2ray_domain_modes(tls_layer, transport_value))
    elif raw_transport in ("shadowtls", "faketls"):
        domain_modes = list(VALID_FAKE_DIRECT_RELAY_DOMAIN_MODES)
    elif proto in SNI_GATEWAY_PROTOS or proto == "naive" or primary.l3 == VPN_SNI_L3 or _is_vpn_by_path(primary):
        domain_modes = list(DIRECT_RELAY_DOMAIN_MODES)
    elif mode == CustomProxyMode.domains_dns_gateway:
        domain_modes = list(DIRECT_DNS_DOMAIN_MODES)
    elif mode == CustomProxyMode.domains_auto_public_ports:
        domain_modes = list(DIRECT_RELAY_DOMAIN_MODES)
    elif mode == CustomProxyMode.ip:
        domain_modes = list(DIRECT_RELAY_DOMAIN_MODES)
    download_tls_layer = None
    download_domain_modes: tuple[str, ...] = ()
    download_tcp_udp = None
    if transport_value == "xhttp":
        tls_layer = _tls_layer_for_alpn(slot.upload_alpn, primary)
        download_tls_layer = _tls_layer_for_alpn(slot.download_alpn, primary)
        if proto in V2RAY_GATEWAY_PROTOS:
            domain_modes = list(_v2ray_domain_modes(tls_layer, transport_value))
            download_domain_modes = _v2ray_domain_modes(download_tls_layer or tls_layer, transport_value, download=True)
        else:
            download_domain_modes = tuple(_download_domain_modes_for_combo(primary))
        if xhttp_alpn_is_quic(slot.upload_alpn):
            domain_modes = filter_domain_modes_without_reality(domain_modes)
        if xhttp_alpn_is_quic(slot.download_alpn):
            download_domain_modes = tuple(filter_domain_modes_without_reality(download_domain_modes))
        # L7 terminates client QUIC; xray/hiddify-core inbound is TCP + h2.
        tcp_udp, download_tcp_udp = InboundTcpUdp.tcp, InboundTcpUdp.tcp
    else:
        tcp_udp = _preset_tcp_udp(
            proto,
            transport=raw_transport if proto in ("mieru", "openvpn") else transport_value,
            l3=primary.l3,
        )
        if _is_vpn_by_path(primary):
            tcp_udp = InboundTcpUdp.tcp
    tag = _backend_tag(primary, core)
    l7_reverse = _preset_l7_reverse_proto(transport_value, mode, slot.l7_reverse_proto, proto=proto)
    # HTTP/2 without TLS (h2c: gRPC over plain HTTP) does not pass CDNs such as Cloudflare: ship it disabled.
    cleartext_h2 = tls_layer == "http" and l7_reverse == "h2"
    inbound_tcp_ports: tuple[int, ...] = ()
    inbound_udp_ports: tuple[int, ...] = ()
    if mode == CustomProxyMode.ip:
        public_port = ip_mode_public_port(
            proto,
            raw_transport,
            wireguard_endpoint=is_wireguard_endpoint(primary),
            slug=slug,
            child_id=child_id,
        )
        if tcp_udp != InboundTcpUdp.udp:
            inbound_tcp_ports = (IKEV2_TCP_PORT,) if proto == "ikev2" else (public_port,)
        if tcp_udp != InboundTcpUdp.tcp:
            inbound_udp_ports = IKEV2_PORTS if proto == "ikev2" else (public_port,)

    client_cores = tuple(
        PresetClientCore(
            core=str(item["core"]),
            version=str(item.get("version") or ""),
            slug=str(item.get("slug") or f"client-{item['core']}"),
            outbounds_template=str(item.get("outbounds_template") or item.get("link_template") or ""),
            is_builtin=bool(item.get("is_builtin", True)),
        )
        for item in build_all_client_configs(primary, core)
    )
    return CustomProxyPreset(
        name=display_name,
        slug=slug,
        enable=False if proto == "socks" or cleartext_h2 else bool(primary.enable),
        mode=mode,
        proto=primary.proto.lower(),
        transport=_parse_transport(primary.transport).value,
        tls_layer=tls_layer,
        l7_reverse_proto=l7_reverse,
        download_tls_layer=download_tls_layer,
        download_domain_modes=download_domain_modes,
        categories=_build_categories(slot),
        domain_modes=tuple(domain_modes),
        custom_path=custom_path,
        server_config=PresetServerConfig(
            core=core,
            inbound_template=inbound_template,
            template_slugs=tuple(template_slugs),
            tag=tag,
            inbound_tcp_ports=inbound_tcp_ports,
            inbound_udp_ports=inbound_udp_ports,
        ),
        client_cores=client_cores,
        tcp_udp=tcp_udp,
        download_tcp_udp=download_tcp_udp,
        is_common_proxy=is_common_proxy,
        # Snell v4 became v5 (same wire protocol): its row, with its settings, is the v5 one now
        legacy_slugs=("hiddify-core-custom-snell", "snell-hc") if slug == "snell-v5-hc" else ((legacy_slug,) if legacy_slug != slug else ()),
    )


def _dns_gateway_server_template(proto: str) -> str:
    from hiddifypanel.proxy_v3.template_catalog.fragment_loader import load_template_slug

    return load_template_slug(f"dns_proxy/{proto}/server", normalize=False)


# DNS tunnels the Hiddify app can dial (hiddify-core outbounds); Slipstream has no client there yet.
DNS_GATEWAY_CLIENT_SLUGS = {
    "dnstt": "hiddify-core/client/presets/dnstt",
    "masterdns": "hiddify-core/client/presets/masterdns",
}


def _dns_gateway_client_cores(proto: str) -> tuple[PresetClientCore, ...]:
    """Without a client core the subscription has no config for the tunnel. Only hiddify-core has these outbounds."""
    slug = DNS_GATEWAY_CLIENT_SLUGS.get(proto)
    if not slug:
        return ()
    return (PresetClientCore(core="hiddify-core", version="", slug="client-hiddify-core", outbounds_template=load_template_slug(slug)),)


def _build_dns_gateway_preset(slot, child_id: int = 0) -> CustomProxyPreset:
    primary = slot.primary
    proto = primary.proto.lower()
    display_name = preset_display_name(slot)
    slug = proxy_slug(f"dns-proxy-{preset_slug_name(slot)}")
    inbound = _dns_gateway_server_template(proto)
    return CustomProxyPreset(
        name=display_name,
        slug=slug,
        enable=False,
        mode=CustomProxyMode.domains_dns_gateway,
        proto=proto,
        transport=_parse_transport(primary.transport).value,
        tls_layer="http",
        l7_reverse_proto=None,
        download_tls_layer=None,
        download_domain_modes=(),
        categories=_build_categories(slot),
        domain_modes=tuple(DIRECT_DNS_DOMAIN_MODES),
        custom_path=_preset_custom_path(primary, child_id),
        server_config=PresetServerConfig(
            core="dns_proxy",
            inbound_template=inbound,
            template_slugs=(f"dns_proxy/{proto}/server", f"dns_proxy/{proto}/args"),
            tag=proxy_slug(preset_tag_name(slot)),
            inbound_tcp_ports=(),
            inbound_udp_ports=(),
        ),
        client_cores=_dns_gateway_client_cores(proto),
        tcp_udp=InboundTcpUdp.udp,
        download_tcp_udp=None,
        is_common_proxy=False,
    )


def iter_custom_proxy_presets(child_id: int = 0) -> list[CustomProxyPreset]:
    rows: list[CustomProxyPreset] = []
    for slot in iter_grouped_preset_slots():
        primary = slot.primary
        if primary.proto.lower() in DNS_GATEWAY_PROTOS:
            rows.append(_build_dns_gateway_preset(slot, child_id))
            continue
        if is_raw_reality_slot(slot):
            rows.append(build_raw_vless_reality_preset(slot, child_id))
            continue
        l7_gateway = _preset_protocol(primary) == CustomProxyMode.domains_l7_gateway
        xray_built: tuple[str, list[str]] | None = None
        hiddify_built: tuple[str, list[str]] | None = None
        if supports_xray_preset(primary):
            try:
                xray_built = build_xray_inbound_template(primary, l7_gateway=l7_gateway)
            except ValueError:
                pass
        if supports_hiddify_preset(primary) or primary.proto == "wireguard" or primary.proto in VPN_ENDPOINT_PROTOS:
            try:
                hiddify_built = build_hiddify_inbound_template(primary, l7_gateway=l7_gateway)
            except ValueError:
                pass
        is_common_proxy = xray_built is not None and hiddify_built is not None
        if xray_built:
            inbound, slugs = xray_built
            rows.append(_build_preset(slot, "xray", inbound, slugs, child_id, is_common_proxy=is_common_proxy))
        if hiddify_built:
            inbound, slugs = hiddify_built
            rows.append(_build_preset(slot, "hiddify-core", inbound, slugs, child_id, is_common_proxy=is_common_proxy))
    rows.append(build_reality_termination_preset(child_id))
    rows.append(build_additional_config_preset(child_id))
    rows.append(build_node_configs_preset(child_id))
    rows.append(build_user_configs_preset(child_id))
    rows.append(build_telegram_web_preset(child_id))
    rows.append(build_telegram_faketls_preset(child_id))
    return _mark_common_proxies(rows)


_COMMON_PROXY_CORES = frozenset({"xray", "hiddify-core"})
_COMMON_PROXY_SKIP_SLUGS = frozenset({"additional-config", "node-configs", "user-configs", "telegram-web", "telegram-faketls", "xray-reality-termination"})


def _preset_slot_key(preset: CustomProxyPreset) -> str | None:
    slug = preset.slug.strip().lower()
    core = preset.server_config.core
    if core == "hiddify-core":
        key = slug[len("hiddify-core-") :] if slug.startswith("hiddify-core-") else slug
    elif core == "xray" and slug.startswith("xray-"):
        key = slug[len("xray-") :]
    else:
        return None
    if key.endswith("-hc"):
        key = key[: -len("-hc")]
    return key or None


def _preset_name_key(preset: CustomProxyPreset) -> str:
    raw = " ".join(preset.name.split())
    if raw.endswith(" HC"):
        raw = raw[: -len(" HC")].rstrip()
    return raw.casefold()


def _mark_common_proxies(rows: list[CustomProxyPreset]) -> list[CustomProxyPreset]:
    cores_by_slot: dict[str, set[str]] = {}
    cores_by_name: dict[str, set[str]] = {}
    for row in rows:
        core = row.server_config.core
        if core not in _COMMON_PROXY_CORES or row.slug in _COMMON_PROXY_SKIP_SLUGS:
            continue
        slot = _preset_slot_key(row)
        if slot:
            cores_by_slot.setdefault(slot, set()).add(core)
        name = _preset_name_key(row)
        if name:
            cores_by_name.setdefault(name, set()).add(core)
    marked: list[CustomProxyPreset] = []
    for row in rows:
        if row.slug in _COMMON_PROXY_SKIP_SLUGS:
            is_common = False
        else:
            slot = _preset_slot_key(row)
            name = _preset_name_key(row)
            is_common = (slot is not None and cores_by_slot.get(slot) == _COMMON_PROXY_CORES) or (bool(name) and cores_by_name.get(name) == _COMMON_PROXY_CORES)
        marked.append(row if row.is_common_proxy == is_common else replace(row, is_common_proxy=is_common))
    return marked


def sync_builtin_presets(child_id: int = 0) -> int:
    from hiddifypanel.proxy_v3.builtin_proxy_sync.orchestrator import (
        sync_base_configs,
        sync_custom_proxy_presets,
        sync_templates,
    )
    sync_templates(child_id)
    sync_base_configs(child_id, refresh_builtin=True)
    added, _updated, _removed, _demoted = sync_custom_proxy_presets(child_id)
    return added

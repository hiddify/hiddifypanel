from __future__ import annotations

import re
from typing import Any

from hiddifypanel.proxy_v3.alpn_helpers import tls_layer_from_l3

from .fragment_loader import load_template_slug
from .inbound_builder import (
    _client_proto_file,
    _proto_file,
    _raw_transport,
    _transport_file,
    _uses_v2ray_transport_proto,
    _xray_client_security_slug,
    supports_hiddify_preset,
    supports_xray_preset,
)
from .paths import preset_shell_slug
from .preset_slots import TRANSPORT_DISPLAY_NAME, V2RAY_GATEWAY_PROTOS
from .proxy_matrix import VPN_ENDPOINT_PROTOS, VPN_SNI_L3, ProxyCombination, is_hysteria2_webrtc
from .template_defaults import default_sublink_link_template

CLIENT_CORES = ("xray", "singbox", "hiddify-core", "clash", "sublink")

from .preset_variant import with_variant

_HIDDIFY_CLIENT_ROOT = "hiddify-core"


def _client_proto_stem(combo: ProxyCombination) -> str | None:
    return _client_proto_file(combo.proto)


def _uses_v2ray_transport_client(combo: ProxyCombination) -> bool:
    proto = _client_proto_stem(combo)
    return _uses_v2ray_transport_proto(proto)


def _xhttp_with_replacements(combo: ProxyCombination) -> dict[str, str]:
    return {}


def _render_shell(core: str, shell_name: str, replacements: dict[str, str]) -> str:
    shell = load_template_slug(preset_shell_slug(core, "client", shell_name), normalize=False)
    for key, value in replacements.items():
        shell = shell.replace(key, value)
    return shell


def _hiddify_client_streams_slug(combo: ProxyCombination) -> str | None:
    if not _uses_v2ray_transport_client(combo):
        return None
    transport = _transport_file(combo.transport)
    if not transport:
        return None
    slug = f"{_HIDDIFY_CLIENT_ROOT}/client/streams/{transport}"
    try:
        load_template_slug(slug)
        return slug
    except FileNotFoundError:
        return None


def _is_plain_ss2022(combo: ProxyCombination) -> bool:
    proto = combo.proto.lower()
    if proto == "v2ray":
        return False
    if _raw_transport(combo.transport) in ("faketls", "shadowtls"):
        return False
    return proto in ("shadowsocks", "ss")


def _skips_hiddify_client_tls(combo: ProxyCombination) -> bool:
    proto = combo.proto.lower()
    # Snell has its own obfuscation and no TLS section: hiddify-core rejects an unknown "tls" field on it
    if proto in ("socks", "ssh", "mieru", "wireguard", "snell") or _is_plain_ss2022(combo):
        return True
    # FakeTLS Shadowsocks looks like TLS through its simple-obfs plugin; a Shadowsocks outbound has no "tls" field
    return proto in ("shadowsocks", "ss") and _raw_transport(combo.transport) == "faketls"


def _hiddify_client_proto_slug(combo: ProxyCombination) -> str | None:
    proto = _client_proto_file(combo.proto)
    if not proto:
        return None
    transport = _raw_transport(combo.transport)
    if proto == "ss" and transport == "faketls":
        name = "ss_faketls"
    elif combo.proto == "v2ray":
        name = "ss_v2ray"
    else:
        name = proto
    slug = f"{_HIDDIFY_CLIENT_ROOT}/client/protocols/{name}"
    try:
        load_template_slug(slug)
        return slug
    except FileNotFoundError:
        return None


def _hiddify_client_tls_slug(combo: ProxyCombination) -> str:
    proto = (combo.proto or "").lower()
    if proto in ("tuic", "hysteria", "hysteria2"):
        return f"{_HIDDIFY_CLIENT_ROOT}/client/tls/shared_cert_tls"
    return f"{_HIDDIFY_CLIENT_ROOT}/client/tls/tls_http"


def _sublink_transport_slug(transport: str) -> str:
    mapped = _transport_file(transport) or "tcp"
    slugs = {
        "ws": "sublink/uri/transport/ws",
        "httpupgrade": "sublink/uri/transport/httpupgrade",
        "grpc": "sublink/uri/transport/grpc",
        "tcp": "sublink/uri/transport/tcp",
        "http": "sublink/uri/transport/http",
        "xhttp": "sublink/uri/transport/xhttp",
    }
    return slugs.get(mapped, "sublink/uri/transport/tcp")


_URI_LINK_BODIES = frozenset(
    {
        "sublink/uri/vless",
        "sublink/uri/trojan",
    }
)

_STANDALONE_URI_BODIES = frozenset(
    {
        "sublink/uri/naive",
        "sublink/uri/anytls",
        "sublink/uri/mieru",
        "sublink/uri/socks",
        "sublink/uri/tuic",
        "sublink/uri/hysteria",
        "sublink/uri/hysteria2",
        "sublink/uri/snell",
        "sublink/uri/wireguard",
        "sublink/uri/ss",
        "sublink/uri/ssh",
    }
)

_SUBLINK_PROTO_BODIES: dict[str, str] = {
    "ss": "sublink/uri/ss",
    "shadowsocks": "sublink/uri/ss",
    "v2ray": "sublink/uri/ss",
    "vmess": "sublink/vmess/base",
    "trojan": "sublink/uri/trojan",
    "vless": "sublink/uri/vless",
    "naive": "sublink/uri/naive",
    "anytls": "sublink/uri/anytls",
    "mieru": "sublink/uri/mieru",
    "socks": "sublink/uri/socks",
    "tuic": "sublink/uri/tuic",
    "hysteria": "sublink/uri/hysteria",
    "hysteria2": "sublink/uri/hysteria2",
    "snell": "sublink/uri/snell",
    "wireguard": "sublink/uri/wireguard",
    "ssh": "sublink/uri/ssh",
}


def _sublink_link_body_slug(combo: ProxyCombination) -> str:
    return _SUBLINK_PROTO_BODIES.get(combo.proto.lower(), "sublink/uri/vless")


def _sublink_tls_slug(combo: ProxyCombination) -> str:
    # if str(combo.l3).lower() == "reality":
    #     return "sublink/uri/security/reality"
    return "sublink/uri/security/tls_http"


def _vmess_transport_slug(combo: ProxyCombination) -> str:
    transport = str(_transport_file(combo.transport) or "tcp").lower()
    slugs = {
        "tcp": "sublink/vmess/transport/tcp",
        "http": "sublink/vmess/transport/http",
        "ws": "sublink/vmess/transport/ws",
        "grpc": "sublink/vmess/transport/grpc",
        "httpupgrade": "sublink/vmess/transport/httpupgrade",
        "xhttp": "sublink/vmess/transport/xhttp",
    }
    return slugs.get(transport, "sublink/vmess/transport/tcp")


def _vmess_security_slug(combo: ProxyCombination) -> str:
    if str(combo.l3).lower() == "reality":
        return "sublink/vmess/security/reality"
    return "sublink/vmess/security/tls_http"


def _apply_sublink_vmess_placeholders(body: str, combo: ProxyCombination) -> str:
    replacements = {
        "__VMESS_TRANSPORT_SLUG__": _vmess_transport_slug(combo),
        "__VMESS_SECURITY_SLUG__": _vmess_security_slug(combo),
    }
    for placeholder, slug in replacements.items():
        body = body.replace(f"{{% include '{placeholder}' %}}", f"{{% include '{slug}' %}}")
    return body


def _apply_sublink_body_placeholders(body: str, combo: ProxyCombination) -> str:
    transport_slug = _sublink_transport_slug(combo.transport)
    tls_slug = _sublink_tls_slug(combo)
    body = body.replace("__TLS_SLUG__", tls_slug)
    body = body.replace("__TRANSPORT_SLUG__", transport_slug)

    return body


def render_sublink_link_template(combo: ProxyCombination) -> str:
    body_slug = _sublink_link_body_slug(combo)
    body = load_template_slug(body_slug)
    if body_slug in _URI_LINK_BODIES:
        body = _apply_sublink_body_placeholders(body, combo)
    elif body_slug == "sublink/vmess/base":
        body = _apply_sublink_vmess_placeholders(body, combo)
    return body


def build_sublink_client(combo: ProxyCombination) -> tuple[str, list[str]]:
    transport_slug = _sublink_transport_slug(combo.transport)
    body_slug = _sublink_link_body_slug(combo)
    tls_slug = _sublink_tls_slug(combo)
    slugs = ["client/tag", body_slug]
    if body_slug in _STANDALONE_URI_BODIES:
        slugs.append("sublink/uri/final_link_maker")
        content = load_template_slug(body_slug)
        return content, slugs
    if body_slug in _URI_LINK_BODIES:
        slugs.extend(
            [
                "sublink/uri/final_link_maker",
                tls_slug,
                transport_slug,
            ]
        )
        if transport_slug == "sublink/uri/transport/xhttp":
            slugs.extend(["sublink/uri/xhttp_extra", "sublink/xhttp_download_settings"])
    elif body_slug == "sublink/vmess/base":
        slugs.extend(
            [
                _vmess_transport_slug(combo),
                _vmess_security_slug(combo),
            ]
        )
        if _vmess_transport_slug(combo) == "sublink/vmess/transport/xhttp":
            slugs.extend(["sublink/vmess/xhttp_extra", "sublink/xhttp_download_settings"])
    content = render_sublink_link_template(combo)
    return content, slugs


def _xray_client_streams_slug(transport: str) -> str | None:
    mapped = _transport_file(transport)
    if not mapped:
        return None
    slug = f"xray/client/streams/{mapped}"
    try:
        load_template_slug(slug)
        return slug
    except FileNotFoundError:
        return "xray/client/streams/tcp"


def _xray_client_proto_slug(proto: str) -> str | None:
    mapped = _proto_file(proto)
    if not mapped:
        return None
    slug = f"xray/client/protocols/{mapped}"
    try:
        load_template_slug(slug)
        return slug
    except FileNotFoundError:
        return None


def build_xray_client_outbound(combo: ProxyCombination) -> tuple[str, list[str]]:
    proto_slug = _xray_client_proto_slug(combo.proto)
    stream_slug = _xray_client_streams_slug(combo.transport)
    if not proto_slug or not stream_slug:
        raise ValueError(f"Unsupported xray client preset: {combo.name}")
    security_slug = _xray_client_security_slug(combo)
    slugs = [
        proto_slug,
        stream_slug,
        security_slug,
        "client/tag",
        "xray/client/snippets/mux",
        "xray/client/snippets/fragment",
    ]
    shell_name = "outbound_xhttp" if str(combo.transport).lower() == "xhttp" else "outbound_v2ray"
    replacements = {
        "__PROTO_SLUG__": proto_slug,
        "__STREAM_SLUG__": stream_slug,
        "__SECURITY_SLUG__": security_slug,
    }
    if shell_name == "outbound_xhttp":
        replacements.update(_xhttp_with_replacements(combo))
    content = _render_shell("xray", shell_name, replacements)
    if shell_name != "outbound_xhttp" and str(combo.l3).lower() == "h3_quic":
        sec_inc = f"{{% include '{security_slug}' %}}"
        content = content.replace(sec_inc, '{% set alpns = ["h3"] %}\n    ' + sec_inc)
    return content, slugs


# Sing-box client outbounds reuse hiddify-core (same JSON dialect) unless a core-specific
# template is needed. Drivers resolve this marker to the proxy's hiddify-core client config.
USE_HIDDIFY_CORE_PLACEHOLDER = "{# use_hiddify_core() #}"
SKIP_UNSUPPORTED_PLACEHOLDER = '{# skip("unsupported") #}'
# rawhttp over TLS needs the http transport's "version": 1 (HTTP/1.1 over TLS), which hiddify-core has since 5.1.0
HIDDIFY_RAWHTTP_TLS_SKIP = (
    '{{ skip("rawhttp over TLS needs Hiddify 5.1+") if "rawhttp" in ctx.proxy.tag|lower and tls_layer != "http"'
    ' and not (ctx.platform.is_hiddify and ctx.platform.hiddify.version >= "5.1.0") }}'
)
_SKIP_UNSUPPORTED_RE = re.compile(r"""\{#\s*skip\s*\(\s*["']unsupported["']\s*\)\s*#\}""")
_SINGBOX_UNSUPPORTED_PROTOS = frozenset({"mieru"})
_SINGBOX_UNSUPPORTED_TRANSPORTS = frozenset({"xhttp", "splithttp"})


def template_skips_unsupported(template: str) -> bool:
    return bool(_SKIP_UNSUPPORTED_RE.search(template or ""))


def singbox_client_is_unsupported(*, proto: str = "", transport: str = "") -> bool:
    if str(proto or "").lower() in _SINGBOX_UNSUPPORTED_PROTOS:
        return True
    return _raw_transport(transport) in _SINGBOX_UNSUPPORTED_TRANSPORTS


def _with_hiddify_rawhttp_tls_skip(content: str) -> str:
    return content.replace(
        "{% block outbounds %}",
        "{% block outbounds %}\n"
        "{% set tls_layer = tls_layer if tls_layer is defined else ctx.proxy.tls_layer %}\n"
        f"{HIDDIFY_RAWHTTP_TLS_SKIP}",
        1,
    )


def _combo_title_is_rawhttp(combo: ProxyCombination) -> bool:
    if "rawhttp" in str(combo.name or "").lower():
        return True
    transport = _raw_transport(combo.transport)
    proto = str(combo.proto or "").lower()
    display = TRANSPORT_DISPLAY_NAME.get(transport, transport) if proto in V2RAY_GATEWAY_PROTOS else transport
    return str(display).lower() == "rawhttp"


def _is_rawhttp_with_tls(combo: ProxyCombination) -> bool:
    return _combo_title_is_rawhttp(combo) and tls_layer_from_l3(combo.l3) != "http"


def _singbox_outbound_stub(body: str) -> str:
    return f"{{% block outbounds %}}\n{body}\n{{% endblock %}}\n"


def build_singbox_client_outbound(combo: ProxyCombination) -> tuple[str, list[str]]:
    """Sing-box client outbounds are stubs: reuse hiddify-core, or skip unsupported proto/transport."""
    if singbox_client_is_unsupported(proto=combo.proto, transport=combo.transport):
        return _singbox_outbound_stub(SKIP_UNSUPPORTED_PLACEHOLDER), []
    return _singbox_outbound_stub(USE_HIDDIFY_CORE_PLACEHOLDER), []


def _build_mieru_hiddify_client_outbound(combo: ProxyCombination) -> tuple[str, list[str]]:
    """Mieru client outbound for hiddify-core (no TLS; sing-box skips this proto)."""
    proto_slug = f"{_HIDDIFY_CLIENT_ROOT}/client/protocols/mieru"
    tls_slug = _hiddify_client_tls_slug(combo)
    content = _render_shell(
        _HIDDIFY_CLIENT_ROOT,
        "outbound_general",
        {"__PROTO_SLUG__": proto_slug, "__TLS_SLUG__": tls_slug},
    )
    content = content.replace(f"{{% include '{tls_slug}' %}}", "")
    return content, [proto_slug]


def build_hiddify_client_outbound(combo: ProxyCombination) -> tuple[str, list[str]]:
    if _is_rawhttp_with_tls(combo):
        content, slugs = _build_hiddify_client_outbound(combo)
        return _with_hiddify_rawhttp_tls_skip(content), slugs
    return _build_hiddify_client_outbound(combo)


def _build_hiddify_client_outbound(combo: ProxyCombination) -> tuple[str, list[str]]:
    if _client_proto_file(combo.proto) == "mieru":
        return _build_mieru_hiddify_client_outbound(combo)
    proto_slug = _hiddify_client_proto_slug(combo)
    if not proto_slug:
        raise ValueError(f"Unsupported hiddify-core client preset: {combo.name}")
    if _client_proto_file(combo.proto) == "wireguard":
        content = _render_shell(_HIDDIFY_CLIENT_ROOT, "wireguard", {})
        return content, [proto_slug]
    if not _uses_v2ray_transport_client(combo):
        tls_slug = _hiddify_client_tls_slug(combo)
        shadowtls_slug = f"{_HIDDIFY_CLIENT_ROOT}/client/protocols/shadowtls"
        is_shadowtls_ss = _raw_transport(combo.transport) == "shadowtls" and _client_proto_file(combo.proto) == "ss"
        is_plain_ss = _skips_hiddify_client_tls(combo)
        slugs = [proto_slug]
        if _client_proto_file(combo.proto) == "open-connect":
            shell_name = "endpoint_general"
        else:
            shell_name = "outbound_general"
        replacements = {"__PROTO_SLUG__": proto_slug, "__TLS_SLUG__": tls_slug}
        if is_shadowtls_ss:
            shell_name = "outbound_with_detour"
            slugs.append(shadowtls_slug)
            replacements["__SHADOWTLS_SLUG__"] = shadowtls_slug
        elif not is_plain_ss:
            slugs.append(tls_slug)
        content = _render_shell(_HIDDIFY_CLIENT_ROOT, shell_name, replacements)
        if is_plain_ss:
            content = content.replace(f"{{% include '{tls_slug}' %}}", "")
        return content, slugs
    stream_slug = _hiddify_client_streams_slug(combo)
    if not stream_slug:
        raise ValueError(f"Unsupported hiddify-core client preset: {combo.name}")
    tls_slug = _hiddify_client_tls_slug(combo)
    shadowtls_slug = f"{_HIDDIFY_CLIENT_ROOT}/client/protocols/shadowtls"
    is_shadowtls_ss = _raw_transport(combo.transport) == "shadowtls" and _client_proto_file(combo.proto) == "ss"
    slugs = [proto_slug]
    if is_shadowtls_ss:
        slugs.append(shadowtls_slug)
    else:
        slugs.extend([stream_slug, tls_slug])
    shell_name = "outbound_with_detour" if is_shadowtls_ss else ("outbound_xhttp" if combo.transport.lower() == "xhttp" else "outbound_v2ray")
    replacements = {
        "__PROTO_SLUG__": proto_slug,
        "__STREAM_SLUG__": stream_slug,
        "__TLS_SLUG__": tls_slug,
    }
    if is_shadowtls_ss:
        replacements["__SHADOWTLS_SLUG__"] = shadowtls_slug
    if combo.transport.lower() == "xhttp":
        replacements.update(_xhttp_with_replacements(combo))
    content = _render_shell(_HIDDIFY_CLIENT_ROOT, shell_name, replacements)
    return content, slugs


_CLASH_V2RAY_PROTOS = frozenset({"vless", "vmess", "trojan"})
_CLASH_STANDALONE_PROTOS = frozenset({"ss", "hysteria2", "tuic", "hysteria", "anytls"})
_CLASH_UNSUPPORTED_TRANSPORTS = frozenset(
    {
        "faketls",
        "shadowtls",
        "custom",
        "ssh",
        "shadowsocks",
        "udp",
        "none",
    }
)


def _clash_client_proto_slug(combo: ProxyCombination) -> str | None:
    proto = _client_proto_file(combo.proto)
    if not proto:
        return None
    if combo.proto == "v2ray":
        # Shadowsocks + v2ray-plugin is not a first-class Clash type here.
        return None
    slug = f"clash/client/protocols/{proto}"
    try:
        load_template_slug(slug)
        return slug
    except FileNotFoundError:
        return None


def _clash_client_streams_slug(combo: ProxyCombination) -> str | None:
    mapped = _transport_file(combo.transport)
    if not mapped or mapped == "none":
        return None
    # Mihomo network "xhttp" is VLESS-only (wiki.metacubex.one transport docs).
    if mapped == "xhttp" and (_client_proto_file(combo.proto) or "") != "vless":
        return None
    slug = f"clash/client/streams/{mapped}"
    try:
        load_template_slug(slug)
        return slug
    except FileNotFoundError:
        return "clash/client/streams/tcp"


def supports_clash_preset(combo: ProxyCombination) -> bool:
    """True when Mihomo/Clash Meta can express this combo as a proxy entry."""
    proto = _client_proto_file(combo.proto)
    if not proto:
        return False
    if combo.proto == "v2ray":
        return False
    if is_hysteria2_webrtc(combo):
        # No release of Mihomo knows this obfs yet, and it refuses the whole config then
        return False
    if proto in _CLASH_V2RAY_PROTOS:
        if _raw_transport(combo.transport) in _CLASH_UNSUPPORTED_TRANSPORTS:
            return False
        if _raw_transport(combo.transport) == "xhttp" and proto != "vless":
            return False
        return _clash_client_streams_slug(combo) is not None and _clash_client_proto_slug(combo) is not None
    if proto in _CLASH_STANDALONE_PROTOS:
        # FakeTLS / ShadowTLS need Clash plugins we do not emit yet.
        if _raw_transport(combo.transport) in ("faketls", "shadowtls"):
            return False
        return _clash_client_proto_slug(combo) is not None
    return False


def build_clash_client_outbound(combo: ProxyCombination) -> tuple[str, list[str]]:
    """Mihomo/Clash Meta proxy entry (JSON subset; dumped as YAML for the subscription).

    Field names follow the sing-box → mihomo map in
    https://core-tutorial.argsment.com/compare/ and the VLESS→Clash converter
    (servername, client-fingerprint, reality-opts, ws + v2ray-http-upgrade, …).
    """
    proto_slug = _clash_client_proto_slug(combo)
    if not proto_slug:
        raise ValueError(f"Unsupported clash client preset: {combo.name}")
    proto = _client_proto_file(combo.proto) or ""
    tls_slug = "clash/client/tls/tls"
    if proto in _CLASH_V2RAY_PROTOS:
        stream_slug = _clash_client_streams_slug(combo)
        if not stream_slug:
            raise ValueError(f"Unsupported clash client transport: {combo.name}")
        slugs = [proto_slug, stream_slug, tls_slug, "client/tag"]
        content = _render_shell(
            "clash",
            "outbound_v2ray",
            {
                "__PROTO_SLUG__": proto_slug,
                "__STREAM_SLUG__": stream_slug,
                "__TLS_SLUG__": tls_slug,
            },
        )
        return content, slugs
    # tuic / hysteria2 embed their own sni / skip-cert-verify; ss has no TLS section.
    slugs = [proto_slug, "client/tag"]
    content = _render_shell(
        "clash",
        "outbound_general",
        {"__PROTO_SLUG__": proto_slug},
    )
    return content, slugs


def _builtin_client_core_entry(core: str, outbound: str) -> dict[str, Any]:
    return {
        "core": core,
        "version": "",
        "slug": f"client-{core}",
        "is_builtin": True,
        "outbounds_template": outbound,
    }


def _openvpn_client_configs() -> list[dict[str, Any]]:
    """OpenVPN: the Hiddify app / sing-box get an openvpn-client endpoint (sing-box reuses hiddify-core's), the OpenVPN
    apps a .ovpn (/openvpn, client core "openvpn"). No share link: no subscription app reads one."""
    return [
        _builtin_client_core_entry("singbox", _singbox_outbound_stub(USE_HIDDIFY_CORE_PLACEHOLDER)),
        _builtin_client_core_entry("hiddify-core", load_template_slug(preset_shell_slug(_HIDDIFY_CLIENT_ROOT, "client", "openvpn"), normalize=False)),
        _builtin_client_core_entry("sublink", "{# OpenVPN has no share link: its apps import the .ovpn from /openvpn #}"),
        _builtin_client_core_entry("openvpn", load_template_slug("openvpn/client/conf")),
        _builtin_client_core_entry("xray", "[]"),
        _builtin_client_core_entry("clash", "[]"),
    ]


def _vpn_endpoint_client_configs(proto: str, l3: str) -> list[dict[str, Any]]:
    """SSTP, IKEv2, MASQUE: a client endpoint for the Hiddify app / sing-box (sing-box reuses hiddify-core's). Only SSTP
    Standard has a share link: the link has no path."""
    endpoint = _render_shell(_HIDDIFY_CLIENT_ROOT, "vpn_endpoint", {"__PROTO_SLUG__": f"{_HIDDIFY_CLIENT_ROOT}/client/protocols/{proto}"})
    link = load_template_slug("sublink/uri/sstp", normalize=False) if proto == "sstp" and l3 == VPN_SNI_L3 else f"{{# {proto} has no share link #}}"
    return [
        _builtin_client_core_entry("singbox", _singbox_outbound_stub(USE_HIDDIFY_CORE_PLACEHOLDER)),
        _builtin_client_core_entry("hiddify-core", endpoint),
        _builtin_client_core_entry("sublink", link),
        _builtin_client_core_entry("xray", "[]"),
        _builtin_client_core_entry("clash", "[]"),
    ]


def build_all_client_configs(combo: ProxyCombination, server_core: str) -> list[dict[str, Any]]:
    """The client cores of a builtin preset: xray, singbox, hiddify-core, sublink, clash; WireGuard and OpenVPN also get
    their own file (.conf, .ovpn)."""
    if combo.proto in VPN_ENDPOINT_PROTOS:
        order = {name: idx for idx, name in enumerate(CLIENT_CORES)}
        vpn_configs = _openvpn_client_configs() if combo.proto == "openvpn" else _vpn_endpoint_client_configs(combo.proto, str(combo.l3))
        return sorted(vpn_configs, key=lambda c: order.get(c["core"], 99))
    configs: list[dict[str, Any]] = []

    if supports_xray_preset(combo):
        try:
            outbound, _slugs = build_xray_client_outbound(combo)
            configs.append(_builtin_client_core_entry("xray", outbound))
        except ValueError:
            pass
    elif (combo.proto or "").lower() == "hysteria2" and not is_hysteria2_webrtc(combo):
        # Xray has Hysteria 2 too (the "hysteria" outbound, version 2), not only the share link
        configs.append(_builtin_client_core_entry("xray", load_template_slug(preset_shell_slug("xray", "client", "outbound_hysteria2"), normalize=False)))
    elif _is_plain_ss2022(combo):
        # and plain Shadowsocks 2022
        configs.append(_builtin_client_core_entry("xray", load_template_slug(preset_shell_slug("xray", "client", "outbound_ss2022"), normalize=False)))

    outbound, _slugs = build_singbox_client_outbound(combo)
    configs.append(_builtin_client_core_entry("singbox", outbound))

    # Pair singbox's use_hiddify_core() stub with a real hiddify-core client config.
    if (
        supports_hiddify_preset(combo)
        or combo.proto in ("wireguard", "mieru")
        or supports_xray_preset(combo)
        or _is_rawhttp_with_tls(combo)
    ):
        try:
            outbound, _slugs = build_hiddify_client_outbound(combo)
            configs.append(_builtin_client_core_entry("hiddify-core", with_variant(outbound, combo)))
        except ValueError:
            if combo.proto == "mieru":
                configs.append(_builtin_client_core_entry("hiddify-core", "{% block outbounds %}\n{% endblock %}\n"))

    try:
        link, _slugs = build_sublink_client(combo)
        configs.append(_builtin_client_core_entry("sublink", with_variant(link, combo)))
    except (ValueError, FileNotFoundError):
        pass

    if combo.proto == "wireguard":  # the WireGuard apps' own format (/wireguard, client core "wireguard")
        configs.append(_builtin_client_core_entry("wireguard", load_template_slug("wireguard/client/conf")))

    if supports_clash_preset(combo):
        try:
            clash_outbound, _clash_slugs = build_clash_client_outbound(combo)
            configs.append(_builtin_client_core_entry("clash", clash_outbound))
        except ValueError:
            pass

    present = {c["core"] for c in configs}
    if "sublink" not in present:
        link = default_sublink_link_template()
        configs.append(_builtin_client_core_entry("sublink", link))
    for core in ("xray", "hiddify-core", "clash"):
        if core not in present and server_core in ("xray", "hiddify-core"):
            configs.append(_builtin_client_core_entry(core, "[]"))

    order = {name: idx for idx, name in enumerate(CLIENT_CORES)}
    configs.sort(key=lambda c: order.get(c["core"], 99))
    return configs

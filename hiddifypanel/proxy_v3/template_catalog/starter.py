"""The settings a new custom proxy starts from: those of the built-in proxy with the same protocol, transport and TLS.

A new proxy's form had a fixed VLESS + TCP + TLS client link and a server inbound without a protocol, whatever was
picked: every new Trojan, WireGuard or WebSocket proxy came out as "VLESS TCP TLS", and the server served nothing.
The built-in proxies are built from the template catalog for each combination; a new one takes the same templates.
"""

from __future__ import annotations

from typing import Any

from hiddifypanel.cache import CacheMode, cache
from hiddifypanel.models.custom_proxy import CustomProxyMode
from hiddifypanel.proxy_v3.builtin_proxy_sync.types import CustomProxyPreset

#: Server cores whose inbound templates the catalog builds (the others render nothing per proxy).
STARTER_CORES = ("xray", "hiddify-core")


def _value(item: Any) -> str:
    return str(getattr(item, "value", item) or "")


@cache.cache(600, modes=(CacheMode.settings, CacheMode.templates))
def _candidates(child_id: int) -> list[CustomProxyPreset]:
    """The built-in proxies a new one can start from (the whole catalog is built: kept 10 minutes, cleared with the
    settings and templates it is built from)."""
    from hiddifypanel.proxy_v3.custom_proxy_validate import server_block_warnings

    from .custom_proxy_presets import iter_custom_proxy_presets

    # Not the ones served by another proxy's inbound (the raw REALITY ones, by REALITY Termination): a copy of theirs
    # would have no inbound of its own. Nor one without client configs (REALITY Termination itself): a new proxy from it
    # would be left with the form's default VLESS TCP TLS link.
    return [
        p
        for p in iter_custom_proxy_presets(child_id)
        if p.mode != CustomProxyMode.no_inbound
        and p.client_cores
        and p.server_config.core in STARTER_CORES
        and not server_block_warnings(p.server_config.inbound_template, p.server_config.core)
    ]


def find_starter(
    proto: str,
    transport: str | None,
    tls_layer: str | None,
    server_core: str | None,
    *,
    mode: str | None = None,
    loose: str = "",
    child_id: int = 0,
) -> tuple[CustomProxyPreset | None, bool, list[dict[str, str]]]:
    """(preset, exact, the combinations the catalog has for ``proto``).

    ``tls_layer`` None: any TLS (a mode whose form has no TLS field, e.g. ip or SNI gateway: the admin cannot pick the
    built-in's one).

    ``exact``: the preset has this protocol, transport, TLS and server core (and ``mode``, when given: its templates are
    the mode's, e.g. no TLS on the server behind the L7 gateway). Without an exact one, ``loose`` says what may differ,
    from what the admin just changed: "tls" (the transport was picked: same transport and core, another TLS), "any"
    (the protocol was picked: the core first, then the transport, the mode and a TLS one preferred).
    """
    proto = (proto or "").lower()
    same_proto = [p for p in _candidates(child_id) if p.proto.lower() == proto]
    available = [{"transport": t, "tls_layer": layer, "core": c} for t, layer, c in sorted({(p.transport or "", p.tls_layer or "", p.server_config.core) for p in same_proto})]

    def best(rows: list[CustomProxyPreset]) -> CustomProxyPreset | None:
        # the mode and TLS picked, then a TLS one (not plain HTTP), an enabled one; the slug only to be stable
        rows = sorted(
            rows,
            key=lambda p: (
                bool(mode) and _value(p.mode) != mode,
                (p.tls_layer or "") != (tls_layer or ""),
                (p.tls_layer or "") == "http",
                not p.enable,
                p.slug,
            ),
        )
        return rows[0] if rows else None

    same_core = [p for p in same_proto if p.server_config.core == server_core]
    same_transport = [p for p in same_core if (p.transport or "") == (transport or "")]
    exact_rows = [p for p in same_transport if (tls_layer is None or (p.tls_layer or "") == tls_layer) and (not mode or _value(p.mode) == mode)]
    if exact_rows:
        return best(exact_rows), True, available
    if loose == "tls":  # the mode stays too (a protocol pick may need another, e.g. WireGuard only on its own port)
        return best([p for p in same_transport if not mode or _value(p.mode) == mode]), False, available
    if loose == "any":
        other_core_same_transport = [p for p in same_proto if (p.transport or "") == (transport or "")]
        return best(same_transport) or best(same_core) or best(other_core_same_transport) or best(same_proto), False, available
    return None, False, available


def starter_fields(preset: CustomProxyPreset, child_id: int = 0) -> dict[str, Any]:
    """The fields of the editor's form a new proxy takes from ``preset``: not its name, slug, path or domains.

    Fixed public ports (``ip`` mode) are free ones, as a duplicate gets: the built-in proxy already uses its own.
    """
    from hiddifypanel.models.custom_proxy import remap_to_free_ports

    server = preset.server_config
    tcp_ports, udp_ports = remap_to_free_ports(list(server.inbound_tcp_ports), list(server.inbound_udp_ports), child_id)
    return {
        "mode": _value(preset.mode),
        "proto": preset.proto,
        "transport": preset.transport or None,
        "tls_layer": preset.tls_layer or None,
        "l7_reverse_proto": preset.l7_reverse_proto,
        "download_tls_layer": preset.download_tls_layer,
        "download_domain_modes": list(preset.download_domain_modes),
        "categories": list(preset.categories),
        "domain_modes": list(preset.domain_modes),
        "server_config": {
            "core": server.core,
            "inbound_template": server.inbound_template,
            "template_slugs": list(server.template_slugs),
            "inbound_tcp_ports": tcp_ports,
            "inbound_udp_ports": udp_ports,
            "tcp_udp": _value(preset.tcp_udp),
            "download_tcp_udp": _value(preset.download_tcp_udp) or None,
        },
        "client_config": {
            "core_configs": [{"core": c.core, "version": c.version, "slug": c.slug, "outbounds_template": c.outbounds_template} for c in preset.client_cores],
        },
    }

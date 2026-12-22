"""A new custom proxy takes its templates from the built-in proxy with the same protocol, transport and TLS: the form's
own defaults were a VLESS + TCP + TLS link and a server inbound without a protocol, whatever was picked."""

from __future__ import annotations

from dataclasses import replace
from unittest import mock

from hiddifypanel.models.custom_proxy import CustomProxyMode, InboundTcpUdp
from hiddifypanel.proxy_v3.builtin_proxy_sync.types import CustomProxyPreset, PresetClientCore, PresetServerConfig
from hiddifypanel.proxy_v3.custom_proxy_validate import server_block_warnings
from hiddifypanel.proxy_v3.template_catalog import starter

INBOUND = "{% block inbounds %}{}{% endblock %}"


def preset(name, proto, transport, tls, core="xray", *, mode=CustomProxyMode.domains_l7_gateway, udp=(), enable=True):
    return CustomProxyPreset(
        name=name,
        slug=name.lower().replace(" ", "-"),
        enable=enable,
        mode=mode,
        proto=proto,
        transport=transport,
        tls_layer=tls,
        l7_reverse_proto="h1",
        categories=(),
        domain_modes=("direct-valid",),
        custom_path="p",
        server_config=PresetServerConfig(core=core, inbound_template=INBOUND, template_slugs=(), tag="t", inbound_udp_ports=udp),
        client_cores=(PresetClientCore(core="sublink", version="", slug="client-sublink", outbounds_template=f"{proto}://"),),
        tcp_udp=InboundTcpUdp.both,
    )


CATALOG = [
    preset("WS Trojan", "trojan", "ws", "tls_h1"),
    preset("WS Trojan HC", "trojan", "ws", "tls_h1", "hiddify-core"),
    preset("Raw Trojan", "trojan", "tcp", "http", mode=CustomProxyMode.ip),
    preset("WS VLess", "vless", "ws", "tls_h1"),
    preset("A WS VLess HTTP", "vless", "ws", "http"),
    preset("WireGuard HC", "wireguard", "other", "quic_tls", "hiddify-core", mode=CustomProxyMode.ip, udp=(51820,)),
]


def find(*args, **kwargs):
    with mock.patch.object(starter, "_candidates", mock.Mock(return_value=CATALOG)):
        return starter.find_starter(*args, **kwargs)


def test_the_exact_combination_and_the_server_core_preferred():
    p, exact, _ = find("trojan", "ws", "tls_h1", "hiddify-core")
    assert (p.name, exact) == ("WS Trojan HC", True)  # the same combination on xray is not taken
    assert find("trojan", "ws", "tls_h1", "xray")[0].name == "WS Trojan"


def test_another_protocol_takes_the_closest_combination():
    # the admin picked Trojan in a form on VLESS + WebSocket: the WebSocket Trojan, not nothing
    p, exact, _ = find("trojan", "ws", "tls", "xray", loose="any")
    assert (p.name, exact) == ("WS Trojan", False)
    # WireGuard has no WebSocket: its only one
    assert find("wireguard", "ws", "tls_h1", "xray", loose="any")[0].name == "WireGuard HC"


def test_a_picked_transport_and_core_stay():
    # the transport was picked: another TLS is fine, another transport or server core is not
    assert find("trojan", "ws", "tls", "xray", loose="tls")[0].name == "WS Trojan"
    assert find("trojan", "grpc", "tls", "xray", loose="tls")[0] is None
    assert find("vless", "ws", "tls_h1", "hiddify-core")[0] is None  # only an xray one: not exact for hiddify-core


def test_no_exact_combination_without_loose_is_nothing():
    p, exact, available = find("trojan", "grpc", "tls", "xray")
    assert (p, exact) == (None, False)
    assert {"transport": "ws", "tls_layer": "tls_h1", "core": "xray"} in available


def test_the_fields_keep_the_proxys_own_ports_free():
    with mock.patch("hiddifypanel.models.custom_proxy.used_server_ports", return_value={51820: "WireGuard HC"}):  # noqa: E501
        fields = starter.starter_fields(CATALOG[-1])
    assert fields["proto"] == "wireguard" and fields["mode"] == "ip"
    assert fields["server_config"]["inbound_udp_ports"] and fields["server_config"]["inbound_udp_ports"] != [51820]
    assert fields["client_config"]["core_configs"][0]["outbounds_template"] == "wireguard://"


def test_a_server_template_without_an_inbound_block_is_a_warning():
    assert server_block_warnings('{"listen": "127.0.0.1"}', "xray")[0]["code"] == "no_server_block"
    assert server_block_warnings(INBOUND, "xray") == []
    assert server_block_warnings("{% block endpoints %}{}{% endblock %}", "hiddify-core") == []
    assert server_block_warnings('{"listen": 1}', "telegram") == []  # a core that takes no block


def test_the_mode_counts_and_a_tls_one_is_preferred():
    # behind the L7 gateway the server template has no TLS: another mode is not the same templates
    assert find("vless", "ws", "tls_h1", "xray", mode="ip")[0] is None
    assert find("vless", "ws", "tls_h1", "xray", mode="domains_l7_gateway")[0].name == "WS VLess"
    # the closest one keeps TLS rather than plain HTTP (whatever the slugs' order)
    assert find("vless", "ws", "tls", "xray", loose="tls")[0].name == "WS VLess"


def test_a_protocol_pick_keeps_the_server_core_first():
    p, _, _ = find("trojan", "grpc", "tls", "hiddify-core", loose="any")
    assert p.server_config.core == "hiddify-core"


def test_a_transport_pick_keeps_the_mode():
    # a transport pick in IP mode does not jump to an L7 one (a protocol pick may: WireGuard is IP only)
    assert find("vless", "ws", "tls_h1", "xray", mode="ip", loose="tls")[0] is None
    assert find("vless", "ws", "tls_h1", "xray", mode="ip", loose="any")[0].name == "WS VLess"


def test_without_a_tls_pick_the_modes_own_tls_is_exact():
    # ip mode has no TLS field: the form still holds the previous pick's TLS, which the built-in does not have
    p, exact, _ = find("trojan", "tcp", None, "xray", mode="ip")
    assert (p.name, exact) == ("Raw Trojan", True)


def test_a_built_in_without_client_configs_is_not_a_starter():
    termination = replace(preset("Termination", "vless", "tcp", "tls", mode=CustomProxyMode.domains_sni_gateway), client_cores=())
    with mock.patch("hiddifypanel.proxy_v3.template_catalog.custom_proxy_presets.iter_custom_proxy_presets", return_value=[termination, CATALOG[0]]):
        assert starter._candidates.__wrapped__(0) == [CATALOG[0]]

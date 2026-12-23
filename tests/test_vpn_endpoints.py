"""SSTP, IKEv2 and MASQUE: hiddify-core's VPN server endpoints and the client endpoints that connect to them."""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import json5
import pytest
from flask import Flask
from jinja2 import ChoiceLoader, DictLoader, Environment, FileSystemLoader, StrictUndefined, Undefined

from hiddifypanel import hutils
from hiddifypanel.cache import cache
from hiddifypanel.database import db
from hiddifypanel.models import Domain, DomainType
from hiddifypanel.models.custom_proxy import CustomProxy, CustomProxyMode, used_server_ports
from hiddifypanel.models.proxy import ProxyProto
from hiddifypanel.proxy_v3.config_builder import dump
from hiddifypanel.proxy_v3.context_vars.builder.utils import fix_duplicate_json_commas, protocol_config_map, tls_layer_config_map
from hiddifypanel.proxy_v3.context_vars.platform import PlatformVar
from hiddifypanel.proxy_v3.context_vars.version import TemplateVersion
from hiddifypanel.proxy_v3.custom_proxy_ports import firewall_protocols_for_proxy, ports_for_proxy_row
from hiddifypanel.proxy_v3.template_catalog import custom_proxy_presets as presets

UUID = "01234567-89ab-cdef-0123-456789abcdef"
PROTOS = ("sstp", "ikev2", "masque")
APP = "HiddifyNext/6.2.1 (android) like ClashMeta v2ray sing-box"


class Skipped(Exception):
    pass


class TemplateLoader(FileSystemLoader):
    def get_source(self, environment, template):
        return super().get_source(environment, template if template.endswith(".j2") else template + ".j2")


@pytest.fixture(scope="module")
def catalog():
    with patch.object(presets, "hconfig", return_value=""):
        rows = {}
        for slot in presets.iter_grouped_preset_slots():
            proto = slot.primary.proto
            if proto in PROTOS:
                server, slugs = presets.build_hiddify_inbound_template(slot.primary)
                rows[proto + {"tls_h2": "-h2", "tls_h1": "-safe"}.get(slot.primary.l3, "")] = presets._build_preset(slot, "hiddify-core", server, slugs)
        return rows


def render(template, preset, *, core="6.2.1", ua=APP, users=(UUID,), trusted=True, usable=True, udp_ports=None, undefined=StrictUndefined, side="server"):
    def skip(reason=""):
        raise Skipped(reason)

    root = Path(presets.__file__).resolve().parents[1] / "proxy_templates"
    tags = {"hiddify-core/server/tag": "vpn", "hiddify-core/client/tag": "vpn", "sublink/tag": "vpn"}
    if preset.mode == CustomProxyMode.domains_l7_gateway:
        tags["hiddify-core/client/tls/tls_http"] = '"tls": {"enabled": true}'
    env = Environment(loader=ChoiceLoader([DictLoader(tags), TemplateLoader(root)]), undefined=undefined)
    env.filters["trim_no_line"] = lambda value: " ".join(str(value).split())
    env.filters["urlencoded"] = lambda v: "&".join(f"{k}={x}" for k, x in v.items() if x) if isinstance(v, dict) else str(v)
    env.globals["skip"] = skip
    tcp, udp = list(preset.server_config.inbound_tcp_ports), list(udp_ports or preset.server_config.inbound_udp_ports)
    domain_cert = SimpleNamespace(is_trusted=trusted, is_usable=usable, cert_lines=["DOMAIN CERT"], key_lines=["DOMAIN KEY"], public_key_sha256="DOMAIN PIN")
    if preset.mode != CustomProxyMode.ip:
        tcp, udp = [48000] if tcp_udp(preset) != "udp" else [], [48000] if tcp_udp(preset) != "tcp" else []
        if side == "client":  # the gateway's port, not the server's own
            tcp, udp = [443] * len(tcp), [443] * len(udp)
    proxy = SimpleNamespace(
        mode=preset.mode, path=preset.custom_path, proto=preset.proto, server="vpn.example", domain=SimpleNamespace(sni="own.example", cert=domain_cert),
        tcp_ports=tcp, udp_ports=udp, tcp_port=(tcp or [0])[0], udp_port=(udp or [0])[0], port=(tcp or udp)[0],
    )
    parser = hutils.flask.parse_user_agent.__globals__
    uncached = getattr(parser["__parse_user_agent"], "__wrapped__", parser["__parse_user_agent"])
    with patch.dict(parser, {"__parse_user_agent": uncached}):  # without the Redis cache
        platform = PlatformVar.from_user_agent(ua)
    cert = SimpleNamespace(
        server_name="vpn.example", is_trusted=trusted, is_usable=usable, cert_lines=["CERT"], key_lines=["KEY"], public_key_sha256="PIN", pinnedPeerCertSha256=[]
    )
    ctx = SimpleNamespace(
        proxy=proxy,
        user=SimpleNamespace(uuid=UUID),
        users=[SimpleNamespace(uuid=u) for u in users],
        shared_cert=cert,
        vpn_cert=cert if preset.mode == CustomProxyMode.ip else SimpleNamespace(**vars(domain_cert), server_name="own.example"),
        platform=SimpleNamespace(hiddifycore_version=TemplateVersion(core), hiddify=platform.hiddify, singbox=platform.singbox, is_hiddify=platform.is_hiddify),
    )
    ctx.iter_ctx_domains = lambda: iter([ctx])
    return env.from_string(template).render(ctx=ctx)


def tcp_udp(preset):
    return str(preset.tcp_udp.value)


def endpoint(text):
    return json5.loads(fix_duplicate_json_commas("[" + text + "]"))[0]


def served(template, preset, **case):
    """False when the template skips itself or has no domain it could serve."""
    try:
        return bool(render(template, preset, **case).strip())
    except Skipped:
        return False


def client_template(preset, core):
    return next(c.outbounds_template for c in preset.client_cores if c.core == core)


def test_only_ikev2_has_ports_of_its_own(catalog):
    """A port scan finds those; SSTP and MASQUE are on 443 only."""
    assert set(catalog) == {"ikev2", "sstp", "sstp-safe", "masque", "masque-h2"}
    assert {k for k, p in catalog.items() if p.server_config.inbound_tcp_ports or p.server_config.inbound_udp_ports} == {"ikev2"}


@pytest.mark.parametrize("proto", PROTOS)
def test_its_own_switch_decides_alone(catalog, proto):
    # not the QUIC or HTTP one
    assert ProxyProto(proto) in protocol_config_map
    assert catalog[proto].tls_layer not in {layer.value for layer in tls_layer_config_map}


def test_ikev2_uses_the_standard_ports_the_systems_clients_know(catalog):
    server = endpoint(render(catalog["ikev2"].server_config.inbound_template, catalog["ikev2"]))
    client = endpoint(render(client_template(catalog["ikev2"], "hiddify-core"), catalog["ikev2"]))
    assert (server["listen_port"], server["nat_traversal_port"]) == (500, 4500)
    assert client["server_port"] == 4500
    assert server["mtu"] == 1280
    assert client["remote_id"] == "vpn.example"
    assert "local_id" not in server  # it answers with the address the client asked for, IPv4 or IPv6


def test_ikev2_works_on_one_port_an_admin_chose(catalog):
    server = endpoint(render(catalog["ikev2"].server_config.inbound_template, catalog["ikev2"], udp_ports=[7000]))
    client = endpoint(render(client_template(catalog["ikev2"], "hiddify-core"), catalog["ikev2"], udp_ports=[7000]))
    assert (server["listen_port"], server["nat_traversal_port"], client["server_port"]) == (7000, 7000, 7000)


def test_ikev2_falls_back_to_tcp_for_the_app(catalog):
    preset = catalog["ikev2"]
    assert (tcp_udp(preset), preset.server_config.inbound_tcp_ports) == ("both", (4500,))
    server = endpoint(render(preset.server_config.inbound_template, preset))
    client = endpoint(render(client_template(preset, "hiddify-core"), preset))
    assert (server["tcp_encapsulation"], server["tcp_port"]) == (True, 4500)
    # UDP first: tcp_fallback is only tried when the server does not answer there
    assert (client["transport"], client["tcp_fallback"], client["tcp_fallback_port"]) == ("udp_encapsulation", True, 4500)
    udp_only = replace(preset, server_config=replace(preset.server_config, inbound_tcp_ports=()))
    assert not {"tcp_encapsulation", "tcp_port"} & set(endpoint(render(preset.server_config.inbound_template, udp_only)))
    assert not {"tcp_fallback", "tcp_fallback_port"} & set(endpoint(render(client_template(preset, "hiddify-core"), udp_only)))


def test_ikev2_takes_what_windows_offers_but_last(catalog):
    server = endpoint(render(catalog["ikev2"].server_config.inbound_template, catalog["ikev2"]))
    for key, weak in (("ike_proposals", "modp1024"), ("esp_proposals", "sha1")):
        assert [weak in proposal.split("-") for proposal in server[key]] == [False, False, True]


@pytest.mark.parametrize("proto", PROTOS)
def test_the_client_logs_in_as_the_server_expects(catalog, proto):
    server = endpoint(render(catalog[proto].server_config.inbound_template, catalog[proto]))
    client = endpoint(render(client_template(catalog[proto], "hiddify-core"), catalog[proto]))
    assert (server["type"], client["type"]) == (f"{proto}-server", f"{proto}-client")
    assert {"username": client["username"], "password": client["password"]} in server["users"]


def test_the_servers_do_not_share_a_subnet(catalog):
    addresses = [endpoint(render(catalog[p].server_config.inbound_template, catalog[p]))["address"] for p in PROTOS]
    assert len({a[0] for a in addresses} | {"10.93.0.1/16", "10.94.0.1/16"}) == 5
    # and IPv6, or a user's IPv6 traffic would go around the VPN
    assert len({a[1] for a in addresses if ":" in a[1]}) == 3


@pytest.mark.parametrize("proto", PROTOS)
@pytest.mark.parametrize("case", [{"core": "5.9.11"}, {"users": ()}, {"usable": False}])
def test_a_server_that_could_not_run_or_would_be_open_is_not_served(catalog, proto, case):
    template = catalog[proto].server_config.inbound_template
    assert served(template, catalog[proto]) and not served(template, catalog[proto], **case)


@pytest.mark.parametrize("proto", PROTOS)
def test_no_client_config_without_the_servers_certificate(catalog, proto):
    template = client_template(catalog[proto], "hiddify-core")
    assert served(template, catalog[proto]) and not served(template, catalog[proto], usable=False)


@pytest.mark.parametrize("proto", PROTOS)
def test_an_app_that_does_not_know_the_endpoint_does_not_get_it(catalog, proto):
    template = client_template(catalog[proto], "hiddify-core")
    # hiddify-core 5.9 is sing-box 1.15 as well, without these clients
    for ua in ("HiddifyNext/5.9.15 (android) sing-box 1.15.0", "SFA/1.14.0 (Build 1; sing-box 1.14.0)"):
        with pytest.raises(Skipped):
            render(template, catalog[proto], ua=ua)
    render(template, catalog[proto], ua="SFA/1.15.0 (Build 1; sing-box 1.15.0)")


@pytest.mark.parametrize("proto,network", [("sstp", "tcp"), ("masque", "both")])
def test_on_443_behind_the_sni_gateway(catalog, proto, network):
    preset = catalog[proto]
    assert (preset.mode, tcp_udp(preset)) == (CustomProxyMode.domains_sni_gateway, network)
    server = endpoint(render(preset.server_config.inbound_template, preset))
    # the gateway sends the PROXY protocol, so nobody else may reach the port
    assert (server["type"], server["listen"], server["proxy_protocol"]) == (f"{proto}-server", "127.0.0.1", True)
    assert (server["tls"]["server_name"], server["tls"]["certificate"]) == ("own.example", ["DOMAIN CERT"])
    client = endpoint(render(client_template(preset, "hiddify-core"), preset, side="client", trusted=False))
    assert (client["server_port"], client["tls"]["server_name"]) == (443, "own.example")
    assert client["tls"]["certificate_public_key_sha256"] == ["DOMAIN PIN"]


def test_masque_h2_by_its_path_on_any_domain(catalog):
    preset = catalog["masque-h2"]
    assert (preset.mode, tcp_udp(preset), preset.l7_reverse_proto) == (CustomProxyMode.domains_l7_gateway, "tcp", "h1")
    assert set(preset.domain_modes) == {"direct-valid", "relay-valid"}  # a CDN does not pass CONNECT-IP
    server = endpoint(render(preset.server_config.inbound_template, preset, usable=False))
    client = endpoint(render(client_template(preset, "hiddify-core"), preset, side="client", usable=False))
    assert (server["listen"], server["proxy_protocol"], server["version"]) == ("127.0.0.1", True, [1])
    assert "tls" not in server  # HAProxy ends it
    assert (client["server_port"], client["version"], client["tls"]["enabled"]) == (443, 2, True)
    assert client["path"] == server["path"] == f"/{preset.custom_path}/{{target}}/{{ipproto}}/" and preset.custom_path


def test_masque_uses_a_path_of_its_own(catalog):
    for key in ("masque", "masque-h2"):
        preset = catalog[key]
        server = endpoint(render(preset.server_config.inbound_template, preset))
        client = endpoint(render(client_template(preset, "hiddify-core"), preset, side="client"))
        assert client["path"] == server["path"] == f"/{preset.custom_path}/{{target}}/{{ipproto}}/" and preset.custom_path


SAFE = {"core": "6.3.0", "ua": APP.replace("6.2.1", "6.3.0")}


def test_sstp_safe_by_its_path_on_any_domain(catalog):
    preset = catalog["sstp-safe"]
    assert (preset.name, catalog["sstp"].name) == ("SSTP Safe HC", "SSTP Standard HC")
    assert (preset.mode, tcp_udp(preset), preset.l7_reverse_proto, preset.tls_layer) == (CustomProxyMode.domains_l7_gateway, "tcp", "h1", "tls_h1")
    assert set(preset.domain_modes) == {"direct-valid", "relay-valid"}  # a CDN does not pass SSTP
    server = endpoint(render(preset.server_config.inbound_template, preset, usable=False, **SAFE))
    client = endpoint(render(client_template(preset, "hiddify-core"), preset, side="client", usable=False, **SAFE))
    assert (server["listen"], server["proxy_protocol"]) == ("127.0.0.1", True)
    assert server["tls"] == {"enabled": False}  # HAProxy ends it: nothing is encrypted twice
    assert (client["server_port"], client["tls"]["enabled"]) == (443, True)
    assert client["path"] == server["path"] == f"/{preset.custom_path}/sstp" and preset.custom_path
    # the standard path for Windows, which cannot use another
    standard = catalog["sstp"]
    assert "path" not in endpoint(render(standard.server_config.inbound_template, standard, **SAFE))
    assert "path" not in endpoint(render(client_template(standard, "hiddify-core"), standard, side="client", **SAFE))


def test_sstp_safe_only_where_the_core_knows_the_path(catalog):
    """An unknown field would break the whole config of the core and of the app."""
    preset = catalog["sstp-safe"]
    server, client = preset.server_config.inbound_template, client_template(preset, "hiddify-core")
    assert served(server, preset, **SAFE) and not served(server, preset, core="6.2.1")
    assert not served(server, preset, core="6.3.0", users=())
    assert served(client, preset, **SAFE)
    for ua in (APP, "SFA/1.16.0 (Build 1; sing-box 1.16.0)"):
        assert not served(client, preset, ua=ua)
    assert "sstp://" not in client_template(preset, "sublink")


def test_the_sstp_link_on_443(catalog):
    link = render(client_template(catalog["sstp"], "sublink"), catalog["sstp"], undefined=Undefined, side="client").strip()
    assert link == f"sstp://{UUID}:{UUID}@vpn.example:443/?sni=own.example#vpn"


def test_an_untrusted_certificate_is_pinned(catalog):
    def client(proto, trusted):
        return endpoint(render(client_template(catalog[proto], "hiddify-core"), catalog[proto], trusted=trusted))

    assert client("ikev2", False)["certificate"] == ["CERT"] and "certificate" not in client("ikev2", True)
    for proto in ("sstp", "masque"):
        assert client(proto, False)["tls"]["certificate_public_key_sha256"] == ["DOMAIN PIN"]
        assert "insecure" not in client(proto, True)["tls"]


class Settings(dict):
    def __call__(self, key, child_id=0):
        return self.get(str(key), "")


@pytest.fixture
def server():
    """A panel database with the built-in IKEv2 proxy, switched on, on a server with hiddify-core 6.2.1."""
    app = Flask("vpn-test")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    settings = Settings(ikev2_enable=True, sstp_enable=True, hysteria_enable=True, quic_enable=True, wireguard_enable=False, wireguard_port="4500")
    platform = SimpleNamespace(hiddifycore_version=TemplateVersion("6.2.1"))
    with (
        app.app_context(),
        patch("hiddifypanel.models.config.hconfig", settings),
        patch("hiddifypanel.proxy_v3.context_vars.server_platform_var.get_server_platform_var", lambda: platform),
        patch("flask_babel.gettext", str),
    ):
        db.create_all()
        yield SimpleNamespace(settings=settings, platform=platform, ikev2=add_proxy("ikev2", [500, 4500], [4500], is_builtin=True))
        db.session.remove()
        db.drop_all()


def add_proxy(proto, udp, tcp=(), *, is_builtin=False):
    row = CustomProxy(
        child_id=0, name=proto, slug=proto, mode=CustomProxyMode.ip, proto=ProxyProto(proto), transport="other", tls_layer="tls",
        server_core="hiddify-core", is_builtin=is_builtin, server_inbound_tcp_udp="both" if tcp else "udp",
        server_inbound_tcp_ports=list(tcp), server_inbound_udp_ports=udp,
    )
    row.enable = True
    db.session.add(row)
    db.session.flush()
    return row


def test_ikev2_is_served_when_its_ports_are_free(server):
    add_proxy("hysteria2", [7000])
    assert server.ikev2.enable


def test_ikev2_gives_way_to_a_service_on_its_ports(server):
    server.settings["wireguard_enable"] = True
    assert not server.ikev2.enable
    assert server.ikev2.blocked_parent_enables()[0]["label"] == "UDP 4500 (WireGuard)"
    server.settings["wireguard_enable"] = False
    other = add_proxy("hysteria2", [500])
    assert [b["label"] for b in server.ikev2.blocked_parent_enables()] == ["UDP 500 (hysteria2)"]
    other.enable = False
    db.session.flush()
    assert server.ikev2.enable


def test_ikev2_gives_way_to_a_program_outside_the_panel(server, tmp_path):
    ports = tmp_path / "foreign-udp-ports"
    with patch("hiddifypanel.models.custom_proxy.FOREIGN_PORTS_DIR", tmp_path):
        assert server.ikev2.enable  # a manager that does not write the file
        ports.write_text("500 charon\n4500 charon\n")
        assert [b["label"] for b in server.ikev2.blocked_parent_enables()] == ["UDP 500 (charon)", "UDP 4500 (charon)"]
        ports.write_text("")
        assert server.ikev2.enable


def test_ikev2_only_loses_the_tcp_fallback_when_its_tcp_port_is_taken(server, tmp_path):
    def protocols():
        ports = ports_for_proxy_row(server.ikev2)
        assert firewall_protocols_for_proxy(server.ikev2) == [p for p, used in (("tcp", ports.tcp_ports), ("udp", ports.udp_ports)) if used]
        assert server.ikev2.enable and ports.udp_ports == [500, 4500]
        return ports.tcp_ports

    assert protocols() == [4500]
    other = add_proxy("vless", [], [4500])
    other.server_inbound_tcp_udp = "tcp"
    assert protocols() == []
    other.enable = False
    db.session.flush()
    assert protocols() == [4500]
    domain = Domain(domain="a.example", mode=DomainType.direct, child_id=0, http_port=4500)
    db.session.add(domain)
    db.session.flush()
    assert protocols() == []
    domain.http_port = None
    db.session.flush()
    with patch("hiddifypanel.models.custom_proxy.FOREIGN_PORTS_DIR", tmp_path):
        (tmp_path / "foreign-tcp-ports").write_text("4500 sshd\n")
        assert protocols() == []


def test_ikev2_gives_way_to_a_domain_with_its_own_quic_port(server):
    db.session.add(Domain(domain="a.example", mode=DomainType.direct, child_id=0, tls_port=4500))
    db.session.flush()
    assert [b["label"] for b in server.ikev2.blocked_parent_enables()] == ["UDP 4500 (a.example)"]


def test_an_older_core_serves_none_of_them(server):
    server.platform.hiddifycore_version = TemplateVersion("5.9.11")
    assert not server.ikev2.enable and not add_proxy("sstp", [], is_builtin=True).enable
    assert add_proxy("hysteria2", [7000]).enable


def test_ikev2_reserves_its_ports_only_while_it_is_served(server):
    assert {500, 4500} <= set(used_server_ports(0))
    server.settings["ikev2_enable"] = False
    assert not {500, 4500} & set(used_server_ports(0))


def test_a_program_that_takes_a_port_clears_the_cached_proxies(tmp_path):
    """The proxies are cached for minutes, and no database change tells that another program came."""
    store, cleared = {}, []
    client = SimpleNamespace(getset=lambda key, value: (store.get(key), store.update({key: value.encode()}))[0])
    with (
        patch.object(cache, "client", client),
        patch.object(cache, "invalidate", lambda *modes: cleared.append(modes)),
        patch("hiddifypanel.hutils.node.child.schedule_notify_parent_config_changed", lambda: None),
        patch("hiddifypanel.models.custom_proxy.FOREIGN_PORTS_DIR", tmp_path),
    ):

        def clears():
            cleared.clear()
            dump._refresh_foreign_ports()
            return bool(cleared)

        assert clears() and not clears()  # nothing known yet, then no change
        (tmp_path / "foreign-tcp-ports").write_text("4500 sshd\n")
        assert clears() and not clears()
        (tmp_path / "foreign-tcp-ports").write_text("")
        assert clears() and not clears()

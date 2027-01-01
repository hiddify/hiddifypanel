"""Hysteria2 WebRTC: a built-in proxy beside Hysteria2, with the obfuscation ``webrtc`` of hiddify-core 6.4."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import json5
import pytest
from jinja2 import ChoiceLoader, DictLoader, Environment, FileSystemLoader, Undefined

from hiddifypanel import hutils
from hiddifypanel.models.custom_proxy import CustomProxy, CustomProxyMode
from hiddifypanel.models.proxy import ProxyProto
from hiddifypanel.proxy_v3.context_vars.builder.utils import fix_duplicate_json_commas
from hiddifypanel.proxy_v3.context_vars.platform import PlatformVar
from hiddifypanel.proxy_v3.context_vars.version import TemplateVersion
from hiddifypanel.proxy_v3.template_catalog import custom_proxy_presets as presets

UUID = "01234567-89ab-cdef-0123-456789abcdef"
APP = "HiddifyNext/6.4.0 (android) like ClashMeta v2ray sing-box"
OLD_APP = "HiddifyNext/6.3.0 (android) like ClashMeta v2ray sing-box"
BROWSER = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0 Safari/537.36"


class Skipped(Exception):
    pass


class TemplateLoader(FileSystemLoader):
    def get_source(self, environment, template):
        return super().get_source(environment, template if template.endswith(".j2") else template + ".j2")


@pytest.fixture(scope="module")
def catalog():
    with patch.object(presets, "hconfig", return_value=""):
        return {
            p.slug: p
            for slot in presets.iter_grouped_preset_slots()
            if slot.primary.proto == "hysteria2"
            for p in [presets._build_preset(slot, "hiddify-core", *presets.build_hiddify_inbound_template(slot.primary))]
        }


@pytest.fixture
def webrtc(catalog):
    return catalog["hysteria2-webrtc-hc"]


@pytest.fixture
def plain(catalog):
    return catalog["hysteria2-quic-hc"]


def render(template, preset, *, core="6.4.0", ua=APP, obfs=True):
    def skip(reason=""):
        raise Skipped(reason)

    root = Path(presets.__file__).resolve().parents[1] / "proxy_templates"
    stubs = {
        "hiddify-core/server/tag": "hy2", "hiddify-core/client/tag": "hy2", "sublink/tag": "hy2",
        "hiddify-core/server/tls/tls": '"tls": {"enabled": true}', "hiddify-core/client/tls/shared_cert_tls": '"tls": {"enabled": true}',
        "hiddify-core/client/snippets/finalmask": "", "hiddify-core/server/snippets/inbound_meta": "", "hiddify-core/server/snippets/multiplex": "",
        "hiddify-core/server/snippets/listen": '"listen_port": {{ ctx.proxy.udp_port }}',
    }
    env = Environment(loader=ChoiceLoader([DictLoader(stubs), TemplateLoader(root)]), undefined=Undefined)
    env.filters["trim_no_line"] = lambda value: " ".join(str(value).split())
    env.filters["urlencoded"] = lambda v: "&".join(f"{k}={x}" for k, x in v.items() if x) if isinstance(v, dict) else str(v)
    env.globals["skip"] = skip
    parser = hutils.flask.parse_user_agent.__globals__
    uncached = getattr(parser["__parse_user_agent"], "__wrapped__", parser["__parse_user_agent"])
    with patch.dict(parser, {"__parse_user_agent": uncached}):  # without the Redis cache
        platform = PlatformVar.from_user_agent(ua)
    port = preset.server_config.inbound_udp_ports[0]
    ctx = SimpleNamespace(
        proxy=SimpleNamespace(server="hy2.example", udp_port=port, port=port, udp_port_ranges=[port], domain=SimpleNamespace()),
        user=SimpleNamespace(uuid=UUID),
        users=[SimpleNamespace(uuid=UUID)],
        hconfig=SimpleNamespace(hysteria_obfs_enable=obfs, hysteria_up_mbps=100, hysteria_down_mbps=200, proxy_path="path"),
        shared_cert=SimpleNamespace(server_name="hy2.example", is_trusted=True),
        platform=SimpleNamespace(
            hiddifycore_version=TemplateVersion(core), hiddify=platform.hiddify, is_hiddify=platform.is_hiddify, is_browser=platform.is_browser
        ),
    )
    ctx.iter_ctx_domains = lambda: iter([ctx])
    return env.from_string(template).render(ctx=ctx)


def config(text):
    return json5.loads(fix_duplicate_json_commas("[" + text + "]"))[0]


def client_template(preset, core):
    return next(c.outbounds_template for c in preset.client_cores if c.core == core)


def test_it_is_a_proxy_of_its_own_beside_hysteria2(catalog, webrtc, plain):
    assert len(catalog) == 2
    assert webrtc.name == "Hysteria 2 WebRTC HC"
    assert (webrtc.mode, webrtc.proto, webrtc.tcp_udp.value) == (CustomProxyMode.ip, "hysteria2", "udp")
    assert webrtc.server_config.inbound_udp_ports != plain.server_config.inbound_udp_ports
    assert "webrtc" in webrtc.categories and "webrtc" not in plain.categories
    # the same switches decide for both
    assert (webrtc.tls_layer, webrtc.domain_modes) == (plain.tls_layer, plain.domain_modes)


@pytest.mark.parametrize("obfs", [True, False])
def test_server_and_client_agree(webrtc, plain, obfs):
    """WebRTC does not follow the Salamander switch: without an obfuscation it would be the plain one."""
    for preset, expected in ((webrtc, "webrtc"), (plain, "salamander" if obfs else None)):
        server = config(render(preset.server_config.inbound_template, preset, obfs=obfs))
        client = config(render(client_template(preset, "hiddify-core"), preset, obfs=obfs))
        assert server.get("obfs") == client.get("obfs") == ({"type": expected, "password": "path"} if expected else None)
        assert server["listen_port"] == client["server_port"]
        link = render(client_template(preset, "sublink"), preset, obfs=obfs)
        assert (f"obfs={expected}&obfs-password=path" in link) if expected else ("obfs" not in link)


def test_an_older_core_does_not_get_the_inbound(webrtc, plain):
    with pytest.raises(Skipped):
        render(webrtc.server_config.inbound_template, webrtc, core="6.3.0")
    render(plain.server_config.inbound_template, plain, core="6.3.0")


@pytest.mark.parametrize("ua", [OLD_APP, "SFA/1.15.0 (Build 1; sing-box 1.15.0)", "v2rayNG/1.10.0"])
def test_an_app_that_does_not_know_it_does_not_get_it(webrtc, plain, ua):
    for core in ("hiddify-core", "sublink"):
        with pytest.raises(Skipped):
            render(client_template(webrtc, core), webrtc, ua=ua)
        render(client_template(plain, core), plain, ua=ua)


def test_the_link_is_there_to_copy_in_a_browser(webrtc):
    assert "obfs=webrtc" in render(client_template(webrtc, "sublink"), webrtc, ua=BROWSER)


def test_xray_and_clash_do_not_get_it(webrtc, plain):
    for core in ("xray", "clash"):
        assert client_template(webrtc, core) == "[]"
        assert "hysteria" in client_template(plain, core)


@pytest.mark.parametrize("core,categories,blocked", [("6.3.0", ["webrtc"], True), ("6.4.0", ["webrtc"], False), ("6.3.0", ["quic"], False)])
def test_the_panel_says_which_core_it_needs(core, categories, blocked):
    row = CustomProxy(proto=ProxyProto.hysteria2, categories=categories, mode=CustomProxyMode.ip)
    with patch("hiddifypanel.proxy_v3.context_vars.server_platform_var.get_server_platform_var", return_value=SimpleNamespace(hiddifycore_version=TemplateVersion(core))):
        labels = [b["label"] for b in row._core_server_blocks()]
    assert labels == (["Hiddify Core 6.4.0+"] if blocked else [])


def test_an_upgraded_panel_gets_it():
    """The presets are only synced after a migration: without a version above 219 (the one before it) it would be missing."""
    from hiddifypanel.panel import init_db

    assert init_db.latest_db_version() >= 220

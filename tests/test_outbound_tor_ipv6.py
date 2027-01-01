"""Tor connects over IPv4 by default: on a server without IPv4 the hiddify-core config makes it use IPv6 only."""

from __future__ import annotations

from ipaddress import ip_address
from pathlib import Path
from unittest import mock

import json5
import pytest
from jinja2 import Environment, FileSystemLoader

from hiddifypanel.models.outbound import OutboundMode
from hiddifypanel.proxy_v3 import outbounds as ob

BASE = Path(ob.__file__).parent / "proxy_templates" / "hiddify-core" / "server" / "base"
IPV6_ONLY = {"ClientUseIPv6": "1", "ClientUseIPv4": "0"}


def rendered(mode: OutboundMode, routes: set[int]) -> dict:
    with mock.patch.object(ob.net, "has_route", side_effect=lambda version: version in routes):
        item = ob.OutboundVar(id=1, name=str(mode), mode=str(mode), is_default=False, xray_tag=str(mode), singbox_tag=str(mode), custom=True, native=True, runs_in="singbox", torrc=ob._torrc(mode))
    template = Environment(loader=FileSystemLoader(BASE)).get_template("outbounds.j2")
    entries = json5.loads("[" + template.render(ctx={"outbounds": ob.OutboundsVar(items=[item])}) + "]")
    return next(e for e in entries if e["tag"] == str(mode))


@pytest.mark.parametrize(("routes", "torrc"), [({6}, IPV6_ONLY), ({4, 6}, None), ({4}, None), (set(), None)])
def test_tor_uses_ipv6_only_without_ipv4(routes, torrc):
    out = rendered(OutboundMode.tor, routes)
    assert out["type"] == "tor"
    assert out.get("torrc") == torrc


def test_psiphon_gets_no_tor_options():
    assert "torrc" not in rendered(OutboundMode.psiphon, {6})


@pytest.mark.parametrize(("source", "routed"), [("203.0.113.5", True), ("10.0.0.2", True), (None, False)])
def test_has_route_also_behind_nat(source, routed):
    with mock.patch.object(ob.net, "_source_address", return_value=source and ip_address(source)):
        assert ob.net.has_route(4) is routed

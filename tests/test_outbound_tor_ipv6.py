"""Tor connects over IPv4 only by default: on a server without IPv4 the hiddify-core config turns its IPv6 on."""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import json5
import pytest
from jinja2 import Environment, FileSystemLoader

from hiddifypanel.models.outbound import OutboundMode
from hiddifypanel.proxy_v3 import outbounds as ob

BASE = Path(ob.__file__).parent / "proxy_templates" / "hiddify-core" / "server" / "base"
IPV6_ON = {"ClientUseIPv6": "1", "ClientPreferIPv6ORPort": "1"}


def rendered(mode: OutboundMode, routes: set[int]) -> dict:
    with mock.patch.object(ob.net, "has_route", side_effect=lambda version: version in routes):
        item = ob.OutboundVar(id=1, name=str(mode), mode=str(mode), is_default=False, xray_tag=str(mode), singbox_tag=str(mode), custom=True, native=True, runs_in="singbox", torrc=ob._torrc(mode))
    template = Environment(loader=FileSystemLoader(BASE)).get_template("outbounds.j2")
    entries = json5.loads("[" + template.render(ctx={"outbounds": ob.OutboundsVar(items=[item])}) + "]")
    return next(e for e in entries if e["tag"] == str(mode))


@pytest.mark.parametrize(("routes", "torrc"), [({6}, IPV6_ON), ({4, 6}, None), ({4}, None), (set(), None)])
def test_tor_uses_ipv6_only_without_ipv4(routes, torrc):
    out = rendered(OutboundMode.tor, routes)
    assert out["type"] == "tor"
    assert out.get("torrc") == torrc


def test_psiphon_gets_no_tor_options():
    assert "torrc" not in rendered(OutboundMode.psiphon, {6})

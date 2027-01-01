"""A server without IPv4 is opened by its IPv6: its links and its first domain never say "None"."""

from __future__ import annotations

import ipaddress
from types import SimpleNamespace
from unittest import mock

import pytest

from hiddifypanel.hutils.network import net

V4, V6 = ipaddress.ip_address("192.0.2.1"), ipaddress.ip_address("2001:db8::1")


def has(*ips):
    return mock.patch.object(net, "get_ip", lambda version: next((ip for ip in ips if ip.version == version), None))


@pytest.mark.parametrize(("ips", "address"), [((V4, V6), "192.0.2.1"), ((V6,), "2001:db8::1"), ((), None)])
def test_the_address_to_open_the_server_by(ips, address):
    with has(*ips):
        assert net.get_server_ip_str() == address


@pytest.mark.parametrize(("ips", "shown"), [((V4, V6), "https://192.0.2.1/"), ((V6,), "https://[2001:db8::1]/"), ((), None)])
def test_the_admin_links_of_the_cli(ips, shown):
    from hiddifypanel.panel import cli

    domain = SimpleNamespace(domain="2001-db8.sslip.io")
    with (
        has(*ips),
        mock.patch.object(cli.AdminUser, "get_super_admin", return_value=None),
        mock.patch.object(cli.Domain, "get_domains", return_value=[domain]),
        mock.patch.object(cli.hiddify, "get_account_panel_link", lambda owner, host, **_: f"https://{cli.hiddify.url_host(str(host))}/"),
    ):
        text = cli.admin_links()
    assert "None" not in text
    assert "https://2001-db8.sslip.io/" in text
    if shown:
        assert shown in text
    else:
        assert "Not Secure" not in text


def test_the_first_sslip_domain_of_an_ipv6_only_server():
    from hiddifypanel import hutils
    from hiddifypanel.panel.commercial.restapi.v2.admin import quick_setup_api

    with has(V6), mock.patch.object(hutils.network, "get_ip_str", net.get_ip_str), mock.patch.object(hutils.network, "get_ip", net.get_ip):
        assert quick_setup_api._default_sslip() == "2001-0db8-0000-0000-0000-0000-0000-0001.sslip.io"

"""The addresses of a domain for the configs: a domain whose DNS does not answer must not hold up an update or a subscription."""

from __future__ import annotations

import ipaddress
import socket
import threading
import time
from types import SimpleNamespace

import pytest

from hiddifypanel.hutils.network import net
from hiddifypanel.models import DomainType, FakeMode
from hiddifypanel.proxy_v3.context_vars import domain as ctx_domain

V4, V6 = "192.0.2.1", "2001:db8::1"


@pytest.fixture
def dns(monkeypatch):
    """``names``: what each name answers (addresses, an error, or "silent"); ``asked``: every lookup."""
    state = SimpleNamespace(names={}, asked=[], over=threading.Event())

    def getaddrinfo(host, _port, family, *_a):
        state.asked.append((host, family))
        found = state.names[host]
        if found == "silent":
            state.over.wait(5)
            raise socket.gaierror(socket.EAI_AGAIN, "timed out")
        if isinstance(found, Exception):
            raise found
        ips = [ip for ip in found if (":" in ip) == (family == socket.AF_INET6)]
        if not ips:
            raise socket.gaierror(socket.EAI_NONAME, "no such name")
        return [(family, None, None, "", (ip, 0)) for ip in ips]

    monkeypatch.setattr(net.socket, "getaddrinfo", getaddrinfo)
    yield state
    state.over.set()


def ips(*texts):
    return {ipaddress.ip_address(t) for t in texts}


def test_both_families(dns):
    dns.names["a.example"] = [V4, V6]
    assert net.get_domain_ips("a.example") == ips(V4, V6)


def test_an_address_needs_no_dns(dns):
    assert net.get_domain_ips(V6) == ips(V6) and net.get_domain_ips(V4) == ips(V4)
    assert dns.asked == []


def test_a_silent_domain_is_left_in_time(dns):
    dns.names["dead.example"] = "silent"
    start = time.monotonic()
    assert net.get_domain_ips("dead.example", 0.3) == set()
    assert time.monotonic() - start < 1


def test_one_silent_family_does_not_lose_the_other(dns, monkeypatch):
    real = net.socket.getaddrinfo
    dns.names.update({"half.example": [V4], "silent": "silent"})
    monkeypatch.setattr(net.socket, "getaddrinfo", lambda host, port, family, *a: real("silent" if family == socket.AF_INET6 else host, port, family, *a))
    assert net.get_domain_ips("half.example", 0.3) == ips(V4)


def test_a_name_that_does_not_exist_is_asked_once(dns):
    dns.names["gone.example"] = []
    assert net.get_domain_ips("gone.example") == set()
    assert len(dns.asked) == 2  # IPv4 and IPv6


def test_a_failure_is_tried_again_but_not_for_ever(dns):
    dns.names["fails.example"] = socket.gaierror(socket.EAI_AGAIN, "SERVFAIL")
    assert net.get_domain_ips("fails.example") == set()
    assert len(dns.asked) == 6


def test_a_text_that_is_no_name(dns):
    dns.names["bad"] = UnicodeError("label too long")
    assert net.get_domain_ips("bad") == set()


def test_get_domain_ip_by_version(monkeypatch):
    monkeypatch.setattr(net, "get_domain_ips_cached", lambda _d: ips(V4))
    assert net.get_domain_ip("a.example") == net.get_domain_ip("a.example", version=4) == ipaddress.ip_address(V4)
    assert net.get_domain_ip("a.example", version=6) is None


def test_get_domain_ip_asks_again_when_none_is_known(monkeypatch):
    monkeypatch.setattr(net, "get_domain_ips_cached", lambda _d: set())
    monkeypatch.setattr(net, "get_domain_ips", lambda _d, _timeout: ips(V4))  # the record was added a moment ago
    assert net.get_domain_ip("new.example") == ipaddress.ip_address(V4)


def test_all_the_domains_are_asked_at_once(monkeypatch):
    together = threading.Barrier(5, timeout=5)
    monkeypatch.setattr(net, "get_domain_ips_cached", lambda _name: together.wait())
    net.warm_domain_ips([*(f"{i}.example" for i in range(5)), "0.example", ""])
    assert not together.broken


def row(domain, mode=DomainType.direct, fake_mode=FakeMode.valid, cdn_ip="", server=None, download=None):
    return SimpleNamespace(domain=domain, mode=mode, fake_mode=fake_mode, cdn_ip=cdn_ip, usable_server_domain=lambda: server, download_domain=download)


def test_only_the_names_the_configs_need_are_asked(monkeypatch):
    asked = []
    monkeypatch.setattr(ctx_domain.hutils.network, "warm_domain_ips", asked.extend)
    monkeypatch.setattr(ctx_domain.DomainIPVar, "from_domain", classmethod(lambda _cls, r: r.domain))
    rows = [
        row("direct.example", download=row("down.example", DomainType.cdn)),
        row("cdn.example", DomainType.cdn, cdn_ip=V4),
        row("fake.example", fake_mode=FakeMode.fake),
        row("*.wild.example"),
        row("relay.example", DomainType.relay, server=row("server.example")),
    ]
    assert ctx_domain.from_domains(iter(rows)) == [r.domain for r in rows]
    assert [name for name in asked if name] == ["direct.example", "down.example", "server.example"]

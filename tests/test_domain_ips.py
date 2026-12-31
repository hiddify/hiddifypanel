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


class FakeRedis(dict):
    def __init__(self):
        super().__init__()
        self.ttl = {}

    def set(self, key, value, ex=None, nx=False):
        if nx and key in self:
            return None
        self[key], self.ttl[key] = value, ex
        return True

    def exists(self, key):
        return key in self


@pytest.fixture(autouse=True)
def redis(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(net, "redis_client", fake)
    return fake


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
    for thread in threading.enumerate():  # the lookups left alone end while the made-up DNS is still in place
        if thread.name.startswith("domain-ips"):
            thread.join(5)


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


def test_an_answer_is_kept(dns, redis):
    dns.names["a.example"] = [V4, V6]
    assert net.get_domain_ips_cached("a.example") == net.get_domain_ips_cached("a.example") == ips(V4, V6)
    assert len(dns.asked) == 2 and redis.ttl["domain-ips:a.example"] == 300


@pytest.mark.parametrize("error", [socket.gaierror(socket.EAI_AGAIN, "SERVFAIL"), socket.gaierror(socket.EAI_MEMORY, "memory"), OSError(24, "too many open files")])
def test_no_answer_is_kept_as_long_as_an_answer(dns, redis, error):
    dns.names["fails.example"] = error
    assert net.get_domain_ips_cached("fails.example") == net.get_domain_ips_cached("fails.example") == set()
    assert len(dns.asked) == 6 and redis.ttl["domain-ips:fails.example"] == 300


def test_the_addresses_are_found_without_redis(dns, monkeypatch):
    def down(*_a, **_k):
        raise ConnectionError

    monkeypatch.setattr(net, "redis_client", SimpleNamespace(get=down, set=down))
    dns.names["a.example"] = [V4]
    assert net.get_domain_ips_cached("a.example") == ips(V4)


def test_get_domain_ip(dns, redis):
    dns.names.update({"both.example": [V4, V6], "six.example": [V6], "new.example": []})
    assert net.get_domain_ip("both.example") in ips(V4, V6)
    assert net.get_domain_ip("six.example") == ipaddress.ip_address(V6)
    assert net.get_domain_ip("new.example") is None
    assert [h for h, _ in dns.asked].count("new.example") == 2  # not asked again at once
    dns.names["new.example"] = [V4]  # the record is added: seen although "none" is still kept
    assert net.get_domain_ip("new.example") == ipaddress.ip_address(V4)
    assert net.get_domain_ips_cached("new.example") == ips(V4)  # and by the configs too


def test_half_an_answer_does_not_replace_a_whole_one(dns, redis):
    dns.names["a.example"] = [V4]
    net.get_domain_ips("a.example")
    dns.names["a.example"] = socket.gaierror(socket.EAI_AGAIN, "SERVFAIL")
    assert net.get_domain_ips("a.example") == set()
    assert net.get_domain_ips_cached("a.example") == ips(V4) and redis.ttl["domain-ips:a.example"] == 300


def test_half_an_answer_replaces_no_address(dns, redis, monkeypatch):
    dns.names.update({"new.example": [], "half.example": [V4], "silent": "silent"})
    assert net.get_domain_ips("new.example") == set() and redis.ttl["domain-ips:new.example"] == 60  # the record may be added any moment
    real = net.socket.getaddrinfo
    monkeypatch.setattr(net.socket, "getaddrinfo", lambda host, port, family, *a: real("silent" if family == socket.AF_INET6 else "half.example", port, family, *a))
    net.get_domain_ips("new.example", 0.3)
    assert net.get_domain_ips_cached("new.example") == ips(V4)


def expire(redis, name):
    redis.pop(f"domain-ips:{name}", None)


def wait_for(check):
    deadline = time.monotonic() + 3
    while not check() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert check()


def test_the_lazy_answer_never_waits_for_a_silent_domain(dns, redis, monkeypatch):
    monkeypatch.setattr(net, "DOMAIN_IPS_SECONDS", 1)
    dns.names["dead.example"] = "silent"
    assert net.get_domain_ips("dead.example", 0.2) == set()  # as when the domain list was built
    for _ in range(2):  # and each time that answer has got old
        expire(redis, "dead.example")
        start = time.monotonic()
        assert net.get_domain_ips_lazy("dead.example") == set()
        assert time.monotonic() - start < 0.15


def test_the_lazy_answer_is_the_last_known_one_and_is_renewed(dns, redis):
    dns.names["a.example"] = [V4]
    assert net.get_domain_ips_lazy("a.example") == ips(V4)  # never asked before: waited for
    dns.names["a.example"] = [V6]
    assert net.get_domain_ips_lazy("a.example") == ips(V4)  # still good
    expire(redis, "a.example")
    asked = len(dns.asked)
    assert net.get_domain_ips_lazy("a.example") == ips(V4)
    wait_for(lambda: "domain-ips:a.example" in redis)
    assert net.get_domain_ips_lazy("a.example") == ips(V6) and len(dns.asked) == asked + 2


def test_a_domain_that_goes_silent_keeps_its_last_addresses(dns, redis):
    dns.names["a.example"] = [V4]
    net.get_domain_ips("a.example")
    expire(redis, "a.example")
    dns.names["a.example"] = socket.gaierror(socket.EAI_AGAIN, "SERVFAIL")
    for _ in range(3):  # the config's name does not change with a hiccup: before, during and after it is asked again
        assert net.get_domain_ips_lazy("a.example") == ips(V4)
        wait_for(lambda: "domain-ips:a.example" in redis)
        assert net.get_domain_ips_lazy("a.example") == ips(V4)
        expire(redis, "a.example")
        redis.pop("domain-ips-asking:a.example", None)


def test_two_tries_without_an_answer_do_not_lose_the_last_addresses(dns, redis):
    dns.names["a.example"] = [V4, V6]
    net.get_domain_ips("a.example")
    expire(redis, "a.example")
    dns.names["a.example"] = socket.gaierror(socket.EAI_AGAIN, "SERVFAIL")
    for _ in range(2):  # the second time (a certificate request, a node's page) while "no answer" is kept from the first
        net.get_domain_ips("a.example")
        assert net.get_domain_ips_lazy("a.example") == ips(V4, V6)
    dns.names["a.example"] = []  # DNS answers that it has no address any more
    net.get_domain_ips("a.example")
    assert net.get_domain_ips_lazy("a.example") == set()


def test_half_an_answer_does_not_change_the_lazy_one(dns, redis, monkeypatch):
    dns.names.update({"a.example": [V4, V6], "silent": "silent"})
    net.get_domain_ips("a.example")
    expire(redis, "a.example")
    real = net.socket.getaddrinfo
    monkeypatch.setattr(net.socket, "getaddrinfo", lambda host, port, family, *a: real("silent" if family == socket.AF_INET6 else host, port, family, *a))
    assert net.get_domain_ips("a.example", 0.3) == ips(V4)
    assert net.get_domain_ips_lazy("a.example") == ips(V4, V6)


def test_one_refresh_for_many_calls(dns, redis):
    dns.names["dead.example"] = "silent"
    net.get_domain_ips("dead.example", 0.1)
    expire(redis, "dead.example")
    asked = len(dns.asked)
    for _ in range(20):
        net.get_domain_ips_lazy("dead.example")
    wait_for(lambda: len(dns.asked) >= asked + 2)
    assert len(dns.asked) == asked + 2


def test_a_config_name_does_not_wait_for_dns(monkeypatch):
    monkeypatch.setattr(ctx_domain.hutils.network, "get_domain_ips_cached", lambda _h: pytest.fail("waits"))
    monkeypatch.setattr(ctx_domain.hutils.network, "get_domain_ips_lazy", lambda _h: ips(V4, V6))
    ctx_domain._labels.clear()
    assert ctx_domain.ip_version_label("a.example") == "IP4/6"
    ctx_domain._labels.clear()


def test_all_the_names_are_asked_at_once():
    together, seen = threading.Barrier(5, timeout=5), []

    def ask(name):
        seen.append(name)
        together.wait()

    net.warm_up(ask, [*(f"{i}.example" for i in range(5)), "0.example", ""], 5)
    assert not together.broken and len(seen) == 5


def test_warming_up_ends_in_time_and_never_raises():
    over = threading.Event()
    start = time.monotonic()
    net.warm_up(lambda name: over.wait(5) if name == "slow" else 1 / 0, ["slow", "breaks"], 0.2)
    assert time.monotonic() - start < 1
    over.set()


def row(domain, mode=DomainType.direct, fake_mode=FakeMode.valid, cdn_ip="", server=None, download=None, ech=False, servernames=""):
    return SimpleNamespace(domain=domain, mode=mode, fake_mode=fake_mode, cdn_ip=cdn_ip, usable_server_domain=lambda: server, download_domain=download, ech=ech, servernames=servernames)


def test_only_the_names_the_configs_need_are_asked(monkeypatch):
    asked = {}
    monkeypatch.setattr(ctx_domain.hutils.network, "warm_up", lambda cached, names, _timeout: asked.update({cached.__name__: [n for n in names if n]}))
    monkeypatch.setattr(ctx_domain.DomainIPVar, "from_domain", classmethod(lambda _cls, r: r.domain))
    rows = [
        row("direct.example", download=row("down.example", DomainType.cdn)),
        row("cdn.example", DomainType.cdn, cdn_ip=f"{V4} MCI", ech=True, servernames="front.example"),
        row("clean.example", DomainType.cdn, cdn_ip=f"edge.example MCI {V4}"),
        row("codes.example", DomainType.cdn, cdn_ip="MCI"),
        row("range.example", DomainType.cdn, cdn_ip="198.51.100.0/24"),
        row("fake.example", fake_mode=FakeMode.fake),
        row("*.wild.example"),
        row("relay.example", DomainType.relay, server=row("server.example")),
    ]
    assert ctx_domain.from_domains(iter(rows)) == [r.domain for r in rows]
    assert list(asked.values()) == [["direct.example", "down.example", "edge.example", "codes.example", "server.example"], ["cdn.example", "front.example"]]


@pytest.mark.parametrize(("found", "reachable", "connected"), [([V6, V4], V4, [V4]), ([V6, V4], V6, [V4, V6]), ([V4, "192.0.2.2"], "192.0.2.2", [V4, "192.0.2.2"]), ([V4], "", [V4]), ([], "", [])])
def test_the_edge_certificate_is_read_by_address(monkeypatch, found, reachable, connected):
    asked = []
    monkeypatch.setattr(ctx_domain.CertVar, "for_domain", classmethod(lambda cls, _d: cls.empty()))
    monkeypatch.setattr(ctx_domain.hutils.network, "get_domain_ips_cached", lambda _h: ips(*found))
    monkeypatch.setattr(ctx_domain.hutils.network, "get_tls_peer_pins", lambda host, sni: asked.append(host) or (("pin", "spki") if host == reachable else ("", "")))
    cert = ctx_domain._client_cert_for_domain(row("cdn.example", DomainType.cdn), hostname="cdn.example", sni="front.example", connect_host="cdn.example")
    assert asked == connected
    assert cert.pinnedPeerCertSha256 == (["pin"] if reachable else [])


@pytest.mark.parametrize(("domain", "sni", "asked"), [("*.a.example", "", 1), ("a.example", "front.example", 2)])
def test_ech_is_asked_by_a_steady_name(monkeypatch, domain, sni, asked):
    names = []
    monkeypatch.setattr(ctx_domain.hutils.network, "get_domain_ech_info", lambda name: names.append(name))
    for _ in range(2):
        ctx_domain._resolve_domain_ech(row(domain, DomainType.cdn, ech=True), sni=sni)
    assert len(set(names)) == asked and not any("*" in name for name in names)

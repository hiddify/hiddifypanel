"""Which of the panel's domains are marked as gone from DNS, or as pointing to another server."""

from __future__ import annotations

import ipaddress
import threading
from types import SimpleNamespace

import dns.exception
import dns.message
import dns.name
import dns.rcode
import dns.resolver
import pytest

from hiddifypanel.hutils.network import domain_dns
from hiddifypanel.hutils.network.domain_dns import DnsAnswer, check_host, check_hosts

V4, V6, OTHER, OTHER6 = "192.0.2.1", "2001:db8::1", "198.51.100.1", "2001:db8:1::1"
SERVER = [ipaddress.ip_address(V4), ipaddress.ip_address(V6)]


def answer(*ips: str, complete: bool = True, failed: bool = False) -> DnsAnswer:
    return DnsAnswer(frozenset(ips), complete, failed)


@pytest.fixture
def zone(monkeypatch):
    names = {domain_dns.CONTROL_NAME: answer(OTHER)}
    monkeypatch.setattr(domain_dns, "lookup", lambda host: names[host])
    return names


@pytest.mark.parametrize(
    ("found", "must_be_here", "kind"),
    [
        (answer(), True, "no_dns"),
        (answer(), False, "no_dns"),
        (answer(V4), True, None),
        (answer(OTHER, V6), True, None),
        (answer(OTHER), True, "elsewhere"),
        (answer(OTHER, OTHER6), True, "elsewhere"),
        (answer(OTHER), False, None),  # behind a CDN: another address is right
        (answer(complete=False), True, None),  # DNS did not answer
        (answer(OTHER, complete=False), True, None),  # the other half of the answer may be this server
        (answer(complete=False, failed=True), True, "no_dns"),  # its name servers are gone
    ],
)
def test_kinds(zone, found, must_be_here, kind):
    zone["a.example"] = found
    result = check_host("a.example", SERVER, must_be_here=must_be_here)
    assert (result and result["kind"]) == kind


def test_dns_down_on_the_server_marks_nothing(zone):
    zone["a.example"] = zone[domain_dns.CONTROL_NAME] = answer(complete=False, failed=True)
    assert check_host("a.example", SERVER, must_be_here=True) is None


def test_an_address_family_the_server_does_not_know_is_not_judged(zone):
    zone["a.example"] = answer(OTHER)
    assert check_host("a.example", [ipaddress.ip_address(V6)], must_be_here=True) is None
    assert check_host("a.example", [], must_be_here=True) is None


def test_ip_addresses_need_no_dns(zone):
    assert check_host(V6, SERVER, must_be_here=True) is None
    assert check_host(OTHER, SERVER, must_be_here=True) == {"kind": "elsewhere", "ips": [OTHER]}


def test_many_and_one_that_breaks(zone):
    zone.update({"gone.example": answer(), "ok.example": answer(V4)})
    hosts = {1: ("gone.example", True), 2: ("ok.example", True), 3: ("unknown.example", True)}  # 3: raises
    assert check_hosts(hosts, SERVER) == {1: {"kind": "no_dns", "ips": []}}
    assert check_hosts({}, SERVER) == {}


def test_a_failure_the_server_reported_counts_even_when_the_next_one_timed_out():
    response = dns.message.make_response(dns.message.make_query("a.example", "A"))
    response.set_rcode(dns.rcode.SERVFAIL)
    errors = [("203.0.113.1", False, 53, "SERVFAIL", response), ("203.0.113.2", False, 53, dns.exception.Timeout(), None)]

    class Resolver:
        def resolve(self, *_a, **_k):
            raise dns.resolver.LifetimeTimeout(timeout=9, errors=errors)

    name = dns.name.from_text("a.example")
    assert domain_dns._ask(Resolver(), name) == answer(complete=False, failed=True)
    errors[0] = errors[1]
    assert domain_dns._ask(Resolver(), name) == answer(complete=False)


def test_the_ipv4_of_a_server_behind_nat_may_be_unknown(zone):
    zone["a.example"] = answer(V4, OTHER6)  # the A record is right, which can not be seen now
    assert check_host("a.example", [ipaddress.ip_address(V6)], must_be_here=True) is None


def test_a_server_without_ipv6_still_sees_a_move(zone):
    zone["a.example"] = answer(OTHER, OTHER6)
    assert check_host("a.example", [ipaddress.ip_address(V4)], must_be_here=True)["kind"] == "elsewhere"


def test_half_an_answer_is_kept_when_the_next_server_fails(monkeypatch):
    raw = domain_dns.lookup.__wrapped__
    answers = [answer(V4, complete=False), answer(complete=False, failed=True)]
    monkeypatch.setattr(domain_dns, "_resolvers", lambda: [SimpleNamespace(), SimpleNamespace()])
    monkeypatch.setattr(domain_dns, "_ask", lambda *_: answers.pop(0))
    monkeypatch.setattr(domain_dns, "lookup", raw)
    assert check_host("a.example", [ipaddress.ip_address(OTHER)], must_be_here=True) is None


def test_a_slow_domain_does_not_hold_the_others(monkeypatch):
    done = threading.Event()
    monkeypatch.setattr(domain_dns, "TOTAL_SECONDS", 0.3)
    monkeypatch.setattr(domain_dns, "lookup", lambda host: done.wait(5) and answer() if host == "slow.example" else answer())
    assert list(check_hosts({1: ("slow.example", True), 2: ("gone.example", True)}, SERVER)) == [2]
    done.set()


def test_wildcards_are_asked_by_a_steady_name():
    probe = domain_dns.wildcard_probe("*.a.example")
    assert probe == domain_dns.wildcard_probe("*.a.example") and probe.endswith(".a.example") and "*" not in probe
    assert domain_dns.wildcard_probe("a.example") == "a.example"

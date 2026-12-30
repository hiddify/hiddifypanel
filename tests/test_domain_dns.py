"""Which of the panel's domains are marked as gone from DNS, or as pointing to another server."""

from __future__ import annotations

import ipaddress
import threading
import time
from types import SimpleNamespace

import dns.exception
import dns.message
import dns.name
import dns.rcode
import dns.resolver
import pytest

from hiddifypanel.hutils.network import domain_dns
from hiddifypanel.hutils.network.domain_dns import DnsAnswer, check_host, check_hosts
from hiddifypanel.models import DomainType, FakeMode
from hiddifypanel.panel import domain_watch
from hiddifypanel.panel.commercial.restapi.v2.admin import domains_page_api as page

V4, V6, OTHER, OTHER6 = "192.0.2.1", "2001:db8::1", "198.51.100.1", "2001:db8:1::1"
SERVER = [ipaddress.ip_address(V4), ipaddress.ip_address(V6)]


def answer(*ips: str, complete: bool = True, failed: bool = False) -> DnsAnswer:
    return DnsAnswer(frozenset(ips), complete, failed)


SILENT, FAILS = answer(complete=False), answer(complete=False, failed=True)


class FakeRedis:
    def __init__(self):
        self.data = {}

    def set(self, key, value, nx=False, ex=None):
        if not (nx and key in self.data):
            self.data[key] = value
            self.kept = ex

    def get(self, key):
        return self.data.get(key)

    def delete(self, key):
        self.data.pop(key, None)

    def expire(self, key, seconds):
        self.kept = seconds


@pytest.fixture(autouse=True)
def redis(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(domain_dns, "redis_client", fake)
    return fake


@pytest.fixture
def zone(monkeypatch):
    """What DNS answers by name; ``dns_works``: whether a name outside of it gets an answer."""
    names = {}
    monkeypatch.setattr(domain_dns, "lookup", lambda host: names[host])
    monkeypatch.setattr(domain_dns, "_dns_works", lambda: names.get("dns_works", True))
    return names


@pytest.fixture
def clock(monkeypatch):
    now = SimpleNamespace(at=1_000_000.0)
    monkeypatch.setattr(domain_dns.time, "time", lambda: now.at)
    return now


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
        (answer(complete=False), True, "unknown"),  # DNS did not answer
        (answer(OTHER, complete=False), True, "unknown"),  # the other half of the answer may be this server
        (answer(V4, complete=False), True, None),
    ],
)
def test_kinds(zone, found, must_be_here, kind):
    zone["a.example"] = found
    result = check_host("a.example", SERVER, must_be_here=must_be_here)
    assert (result and result["kind"]) == kind


@pytest.mark.parametrize("failed", [True, False])  # False: no DNS server says anything about it
def test_a_failing_domain_is_marked_at_the_second_failure(zone, clock, failed):
    zone["a.example"] = answer(complete=False, failed=failed)  # its name servers are gone, or have an outage

    def kind():
        return check_host("a.example", SERVER, must_be_here=True)["kind"]

    assert kind() == "unknown"
    clock.at += domain_dns.CACHE_SECONDS - 1  # still the same cached answer
    assert kind() == "unknown"
    clock.at += 2
    assert kind() == "no_dns"


def test_only_two_failures_close_together_count(zone, clock, redis):
    zone["a.example"] = SILENT
    check_host("a.example", SERVER, must_be_here=True)
    assert redis.kept == domain_dns.FIRST_FAILURE_SECONDS  # forgotten then: a failure of tomorrow is a first one again
    clock.at += domain_dns.CONFIRM_SECONDS + 1
    assert check_host("a.example", SERVER, must_be_here=True)["kind"] == "no_dns"
    assert redis.kept == domain_dns.FAILURE_MEMORY_SECONDS


def test_a_good_answer_between_two_failures_starts_over(zone, clock):
    failing, good = answer(complete=False, failed=True), answer(V4)
    kinds = []
    for found in (failing, good, failing):
        zone["a.example"] = found
        kinds.append((check_host("a.example", SERVER, must_be_here=True) or {}).get("kind"))
        clock.at += 3600
    assert kinds == ["unknown", None, "unknown"]


@pytest.mark.parametrize("failed", [True, False])
def test_dns_down_on_the_server_marks_nothing(zone, clock, failed):
    zone.update({"a.example": answer(complete=False, failed=failed), "dns_works": False})
    for _ in range(3):
        assert check_host("a.example", SERVER, must_be_here=True)["kind"] == "unknown"
        clock.at += 3600


@pytest.mark.parametrize(
    ("own", "public", "stub", "found", "asked"),
    [
        (answer(V4), None, None, answer(V4), ["own"]),  # an answer: nobody else is asked
        (SILENT, FAILS, None, FAILS, ["own", "public"]),  # Hetzner's DNS says nothing about a dead domain
        (FAILS, FAILS, None, FAILS, ["own", "public"]),
        (FAILS, answer(V4), None, answer(V4), ["own", "public"]),  # the server's own DNS is wrong: the domain works
        (FAILS, SILENT, None, FAILS, ["own", "public"]),
        (SILENT, SILENT, answer(V4), answer(V4), ["own", "public", "stub"]),
        (SILENT, SILENT, SILENT, SILENT, ["own", "public", "stub"]),
    ],
)
def test_which_dns_servers_are_asked(monkeypatch, own, public, stub, found, asked):
    answers, seen = {"own": own, "public": public, "stub": stub}, []
    resolvers = [SimpleNamespace(name=n, nameservers=list(domain_dns._PUBLIC) if n == "public" else [n]) for n in answers]
    monkeypatch.setattr(domain_dns, "_resolvers", lambda: resolvers)
    monkeypatch.setattr(domain_dns, "_ask", lambda resolver, *_: seen.append(resolver.name) or answers[resolver.name])
    assert domain_dns.lookup.__wrapped__("a.example") == found
    assert seen == asked


@pytest.mark.parametrize(("system", "order"), [("192.0.2.53", ["192.0.2.53", "public"]), ("127.0.0.53", ["upstream", "public", "127.0.0.53"])])
def test_the_order_of_the_dns_servers(monkeypatch, system, order):
    def resolver(path=None, configure=True):
        return SimpleNamespace(nameservers=["upstream" if path else system] if configure else [])

    monkeypatch.setattr(domain_dns.dns.resolver, "Resolver", resolver)
    servers = [r.nameservers for r in domain_dns._resolvers()]
    assert ["public" if s == list(domain_dns._PUBLIC) else s[0] for s in servers] == order


def test_whether_dns_works_is_asked_once_for_all_the_domains(zone, monkeypatch, clock):
    asked = []
    monkeypatch.setattr(domain_dns, "_dns_works", lambda: asked.append(1) or True)
    zone.update({f"{i}.example": SILENT for i in range(5)})
    hosts = {i: (f"{i}.example", True) for i in range(5)}
    assert {f["kind"] for f in check_hosts(hosts, SERVER).values()} == {"unknown"}
    clock.at += domain_dns.CONFIRM_SECONDS + 1
    assert {f["kind"] for f in check_hosts(hosts, SERVER).values()} == {"no_dns"}
    assert len(asked) == 2


def test_whether_dns_works_is_asked_with_a_name_no_cache_has(monkeypatch):
    asked = []
    monkeypatch.setattr(domain_dns, "lookup", SimpleNamespace(__wrapped__=lambda host: asked.append(host) or answer()))
    assert domain_dns._dns_works() and domain_dns._dns_works()
    assert len(set(asked)) == 2


def test_an_address_family_the_server_does_not_know_is_not_judged(zone):
    zone["a.example"] = answer(OTHER)
    assert check_host("a.example", [ipaddress.ip_address(V6)], must_be_here=True)["kind"] == "unknown"
    assert check_host("a.example", [], must_be_here=True)["kind"] == "unknown"


def test_ip_addresses_need_no_dns(zone):
    assert check_host(V6, SERVER, must_be_here=True) is None
    assert check_host(OTHER, SERVER, must_be_here=True) == {"kind": "elsewhere", "ips": [OTHER]}


def test_many_and_one_that_breaks(zone):
    zone.update({"gone.example": answer(), "ok.example": answer(V4)})
    hosts = {1: ("gone.example", True), 2: ("ok.example", True), 3: ("unknown.example", True)}  # 3: raises
    assert check_hosts(hosts, SERVER) == {1: {"kind": "no_dns", "ips": []}, 3: {"kind": "unknown", "ips": []}}
    assert check_hosts({}, SERVER) == {}


def test_a_failure_the_server_reported_counts_even_when_the_next_one_timed_out():
    response = dns.message.make_response(dns.message.make_query("a.example", "A"))
    response.set_rcode(dns.rcode.SERVFAIL)
    errors = [("203.0.113.1", False, 53, "SERVFAIL", response), ("203.0.113.2", False, 53, dns.exception.Timeout(), None)]

    class Resolver:
        def resolve(self, *_a, **_k):
            raise dns.resolver.LifetimeTimeout(timeout=9, errors=errors)

    name = dns.name.from_text("a.example")
    assert domain_dns._ask(Resolver(), name, time.monotonic() + 9) == answer(complete=False, failed=True)
    errors[0] = errors[1]
    assert domain_dns._ask(Resolver(), name, time.monotonic() + 9) == answer(complete=False)


def test_the_ipv4_of_a_server_behind_nat_may_be_unknown(zone):
    zone["a.example"] = answer(V4, OTHER6)  # the A record is right, which can not be seen now
    assert check_host("a.example", [ipaddress.ip_address(V6)], must_be_here=True)["kind"] == "unknown"


def test_a_server_without_ipv6_still_sees_a_move(zone):
    zone["a.example"] = answer(OTHER, OTHER6)
    assert check_host("a.example", [ipaddress.ip_address(V4)], must_be_here=True)["kind"] == "elsewhere"


def test_half_an_answer_is_kept_when_the_next_server_fails(monkeypatch):
    raw = domain_dns.lookup.__wrapped__
    answers = [answer(V4, complete=False), answer(complete=False, failed=True)]
    monkeypatch.setattr(domain_dns, "_resolvers", lambda: [SimpleNamespace(nameservers=[]), SimpleNamespace(nameservers=[])])
    monkeypatch.setattr(domain_dns, "_ask", lambda *_: answers.pop(0))
    monkeypatch.setattr(domain_dns, "lookup", raw)
    assert check_host("a.example", [ipaddress.ip_address(OTHER)], must_be_here=True)["kind"] == "unknown"


def test_a_slow_domain_does_not_hold_the_others(monkeypatch):
    done = threading.Event()
    monkeypatch.setattr(domain_dns, "TOTAL_SECONDS", 0.3)
    monkeypatch.setattr(domain_dns, "lookup", lambda host: done.wait(5) and answer() if host == "slow.example" else answer())
    found = check_hosts({1: ("slow.example", True), 2: ("gone.example", True)}, SERVER)
    assert {key: f["kind"] for key, f in found.items()} == {1: "unknown", 2: "no_dns"}
    done.set()


def test_wildcards_are_asked_by_a_steady_name():
    probe = domain_dns.wildcard_probe("*.a.example")
    assert probe == domain_dns.wildcard_probe("*.a.example") and probe.endswith(".a.example") and "*" not in probe
    assert domain_dns.wildcard_probe("a.example") == "a.example"


def records(*ips: str) -> SimpleNamespace:
    return SimpleNamespace(rrset=[SimpleNamespace(address=ip) for ip in ips])


def test_nxdomain_for_aaaa_does_not_undo_the_a_record():
    class Resolver:
        def resolve(self, _name, kind, **_k):
            if kind == "AAAA":
                raise dns.resolver.NXDOMAIN
            return records(V4)

    found = domain_dns._ask(Resolver(), dns.name.from_text("a.example"), time.monotonic() + 9)
    assert found == answer(V4)


def test_a_lookup_ends_in_time_with_every_resolver_silent(monkeypatch):
    class Silent:
        nameservers = ()

        def resolve(self, *_a, lifetime, **_k):
            time.sleep(lifetime)
            raise dns.resolver.LifetimeTimeout(timeout=lifetime, errors=[])

    monkeypatch.setattr(domain_dns, "QUERY_SECONDS", 0.3)
    monkeypatch.setattr(domain_dns, "LOOKUP_SECONDS", 0.4)
    monkeypatch.setattr(domain_dns, "_resolvers", lambda: [Silent(), Silent(), Silent()])
    start = time.monotonic()
    assert domain_dns.lookup.__wrapped__("a.example") == answer(complete=False)
    assert time.monotonic() - start < 0.6


def test_the_time_limits_fit_the_page():
    assert domain_dns.LOOKUP_SECONDS < 30  # DomainIpsDialog.vue
    assert domain_dns.LOOKUP_SECONDS < domain_dns.TOTAL_SECONDS  # else a dead domain is never told from a slow one
    assert domain_dns.BUSY_SECONDS + domain_dns.TOTAL_SECONDS < 45  # api.ts


def test_a_second_request_does_not_wait_for_a_slow_one(monkeypatch):
    started, done = threading.Event(), threading.Event()
    monkeypatch.setattr(domain_dns, "BUSY_SECONDS", 0.1)
    monkeypatch.setattr(domain_dns, "lookup", lambda _host: started.set() or done.wait(5) and answer())
    hosts = {1: ("a.example", True)}
    first = threading.Thread(target=check_hosts, args=(hosts, SERVER))
    first.start()
    assert started.wait(5)
    assert check_hosts(hosts, SERVER)[1]["kind"] == "unknown"
    done.set()
    first.join(5)
    assert check_hosts(hosts, SERVER)[1]["kind"] == "no_dns"  # and the next one gets its turn


# ------------------------------------------------------------------------------------------------ the API


@pytest.fixture
def api(monkeypatch):
    """The page's API without a database; ``events``: what happened, in order."""
    state = SimpleNamespace(domains=[], events=[], dns={}, hosts=None)
    monkeypatch.setattr(page, "_domains", lambda _child: state.domains)
    monkeypatch.setattr(page, "_get_domain", lambda i: next(d for d in state.domains if d.id == i))
    monkeypatch.setattr(domain_watch, "redis_client", FakeRedis())
    monkeypatch.setattr(domain_watch, "_domains", lambda _child: [d for d in state.domains if domain_watch.needs_dns(d)])
    monkeypatch.setattr(domain_watch, "own_addresses", lambda _child, wait=True: state.events.append(f"addresses wait={wait}") or set(SERVER))
    monkeypatch.setattr(page.db.session, "commit", lambda: state.events.append("released"))
    monkeypatch.setattr("hiddifypanel.live.changes.publish", lambda _tags: None)

    def lookup_now(*hosts):
        state.events.append("dns")
        return [[ipaddress.ip_address(ip) for ip in state.dns[h]] for h in hosts]

    def fake_check(hosts, _mine):
        state.events.append("dns")
        state.hosts = hosts
        return {i: f for i, f in {1: {"kind": "no_dns", "ips": []}, 2: {"kind": "unknown", "ips": []}}.items() if i in hosts}

    monkeypatch.setattr(domain_dns, "lookup_now", lookup_now)
    monkeypatch.setattr(domain_dns, "check_hosts", fake_check)
    return state


def row(id: int, domain: str, mode=DomainType.direct, fake_mode=FakeMode.valid, cdn_ip="", server=None):
    return SimpleNamespace(id=id, child_id=0, domain=domain, mode=mode, fake_mode=fake_mode, cdn_ip=cdn_ip, usable_server_domain=lambda: server, get_server=lambda: server or cdn_ip or domain)


def test_domains_that_could_not_be_checked_are_named(api):
    api.domains = [row(1, "gone.example"), row(2, "slow.example"), row(3, "sni.example", fake_mode=FakeMode.fake), row(4, "relay.example", DomainType.relay, cdn_ip=OTHER)]
    result = page.domain_dns_problems(0)
    assert [(p["id"], p["kind"]) for p in result["problems"]] == [(1, "no_dns")] and result["unknown"] == [2]
    assert list(api.hosts) == [1, 2]


def test_the_database_is_released_before_dns_is_asked(api):
    api.domains, api.dns = [row(1, "a.example")], {"a.example": []}
    page.domain_dns_problems(0)
    page.DomainsPageIpsApi.get(None, 1)
    assert api.events == ["addresses wait=True", "released", "dns", "addresses wait=False", "released", "dns"]


def test_the_ips_dialog_shows_the_domain_its_mark_is_about(api):
    api.domains = [row(1, "cdn.example", DomainType.cdn, cdn_ip=OTHER), row(2, "a.example"), row(3, "relay.example", DomainType.relay, cdn_ip=OTHER)]
    api.dns = {OTHER: [OTHER], "cdn.example": [], "a.example": [V4]}
    marked = page.DomainsPageIpsApi.get(None, 1)
    assert (marked["target"], [r["ip"] for r in marked["ips"]], marked["own_ips"]) == (OTHER, [OTHER], [])
    plain = page.DomainsPageIpsApi.get(None, 2)
    assert plain["ips"] == [{"ip": V4, "version": 4, "is_server_ip": True}] and plain["own_ips"] is None
    assert page.DomainsPageIpsApi.get(None, 3)["own_ips"] is None  # needs no DNS of its own


def test_the_ips_dialog_drops_the_cached_answer_of_every_name(monkeypatch):
    dropped = []

    def fresh(host):
        return answer(V6, V4) if host in dropped else answer(OTHER)

    fresh.invalidate = dropped.append
    monkeypatch.setattr(domain_dns, "lookup", fresh)
    assert [[str(ip) for ip in ips] for ips in domain_dns.lookup_now("a.example", OTHER, "b.example")] == [[V4, V6], [OTHER], [V4, V6]]
    assert sorted(dropped) == ["a.example", "b.example"]

"""Addresses that left the server are not offered as its own any more, and a network hiccup does not cost a good one."""

from __future__ import annotations

import ipaddress
import json
import time
from types import SimpleNamespace

import pytest

from hiddifypanel.hutils.network import net, server_ip_sync
from hiddifypanel.hutils.network.server_ip_sync import current_rows

OLD, NEW, MANUAL = "8.8.4.4", "8.8.8.8", "1.1.1.1"


class FakeRedis:
    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value, **_):
        self.data[key] = value

    def hgetall(self, key):
        return {k.encode(): str(v).encode() for k, v in self.data.get(key, {}).items()}

    def hset(self, key, mapping):
        self.data.setdefault(key, {}).update(mapping)

    def hdel(self, key, *fields):
        for f in fields:
            self.data.get(key, {}).pop(f, None)


@pytest.fixture
def host(monkeypatch):
    """A machine with one public IPv4; ``asked`` is what the outside lookup answers (None: it fails)."""
    state = SimpleNamespace(redis=FakeRedis(), source=NEW, interface=[NEW], asked=None, lookups=0)

    def urlopen(*_a, **_k):
        state.lookups += 1
        if state.asked is None:
            raise OSError
        import contextlib

        return contextlib.nullcontext(SimpleNamespace(read=lambda: state.asked.encode()))

    monkeypatch.setattr(net, "redis_client", state.redis)
    monkeypatch.setattr(server_ip_sync, "redis_client", state.redis)
    monkeypatch.setattr(net, "_IPS_MEMO_SECONDS", 0)
    monkeypatch.setattr(net, "_source_address", lambda v: ipaddress.ip_address(state.source) if v == 4 and state.source else None)
    monkeypatch.setattr(net, "get_interface_public_ip", lambda v: [ipaddress.ip_address(a) for a in state.interface] if v == 4 else [])
    monkeypatch.setattr(net, "_warp_addresses", set)
    monkeypatch.setattr(net, "kernel_ipv6_available", lambda: False)
    monkeypatch.setattr(net, "_refresh_external_ips", net._ips_refreshing.release)
    monkeypatch.setattr(net.urllib.request, "urlopen", urlopen)
    return state


def make_old(state):
    kept = json.loads(state.redis.data["server-external-ip:4"])
    state.redis.data["server-external-ip:4"] = json.dumps({**kept, "at": time.time() - 3600})


def ips(values):
    return [ipaddress.ip_address(v) for v in values]


def shown(items, live):
    return [r.address for r in current_rows([SimpleNamespace(address=a, is_auto=auto) for a, auto in items], ips(live))]


def test_an_old_auto_address_goes_and_a_manual_one_stays(host):
    assert shown([(OLD, True), (NEW, True), (MANUAL, False)], [NEW]) == [NEW, MANUAL]


@pytest.mark.parametrize("source, kept", [("10.0.0.2", [OLD]), (None, [])])
def test_with_nothing_found_only_a_missing_route_means_gone(host, source, kept):
    host.source = source
    assert shown([(OLD, True)], []) == kept


def test_a_failed_lookup_keeps_the_last_external_address(host):
    host.asked = OLD
    assert net.get_ips(4) == ips([NEW, OLD])
    make_old(host)
    host.asked = None
    assert net.get_ips(4) == ips([NEW, OLD])
    assert net.get_ips_lazy(4) == ips([NEW, OLD])


def test_the_external_address_is_dropped_when_the_local_ones_change(host):
    host.source, host.interface, host.asked = OLD, [OLD], OLD
    net.get_ips(4)
    host.source, host.interface, host.asked = NEW, [NEW], None
    assert net.get_ips_lazy(4) == net.get_ips(4) == ips([NEW])
    assert net.get_ip_str(4) == NEW


def test_behind_nat_a_new_public_address_is_seen_after_a_minute(host):
    host.source, host.interface, host.asked = "10.0.0.2", [], OLD
    assert net.get_ip_str(4) == OLD
    make_old(host)
    host.asked = NEW
    assert net.get_ips(4, max_age=60) == ips([NEW])
    assert net.get_ip_str(4) == NEW


def test_the_outside_is_not_asked_every_time(host):
    for _ in range(5):
        net.get_ips(4)
    assert host.lookups == 1


def test_a_row_is_removed_only_after_it_is_missing_for_a_while(host, monkeypatch):
    row = SimpleNamespace(address=OLD)
    assert server_ip_sync._gone_for_long(0, [row]) == []
    now = time.time()
    monkeypatch.setattr(server_ip_sync.time, "time", lambda: now + server_ip_sync.REMOVE_AFTER + 1)
    assert server_ip_sync._gone_for_long(0, [row]) == [row]
    # back in between: the wait starts again
    assert server_ip_sync._gone_for_long(0, []) == []
    assert server_ip_sync._gone_for_long(0, [row]) == []


def test_a_manual_address_written_differently_is_not_stored_twice(host, monkeypatch):
    added = []
    row = SimpleNamespace(address="2001:4860:4860::8888".upper(), is_auto=False, enabled=True, label="")
    query = SimpleNamespace(filter=lambda *_: SimpleNamespace(all=lambda: [row]))

    class Row:
        child_id = 0

        def __init__(self, **kw):
            added.append(kw["address"])

    Row.query = query
    monkeypatch.setattr(server_ip_sync, "ServerIp", Row)
    monkeypatch.setattr(server_ip_sync.hutils.network, "get_ips", lambda **_: ips(["2001:4860:4860::8888", NEW]))
    monkeypatch.setattr(server_ip_sync, "db", SimpleNamespace(session=SimpleNamespace(add=lambda _r: None, commit=lambda: None)))
    assert server_ip_sync.sync_server_ips() == 1
    assert added == [NEW]


@pytest.mark.parametrize(
    "live, manual, expected",
    [([NEW, OLD], [MANUAL], [NEW, OLD, MANUAL]), ([NEW], [], [NEW]), ([NEW, OLD, "9.9.9.9"], [], [NEW, OLD])],
)
def test_the_server_sheet_lists_current_addresses_first_and_keeps_a_manual_one(live, manual, expected):
    assert server_ip_sync.shown_addresses(live, manual) == expected

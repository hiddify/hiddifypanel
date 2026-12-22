"""Addresses that left the server are not offered as its own any more; the ones added by hand are kept."""

from __future__ import annotations

import ipaddress
from types import SimpleNamespace

import pytest

from hiddifypanel.hutils.network import net
from hiddifypanel.hutils.network.server_ip_sync import current_rows

OLD, NEW, MANUAL = "8.8.4.4", "8.8.8.8", "1.1.1.1"


def rows(*items):
    return [SimpleNamespace(address=a, is_auto=auto) for a, auto in items]


def shown(items, live):
    return [r.address for r in current_rows(rows(*items), [ipaddress.ip_address(a) for a in live])]


def test_an_old_auto_address_goes_and_a_manual_one_stays(monkeypatch):
    monkeypatch.setattr(net, "_has_route", lambda v: True)
    assert shown([(OLD, True), (NEW, True), (MANUAL, False)], [NEW]) == [NEW, MANUAL]


@pytest.mark.parametrize("route, kept", [(True, [OLD]), (False, [])])
def test_with_nothing_found_only_a_missing_route_means_gone(monkeypatch, route, kept):
    monkeypatch.setattr(net, "_has_route", lambda v: route)
    assert shown([(OLD, True)], []) == kept


def test_the_kept_list_is_dropped_when_the_local_addresses_change(monkeypatch):
    old, new = ipaddress.ip_address(OLD), ipaddress.ip_address(NEW)
    monkeypatch.setattr(net, "_refresh_ips_snapshot", net._ips_refreshing.release)
    monkeypatch.setitem(net._ips_snapshot, 4, (OLD, [old]))
    monkeypatch.setattr(net, "_local_ips", lambda v: [new])
    assert net.get_ips_lazy(4) == [new]

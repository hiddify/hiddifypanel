"""The server's addresses that Add a Domain and the IP sheet show, in every order in which a server's IPs are added,
replaced and deleted: the Domains page decides which."""

from ipaddress import ip_address
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from flask import Flask

from hiddifypanel import hutils
from hiddifypanel.database import db
from hiddifypanel.hutils.network import net
from hiddifypanel.hutils.network import server_ip_sync as ips
from hiddifypanel.models import Domain, DomainType, FakeMode
from hiddifypanel.models.server_ip import ServerIp

A4, B4, C4, D4 = "1.1.1.1", "8.8.8.8", "8.8.4.4", "9.9.9.9"
A6, B6 = "2606:4700:4700::1111", "2620:fe::fe"


class Server:
    """A machine and its panel: ``have`` sets its IPs, ``add`` / ``delete`` / ``rename`` are the Domains page."""

    def __init__(self):
        self.live = []
        self.route = True  # behind NAT: a route to the internet, but no public address of its own

    def have(self, *addresses, sync=True):
        self.live = [ip_address(a) for a in addresses]
        if sync:  # the scheduled look, long enough after the change
            with patch.object(ips, "_gone_for_long", lambda _child, old: old):
                ips.sync_server_ips()

    def add(self, name, mode=DomainType.direct, fake_mode=FakeMode.valid):
        db.session.add(Domain(domain=name, mode=mode, fake_mode=fake_mode, child_id=0))
        db.session.flush()
        ips.follow_domains_page()

    def delete(self, name):
        row = Domain.query.filter(Domain.domain == name).one()
        own = ips.is_own_ip_row(row.domain, row.mode, row.fake_mode)
        db.session.delete(row)
        db.session.flush()
        ips.follow_domains_page(removed=name if own else "")

    def rename(self, name, new):
        Domain.query.filter(Domain.domain == name).one().domain = new
        db.session.flush()
        ips.follow_domains_page(removed=name)

    @property
    def shown(self):
        return [str(a.ip) + (" gone" if a.gone else "") for a in ips.server_addresses()]

    @property
    def rows(self):
        return {r.address: r.enabled for r in ServerIp.query.all()}


@pytest.fixture
def server():
    app = Flask("server-addresses")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    s = Server()
    source = lambda version: ip_address("10.0.0.2" if version == 4 else "fd00::2") if s.route else None  # noqa: E731
    with (
        app.app_context(),
        patch.object(hutils.network, "get_ips", lambda **_: list(s.live)),
        patch.object(hutils.network, "get_ips_lazy", lambda: list(s.live)),
        patch.object(net, "_source_address", source),
    ):
        db.create_all()
        yield s
        db.session.rollback()
        db.drop_all()


# ---- one IPv4 and one IPv6


@pytest.mark.parametrize("old, new, other", [(A4, B4, A6), (A6, B6, A4)])
def test_replaced_new_one_added_first(server, old, new, other):
    server.have(old, other)
    server.add(old)
    server.add(other)
    server.have(old, new, other)
    server.add(new)
    assert set(server.shown) == {old, new, other}
    server.delete(old)  # while the machine still has it
    assert set(server.shown) == {new, other}
    server.have(new, other)
    assert set(server.shown) == {new, other}


@pytest.mark.parametrize("old, new, other", [(A4, B4, A6), (A6, B6, A4)])
def test_replaced_by_the_provider_before_the_page_is_changed(server, old, new, other):
    server.have(old, other)
    server.add(old)
    server.add(other)
    server.have(new, other)
    # the new one before it is on the page, before the dead one, which is marked
    assert set(server.shown) == {new, other, old + " gone"}
    assert server.shown.index(new) < server.shown.index(old + " gone")
    server.add(new)
    server.delete(old)
    assert set(server.shown) == {new, other} and old not in server.rows


def test_replaced_many_times_leaves_nothing_behind(server):
    for address in (A4, B4, C4, D4):
        server.have(address, A6)
    assert server.shown == [D4, A6] and set(server.rows) == {D4, A6}


def test_ipv6_deleted_alone(server):
    """Such as one that does not work: it stays away."""
    server.have(A4, A6)
    server.add(A6)
    server.delete(A6)
    server.have(A4, A6)
    assert server.shown == [A4]


def test_the_only_ipv4_never_gets_lost(server):
    """Deleted or renamed to a real domain, a new domain still has to point to it."""
    server.have(A4, A6)
    server.add(A4)
    server.rename(A4, "panel.example.com")
    assert server.shown == [A4, A6]
    server.have(A4, B4, A6)
    assert server.shown == [B4, A6]  # another one took over: the removed one is hidden


def test_all_deleted(server):
    server.have(A6, B6)
    for address in (A6, B6):
        server.add(address)
    for address in (A6, B6):
        server.delete(address)
    assert server.shown == [A6]


# ---- several of a version


def test_several_added_some_deleted_and_new_ones_added(server):
    server.have(A4, B4, C4, A6, B6)
    for address in (A4, B4, C4, A6, B6):
        server.add(address)
    assert server.shown == [A4, B4, C4, A6, B6]
    server.delete(B4)
    server.delete(A6)
    assert server.shown == [A4, C4, B6]
    server.have(A4, B4, C4, D4, A6, B6)  # the machine keeps the deleted ones and gets one more
    server.add(D4)
    assert server.shown == [A4, C4, D4, B6]
    server.delete(A4)
    server.delete(C4)
    assert server.shown == [D4, B6]


def test_deleted_and_added_again(server):
    server.have(A4, B4)
    server.add(B4)
    server.delete(B4)
    assert server.shown == [A4] and server.rows[B4] is False
    server.add(B4)
    assert server.shown == [B4, A4] and server.rows[B4] is True
    server.delete(B4)
    assert server.shown == [A4]


def test_renamed_to_another_ip(server):
    server.have(A4, B4, C4)
    server.add(A4)
    server.rename(A4, B4)
    assert server.shown == [B4, C4]


def test_ipv6_written_differently_is_the_same(server):
    server.have(A4, A6, B6)
    server.add("2606:4700:4700:0:0:0:0:1111")
    assert server.shown == [A4, A6, B6]
    server.delete("2606:4700:4700:0:0:0:0:1111")
    assert server.shown == [A4, B6]


# ---- other rows, and what is not known


@pytest.mark.parametrize("kind", [{"mode": DomainType.relay}, {"mode": DomainType.cdn}, {"fake_mode": FakeMode.fake}, {"fake_mode": FakeMode.reality}])
def test_a_row_that_is_not_the_servers_own_ip(server, kind):
    server.have(A4, B4)
    server.add(D4, **kind)
    assert server.shown == [A4, B4]
    server.add(B4, **kind)
    server.delete(B4)
    assert server.shown == [A4, B4]


def test_deleted_while_the_look_from_outside_fails(server):
    """Behind NAT: the address is not seen just then, and must not come back when it is again."""
    server.have(A4, A6)
    server.add(A4)
    server.have(A6, sync=False)
    server.delete(A4)
    server.have(A4, B4, A6)
    assert server.shown == [B4, A6]


def test_an_address_not_seen_for_a_moment_is_not_called_gone(server):
    server.have(A4)
    server.add(A4)
    server.have(sync=False)
    assert server.shown == [A4]
    server.route = False
    assert server.shown == [A4 + " gone"]


def test_added_by_hand_keeps_its_label(server):
    server.have(A4)
    db.session.add(ServerIp(child_id=0, address=D4, version=4, enabled=True, is_auto=False, label="floating"))
    db.session.flush()
    assert [(str(a.ip), a.label, a.gone) for a in ips.server_addresses()] == [(A4, "", False), (D4, "floating", False)]
    server.add(D4)
    server.delete(D4)
    assert server.shown == [A4]
    server.add(D4)
    assert ips.server_addresses()[1].label == "floating"


def test_a_nodes_addresses_are_its_own(server):
    server.have(A4)
    assert [str(a.ip) for a in ips.server_addresses(5, live=[ip_address(B4), ip_address("10.0.0.1")])] == [B4]


@pytest.mark.parametrize("enabled, kept", [(True, []), (False, [A4])])
def test_a_deleted_one_stays_deleted_after_a_restore(server, enabled, kept):
    from hiddifypanel.panel import hiddify

    row = {"address": A4, "is_auto": True, "enabled": enabled}
    with patch.object(hiddify, "Child", SimpleNamespace(current=lambda: SimpleNamespace(id=0))), patch.object(hiddify, "child_id_from_row", lambda _row: 0):
        assert [r["address"] for r in hiddify._restorable_server_ips([row])] == kept

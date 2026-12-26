"""The server's addresses that Add a Domain and the IP sheet show: the Domains page decides which."""

from ipaddress import ip_address
from unittest.mock import patch

import pytest
from flask import Flask

from hiddifypanel import hutils
from hiddifypanel.database import db
from hiddifypanel.hutils.network import server_ip_sync as ips
from hiddifypanel.models import Domain, DomainType, FakeMode
from hiddifypanel.models.server_ip import ServerIp

OLD, OLD2, NEW, OTHER, V6 = "9.9.9.9", "9.9.9.10", "1.1.1.1", "8.8.8.8", "2606:4700:4700::1111"


@pytest.fixture
def server():
    """A machine whose addresses were OLD and OLD2, and are NEW and V6 now."""
    app = Flask("server-addresses")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    live = [ip_address(NEW), ip_address(V6)]
    with app.app_context(), patch.object(hutils.network, "get_ips", lambda **_: live), patch.object(hutils.network, "get_ips_lazy", lambda: live):
        db.create_all()
        for address in (OLD, OLD2):
            db.session.add(ServerIp(child_id=0, address=address, version=4, enabled=True, is_auto=True))
        db.session.flush()
        yield live
        db.session.rollback()
        db.drop_all()


def add(name, mode=DomainType.direct, fake_mode=FakeMode.valid):
    row = Domain(domain=name, mode=mode, fake_mode=fake_mode, child_id=0)
    db.session.add(row)
    db.session.flush()
    return row


def remove(row):
    name = row.domain
    db.session.delete(row)
    db.session.flush()
    ips.forget_server_ip(name)


def shown():
    return [str(a.ip) for a in ips.server_addresses()]


def rows():
    return {r.address: r.enabled for r in ServerIp.query.all()}


def test_addresses_the_server_had_once_are_not_shown(server):
    assert shown() == [NEW, V6]


def test_added_on_the_domains_page_is_shown(server):
    """Also one the machine does not know itself (a floating address); the one in use stays first."""
    add(OTHER)
    add("sub.example.com")
    assert shown() == [NEW, OTHER, V6]


@pytest.mark.parametrize("kind", [{"mode": DomainType.relay}, {"mode": DomainType.cdn}, {"fake_mode": FakeMode.fake}])
def test_another_servers_address_is_not_this_servers(server, kind):
    add(OTHER, **kind)
    assert OTHER not in shown()


def test_deleted_on_the_domains_page_is_gone_though_the_machine_has_it(server):
    row = add(V6)
    add(NEW)
    remove(row)
    assert shown() == [NEW] and rows()[V6] is False
    with patch.object(ips, "_gone_for_long", lambda _child, old: old):
        ips.sync_server_ips()
    assert shown() == [NEW] and rows() == {NEW: True, V6: False}  # not back; the two old ones are gone
    add(V6)  # and back
    assert shown() == [NEW, V6]


def test_a_deleted_old_address_leaves_nothing(server):
    remove(add(OLD))
    assert shown() == [NEW, V6] and OLD not in rows()


def test_the_last_address_still_shows(server):
    """With none, the wizard could not say where to point a new domain."""
    server.pop()
    remove(add(NEW))
    assert shown() == [NEW]


def test_added_by_hand_stays_with_its_label(server):
    db.session.add(ServerIp(child_id=0, address=OTHER, version=4, enabled=True, is_auto=False, label="second"))
    db.session.flush()
    assert [(str(a.ip), a.label) for a in ips.server_addresses()] == [(NEW, ""), (OTHER, "second"), (V6, "")]


def test_a_nodes_addresses_are_its_own(server):
    assert [str(a.ip) for a in ips.server_addresses(5, live=[ip_address(OTHER), ip_address("10.0.0.1")])] == [OTHER]

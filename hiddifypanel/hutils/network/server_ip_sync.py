from __future__ import annotations

import ipaddress
import time
from dataclasses import dataclass

from hiddifypanel import hutils
from hiddifypanel.cache import redis_client
from hiddifypanel.database import db
from hiddifypanel.models.child import Child, ChildMode
from hiddifypanel.models.server_ip import ServerIp

#: An auto-detected address is hidden as soon as it is gone, and removed only after this long: a short outage of the
#: network must not cost the row.
REMOVE_AFTER = 3600
_MISSING_KEY = "server-ips-missing"


def _parsed(address: str):
    try:
        return ipaddress.ip_address(str(address).strip())
    except ValueError:
        return None


def current_rows(rows: list[ServerIp], live: list) -> list[ServerIp]:
    """The stored addresses without the auto-detected ones that have left this server. The ones added by hand stay."""
    return [row for row in rows if not (row.is_auto and hutils.network.is_old_server_ip(row.address, live))]


def stored_ips(child_id: int, live: list | None = None) -> list[ServerIp]:
    """The stored addresses of a panel, without the ones this server no longer has. A remote node's are all returned:
    they are not on this machine."""
    rows = ServerIp.query.filter(ServerIp.child_id == child_id).order_by(ServerIp.id).all()
    child = Child.by_id(child_id)
    if not rows or (child and child.mode != ChildMode.virtual):
        return rows
    return current_rows(rows, hutils.network.get_ips_lazy() if live is None else live)


@dataclass(frozen=True)
class ServerAddress:
    ip: ipaddress.IPv4Address | ipaddress.IPv6Address
    label: str = ""
    #: On the Domains page, but the server does not have it now (its IP changed and the row was not deleted yet).
    gone: bool = False


def is_own_ip_row(name: str, mode, fake_mode) -> bool:
    """A row of the Domains page that is an IP of the server itself: not a relay's or a CDN's, nor a fake or Reality one."""
    from hiddifypanel.models.domain import DomainType, FakeMode

    return mode == DomainType.direct and fake_mode in (None, FakeMode.valid) and _parsed(name) is not None


def domain_page_ips(child_id: int = 0) -> list:
    """The server's addresses on the Domains page, in its order."""
    from hiddifypanel.models.domain import Domain

    rows = Domain.query.filter(Domain.child_id == child_id).order_by(*Domain.ordering()).all()
    return list(dict.fromkeys(_parsed(d.domain) for d in rows if is_own_ip_row(d.domain, d.mode, d.fake_mode)))


def server_addresses(child_id: int = 0, live: list | None = None) -> list[ServerAddress]:
    """The public addresses to show as a server's, IPv4 first. ``live``: the ones it has now (default: this machine's).

    The Domains page decides, for each IP by itself, however many there are:
    - live: shown, unless it was deleted on the page (its row is turned off, see ``follow_domains_page``);
    - on the page: shown; when the server no longer has it, after the live ones and marked ``gone``;
    - added by hand: shown;
    - had once and on neither: not shown.
    An IPv4 server never loses its last live IPv4, nor any server its last live address: a new domain has to point
    somewhere."""
    if live is None:
        live = hutils.network.get_ips_lazy()
    live = [ip for ip in dict.fromkeys(live) if ip.is_global]
    rows = {ip: row for row in stored_ips(child_id, live) if (ip := _parsed(row.address))}
    on_page = [ip for ip in domain_page_ips(child_id) if ip.is_global]
    current = [ip for ip in live if ip in on_page or ip not in rows or rows[ip].enabled]
    if not any(ip.version == 4 for ip in current):
        current += [ip for ip in live if ip.version == 4][:1]
    current = current or live[:1]
    by_hand = [ip for ip, row in rows.items() if row.enabled and ip.is_global and not row.is_auto]
    stored = [ip for ip, row in rows.items() if row.enabled and ip.is_global]
    # live and on the page first: the ones in use
    order = dict.fromkeys([*(ip for ip in on_page if ip in live), *current, *by_hand, *stored, *on_page])
    gone = {ip for ip in on_page if ip not in live and ip not in by_hand and hutils.network.is_old_server_ip(str(ip), live)}
    order = sorted(order, key=lambda ip: (ip.version, ip in gone))
    return [ServerAddress(ip, (rows[ip].label or "") if ip in rows else "", ip in gone) for ip in order]


def follow_domains_page(child_id: int = 0, removed: str = "") -> None:
    """After a change on the Domains page (``removed``: an IP of the server that left it).

    One the machine still has, or may have (behind NAT the look from outside can fail), stays as a row that is turned off:
    without it the next look would bring it back. So does one added by hand, with its label. On the page again, the row
    is turned on."""
    on_page = domain_page_ips(child_id)
    rows = {_parsed(row.address): row for row in ServerIp.query.filter(ServerIp.child_id == child_id).all()}
    for ip in on_page:
        if ip in rows and not rows[ip].enabled:
            rows[ip].enabled = True
    if (ip := _parsed(removed)) and ip not in on_page:
        row = rows.get(ip)
        live = hutils.network.get_ips()
        if ip not in live and hutils.network.is_old_server_ip(str(ip), live) and (row is None or (row.is_auto and not row.label)):
            if row:
                db.session.delete(row)
        else:
            if not row:
                row = ServerIp(child_id=child_id, address=str(ip), version=ip.version, is_auto=True)
                db.session.add(row)
            row.enabled = False
    db.session.commit()


def _gone_for_long(child_id: int, old: list[ServerIp]) -> list[ServerIp]:
    """Of the rows not found now, the ones first missed ``REMOVE_AFTER`` ago."""
    key = f"{_MISSING_KEY}:{child_id}"
    now = time.time()
    since = {address.decode(): float(at) for address, at in redis_client.hgetall(key).items()}
    missing = {row.address: since.get(row.address, now) for row in old}
    if back := [address for address in since if address not in missing]:
        redis_client.hdel(key, *back)
    if missing:
        redis_client.hset(key, mapping=missing)
    return [row for row in old if now - missing[row.address] >= REMOVE_AFTER]


def sync_server_ips(child_id: int = 0, *, commit: bool = True, max_age: float = 600) -> int:
    """Store this server's new addresses and remove the auto-detected ones it has not had for a while.

    A row the admin labelled or turned off is not removed (only hidden): it would come back without that."""
    live = hutils.network.get_ips(max_age=max_age)
    rows = ServerIp.query.filter(ServerIp.child_id == child_id).all()
    kept = current_rows(rows, live)
    removed = [row for row in _gone_for_long(child_id, [row for row in rows if row not in kept]) if row.enabled and not row.label]
    for row in removed:
        db.session.delete(row)
    stored = {_parsed(row.address) for row in rows}  # compared as addresses: one added by hand may be written differently
    added = 0
    for ip in live:
        if ip in stored:
            continue
        db.session.add(ServerIp(child_id=child_id, address=str(ip), version=ip.version, enabled=True, is_auto=True))
        added += 1
    if commit and (added or removed):
        db.session.commit()
    return added


def sync_all() -> None:
    """The scheduled run: every panel that lives on this machine, with a fresh answer from outside."""
    for child in Child.query.filter(Child.mode == ChildMode.virtual).all():
        sync_server_ips(child.id, max_age=60)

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


def domain_page_ips(child_id: int = 0) -> list:
    """The server's addresses on the Domains page, in its order: the direct domains that are an IP."""
    from hiddifypanel.models.domain import Domain, DomainType, FakeMode

    rows = Domain.query.filter(Domain.child_id == child_id, Domain.mode == DomainType.direct).order_by(*Domain.ordering()).all()
    return list(dict.fromkeys(ip for d in rows if d.fake_mode in (None, FakeMode.valid) and (ip := _parsed(d.domain))))


def server_addresses(child_id: int = 0, live: list | None = None) -> list[ServerAddress]:
    """The public addresses to show as a server's. The Domains page decides: an IP added there is shown, and one deleted
    there is not, though the machine still has it (see ``forget_server_ip``), unless nothing else is left. Then the ones
    it has now (``live``; default: this machine's), and the ones added by hand.

    The one in use comes first of its version: on the Domains page and live, then the one the server goes out with."""
    if live is None:
        live = hutils.network.get_ips_lazy()
    rows = {ip: row for row in stored_ips(child_id, live) if (ip := _parsed(row.address))}
    on_page = domain_page_ips(child_id)
    now = [ip for ip in live if ip not in rows or rows[ip].enabled]
    main = [next(iter(ip for ip in now if ip.version == version), None) for version in (4, 6)]
    stored = sorted((ip for ip, row in rows.items() if row.enabled), key=lambda ip: bool(rows[ip].is_auto))
    order = dict.fromkeys([*(ip for ip in on_page if ip in live), *main, *on_page, *stored, *now])
    shown = [ip for ip in order if ip and ip.is_global] or [ip for ip in dict.fromkeys(live) if ip.is_global]
    return [ServerAddress(ip, (rows[ip].label or "") if ip in rows else "") for ip in sorted(shown, key=lambda ip: ip.version)]


def forget_server_ip(address: str, child_id: int = 0) -> None:
    """``address`` was deleted on the Domains page. One the machine still has stays as a row that is turned off: without
    it the next look at the machine would bring it back."""
    if not (ip := _parsed(address)) or ip in domain_page_ips(child_id):
        return
    row = next((r for r in ServerIp.query.filter(ServerIp.child_id == child_id).all() if _parsed(r.address) == ip), None)
    if ip in hutils.network.get_ips():
        if not row:
            row = ServerIp(child_id=child_id, address=str(ip), version=ip.version, is_auto=True)
            db.session.add(row)
        row.enabled = False
    elif row:
        db.session.delete(row)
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

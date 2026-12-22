from __future__ import annotations

import ipaddress
import time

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


def shown_addresses(found: list[str], by_hand: list[str]) -> list[str]:
    """The addresses for the IP sheet, IPv4 first: the first two public ones of each version, and one more of ``by_hand``."""
    def public(values: list[str], version: int) -> list[str]:
        ips = [ip for ip in map(_parsed, values) if ip and ip.version == version and ip.is_global]
        return list(dict.fromkeys(map(str, ips)))

    out = []
    for version in (4, 6):
        current = public(found, version)
        out += current[:2] + [ip for ip in public(by_hand, version) if ip not in current][:1]
    return out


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

from __future__ import annotations

from hiddifypanel import hutils
from hiddifypanel.database import db
from hiddifypanel.models.server_ip import ServerIp


def current_rows(rows: list[ServerIp], live: list) -> list[ServerIp]:
    """The stored addresses without the auto-detected ones that have left this server. The ones added by hand stay."""
    return [row for row in rows if not (row.is_auto and hutils.network.is_old_server_ip(row.address, live))]


def sync_server_ips(child_id: int = 0, *, commit: bool = True) -> int:
    """Store this server's new addresses and remove the auto-detected ones it no longer has."""
    live = hutils.network.get_ips()
    rows = ServerIp.query.filter(ServerIp.child_id == child_id).all()
    kept = current_rows(rows, live)
    old = [row for row in rows if row not in kept]
    for row in old:
        db.session.delete(row)
    stored = {row.address for row in kept}
    added = 0
    for ip in live:
        if str(ip) in stored:
            continue
        db.session.add(ServerIp(child_id=child_id, address=str(ip), version=ip.version, enabled=True, is_auto=True))
        added += 1
    if commit and (added or old):
        db.session.commit()
    return added

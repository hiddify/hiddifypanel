"""Quota notices: an agent's quota (users, active users, traffic) was raised or lowered by an admin above it. Only the
agent whose quota changed gets one (never its sub-agents); the Admins page's bell shows them."""

from __future__ import annotations

import datetime

from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from hiddifypanel.database import db

#: Shown for this long, newest first
KEEP_DAYS = 30
MAX_SHOWN = 30


class QuotaNotice(db.Model):  # type: ignore
    __tablename__ = "quota_notice"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    #: The agent whose quota changed (the one that sees it)
    admin_id: Mapped[int] = mapped_column(Integer, index=True)
    #: Who changed it (its name at the time)
    by_name: Mapped[str] = mapped_column(String(512), default="")
    #: max_users | max_active_users | max_total_usage_GB
    key: Mapped[str] = mapped_column(String(32))
    #: Before and after (traffic: GB; None: no limit)
    old: Mapped[float | None] = mapped_column(Float, nullable=True)
    new: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=datetime.datetime.now, index=True)

    def to_dict(self) -> dict:
        # The server's local time with its offset, so a browser in another time zone shows it right
        return {"id": self.id, "by": self.by_name, "key": self.key, "old": self.old, "new": self.new, "at": self.created_at.astimezone().isoformat(timespec="seconds")}

    @classmethod
    def recent_for(cls, admin_id: int) -> list[QuotaNotice]:
        since = datetime.datetime.now() - datetime.timedelta(days=KEEP_DAYS)
        return cls.query.filter(cls.admin_id == admin_id, cls.created_at >= since).order_by(cls.id.desc()).limit(MAX_SHOWN).all()


def quota_snapshot(admin) -> dict[str, float | None]:
    """The agent's quotas now (traffic: 0 / empty is no limit)."""
    return {
        "max_users": admin.max_users,
        "max_active_users": admin.max_active_users,
        "max_total_usage_GB": admin.max_total_usage_GB or None,
    }


def record_quota_changes(admin, before: dict[str, float | None] | None, by) -> None:
    """A notice for each quota of ``admin`` that ``by`` changed (``before`` None: ``admin`` was just made, so what it got).
    Nothing for a super admin, for a change by the agent itself, or for sub-agents. Not committed."""
    from hiddifypanel.models.admin import AdminMode

    if admin is None or admin.mode == AdminMode.super_admin or (by is not None and by.id == admin.id):
        return
    after = quota_snapshot(admin)
    for key, new in after.items():
        old = (before or {}).get(key) if before is not None else 0
        if before is None and new is None:
            continue  # made with no limit: nothing was given
        if old == new or (old is not None and new is not None and abs(old - new) < 1e-9):
            continue
        db.session.add(QuotaNotice(admin_id=admin.id, by_name=(by.name if by is not None else "") or "", key=key, old=old, new=new))
    # Older than they are shown: gone (the table does not grow for ever)
    QuotaNotice.query.filter(QuotaNotice.created_at < datetime.datetime.now() - datetime.timedelta(days=KEEP_DAYS)).delete(synchronize_session=False)

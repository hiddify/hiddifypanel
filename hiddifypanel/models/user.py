from __future__ import annotations

import datetime
import json
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

from sqlalchemy import BigInteger, Date, DateTime, Enum, ForeignKey, String, Text, case, event, func
from sqlalchemy.orm import DynamicMapped, Mapped, Session, mapped_column, relationship, validates

from hiddifypanel.database import db
from hiddifypanel.models.admin import AdminMode, AdminUser, marking_gifts, quota_marks_restoring
from hiddifypanel.models.base_account import BaseAccount
from hiddifypanel.models.reset_mode import UserMode, days_to_reset, package_mode_dic, should_reset  # noqa: F401 (re-exported)
from hiddifypanel.models.role import Role
from hiddifypanel.proxy_v3 import fast_json5

if TYPE_CHECKING:
    from hiddifypanel.models.external_model.account import AccountModel, UserModel

ONE_GIG = 1024 * 1024 * 1024


class UserDetail(db.Model):
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), default=0)
    child_id: Mapped[int] = mapped_column(ForeignKey("child.id"), default=0)
    last_online: Mapped[datetime.datetime] = mapped_column(DateTime, default=datetime.datetime.min)
    current_usage: Mapped[int] = mapped_column(BigInteger, default=0)
    connected_devices: Mapped[str] = mapped_column(String(512), default="")

    @property
    def current_usage_GB(self):
        return (self.current_usage or 0) / ONE_GIG

    @current_usage_GB.setter
    def current_usage_GB(self, value):
        self.current_usage = (value or 0) * ONE_GIG

    @property
    def devices(self):
        return []
        # return [] if not self.connected_devices else self.connected_devices.split(",")


class User(BaseAccount):
    """
    This is a model class for a user in a database that includes columns for their ID, UUID, name, online status,
    account expiration date, usage limit, package days, mode, start date, current usage, last reset time, and comment.
    """

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    # removed
    # expiry_time = db.Column(db.Date, default=datetime.date.today() + relativedelta.relativedelta(months=6))
    usage_limit: Mapped[int] = mapped_column(BigInteger, default=1000 * ONE_GIG)
    package_days: Mapped[int] = mapped_column(default=90)
    mode: Mapped[UserMode] = mapped_column(Enum(UserMode), default=UserMode.no_reset)
    monthly: Mapped[bool | None] = mapped_column(default=False)  # removed
    start_date: Mapped[datetime.date | None] = mapped_column(Date)
    current_usage: Mapped[int] = mapped_column(BigInteger, default=0)
    last_reset_time: Mapped[datetime.date | None] = mapped_column(Date, default=datetime.date.today)
    added_by: Mapped[int | None] = mapped_column(ForeignKey("admin_user.id"), default=1)
    max_ips: Mapped[int] = mapped_column(default=100)
    #: What of this user counts against nobody's quota: the bytes of its limit the super admin gave (it has no limits)
    #: or an admin's reset of its owner freed (``quota_free_traffic``, used first: a reset or a delete uses it up), and
    #: the user itself / it being on (the super admin created, moved or turned it on). See AdminUser._quota_used_map.
    quota_free_traffic: Mapped[int | None] = mapped_column(BigInteger, default=0, nullable=True)
    quota_free_user: Mapped[bool | None] = mapped_column(default=False, nullable=True)
    quota_free_active: Mapped[bool | None] = mapped_column(default=False, nullable=True)
    details: DynamicMapped[UserDetail] = relationship(
        "UserDetail",
        cascade="all,delete",
        backref="user",
        lazy="dynamic",
    )

    ed25519_private_key: Mapped[str | None] = mapped_column(String(500), default="")
    ed25519_public_key: Mapped[str | None] = mapped_column(String(100), default="")
    wg_pk: Mapped[str | None] = mapped_column(String(50), default="")
    wg_pub: Mapped[str | None] = mapped_column(String(50), default="")
    wg_psk: Mapped[str | None] = mapped_column(String(50), default="")
    #: JSON object. Keys the dashboard manages: ``preferred_outbound`` (outbound id: all of the user's
    #: traffic leaves there) and ``additional_configs`` ([kind, target, value] rows, see USER_CONFIG_*).
    extra_params: Mapped[str | None] = mapped_column(Text, default="{}")

    @validates("extra_params")
    def _normalize_extra_params(self, _key, value):
        # Stored as plain JSON, so reading it never needs the (slow) JSON5 parser.
        return fast_json5.normalize(value)

    def extra_params_json(self):
        return fast_json5.loads_object(self.extra_params)

    @property
    def role(self) -> Role | None:
        return Role.user

    def get_id(self) -> str | None:
        return f"user_{self.id}"

    @property
    def current_usage_GB(self):
        return (self.current_usage or 0) / ONE_GIG

    @current_usage_GB.setter
    def current_usage_GB(self, value):
        self.current_usage = min(1000000 * ONE_GIG, (value or 0) * ONE_GIG)

    @property
    def usage_limit_GB(self):
        return (self.usage_limit or 0) / ONE_GIG

    @usage_limit_GB.setter
    def usage_limit_GB(self, value):
        self.usage_limit = min(1000000 * ONE_GIG, (value or 0) * ONE_GIG)

    @classmethod
    def count_active(cls, limit: int) -> int | None:
        """Users the cores accept now (``is_active``: expiry and usage limit too, so each row is checked in Python).
        ``None`` above ``limit`` users, where that would be slow."""
        if cls.query.count() > limit:
            return None
        return sum(1 for user in cls.query.all() if user.is_active)

    @property
    def is_active(self) -> bool:
        """
        The "is_active" function checks if the input user object "user" is active by verifying if their mode is not
        "disable", if their usage limit hasn't been exceeded, and if there are remaining days on their account. The
        function returns a boolean value indicating whether the user is active or not.
        """

        if not self:
            return False
        if self.deleted:
            return False
        if not self.enable:
            return False
        # Column defaults are not on the instance until flush; create payloads can hit this with None.
        elif (self.usage_limit or 0) < (self.current_usage or 0):
            return False
        elif self.remaining_days < 0:
            return False
        # elif len(self.devices) > max(3, self.max_ips):
        #     is_active = False
        return True

    @property
    def devices(self) -> list[str]:
        res = []
        return res
        for detail in UserDetail.query.filter(UserDetail.user_id == self.id):
            for device in detail.devices:
                res[device] = 1
        return list(res.keys())

    def user_should_reset(self) -> bool:
        return should_reset(self.mode, self.start_date, self.last_reset_time)

    @staticmethod
    def free_after_limit(free: int, old_limit: int, new_limit: int, usage: int, *, gift: bool) -> int:
        """The free part of a limit (quota_free_traffic) once it goes from ``old_limit`` to ``new_limit``: the super
        admin's raise (``gift``) is its gift and its lowering comes off its gift first; anyone else's lowering comes off
        their own share first; and what the user already used of the free part stays free. (free_after_limit_sql: the
        same in SQL, for a bulk change.)"""
        new_free = free + (new_limit - old_limit if gift else 0)
        return max(0, min(new_free, new_limit), min(free, usage))

    @classmethod
    def free_after_limit_sql(cls, new_limit, *, gift: bool):
        """free_after_limit as SQL for an UPDATE that sets usage_limit to ``new_limit`` (an expression of the old row:
        put this assignment before usage_limit's, MySQL gives a later SET the values the earlier ones wrote)."""
        free = func.coalesce(cls.quota_free_traffic, 0)
        usage = func.coalesce(cls.current_usage, 0)
        new_free = free + (new_limit - func.coalesce(cls.usage_limit, 0)) if gift else free
        capped = case((new_free > new_limit, new_limit), else_=new_free)
        used_free = case((free < usage, free), else_=usage)
        return case((capped > used_free, capped), else_=used_free)

    def reset_cost(self, used: int | None = None) -> int:
        """How much more its owner's traffic quota counts once ``used`` bytes of its usage (all of it by default) are
        wiped by an admin's reset or renew (spend_traffic): the free part of its limit is used first."""
        used = int(self.current_usage or 0) if used is None else int(used)
        limit, free = int(self.usage_limit or 0), int(getattr(self, "quota_free_traffic", 0) or 0)
        free_after = free - min(free, used)
        return max(0, limit - free_after) + max(0, used - free) - max(0, limit - free)

    def counted_limit(self) -> int:
        """The bytes of its limit that count against its owner's traffic quota (not the free part)."""
        return max(0, (self.usage_limit or 0) - (self.quota_free_traffic or 0))

    @classmethod
    def counted_limit_sql(cls):
        """counted_limit as SQL."""
        free = func.coalesce(cls.quota_free_traffic, 0)
        return case((cls.usage_limit > free, cls.usage_limit - free), else_=0)

    def reset_usage_by_admin(self) -> None:
        """An admin resets this user's usage (a reset or a renew): what it used stays given out by its admin
        (max_total_usage_GB), so the admin gives that traffic again. The periodic resets do not come here."""
        from .admin import AdminUser

        AdminUser.spend_traffic(self, self.current_usage or 0, regive=True)
        self.reset_usage()

    def reset_usage(self, commit: bool = False):
        """Resets the user usages"""
        self.last_reset_time = datetime.date.today()
        self.current_usage_GB = 0

        # there's no usage of UserDetail yet, but we reset it too
        # if ud := UserDetail.query.filter(UserDetail.user_id == self.id).first():
        #    ud.current_usage_GB = 0

        if commit:
            db.session.commit()

    def days_to_reset(self):
        """Days until the user's data usage is reset (the whole period when the package has not started)."""
        return days_to_reset(self.mode, self.start_date)

    @property
    def remaining_days(self) -> int:
        """
        The "remaining_days" function calculates the number of days remaining for a user's account package based on the
        current date and the user's start date. The function returns the remaining days as an integer value. If the start
        date is not available, the function returns the total package days.
        """
        res = -1
        if self.package_days is None:
            res = -1
        elif self.start_date:
            # print(datetime.date.today(), u.start_date,u.package_days, u.package_days - (datetime.date.today() - u.start_date).days)
            res = self.package_days - (datetime.date.today() - self.start_date).days
        else:
            # print("else",u.package_days )
            res = self.package_days
        return min(res, 10000)

    def remove(self, commit: bool = True, *, drivers: bool = True) -> None:
        """Soft-delete the user (keep the row; hide from admin/API lists).
        ``drivers=False``: the caller takes it out of the cores itself (a bulk delete does it in one batch)."""
        from hiddifypanel import hutils
        from hiddifypanel.drivers import user_driver

        # What it used stays given out by its admin (max_total_usage_GB): deleting a user frees only the unused rest.
        if not self.deleted and not hutils.node.is_child():
            from .admin import AdminUser

            AdminUser.spend_traffic(self, self.current_usage or 0, regive=False)
        if drivers:
            user_driver.remove_client(self)
        super().remove(commit=commit)

    def removed_by_sync(self) -> None:
        self.remove(commit=False)

    def purge(self, commit: bool = True) -> None:
        """Permanently remove the user row (frees the UUID for reuse)."""
        from hiddifypanel.drivers import user_driver

        user_driver.remove_client(self)
        db.session.delete(self)
        if commit:
            db.session.commit()
        else:
            db.session.flush()

    @classmethod
    def purge_by_uuid(cls, uuid: str, commit: bool = True) -> bool:
        """Hard-delete any user (including soft-deleted) with this UUID. Returns True if a row was removed."""
        dbuser = cls.query.filter(cls.uuid == uuid).first()
        if not dbuser:
            return False
        dbuser.purge(commit=commit)
        return True

    @classmethod
    def new_for_uuid(cls, uuid: str) -> User:
        return User(uuid=uuid, name="unknown", added_by=AdminUser.current_admin_or_owner().id)

    @classmethod
    def remove_by_uuid(cls, uuid: str, commit: bool = True):
        dbuser = User.by_uuid(uuid, include_deleted=True)
        if dbuser:
            dbuser.remove(commit=commit)

    @classmethod
    def external_model(cls) -> type[UserModel]:
        from hiddifypanel.models.external_model.account import UserModel

        return UserModel

    @classmethod
    def bulk_register(cls, accounts: Iterable[Any] = (), commit: bool = True, remove: bool = False):
        from hiddifypanel.models.external_model import as_row

        # Preserve soft-delete flag from backup; only default when missing (before validation).
        super().bulk_register(({"deleted": False, **as_row(account)} for account in accounts), commit=commit, remove=remove)

    @classmethod
    def add_or_update(cls, commit: bool = True, old_uuid: str | None = None, **data) -> User:
        return cls.upsert(cls.external_model().coerce(data), commit=commit, old_uuid=old_uuid)

    @classmethod
    def upsert(cls, data: AccountModel, *, commit: bool = True, old_uuid: str | None = None) -> User:
        row = cls.external_model().coerce(data)
        dbuser: User = super().upsert(row, commit=False, old_uuid=old_uuid)
        if row.added_by_uuid:
            # Never auto-create admins from user input.
            admin = AdminUser.by_uuid(row.added_by_uuid, create=False) or AdminUser.current_admin_or_owner()
            dbuser.added_by = admin.id
        elif not dbuser.added_by:
            dbuser.added_by = 1

        if row.package_days is not None:
            dbuser.package_days = row.package_days

        if row.has("start_date"):
            dbuser.start_date = row.start_date

        if row.current_usage_GB is not None:
            dbuser.current_usage_GB = row.current_usage_GB
        elif row.current_usage is not None:
            dbuser.current_usage = row.current_usage
        elif dbuser.current_usage is None:
            dbuser.current_usage = 0

        if row.usage_limit_GB is not None:
            dbuser.usage_limit_GB = row.usage_limit_GB
        elif row.usage_limit is not None:
            dbuser.usage_limit = row.usage_limit

        if row.enable is not None:
            dbuser.enable = row.enable

        if row.ed25519_private_key and row.ed25519_public_key:
            dbuser.ed25519_private_key = row.ed25519_private_key
            dbuser.ed25519_public_key = row.ed25519_public_key
        if row.wg_pk is not None:
            dbuser.wg_pk = row.wg_pk
        if row.wg_pub is not None:
            dbuser.wg_pub = row.wg_pub
        if row.wg_psk is not None:
            dbuser.wg_psk = row.wg_psk

        if row.mode is not None or dbuser.mode is None:
            dbuser.mode = row.mode or UserMode.no_reset

        if row.has("preferred_outbound_slug"):
            from hiddifypanel.models.outbound import Outbound

            _set_preferred_outbound(dbuser, Outbound.id_by_slug(row.preferred_outbound_slug))

        # The quota marks as they were, after the fields above: only from a restore or a node sync (bulk_register), never
        # from an API call (a client sending back what it read would undo the bookkeeping)
        if quota_marks_restoring():
            for mark in ("quota_free_traffic", "quota_free_user", "quota_free_active"):
                if getattr(row, mark) is not None:
                    setattr(dbuser, mark, getattr(row, mark))
            # Left out, every restored user counted as reset today: one whose period ends today (reset_mode.should_reset)
            # missed that reset, and a monthly user had to wait another month for its traffic
            if row.last_reset_time is not None:
                last = row.last_reset_time
                dbuser.last_reset_time = last.date() if isinstance(last, datetime.datetime) else last

        if row.last_online is not None:
            dbuser.last_online = row.last_online
        if row.last_modified_time is not None:
            dbuser.last_modified_time = row.last_modified_time
        if commit:
            db.session.commit()
        return dbuser

    @staticmethod
    def form_schema(schema):
        return schema.dump(User())

    def to_schema(self):
        from hiddifypanel.panel.commercial.restapi.v2.admin.schema import UserSchema

        # The outbound choice is for node sync only: it stays out of to_dict (backups, golden dumps).
        return UserSchema.model_validate({**self.to_dict(dump_id=True), "preferred_outbound_slug": _preferred_outbound_slug(self)})

    def to_model(self) -> UserModel:
        from hiddifypanel.models import ConfigEnum, hconfig
        from hiddifypanel.models.external_model.account import UserModel

        return UserModel(
            name=self.name,
            comment=self.comment,
            uuid=self.uuid,
            telegram_id=self.telegram_id,
            lang=self.lang or hconfig(ConfigEnum.lang),
            id=self.id,
            last_online=self.last_online,
            last_modified_time=self.last_modified_time,
            usage_limit_GB=self.usage_limit_GB,
            package_days=self.package_days,
            mode=self.mode,
            start_date=self.start_date,
            current_usage_GB=self.current_usage_GB,
            last_reset_time=self.last_reset_time,
            added_by_uuid=self.admin.uuid if self.admin else None,
            ed25519_private_key=self.ed25519_private_key,
            ed25519_public_key=self.ed25519_public_key,
            wg_pk=self.wg_pk,
            wg_pub=self.wg_pub,
            wg_psk=self.wg_psk,
            is_active=self.is_active,
            enable=self.enable,
            deleted=bool(self.deleted),
            quota_free_traffic=self.quota_free_traffic or 0,
            quota_free_user=bool(self.quota_free_user),
            quota_free_active=bool(self.quota_free_active),
            **({"preferred_outbound_slug": slug} if (slug := _preferred_outbound_slug(self)) else {}),
        )

    def to_dict(self, convert_date=True, dump_id=False) -> dict:
        return self.to_model().to_dict(exclude=None if dump_id else {"id"}, convert_date=convert_date)

    # @staticmethod
    # def from_dict(data):
    #     """
    #     Returns a new User object created from a dictionary.
    #     """

    #     return User(
    #         name=data.get('name', ''),
    #         expiry_time=data.get('expiry_time', datetime.date.today() + relativedelta.relativedelta(months=6)),
    #         usage_limit_GB=data.get('usage_limit_GB', 1000),
    #         package_days=data.get('package_days', 90),
    #         mode=UserMode[data.get('mode', 'no_reset')],
    #         monthly=data.get('monthly', False),
    #         start_date=data.get('start_date', None),
    #         current_usage_GB=data.get('current_usage_GB', 0),
    #         last_reset_time=data.get('last_reset_time', datetime.date.today()),
    #         comment=data.get('comment', None),
    #         telegram_id=data.get('telegram_id', None),
    #         added_by=data.get('added_by', 1)
    #     )


def _preferred_outbound(user: User) -> int | None:
    value = user.extra_params_json().get("preferred_outbound")
    try:
        return int(value) if value not in (None, "", False) else None
    except (TypeError, ValueError):
        return None


def _preferred_outbound_slug(user: User) -> str | None:
    from hiddifypanel.models.outbound import Outbound

    return Outbound.slug_by_id(_preferred_outbound(user))


def _set_preferred_outbound(user: User, outbound_id: int | None) -> None:
    """Set (or clear) the preferred outbound in ``extra_params``, keeping its other keys."""
    if _preferred_outbound(user) == (outbound_id or None):
        return
    extra = user.extra_params_json()
    extra.pop("outbound", None)  # legacy key
    if outbound_id:
        extra["preferred_outbound"] = int(outbound_id)
    else:
        extra.pop("preferred_outbound", None)
    user.extra_params = json.dumps(extra, ensure_ascii=False) if extra else "{}"


@event.listens_for(User, "before_insert")
def on_user_insert(mapper, connection, target):
    from hiddifypanel import hutils

    hutils.model.gen_username(target)
    # hutils.model.gen_password(target)
    hutils.model.gen_ed25519_keys(target)
    hutils.model.gen_wg_keys(target)
    target.last_modified_time = datetime.datetime.now()


@event.listens_for(User, "before_update")
def on_user_update(mapper, connection, target):
    """Bump last_modified_time on any ORM attribute change (admin edits, usage via ORM, etc.)."""
    target.last_modified_time = datetime.datetime.now()


# ---------------------------------------------------------------- the quota marks (User.quota_free_*)
# Set once per flush, from each user's final state (owner, limit, usage, on or not) against the last flushed one: what
# the super admin gives an agent's user (it has no limits) counts against nobody's quota, and taking it back (a lower
# limit, a delete, turning it off, ending) takes the mark back. Not while accounts are written as they were (a restore,
# a node sync, a deleted agent's users moving up: AdminUser.quota_marks_off): their marks come with them.

_STATE = ("enable", "usage_limit", "current_usage", "package_days", "start_date", "mode", "deleted", "added_by")


def _keep_old_value(_target, value, _oldvalue, _initiator):
    return value


# The old value of each field the marks compare is loaded when it changes (also on a row read before a commit)
for _name in _STATE:
    event.listen(getattr(User, _name), "set", _keep_old_value, active_history=True, retval=True)


class _Before:
    """A user as it was at the last flush (the changed fields' old values), for its properties (is_active)."""

    def __init__(self, user: User, old: dict):
        self._user, self._old = user, old

    def __getattr__(self, name):
        if name in self._old:
            return self._old[name]
        attr = getattr(type(self._user), name, None)
        if isinstance(attr, property):
            return attr.fget(self)
        return getattr(self._user, name)


def _is_super(admin_id: int | None) -> bool:
    owner = db.session.get(AdminUser, admin_id or 1)
    return owner is not None and owner.mode == AdminMode.super_admin


def _mark_new(user: User) -> None:
    """The super admin creates it for an agent: none of it counts there."""
    if _is_super(user.added_by):
        return  # its own users: no quota counts them
    user.quota_free_user = True
    limit = user.usage_limit if user.usage_limit is not None else User.__table__.c.usage_limit.default.arg
    user.quota_free_traffic = int(limit or 0)


def _mark_changed(user: User, gift: bool) -> None:
    from sqlalchemy import inspect as sa_inspect

    attrs = sa_inspect(user).attrs
    old = {}
    for name in _STATE:
        hist = attrs[name].history
        if hist.deleted:
            old[name] = hist.deleted[0]
    if not old:
        return
    if old.get("deleted") and not user.deleted:
        # back from deleted (an upsert of its uuid): as a new user, the super admin's gift or counted again
        if gift:
            _mark_new(user)
        else:
            user.quota_free_user, user.quota_free_traffic, user.quota_free_active = False, 0, False
        return
    before = _Before(user, old)
    if "added_by" in old and old["added_by"] != user.added_by and gift and not _is_super(user.added_by):
        user.quota_free_user = True  # the super admin gives the new owner this user: none of it counts there
        user.quota_free_traffic = max(user.usage_limit or 0, user.quota_free_traffic or 0)
        user.quota_free_active = False
        return
    if "usage_limit" in old and old["usage_limit"] is not None and user.usage_limit is not None:
        # the free part is already less what a reset in this change used (spend_traffic)
        user.quota_free_traffic = User.free_after_limit(user.quota_free_traffic or 0, int(old["usage_limit"]), int(user.usage_limit), user.current_usage or 0, gift=gift)
    was_on, is_on = before.is_active, user.is_active
    if not user.enable:
        user.quota_free_active = False  # off: on again counts (unless the super admin does it)
    elif is_on and not was_on:
        user.quota_free_active = gift  # back on (turned on, days, data, a reset): the super admin's gift, or it counts


@event.listens_for(Session, "before_flush")
def _quota_marks(session, _flush_context, _instances) -> None:
    users_new = [o for o in session.new if isinstance(o, User)]
    users_dirty = [o for o in session.dirty if isinstance(o, User)]
    if not (users_new or users_dirty) or quota_marks_restoring():
        return
    gift = marking_gifts()
    with session.no_autoflush:
        if gift:
            for user in users_new:
                if not user.deleted:
                    _mark_new(user)
        for user in users_dirty:
            if not user.deleted and session.is_modified(user, include_collections=False):
                _mark_changed(user, gift)

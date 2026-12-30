from __future__ import annotations

import contextlib
import datetime
import math
from enum import auto
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import BigInteger, Date, Enum, ForeignKey, String, case, event, func, update
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON
from strenum import StrEnum

from hiddifypanel import g
from hiddifypanel.database import db, db_execute
from hiddifypanel.models.base_account import BaseAccount
from hiddifypanel.models.reset_mode import UserMode, days_to_reset, should_reset
from hiddifypanel.models.role import Role
from hiddifypanel.models.usage import DailyUsage

if TYPE_CHECKING:
    from hiddifypanel.models.external_model.account import AccountModel, AdminModel
    from hiddifypanel.models.user import User


class AdminMode(StrEnum):
    """
    The "UserMode" class is an enumeration that defines five possible modes: "no_reset", "monthly", "weekly",
    "daily", and "disable". These modes represent different settings that can be applied to a user account,
    such as the frequency at which data is reset or whether the account is currently disabled. The class is
    implemented using the "StrEnum" base class and the "auto()" function to generate unique values for each mode.
    """

    super_admin = auto()
    admin = auto()
    agent = auto()


def _outbound_slug(outbound_id: int | None) -> str | None:
    from hiddifypanel.models.outbound import Outbound

    return Outbound.slug_by_id(outbound_id)


class AdminUser(BaseAccount):
    """
    This is a model class for a user in a database that includes columns for their ID, UUID, name, online status,
    account expiration date, usage limit, package days, mode, start date, current usage, last reset time, and comment.
    """

    hide_deleted = True

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    mode: Mapped[AdminMode] = mapped_column(Enum(AdminMode), default=AdminMode.agent)

    @classmethod
    def count_by_mode(cls) -> dict[AdminMode, int]:
        """Admins (not deleted) of each mode."""
        return {mode: n for mode, n in db.session.query(cls.mode, func.count()).group_by(cls.mode).all()}
    can_add_admin: Mapped[bool] = mapped_column(default=False)
    #: Which actions this admin may perform / grant to its sub-admins (see hiddifypanel.admin_capabilities).
    #: Super admins ignore this and always have every capability.
    capabilities: Mapped[dict | None] = mapped_column(JSON, default=None, nullable=True)
    max_users: Mapped[int] = mapped_column(default=100)
    max_active_users: Mapped[int] = mapped_column(default=100)
    # None = no limit. Online means seen in the last 24 hours.
    max_online_users: Mapped[int | None] = mapped_column(default=None, nullable=True)
    # Traffic (GB) this admin and its sub-admins may give out to their users (see given_traffic_GB); None = no limit.
    max_total_usage_GB: Mapped[float | None] = mapped_column(default=None, nullable=True)
    #: Traffic (bytes) this admin's users used that is no longer in their limits: wiped by a usage reset or a renew the
    #: admin made, or used by a user it deleted. With the users' limits it is the traffic this admin gave out.
    spent_traffic: Mapped[int | None] = mapped_column(BigInteger, default=0, nullable=True)
    #: The part of this agent's quotas (users, active users, traffic in bytes) the super admin gave it directly: the
    #: super admin has no limits, so that part does not come out of the quotas of the agents above it.
    gift_users: Mapped[int | None] = mapped_column(default=0, nullable=True)
    gift_active_users: Mapped[int | None] = mapped_column(default=0, nullable=True)
    gift_traffic: Mapped[int | None] = mapped_column(BigInteger, default=0, nullable=True)
    #: No traffic limit of its own as the super admin's gift: its parent keeps paying its share as before
    #: (``unlimited_share_traffic``, bytes) and beyond that its use counts against nobody's quota
    gift_unlimited_traffic: Mapped[bool | None] = mapped_column(default=False, nullable=True)
    unlimited_share_traffic: Mapped[int | None] = mapped_column(BigInteger, default=0, nullable=True)
    #: Traffic (bytes) of this admin's users and all its sub-admins' users since the last reset: the usage update adds
    #: to it (``add_usages``), so it is not lowered when a user is reset or deleted. ``max_total_usage_GB`` limits it.
    current_usage: Mapped[int | None] = mapped_column(BigInteger, default=0, nullable=True)
    #: How often ``current_usage`` goes back to zero, counted from ``start_date`` (its first traffic), as for users.
    usage_mode: Mapped[UserMode | None] = mapped_column(Enum(UserMode), default=UserMode.no_reset, nullable=True)
    start_date: Mapped[datetime.date | None] = mapped_column(Date, default=None, nullable=True)
    last_reset_time: Mapped[datetime.date | None] = mapped_column(Date, default=datetime.date.today, nullable=True)
    #: Sign-in username instead of the UUID (lowercase, unique; never for super admins; needs a strong
    #: password). See hiddifypanel.admin_credentials.
    alias: Mapped[str | None] = mapped_column(String(64), default=None, nullable=True, index=True)
    #: Whether the password was strong when it was set (only its hash is kept): an alias needs a strong one.
    password_strong: Mapped[bool | None] = mapped_column(default=False, nullable=True)
    #: [kind, target, value] rows added to the subscription of every user of this admin and its
    #: sub-admins (merged with the users' own; see proxy_v3.user_configs).
    additional_configs: Mapped[list | None] = mapped_column(JSON, default=list, nullable=True)
    #: Outbound id this admin's users (and its sub-admins' users) leave through, unless the user (or a nearer
    #: admin) chose another; None = automatic. See proxy_v3.outbounds.admin_default_outbounds.
    default_outbound_id: Mapped[int | None] = mapped_column(default=None, nullable=True)
    # Admin V2 users page, this admin's own: {"pinned": [user uuid…], "order": [user uuid…], "guide_seen": bool}.
    # Not part of the admin's synced data (AdminModel lists its fields), so it stays on this panel.
    users_layout: Mapped[dict | None] = mapped_column(JSON, default=None, nullable=True)
    #: {ConfigEnum key: value} for this admin's users and its sub-admins' users (the user page's customization);
    #: see hiddifypanel.admin_overrides. Not synced to nodes, like additional_configs.
    override_settings: Mapped[dict | None] = mapped_column(JSON, default=None, nullable=True)
    #: The free test package of this admin's Telegram link: {"enabled", "days", "usage_gb", "approval"}; None = the
    #: nearest parent's (see hiddifypanel.free_test). Not synced to nodes, like override_settings.
    free_package: Mapped[dict | None] = mapped_column(JSON, default=None, nullable=True)
    users: Mapped[list[User]] = relationship("User", backref="admin")
    usages: Mapped[list[DailyUsage]] = relationship("DailyUsage", backref="admin")
    parent_admin_id: Mapped[int | None] = mapped_column(ForeignKey("admin_user.id"), default=1)
    # post_update: the owner is its own parent; a row that depends on itself can only be written with its parent set after it.
    parent_admin: Mapped[AdminUser | None] = relationship("AdminUser", remote_side=[id], backref="sub_admins", post_update=True)

    def _password_set(self, password: str) -> None:
        from hiddifypanel import admin_credentials as creds

        self.password_strong = creds.is_strong(password, avoid=creds.admin_avoid(self))

    @property
    def role(self) -> Role | None:
        match self.mode:
            case AdminMode.super_admin:
                return Role.super_admin
            case AdminMode.admin:
                return Role.admin
            case AdminMode.agent:
                return Role.agent
        return None

    @staticmethod
    def form_schema(schema):
        return schema.dump(AdminUser())

    def to_schema(self):
        from hiddifypanel.panel.commercial.restapi.v2.admin.schema import AdminSchema

        return AdminSchema.model_validate({**self.to_dict(), "default_outbound_slug": _outbound_slug(self.default_outbound_id)})

    def get_id(self) -> str | None:
        return f"admin_{self.id}"

    def to_model(self) -> AdminModel:
        from hiddifypanel.models import ConfigEnum, hconfig
        from hiddifypanel.models.external_model.account import AdminModel

        return AdminModel(
            name=self.name,
            comment=self.comment,
            uuid=self.uuid,
            telegram_id=self.telegram_id,
            lang=self.lang or hconfig(ConfigEnum.admin_lang),
            id=self.id,
            mode=self.mode,
            can_add_admin=self.can_add_admin,
            capabilities=dict(self.capabilities) if self.capabilities else None,
            parent_admin_uuid=self.parent_admin.uuid if self.parent_admin else None,
            max_users=self.max_users,
            max_active_users=self.max_active_users,
            max_online_users=self.max_online_users,
            max_total_usage_GB=self.max_total_usage_GB,
            usage_mode=self.usage_mode or UserMode.no_reset,
            current_usage_GB=self.current_usage_GB,
            spent_traffic=self.spent_traffic or 0,
            gift_users=self.gift_users or 0,
            gift_active_users=self.gift_active_users or 0,
            gift_traffic=self.gift_traffic or 0,
            gift_unlimited_traffic=bool(self.gift_unlimited_traffic),
            unlimited_share_traffic=self.unlimited_share_traffic or 0,
            start_date=self.start_date,
            last_reset_time=self.last_reset_time,
            **({"default_outbound_slug": slug} if (slug := _outbound_slug(self.default_outbound_id)) else {}),
            # Only a deleted admin carries it (it travels to the nodes); backups never see one, since queries hide them.
            **({"deleted": True} if self.deleted else {}),
        )

    def to_dict(self, convert_date=True, dump_id=False) -> dict:
        return self.to_model().to_dict(exclude=None if dump_id else {"id"})

    @classmethod
    def new_for_uuid(cls, uuid: str) -> AdminUser:
        return AdminUser(uuid=uuid, name="unknown", parent_admin_id=AdminUser.current_admin_or_owner().id)

    @classmethod
    def external_model(cls) -> type[AdminModel]:
        from hiddifypanel.models.external_model.account import AdminModel

        return AdminModel

    @classmethod
    def add_or_update(cls, commit: bool = True, old_uuid=None, **data) -> AdminUser:
        # Forward old_uuid so uuid renames update the existing row instead of inserting a duplicate.
        return cls.upsert(cls.external_model().coerce(data), commit=commit, old_uuid=old_uuid)

    @classmethod
    def upsert(cls, data: AccountModel, *, commit: bool = True, old_uuid: str | None = None) -> AdminUser:
        row = cls.external_model().coerce(data)
        dbuser = super().upsert(row, commit=False, old_uuid=old_uuid)

        if dbuser.id != 1 and row.has("parent_admin_uuid"):
            parent = row.parent_admin_uuid
            if not parent or parent == str(dbuser.uuid):
                parent_admin = cls.current_admin_or_owner()
            else:
                parent_admin = cls.by_uuid(parent, create=False) or cls.current_admin_or_owner()
            # Never make an admin its own parent (detaches from the tree / parent quotas).
            if parent_admin.id == dbuser.id:
                if not dbuser.parent_admin_id:
                    dbuser.parent_admin_id = cls.get_super_admin().id
            else:
                dbuser.parent_admin_id = parent_admin.id
        elif dbuser.id != 1 and not dbuser.parent_admin_id:
            owner = cls.current_admin_or_owner()
            dbuser.parent_admin_id = owner.id if owner.id != dbuser.id else cls.get_super_admin().id

        if row.mode is not None:
            dbuser.mode = row.mode
        # Account 1 is this panel's owner, its Super Admin: also on a node, where the parent's list (which has the
        # node's owner as an agent) would otherwise leave the node without one.
        if dbuser.id == 1:
            dbuser.mode = AdminMode.super_admin
        if row.has("capabilities") and row.capabilities is not None:
            from hiddifypanel import admin_capabilities as caps

            dbuser.capabilities = caps.normalize(row.capabilities)
            dbuser.can_add_admin = caps.sync_can_add_admin(dbuser.capabilities)
        elif row.can_add_admin is not None:
            dbuser.can_add_admin = row.can_add_admin
            # Keep capabilities.add_sub_admins in sync when only the legacy flag is sent.
            from hiddifypanel import admin_capabilities as caps

            current = caps.own(dbuser) if dbuser.capabilities else caps.defaults_for_mode(dbuser.mode, can_add_admin=row.can_add_admin)
            current[caps.ADD_SUB_ADMINS] = bool(row.can_add_admin)
            dbuser.capabilities = current
        if row.max_users is not None:
            dbuser.max_users = row.max_users
        if row.max_active_users is not None:
            dbuser.max_active_users = row.max_active_users
        # 0 or a negative value clears these optional limits (None alone means "not sent").
        if row.max_online_users is not None:
            dbuser.max_online_users = row.max_online_users if row.max_online_users > 0 else None
        if row.max_total_usage_GB is not None:
            dbuser.max_total_usage_GB = row.max_total_usage_GB if row.max_total_usage_GB > 0 else None
        if row.usage_mode is not None:
            dbuser.usage_mode = row.usage_mode
        if row.current_usage_GB is not None:
            dbuser.current_usage_GB = row.current_usage_GB
        if row.has("start_date"):
            dbuser.start_date = row.start_date
        if row.last_reset_time is not None:
            dbuser.last_reset_time = row.last_reset_time
        if quota_marks_restoring():  # a restore, a node sync: never from an API call (a stale copy would undo them)
            for kept in ("spent_traffic", "gift_users", "gift_active_users", "gift_traffic", "gift_unlimited_traffic", "unlimited_share_traffic"):
                if getattr(row, kept) is not None:
                    setattr(dbuser, kept, getattr(row, kept))
        if row.has("default_outbound_slug"):
            from hiddifypanel.models.outbound import Outbound

            dbuser.default_outbound_id = Outbound.id_by_slug(row.default_outbound_slug)
        if dbuser.id == 1 and dbuser.deleted:  # the owner is never deleted
            dbuser.undelete(commit=False)
        elif dbuser.deleted:  # deleted on the other panel: what is still under it here goes to the owner
            dbuser.hand_over_to(cls.get_super_admin())
        if commit:
            db.session.commit()
        return dbuser

    def recursive_users_query(self):
        from .user import User

        admin_ids = self.recursive_sub_admins_ids()
        return User.query.filter(User.added_by.in_(admin_ids), User.deleted.is_(False))

    def limited_ancestors(self) -> list[AdminUser]:
        """This admin and its parents up to the first super admin: each one's limits apply to the users below it."""
        chain: list[AdminUser] = []
        admin: AdminUser | None = self
        seen: set[int] = set()
        while admin is not None and admin.id not in seen and admin.mode != AdminMode.super_admin:
            chain.append(admin)
            seen.add(admin.id)
            admin = admin.parent_admin
        return chain

    @property
    def current_usage_GB(self) -> float:
        return (self.current_usage or 0) / 1024**3

    @current_usage_GB.setter
    def current_usage_GB(self, value: float | None) -> None:
        self.current_usage = int(max(0.0, min(1_000_000.0, value or 0)) * 1024**3)

    def total_usage_GB(self) -> float:
        """Traffic used by this admin's users and all its sub-admins' users since the last reset."""
        return self.current_usage_GB

    def usage_should_reset(self) -> bool:
        return should_reset(self.usage_mode, self.start_date, self.last_reset_time)

    def reset_usage(self, *, by_parent: bool = False, by_super: bool = False, charge: int | None = None, branch: list[AdminUser] | None = None) -> None:
        """A new period: the used traffic and what its users' resets spent start again from 0.

        ``by_parent``: an admin above resets it by hand: its traffic counter starts again from 0, its whole traffic quota
        is free again, and what it had given out moves up to its parent's quota (``by_super``: the super admin's reset,
        which has no limits, so nothing moves up). Its users are not changed in any way: the limits they have simply no
        longer count against its quota (``User.quota_free_traffic``, bookkeeping only). The same for its sub-agents
        without a traffic limit of their own (they spend its quota); a sub-agent with one keeps the quota it was given.
        On its own reset period, with a traffic limit of its own, only the spent traffic starts again (the quota its
        parent gave it is a quota per period); without one it spends its parent's quota, so that moves up.
        """
        from .user import User

        self.last_reset_time = datetime.date.today()
        self.current_usage = 0
        parent = self.parent_admin
        has_parent = parent is not None and parent.id != self.id
        if by_parent:
            branch = branch if branch is not None else self._spending_branch()
            if charge is None:
                charge = self.reset_charge(branch)
            if charge and has_parent and not by_super:
                parent.spent_traffic = (parent.spent_traffic or 0) + charge
            ids = [a.id for a in branch]
            # all of each limit free; a larger free part (what it used of a lowered limit) stays as it is
            free = func.coalesce(User.quota_free_traffic, 0)
            User.query.filter(User.added_by.in_(ids), User.deleted.is_(False)).update(
                {User.quota_free_traffic: case((free > User.usage_limit, free), else_=User.usage_limit), User.last_modified_time: datetime.datetime.now()},
                synchronize_session="fetch",
            )
            for a in branch:
                a.spent_traffic = 0
            return
        moves_up = self.charge_limit("max_total_usage_GB") is None  # it spends its parent's quota
        if moves_up and self.spent_traffic and has_parent:
            parent.spent_traffic = (parent.spent_traffic or 0) + self.spent_traffic
        self.spent_traffic = 0

    def reset_by_admin(self, *, by_super: bool) -> None:
        """An admin above resets this agent's usage by hand (the Admins page, the admin APIs): reset_usage(by_parent=True)
        after checking its parent has the traffic left to pay for it (ValueError when not; the super admin pays
        nothing). Call it after the rest of the save (a new parent, a new quota)."""
        db.session.flush()
        db.session.expire(self, ["parent_admin"])
        parent = self.parent_admin
        if not by_super and AdminUser.gift_outsider(parent):
            raise ValueError(AdminUser.GIFT_OUTSIDER_MESSAGE)  # it would give out more under someone else's unlimited gift
        branch = self._spending_branch()
        charge = self.reset_charge(branch)  # once: checked and charged the same
        if parent is not None and self.charge_limit("max_total_usage_GB") is not None and not by_super:
            if charge > 0 and not AdminUser.traffic_fits({parent.id: charge / 1024**3}):
                raise ValueError("Traffic limit reached: the admin above has not enough traffic left for this reset")
        self.reset_usage(by_parent=True, by_super=by_super, charge=charge, branch=branch)

    def reset_charge(self, branch: list[AdminUser] | None = None) -> int:
        """What an admin's reset of this agent costs its parent (bytes): the part of the parent's own share of the agent's
        traffic quota (its limit less the super admin's gift) the reset frees. The reset frees what the agent and the
        sub-agents spending its quota gave out (``given``); the quotas of sub-agents with a limit of their own stay
        used. The gift is used last: of the agent's use ``used``, ``min(share, used)`` is the parent's share, and after
        the reset ``min(share, used - given)`` of it is still used."""
        given = sum(a.own_traffic_bytes() for a in (branch if branch is not None else self._spending_branch()))
        share = self.charge_limit("max_total_usage_GB")
        if share is None:
            return given  # no limit of its own: it spends its parent's quota, all of it moves up
        share_b, used = int(share * 1024**3), int(self.quota_used("max_total_usage_GB") * 1024**3)
        return max(0, min(share_b, used) - min(share_b, max(0, used - given)))

    def _spending_branch(self) -> list[AdminUser]:
        """This agent and the agents below it that spend its traffic quota (no traffic limit of their own, all the way)."""
        out, todo, seen = [], [self], set()
        while todo:
            admin = todo.pop()
            if admin.id in seen:
                continue
            seen.add(admin.id)
            out.append(admin)
            todo.extend(sub for sub in admin.sub_admins if sub.id != admin.id and sub.charge_limit("max_total_usage_GB") is None)
        return out

    # ------------------------------------------------------------------ quotas (reservation model)
    # An agent's quota (max_users, max_active_users, max_total_usage_GB) is spent by its own users AND by the quotas it
    # gives its sub-agents: a sub-agent's quota leaves its parent's at once. So what an agent has left is exactly what
    # it may still give, and every check looks at one agent only: the owner of the change (or, for an agent without
    # that limit, the first agent above it that has it).
    QUOTA_KEYS = ("max_users", "max_active_users", "max_total_usage_GB")

    def quota_limit(self, key: str) -> float | None:
        """This agent's own ``key`` limit; None: none of its own (a super admin; traffic: empty or 0)."""
        if self.mode == AdminMode.super_admin:
            return None
        value = getattr(self, key)
        if key == "max_total_usage_GB":
            return value or None
        return value

    def quota_used(self, key: str) -> float:
        """How much of its ``key`` quota this agent has used: its own users (traffic: their limits plus what it spent)
        and the quota of each sub-agent (a sub-agent without that limit of its own passes its use up). A few queries for
        the whole branch, whatever its depth."""
        return self._quota_used_map(key)[self.id]

    def quota_charge(self, key: str) -> float:
        """What this agent takes of its parent's ``key`` quota: its own limit (less what the super admin gave it), or (no
        limit of its own) what it uses."""
        limit = self.charge_limit(key)
        return float(limit) if limit is not None else self.quota_used(key)

    _GIFTS = {"max_users": "gift_users", "max_active_users": "gift_active_users", "max_total_usage_GB": "gift_traffic"}

    def quota_gift(self, key: str) -> float:
        """The part of its ``key`` quota the super admin gave it (traffic in GB)."""
        value = getattr(self, self._GIFTS[key]) or 0
        return value / 1024**3 if key == "max_total_usage_GB" else float(value)

    def _set_gift(self, key: str, amount: float) -> None:
        amount = max(0.0, amount)
        setattr(self, self._GIFTS[key], int(amount * 1024**3) if key == "max_total_usage_GB" else int(round(amount)))

    def unlimited_gift(self, key: str) -> bool:
        """Whether it has no ``key`` limit of its own as the super admin's gift: beyond its parent's share
        (unlimited_share_traffic) its use counts against nobody's quota."""
        return key == "max_total_usage_GB" and bool(self.gift_unlimited_traffic) and self.mode != AdminMode.super_admin and not self.max_total_usage_GB

    def charge_limit(self, key: str) -> float | None:
        """Its own ``key`` limit as its parent's quota counts it, less the super admin's gift (unlimited as its gift: its
        parent's share, kept from before; None: no limit of its own, so it spends its parent's quota)."""
        if self.unlimited_gift(key):
            return (self.unlimited_share_traffic or 0) / 1024**3
        limit = self.quota_limit(key)
        return None if limit is None else max(0.0, float(limit) - self.quota_gift(key))

    @staticmethod
    def gift_for(old_limit: float | None, old_gift: float, new_limit: float | None, *, by_super: bool, whole: bool = False) -> float:
        """The super admin's gift of one quota once the limit goes from ``old_limit`` to ``new_limit`` (None: no limit):
        its raise adds to it and its lowering comes off it first; anyone else's lowering keeps it no larger than the
        limit. ``whole``: all of it is the super admin's (a new agent, or one it moves under another parent)."""
        if new_limit is None:
            return 0.0
        gift = old_gift
        if by_super:
            gift = float(new_limit) if whole or old_limit is None else gift + float(new_limit) - float(old_limit)
        return max(0.0, min(gift, float(new_limit)))

    @classmethod
    def gift_if(cls, agent: AdminUser | None, key: str, value: float | None, *, by_super: bool, moved: bool = False) -> float:
        """gift_for an agent (None: a new one) about to get a ``key`` limit of ``value`` (``moved``: under another
        parent)."""
        if agent is None:
            return cls.gift_for(None, 0.0, value, by_super=by_super, whole=True)
        if agent.unlimited_gift(key) and value is not None:  # a limit on it: above its parent's share, the super admin's
            share = 0.0 if moved else agent.charge_limit(key) or 0.0
            return max(0.0, float(value) - share) if by_super else 0.0
        return cls.gift_for(agent.quota_limit(key), agent.quota_gift(key), value, by_super=by_super, whole=moved)

    def note_quota_change(self, before: dict[str, float | None] | None, *, by_super: bool, whole: bool = False) -> None:
        """After its quotas were set (``before``: quota_notice.quota_snapshot before; None for a new agent): its gifts
        (see gift_for; ``whole``: the super admin moved it under another parent).

        The super admin taking an agent's traffic limit away (it had one), or leaving it empty on a new agent or one it
        moves, under a limited parent is its unlimited gift (an agent that already had none and stays put keeps spending
        its parent's quota: a save that only renames it changes nothing): the parent keeps paying its share as before (unlimited_share_traffic: its old limit less the gift, or
        what it used when it had none; nothing for a new agent or a move by the super admin) and beyond that its use
        counts nowhere. A limit set on it later ends that (the super admin's limit above the share is its gift)."""
        T = "max_total_usage_GB"
        for key in self.QUOTA_KEYS:
            if key != T:
                old = (before or {}).get(key)
                self._set_gift(key, self.gift_for(old, self.quota_gift(key) if before else 0.0, self.quota_limit(key), by_super=by_super, whole=whole or before is None))
        new, old = self.quota_limit(T), (before or {}).get(T)
        was_unlimited = bool(self.gift_unlimited_traffic) and before is not None and old is None
        if was_unlimited:
            if new is None:  # still unlimited (whoever saved it); moved by the super admin: none of it the new parent's
                if whole:
                    self.unlimited_share_traffic = 0
                return
            share = (self.unlimited_share_traffic or 0) / 1024**3
            self.gift_unlimited_traffic, self.unlimited_share_traffic = False, 0
            self._set_gift(T, max(0.0, float(new) - (0.0 if whole else share)) if by_super else 0.0)
            return
        if new is None and by_super and (before is None or whole or old is not None) and self._limited_above(T):
            if before is None or whole:
                share = 0.0
            elif old is not None:
                share = max(0.0, float(old) - self.quota_gift(T))
            else:
                share = self.quota_used(T)
            self.gift_unlimited_traffic, self.unlimited_share_traffic = True, int(share * 1024**3)
            self._set_gift(T, 0)
            return
        if new is not None:
            self.gift_unlimited_traffic, self.unlimited_share_traffic = False, 0
        self._set_gift(T, self.gift_for(old, self.quota_gift(T) if before else 0.0, new, by_super=by_super, whole=whole or before is None))

    def _limited_above(self, key: str) -> bool:
        """Whether some agent above this one has a ``key`` limit (only then does an unlimited gift matter). Its parent as
        saved now (a move sets only parent_admin_id)."""
        parent = db.session.get(AdminUser, self.parent_admin_id) if self.parent_admin_id else None
        return parent is not None and parent.id != self.id and parent.quota_holder(key) is not None

    def _quota_used_map(self, key: str) -> dict[int, float]:
        """``quota_used(key)`` of this agent and every agent below it, from one load of the branch."""
        from .user import User

        ids = self.recursive_sub_admins_ids()
        admins = {a.id: a for a in AdminUser.query.filter(AdminUser.id.in_(ids)).all()}
        own: dict[int, float] = {i: 0.0 for i in admins}
        # What the super admin gave and what a reset freed (User.quota_free_*) counts against nobody's quota
        alive = (User.added_by.in_(ids), User.deleted.is_(False))
        if key == "max_users":
            counted = (*alive, User.quota_free_user.isnot(True))
            for owner_id, n in db.session.query(User.added_by, func.count(User.id)).filter(*counted).group_by(User.added_by).all():
                own[owner_id] = float(n)
        elif key == "max_active_users":
            for u in User.query.filter(*alive, User.quota_free_user.isnot(True), User.quota_free_active.isnot(True)).all():
                if u.is_active:
                    own[u.added_by] = own.get(u.added_by, 0.0) + 1
        else:
            counted_limit = func.coalesce(func.sum(User.counted_limit_sql()), 0)
            limits = {owner_id: int(total or 0) for owner_id, total in db.session.query(User.added_by, counted_limit).filter(*alive).group_by(User.added_by).all()}  # MySQL sums come back as Decimal
            for a in admins.values():
                own[a.id] = (limits.get(a.id, 0) + (a.spent_traffic or 0)) / 1024**3
        children: dict[int, list[int]] = {}
        for a in admins.values():
            if a.parent_admin_id in admins and a.parent_admin_id != a.id and a.id != self.id:
                children.setdefault(a.parent_admin_id, []).append(a.id)
        used: dict[int, float] = {}

        def walk(admin_id: int, seen: set[int]) -> float:
            if admin_id in used:
                return used[admin_id]
            seen.add(admin_id)
            total = own.get(admin_id, 0.0)
            for child in children.get(admin_id, []):
                if child in seen:
                    continue
                child_used = walk(child, seen)
                limit = admins[child].charge_limit(key)
                total += float(limit) if limit is not None else child_used
            used[admin_id] = total
            return total

        walk(self.id, set())
        return used

    def unlimited_root(self, key: str = "max_total_usage_GB") -> AdminUser | None:
        """The first agent (this one or above, all the way up) that is unlimited as the super admin's gift: everything under
        it, its limited sub-agents too (their quotas came from it for free), counts against nobody's quota."""
        admin: AdminUser | None = self
        seen: set[int] = set()
        while admin is not None and admin.id not in seen and admin.mode != AdminMode.super_admin:
            if admin.unlimited_gift(key):
                return admin
            seen.add(admin.id)
            admin = admin.parent_admin
        return None

    @classmethod
    def gift_outsider(cls, owner: AdminUser | None) -> bool:
        """Whether the acting admin is above an unlimited gift of the super admin's that ``owner`` is under: what it
        would give there (a user, more data, a reset, a quota) would count against nobody's quota, so it may not. The
        super admin, that agent and the admins below it may."""
        if owner is None or acting_super():
            return False
        actor = _actor()
        if not isinstance(actor, AdminUser):
            return False  # no admin acts (a stranger's free test, the panel's own work): the agent's own flow
        root = owner.unlimited_root()
        if root is None:
            return False
        admin, seen = actor, set()
        while isinstance(admin, AdminUser) and admin.id not in seen:  # is the actor that agent or below it?
            if admin.id == root.id:
                return False
            seen.add(admin.id)
            admin = admin.parent_admin if admin.parent_admin_id != admin.id else None
        return True

    GIFT_OUTSIDER_MESSAGE = "This agent is unlimited as the super admin's gift: only it and its sub-admins can give out more there"

    @classmethod
    def placing_problem(cls, owner: AdminUser | None) -> str | None:
        """Why the acting admin may not put a user or an agent under ``owner`` (see gift_outsider)."""
        return cls.GIFT_OUTSIDER_MESSAGE if cls.gift_outsider(owner) else None

    def quota_holder(self, key: str) -> AdminUser | None:
        """The agent whose ``key`` quota a change here counts against: this one, or the first above it with that limit
        (None: no limit up to the super admin)."""
        admin: AdminUser | None = self
        seen: set[int] = set()
        while admin is not None and admin.id not in seen and admin.mode != AdminMode.super_admin:
            if admin.quota_limit(key) is not None:
                return admin
            if admin.unlimited_gift(key):
                return None  # unlimited as the super admin's gift: nothing above counts it
            seen.add(admin.id)
            admin = admin.parent_admin
        return None

    def quota_left(self, key: str) -> float | None:
        """What is left of the ``key`` quota a change here counts against (None: no limit)."""
        holder = self.quota_holder(key)
        if holder is None:
            return None
        return holder.quota_limit(key) - holder.quota_used(key)

    def own_traffic_bytes(self) -> int:
        """What this admin itself gave out (bytes; not its sub-agents): its users' limits that count (less what the super
        admin gave and what a reset freed) and what it spent."""
        from .user import User

        total = db.session.query(func.coalesce(func.sum(User.counted_limit_sql()), 0)).filter(User.added_by == self.id, User.deleted.is_(False)).scalar()
        return int(total or 0) + (self.spent_traffic or 0)  # MySQL sums come back as Decimal

    def given_traffic_GB(self) -> float:
        """Traffic this agent gave out (what max_total_usage_GB limits): its users' limits, what its resets, renews and
        deletes spent, and the traffic quotas of its sub-agents."""
        return self.quota_used("max_total_usage_GB")

    @classmethod
    def traffic_fits(cls, extra_GB_by_owner: dict[int, float]) -> bool:
        """Whether giving out this much more traffic (GB per owning admin id: a higher limit, a usage reset, a new user)
        fits the traffic quota it counts against (the owner's, or the first agent above it with one)."""
        if acting_super():
            # The super admin has no limits, and what it gives is marked on the users (User.quota_free_traffic)
            return True
        if any(gb > 0 and cls.gift_outsider(db.session.get(cls, owner_id)) for owner_id, gb in extra_GB_by_owner.items()):
            return False  # under someone else's unlimited gift it would count for nobody
        need: dict[int, float] = {}
        holders: dict[int, AdminUser] = {}
        for owner_id, gb in extra_GB_by_owner.items():
            owner = db.session.get(cls, owner_id) if gb > 0 else None
            holder = owner.quota_holder("max_total_usage_GB") if owner else None
            if holder is not None:
                need[holder.id] = need.get(holder.id, 0.0) + gb
                holders[holder.id] = holder
        # a little slack: GB values go through float conversions on the way
        return all(holders[i].given_traffic_GB() + gb <= holders[i].max_total_usage_GB + 1e-6 for i, gb in need.items())

    def sub_quota_problem(self, key: str, value: float | None, *, child: AdminUser | None = None, gift: float = 0.0, by_super: bool = False) -> str | None:
        """Why this agent can not give a sub-agent (``child``: an existing one, already under it) a ``key`` quota of
        ``value`` (None: no limit), or None when it can. What it takes of this agent's quota (``value`` less the super
        admin's ``gift``, see gift_if) leaves it at once, so it must fit what is left; and an existing sub-agent's
        quota can not go below what it already uses."""
        if value is not None and key == "max_total_usage_GB" and value <= 0:
            value = None
        if value is None and by_super:
            return None  # unlimited as the super admin's gift: nothing above counts it
        if not by_super and AdminUser.gift_outsider(self):
            current_limit = child.quota_limit(key) if child is not None else None
            raising = child is None or value is None or current_limit is None or float(value) > float(current_limit) + 1e-6
            if raising:
                return AdminUser.GIFT_OUTSIDER_MESSAGE
        if value is None and child is not None and child.unlimited_gift(key):
            if child.parent_admin_id == self.id:
                return None  # kept unlimited where it is: its parent pays its share as before
            value, gift = child.charge_limit(key), 0.0  # moved by someone else: the new parent pays its share
        elif child is not None and value is not None and not by_super:  # the super admin may set it below its use too
            used = child.quota_used(key)
            if value + 1e-6 < used:
                return f"{key} can not be lower than what the sub-admin already uses ({used:g})"
        holder = self.quota_holder(key)
        if holder is None:
            return None
        if value is None:
            return f"{key} needs a limit: yours is limited"
        # An existing sub-admin already counts in this quota when it sits under the same holder (its parent, or a move
        # between two agents that share one)
        old_holder = child.parent_admin.quota_holder(key) if child is not None and child.parent_admin is not None else None
        current = child.quota_charge(key) if old_holder is not None and old_holder.id == holder.id else 0.0
        left = holder.quota_limit(key) - holder.quota_used(key) + current
        charge = max(0.0, float(value) - gift)
        if charge <= current + 1e-6:  # it takes no more of this quota than it does now (the super admin's gift)
            return None
        if charge > left + 1e-6:
            return f"{key} can be at most {max(0.0, left) + gift:g} (what you have left)"
        return None

    @classmethod
    def spend_traffic(cls, user, used_bytes: int, owner_id: int | None = None, *, regive: bool) -> None:
        """A user's usage leaves its limit: what it used stays given out by its admin (``owner_id``, else its owner). The
        free part of its limit (User.quota_free_traffic) is used first and is gone with it; the rest is the admin's.
        ``regive``: a reset or renew gives that traffic again (the super admin's is its gift: nothing is spent); else a
        delete (what was used stays used, whoever deletes it)."""
        used_bytes = int(used_bytes or 0)
        if not used_bytes:
            return
        if regive and acting_super():
            # its gift: nothing is spent, and a free part kept above the limit for what was used is not needed any more
            user.quota_free_traffic = min(user.quota_free_traffic or 0, user.usage_limit or 0)
            return
        free = user.quota_free_traffic or 0
        user.quota_free_traffic = max(0, free - used_bytes)
        owner_id = owner_id or user.added_by
        if owner_id is not None and (amount := used_bytes - min(free, used_bytes)) and (owner := db.session.get(cls, owner_id)):
            owner.spent_traffic = (owner.spent_traffic or 0) + amount

    def days_to_reset(self) -> int | None:
        """None without a reset period."""
        if (self.usage_mode or UserMode.no_reset) == UserMode.no_reset:
            return None
        return days_to_reset(self.usage_mode, self.start_date)

    @classmethod
    def usage_with_ancestors(cls, direct: dict[int | None, int]) -> dict[int, int]:
        """Bytes used by the users of each admin (``direct``, by ``added_by``) -> bytes to add to each admin: its own
        users' and those of every admin below it. One query for the tree, then a walk up per admin, not per user."""
        parents: dict[int, int | None] = dict(cls.query_with_deleted().with_entities(cls.id, cls.parent_admin_id).all())
        totals: dict[int, int] = {}
        for admin_id, amount in direct.items():
            if not amount:
                continue
            if admin_id not in parents:  # unknown admin: the owner, as for the daily usage
                admin_id = 1
            seen: set[int] = set()
            while admin_id is not None and admin_id not in seen:  # the owner is its own parent
                seen.add(admin_id)
                totals[admin_id] = totals.get(admin_id, 0) + amount
                admin_id = parents.get(admin_id)
        return totals

    @classmethod
    def add_usages(cls, direct: dict[int | None, int], today: datetime.date) -> None:
        """Add the traffic of users (bytes by their admin id) to their admins and all the admins above them: a single
        UPDATE. Not committed. ``last_modified_time`` stays (the nodes are not sent every admin every minute)."""
        totals = cls.usage_with_ancestors(direct)
        if not totals:
            return
        table = cls.__table__
        db.session.execute(
            update(table)
            .where(table.c.id.in_(list(totals)))
            .values(
                current_usage=func.coalesce(table.c.current_usage, 0) + case(totals, value=table.c.id, else_=0),
                start_date=func.coalesce(table.c.start_date, today),
            )
        )

    def can_have_more_users(self, gb: float = 0) -> bool:
        """Room to create one more user (``gb`` GB) under this agent's quotas."""
        return self.room_for_users(1, gb) >= 1

    def room_for_users(self, wanted: int, gb_each: float = 0) -> int:
        """How many of ``wanted`` new users (``gb_each`` GB each) this agent may create now: what is left of its user,
        active-user (a new user is active) and traffic quotas. One check for a whole batch. The super admin: no limit."""
        if acting_super():
            return wanted
        if AdminUser.gift_outsider(self):
            return 0
        room = wanted
        for key in ("max_users", "max_active_users"):
            left = self.quota_left(key)
            if left is not None:
                room = min(room, math.floor(left + 1e-6))
        # Traffic: only for users that get some (a 0 GB user takes nothing of it)
        left = self.quota_left("max_total_usage_GB")
        if left is not None and gb_each > 0:
            room = min(room, max(0, math.floor(left / gb_each + 1e-6)))
        return max(0, room)

    def room_to_activate(self, wanted: int) -> int:
        """How many of ``wanted`` inactive users may be turned on now (what is left of the active-user quota)."""
        if acting_super():
            return wanted
        if AdminUser.gift_outsider(self):
            return 0
        left = self.quota_left("max_active_users")
        return wanted if left is None else max(0, min(wanted, math.floor(left + 1e-6)))

    @classmethod
    def can_turn_on(cls, user, owner: AdminUser | None = None) -> bool:
        """Whether ``user`` may be turned on (back) under ``owner`` (else its own): a user that counts against nobody's
        quota (the super admin's) always may, else as can_activate_more_users."""
        owner = owner or cls.owner_of(user)
        if cls.gift_outsider(owner):
            return False
        return bool(user.quota_free_user) or owner.can_activate_more_users()

    def can_activate_more_users(self) -> bool:
        """Whether this agent may turn one more user on (max_active_users)."""
        if acting_super():
            return True
        if AdminUser.gift_outsider(self):
            return False
        left = self.quota_left("max_active_users")
        return left is None or left >= 1 - 1e-6

    @classmethod
    def owner_of(cls, user) -> AdminUser:
        """The agent a user belongs to (its quotas count the user)."""
        return (db.session.get(cls, user.added_by) if user.added_by else None) or cls.get_super_admin()

    @classmethod
    def move_problem(cls, user, old_owner_id: int | None, new_owner_id: int, *, active: bool | None = None) -> str | None:
        """Why ``user`` can not move from one agent to another (its user / active-user quota is full), or None. Within
        the same quota a move takes nothing more."""
        old = db.session.get(cls, old_owner_id) if old_owner_id else None
        new = db.session.get(cls, new_owner_id)
        if new is not None and (problem := cls.placing_problem(new)):
            return problem
        if acting_super() or user.quota_free_user:  # the super admin has no limits; a free user counts nowhere
            return None
        for key in ("max_users", "max_active_users"):
            if key == "max_active_users" and (user.quota_free_active or not (user.is_active if active is None else active)):
                continue
            holder = new.quota_holder(key) if new else None
            if holder is None or (old is not None and (h := old.quota_holder(key)) is not None and h.id == holder.id):
                continue
            if holder.quota_limit(key) - holder.quota_used(key) < 1 - 1e-6:
                return "User limit reached: the new owner has no users or active users left"
        return None

    @classmethod
    def activations_that_fit(cls, users: list) -> list:
        """The ``users`` (to be turned on) that fit what is left of their owners' active-user quotas, in order."""
        if acting_super():
            return list(users)
        left: dict[int, float] = {}
        fit = []
        per_owner: dict[int | None, tuple[bool, AdminUser | None]] = {}  # owner id -> (outsider, holder): once each
        for user in users:
            if user.added_by not in per_owner:
                owner = cls.owner_of(user)
                per_owner[user.added_by] = (cls.gift_outsider(owner), owner.quota_holder("max_active_users"))
            outsider, holder = per_owner[user.added_by]
            if outsider:
                continue
            if user.quota_free_user:  # counts against nobody's quota
                fit.append(user)
                continue
            if holder is None:
                fit.append(user)
                continue
            if holder.id not in left:
                left[holder.id] = holder.quota_limit("max_active_users") - holder.quota_used("max_active_users")
            if left[holder.id] >= 1 - 1e-6:
                left[holder.id] -= 1
                fit.append(user)
        return fit

    def recursive_sub_admins_ids(self, depth=20, seen=None):
        if seen is None:
            seen = set()
        sub_admin_ids = []
        if self.id not in seen:
            sub_admin_ids.append(self.id)
            seen.add(self.id)
        if depth > 0:
            for sub_admin in self.sub_admins:
                sub_admin_ids += sub_admin.recursive_sub_admins_ids(depth - 1, seen=seen)
        return sub_admin_ids

    def remove(self, commit: bool = True) -> None:
        """Delete this admin and its sub-admins (kept as deleted); their users and usage go to its parent."""
        if self.id == 1 or self.id == g.account.id:
            # raise ValidationError(_("Owner can not be deleted!"))
            from apiflask import abort
            from flask_babel import gettext as __

            abort(422, __("Owner can not be deleted!"))
        # Its parent takes its users: the parent had given it its quotas, so the users and what it gave out always fit
        # there (only the part it had not used comes back to the parent).
        heir = self.parent_admin if self.parent_admin is not None and self.parent_admin_id != self.id else g.account
        users = self.recursive_users_query().all()
        # What an unlimited gift of the super admin's covered (everything under it: its users, its sub-agents' users,
        # what they spent) stays its gift: their limits are free at the heir and their spent traffic does not move. The
        # heir keeps paying what its share covered of it (min(share, what was given out there)), as before.
        unlimited_ids: set[int] = set()
        for admin in AdminUser.query.filter(AdminUser.id.in_(self.recursive_sub_admins_ids())).all():
            if admin.id == heir.id or not admin.unlimited_gift("max_total_usage_GB"):
                continue
            above = admin.parent_admin.unlimited_root() if admin.parent_admin is not None and admin.parent_admin_id != admin.id else None
            if above is not None and above.id != heir.id and above.id in set(self.recursive_sub_admins_ids()):
                continue  # inside an outer unlimited gift that goes too: that one counts for it
            # what its share covered: of what it uses (its users, its sub-agents' quotas, nested gifts' shares)
            used = int(admin.quota_used("max_total_usage_GB") * 1024**3)
            heir.spent_traffic = (heir.spent_traffic or 0) + min(admin.unlimited_share_traffic or 0, used)
            unlimited_ids.update(admin.recursive_sub_admins_ids())
        for u in users:
            if u.added_by in unlimited_ids:
                u.quota_free_traffic = max(u.usage_limit or 0, u.quota_free_traffic or 0)
        with quota_marks_off(restoring=False):  # its users move up as they are: no gift of the super admin's (flushed while off)
            for u in users:
                u.added_by = heir.id
            db.session.flush()

        ids = self.recursive_sub_admins_ids()
        DailyUsage.query.filter(DailyUsage.admin_id.in_(ids)).update({"admin_id": heir.id})
        for admin in AdminUser.query.filter(AdminUser.id.in_(ids)).all():
            if admin.id in unlimited_ids:
                admin.spent_traffic = 0
                admin.gift_unlimited_traffic, admin.unlimited_share_traffic = False, 0
            # What they gave out stays given out, now by the admin who takes their users
            if admin.spent_traffic and admin.id != heir.id:
                heir.spent_traffic = (heir.spent_traffic or 0) + admin.spent_traffic
                admin.spent_traffic = 0
            # The part of its quotas the super admin gave (its users may use it) stays the super admin's: the quota
            # that takes them (the heir's, or the first above with that limit) grows by it, as its gift
            if admin.id != heir.id:
                for key in self.QUOTA_KEYS:
                    gift = admin.quota_gift(key)
                    holder = heir.quota_holder(key) if gift > 0 else None
                    if holder is not None:
                        setattr(holder, key, (getattr(holder, key) or 0) + (gift if key == "max_total_usage_GB" else int(round(gift))))
                        holder._set_gift(key, holder.quota_gift(key) + gift)
                    admin._set_gift(key, 0)
            admin.soft_delete(commit=False)
        if commit:
            db.session.commit()

    def removed_by_sync(self) -> None:
        if self.id != 1:
            super().removed_by_sync()
            self.hand_over_to(AdminUser.get_super_admin())

    def absorb(self, other: AdminUser) -> None:
        """``other`` is this same person's second account here (the owner of a restored panel, kept as an agent before):
        everything of it comes to this one with its UUID, and an empty deleted account is left. Not committed."""
        import uuid as uuidlib

        from .message import Conversation

        other_uuid = other.uuid
        other.hand_over_to(self)
        DailyUsage.query.filter(DailyUsage.admin_id == other.id).update({"admin_id": self.id}, synchronize_session=False)
        mine = {t for (t,) in db.session.query(Conversation.telegram_id).filter(Conversation.admin_id == self.id)}
        for conversation in Conversation.query.filter(Conversation.admin_id == other.id).all():
            if conversation.telegram_id not in mine:
                conversation.admin_id = self.id
        other.soft_delete(commit=False)
        other.alias, other.telegram_id, other.spent_traffic = None, None, 0
        other.parent_admin_id = self.id
        other.uuid = str(uuidlib.uuid4())
        db.session.flush()  # the UUID is unique: free it first
        self.uuid = other_uuid
        db.session.flush()

    def hand_over_to(self, heir: AdminUser) -> None:
        """This admin's own users and sub-admins go to ``heir`` (a deleted admin would hide them from every list)."""
        from .user import User

        now = datetime.datetime.now()  # bulk updates skip the ORM hooks: the nodes see these rows changed
        User.query.filter(User.added_by == self.id).update({"added_by": heir.id, "last_modified_time": now}, synchronize_session=False)
        AdminUser.query_with_deleted().filter(AdminUser.parent_admin_id == self.id, AdminUser.id != self.id).update(
            {"parent_admin_id": heir.id, "last_modified_time": now}, synchronize_session=False
        )

    def __str__(self):
        return str(self.name)

    @staticmethod
    def get_super_admin() -> "AdminUser":
        admin = AdminUser.by_id(1)
        if not admin:
            db.session.add(AdminUser(id=1, uuid=str(uuid4()), name="Owner", mode=AdminMode.super_admin, comment=""))
            db.session.commit()

            db_execute("update admin_user set id=1 where name='Owner'", commit=True)
            admin = AdminUser.by_id(1)

        return admin

    @staticmethod
    def get_super_admin_uuid() -> str:
        return AdminUser.get_super_admin().uuid

    @staticmethod
    def current_admin_or_owner():
        if g and hasattr(g, "account") and g.account and isinstance(g.account, AdminUser):
            return g.account
        return AdminUser.by_id(1)  # from the session once loaded (it is asked for every new user)


@event.listens_for(AdminUser, "before_insert")
def before_insert(mapper, connection, target):
    from hiddifypanel import hutils

    hutils.model.gen_username(target)
    # hutils.model.gen_password(target)
    target.last_modified_time = datetime.datetime.now()


@event.listens_for(AdminUser, "before_update")
def on_admin_update(mapper, connection, target):
    """Bump last_modified_time so parent/node usage sync can detect admin changes."""
    target.last_modified_time = datetime.datetime.now()


@contextlib.contextmanager
def _flag(name: str):
    """Sets ``g.<name>`` while the block runs (nothing outside an app context)."""
    from flask import has_app_context

    if not has_app_context():
        yield
        return
    before = getattr(g, name, False)
    setattr(g, name, True)
    try:
        yield
    finally:
        setattr(g, name, before)


def _is_set(name: str) -> bool:
    from flask import has_app_context

    return has_app_context() and bool(getattr(g, name, False))


def quota_marks_off(*, restoring: bool = True):
    """Bookkeeping, not giving: the super admin's gift marks (User.quota_free_*) are not set while it runs (flush in
    it). ``restoring``: accounts are written as they were (bulk_register: a restore, a node sync), so their marks,
    spent traffic and gifts come from the incoming rows; else (a deleted agent's users moving up) only no gifts."""
    return _flag("quota_restoring" if restoring else "quota_no_gifts")


def quota_system_work():
    """The panel's own work (a usage update's periodic resets), even inside the super admin's request: nobody's gift."""
    return _flag("quota_system_work")


def quota_marks_restoring() -> bool:
    """Whether accounts are being written as they were (see quota_marks_off)."""
    return _is_set("quota_restoring")


def marking_gifts() -> bool:
    """Whether a change made now is a gift of the super admin's, to mark on the user."""
    return acting_super() and not any(_is_set(n) for n in ("quota_restoring", "quota_no_gifts", "quota_system_work"))


def _actor():
    """Who makes this change: the signed-in account, or the Telegram bot's admin where nobody signed in (its webhook)."""
    from flask import has_app_context

    if not has_app_context():
        return None
    return getattr(g, "account", None) or getattr(g, "quota_actor", None)


def acting_super() -> bool:
    """Whether the super admin is making this change (the panel signed in as one, or the Telegram bot for one): it has no
    limits, so quota checks let it through and what it gives comes out of nobody's quota."""
    actor = _actor()
    return isinstance(actor, AdminUser) and actor.mode == AdminMode.super_admin


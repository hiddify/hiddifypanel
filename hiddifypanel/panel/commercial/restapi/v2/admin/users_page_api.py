"""Users page of the new dashboard: list with status, create/edit, quick actions and bulk actions.

Same rules as the classic user admin (UserAdmin.py): users of the signed-in admin and its sub-admins,
soft delete, at least one user kept, admin user limits, and apply after every change.
"""

from __future__ import annotations

import datetime
import json
import re
import uuid as uuid_lib
from typing import Any

from apiflask import abort
from flask import request
from flask.views import MethodView
from sqlalchemy import case, func

from hiddifypanel import admin_capabilities as caps
from hiddifypanel import g, hutils
from hiddifypanel.auth import login_required
from hiddifypanel.database import db
from hiddifypanel.drivers import user_driver
from hiddifypanel.models import AdminUser, ConfigEnum, User, UserMode, hconfig, set_hconfig
from hiddifypanel.models.admin import marking_gifts
from hiddifypanel.models.outbound import Outbound
from hiddifypanel.models.role import Role
from hiddifypanel.models.tag import Tag, TagLink, tags_of
from hiddifypanel.models.user import ONE_GIG, package_mode_dic
from hiddifypanel.proxy_v3 import outbounds as ob
from hiddifypanel.proxy_v3 import user_configs

from . import node_read_only
from .admins_api import _link_domains

ALL_ROLES = {Role.super_admin, Role.admin, Role.agent}
#: Extra-param keys the form manages itself (not shown in the JSON editor).
MANAGED_EXTRA = ("preferred_outbound", user_configs.EXTRA_KEY)
MAX_PACKAGE_DAYS = 10000
MAX_USAGE_GB = 1_000_000
_UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


# --------------------------------------------------------------------------- reading


def _visible_admin_ids() -> list[int]:
    return g.account.recursive_sub_admins_ids()


def _users_query():
    return User.query.filter(User.added_by.in_(_visible_admin_ids()), User.deleted.is_(False))


def _status(user: User) -> str:
    """One clear state: disabled (turned off) > expired (no days left) > no_data (usage used up) > active."""
    if not user.enable:
        return "disabled"
    if user.remaining_days < 0:
        return "expired"
    if (user.usage_limit or 0) < (user.current_usage or 0):
        return "no_data"
    return "active"


def _iso(value: datetime.date | datetime.datetime | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        # Naive database times follow the panel process timezone (UTC in Docker).
        # Include the offset so browsers do not parse them as browser-local time.
        return None if value.year < 1970 else value.astimezone(datetime.timezone.utc).isoformat()
    return value.isoformat()


def _row(user: User, admins: dict[int, AdminUser], tag_map: dict[str, list[int]] | None = None) -> dict[str, Any]:
    owner = admins.get(user.added_by or 0)
    extra = user.extra_params_json()
    expires = user.start_date + datetime.timedelta(days=user.package_days or 0) if user.start_date else None
    periodic = user.mode in package_mode_dic
    return {
        "id": user.id,
        "uuid": user.uuid,
        "name": user.name,
        "comment": user.comment or "",
        "enable": bool(user.enable),
        "status": _status(user),
        "current_usage_GB": round(user.current_usage_GB, 3),
        "usage_limit_GB": round(user.usage_limit_GB, 3),
        "package_days": user.package_days,
        "remaining_days": user.remaining_days,
        # Not started: the package starts at the first connection.
        "start_date": _iso(user.start_date),
        "expire_date": _iso(expires),
        "mode": str(user.mode or UserMode.no_reset),
        "days_to_reset": user.days_to_reset() if periodic else None,
        "last_reset_time": _iso(user.last_reset_time),
        "last_online": _iso(user.last_online),
        "owner_uuid": owner.uuid if owner else None,
        "owner_name": owner.name if owner else "",
        "preferred_outbound": ob.preferred_outbound_id(extra),
        "additional_configs": len(extra.get(user_configs.EXTRA_KEY) or []) if isinstance(extra.get(user_configs.EXTRA_KEY), list) else 0,
        "telegram_id": user.telegram_id or None,
        "tags": (tag_map if tag_map is not None else tags_of("user", [user.uuid])).get(user.uuid, []),
    }


def _detail(user: User, admins: dict[int, AdminUser], tag_map: dict[str, list[int]] | None = None, inherited: int | None = None) -> dict[str, Any]:
    extra = user.extra_params_json()
    rows, _problems = user_configs.clean_rows(extra.get(user_configs.EXTRA_KEY))
    rest = {k: v for k, v in extra.items() if k not in MANAGED_EXTRA}
    return {
        **_row(user, admins, tag_map),
        "additional_configs": rows,
        # Rows the user also gets from its admin and the admins above.
        "inherited_configs": inherited if inherited is not None else len(user_configs.inherited_rows(user.uuid)),
        "extra_params": json.dumps(rest, indent=2, ensure_ascii=False) if rest else "{}",
    }


def _admins_map() -> dict[int, AdminUser]:
    ids = _visible_admin_ids()
    return {a.id: a for a in AdminUser.query.filter(AdminUser.id.in_(ids)).all()}


def _meta(admins: dict[int, AdminUser]) -> dict[str, Any]:
    actor: AdminUser = g.account
    outbounds = ob.ordered_rows(0)
    return {
        "me_uuid": actor.uuid,
        "link_domains": _link_domains(ConfigEnum.proxy_path_client),
        "admins": [
            {"uuid": a.uuid, "name": a.name, "parent_uuid": a.parent_admin.uuid if a.parent_admin and a.parent_admin.id in admins and a.id != actor.id else None}
            for a in sorted(admins.values(), key=lambda a: a.id)
        ],
        "outbounds": [{"id": o.id, "name": o.name, "mode": str(o.mode), "enabled": bool(o.enabled)} for o in outbounds],
        "can_add": actor.can_have_more_users() and not node_read_only.is_read_only(),
        "capabilities": caps.of(actor),
        "read_only": node_read_only.is_read_only(),
    }


# --------------------------------------------------------------------------- writing


def _number(body: dict, key: str, *, low: float, high: float, integer: bool) -> float | int:
    try:
        value = int(body[key]) if integer else float(body[key])
    except (TypeError, ValueError, KeyError):
        abort(400, f"{key} must be a number")
    if not low <= value <= high:
        abort(400, f"{key} must be between {low:g} and {high:g}")
    return value


TRAFFIC_LIMIT_MESSAGE = "Traffic limit reached: you (or an admin above you) gave out all the traffic you may give"


def _require_traffic(need: dict[int, float]) -> None:
    """Abort unless the traffic about to be given out (GB per owning admin id) fits every limit it counts for."""
    need = {owner: gb for owner, gb in need.items() if gb > 1e-9}
    if need and not AdminUser.traffic_fits(need):
        abort(400, TRAFFIC_LIMIT_MESSAGE)


def require_given_traffic(old_owner_id: int | None, new_owner_id: int | None, old_limit: int, new_limit: int, wiped: int, free: int = 0) -> None:
    """An edit gives out more traffic when it raises a user's limit (bytes), wipes some of its usage (a reset: ``wiped``
    is what that adds to the count, User.reset_cost), or moves it to an agent whose traffic quota did not count it yet. A change counts against one quota: the
    owner's (or the first agent above it with a traffic limit)."""
    old_owner = db.session.get(AdminUser, old_owner_id) if old_owner_id else None
    new_owner = db.session.get(AdminUser, new_owner_id) if new_owner_id else None
    old_holder = old_owner.quota_holder("max_total_usage_GB") if old_owner else None
    new_holder = new_owner.quota_holder("max_total_usage_GB") if new_owner else None
    if old_owner is None or (old_holder and new_holder and old_holder.id == new_holder.id) or old_holder is new_holder:
        _require_traffic({new_owner_id: (new_limit - old_limit + wiped) / ONE_GIG})
        return
    # Another quota: it takes all of it there, but the free part of its limit (``free``, User.quota_free_traffic)
    _require_traffic({new_owner_id: (max(0, new_limit - free) + wiped) / ONE_GIG})


def _apply_fields(user: User, body: dict[str, Any], *, creating: bool) -> None:
    # The quota checks below read the stored rows: no flush of this user's half-applied change before them (a lookup
    # such as the owner's would otherwise write the new limit first, and the change would count twice)
    with db.session.no_autoflush:
        _apply_fields_now(user, body, creating=creating)


def _apply_fields_now(user: User, body: dict[str, Any], *, creating: bool) -> None:
    old_limit, old_owner_id = (user.usage_limit or 0), user.added_by
    if creating or "name" in body:
        name = str(body.get("name") or "").strip()[:512]
        if not name:
            abort(400, "Name is required")
        user.name = name
    if "comment" in body:
        user.comment = str(body.get("comment") or "")[:512]
    # Limits/days before enable: is_active compares usage_limit, which is still None until flush
    # (and until these fields are applied on create).
    if "usage_limit_GB" in body:
        user.usage_limit_GB = _number(body, "usage_limit_GB", low=0, high=MAX_USAGE_GB, integer=False)
    if "package_days" in body:
        user.package_days = _number(body, "package_days", low=0, high=MAX_PACKAGE_DAYS, integer=True)
    if "enable" in body:
        want = bool(body.get("enable"))
        # Creating is gated in post(); here only enable off→on checks the *active* ceiling —
        # max_users must not block editing or turning someone back on.
        if want and not user.enable:
            # The active-user quota of the agent the user belongs to (the new one when it moves too)
            moving_to = AdminUser.by_uuid(str(body["owner_uuid"])) if body.get("owner_uuid") else None
            if not creating and not AdminUser.can_turn_on(user, moving_to):
                abort(400, "Active user limit reached: disable another user or raise max active users")
        user.enable = want
    if "mode" in body:
        try:
            user.mode = UserMode(str(body.get("mode")))
        except ValueError:
            abort(400, "Unknown reset mode")
    if "telegram_id" in body:
        raw = body.get("telegram_id")
        user.telegram_id = int(raw) if str(raw or "").strip().isdigit() else None

    if "owner_uuid" in body and body.get("owner_uuid"):
        owner = AdminUser.by_uuid(str(body["owner_uuid"]))
        if not owner or owner.id not in _visible_admin_ids():
            abort(403, "The owner must be you or one of your sub-admins")
        if not creating and owner.id != old_owner_id and (problem := AdminUser.move_problem(user, old_owner_id, owner.id)):
            abort(400, problem)
        user.added_by = owner.id

    if not creating:
        wiped = user.reset_cost() if body.get("reset_usage") else 0  # what the reset adds to the count
        require_given_traffic(old_owner_id, user.added_by, old_limit, user.usage_limit or 0, wiped, user.quota_free_traffic or 0)

    # Quick actions (classic "reset package days" / "reset usage" switches). The reset after the owner change: what it
    # wipes stays given out by the owner it was checked for (the new one on a move).
    if body.get("reset_days"):
        user.start_date = None
    if body.get("reset_usage"):
        user.reset_usage_by_admin()

    # Extra params: the JSON editor's keys plus the ones the form manages.
    extra = user.extra_params_json()
    if "extra_params" in body:
        caps.require(caps.MODIFY_USER_EXTRA)
        raw = body.get("extra_params")
        try:
            parsed = json.loads(raw) if isinstance(raw, str) else (raw or {})
        except ValueError:
            abort(400, "Extra params must be valid JSON")
        if not isinstance(parsed, dict):
            abort(400, "Extra params must be a JSON object")
        extra = {k: v for k, v in extra.items() if k in MANAGED_EXTRA} | {k: v for k, v in parsed.items() if k not in MANAGED_EXTRA}
    if "preferred_outbound" in body:
        caps.require(caps.OVERRIDE_PREFERRED_OUTBOUND)
        oid = body.get("preferred_outbound")
        if oid in (None, "", 0):
            extra.pop("preferred_outbound", None)
            extra.pop("outbound", None)  # legacy key
        else:
            if not Outbound.query.filter(Outbound.id == int(oid)).first():
                abort(400, "Unknown outbound")
            extra["preferred_outbound"] = int(oid)
    if user_configs.EXTRA_KEY in body:
        caps.require(caps.ADD_EXTRA_SUBLINKS)
        rows, problems = user_configs.clean_rows(body.get(user_configs.EXTRA_KEY))
        if problems:
            abort(400, "Additional configs: " + "; ".join(problems[:5]))
        if rows:
            extra[user_configs.EXTRA_KEY] = rows
        else:
            extra.pop(user_configs.EXTRA_KEY, None)
    user.extra_params = json.dumps(extra, ensure_ascii=False) if extra else "{}"


#: A bulk change bigger than this reaches the cores after the response (see user_driver.add_clients).
BACKGROUND_AFTER = 100


def _after_change(users: list[User], *, created: bool = False) -> bool:
    """Give the changed users to the cores' APIs, then write the configs (no xray reload: live connections stay).
    Many users go in one batch per driver; ``created``: new users, none is in a core yet (nothing to remove).
    Returns whether that batch is still running (in the background) when this returns."""
    background = len(users) > BACKGROUND_AFTER
    if len(users) == 1 and not created:
        user = users[0]
        user_driver.add_client(user) if user.is_active else user_driver.remove_client(user)
    else:
        user_driver.add_clients([user for user in users if user.is_active], background=background)
        if not created:
            user_driver.remove_clients([user for user in users if not user.is_active], background=background)
    hutils.apply_users.quick_apply_users(users_only=True)
    hutils.node.parent.notify_childs_users_changed()
    return background


def _get_user(uuid: str) -> User:
    user = User.by_uuid(str(uuid))
    if not user or user.added_by not in _visible_admin_ids():
        abort(404, "User not found")
    return user


class UsersPageApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def get(self):
        """Users page: users of the signed-in admin and its sub-admins, with what the page needs"""
        admins = _admins_map()
        users = _users_query().order_by(User.id.desc()).all()
        tag_map = tags_of("user")
        return {"users": [_row(u, admins, tag_map) for u in users], **_meta(admins)}

    def post(self):
        """Users page: add a user"""
        node_read_only.deny_write_on_node()
        body = request.get_json(silent=True) or {}
        actor: AdminUser = g.account
        body.setdefault("usage_limit_GB", 100)
        new_uuid = str(body.get("uuid") or uuid_lib.uuid4()).strip().lower()
        if not _UUID_RE.match(new_uuid):
            abort(400, "UUID is not valid")
        existing = User.query.filter(User.uuid == new_uuid).first()
        if existing and not existing.deleted:
            abort(400, "A user with this UUID exists")
        if existing:
            existing.purge(commit=False)  # a deleted user still held the UUID
        user = User(uuid=new_uuid, added_by=actor.id, enable=True, mode=UserMode.no_reset, current_usage=0)
        body.setdefault("package_days", 30)
        _apply_fields(user, body, creating=True)
        # Its owner's quotas (an owner picked in the form may be a sub-admin): users, active users, its data
        with db.session.no_autoflush:
            if problem := AdminUser.placing_problem(db.session.get(AdminUser, user.added_by)):
                abort(400, problem)
            if not db.session.get(AdminUser, user.added_by).can_have_more_users():
                abort(400, "User limit reached: you have no users, active users or traffic left")
            _require_traffic({user.added_by: (user.usage_limit or 0) / ONE_GIG})
        db.session.add(user)
        db.session.commit()
        if hconfig(ConfigEnum.first_setup):
            set_hconfig(ConfigEnum.first_setup, False)
        _after_change([user])
        return {"user": _detail(user, _admins_map())}


class UserPageApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def get(self, uuid):
        """Users page: one user, with extra params and additional configs"""
        return {"user": _detail(_get_user(uuid), _admins_map())}

    def patch(self, uuid):
        """Users page: update a user (also inline edits and quick resets)"""
        node_read_only.deny_write_on_node()
        user = _get_user(uuid)
        body = request.get_json(silent=True) or {}
        if "uuid" in body and str(body["uuid"]).strip().lower() != user.uuid:
            new_uuid = str(body["uuid"]).strip().lower()
            if not _UUID_RE.match(new_uuid):
                abort(400, "UUID is not valid")
            other = User.query.filter(User.uuid == new_uuid).first()
            if other and not other.deleted:
                abort(400, "A user with this UUID exists")
            if other:
                other.purge(commit=False)
            user_driver.remove_client(user)
            user.uuid = new_uuid
        _apply_fields(user, body, creating=False)
        db.session.commit()
        _after_change([user])
        return {"user": _detail(user, _admins_map())}

    def delete(self, uuid):
        """Users page: delete a user (kept as deleted; the UUID is freed when reused)"""
        node_read_only.deny_write_on_node()
        user = _get_user(uuid)
        if User.query.filter(User.deleted.is_(False)).count() <= 1:
            abort(400, "At least one user must exist")
        user.remove(commit=False)
        db.session.commit()
        hutils.apply_users.quick_apply_users(users_only=True)
        hutils.node.parent.notify_childs_users_changed()
        return {"status": 200, "msg": "ok"}


BULK_ACTIONS = ("enable", "disable", "delete", "reset_usage", "reset_days", "add_days", "add_limits")


def _chunks(items: list, size: int = 900) -> list[list]:
    """Pieces small enough for one IN (...) (SQLite allows 999 parameters by default)."""
    return [items[i : i + size] for i in range(0, len(items), size)]


def _capped_add(column, amount, cap):
    """``min(cap, column + amount)``, and a value already at ``cap`` ("unlimited") stays as it is."""
    current = func.coalesce(column, 0)
    return case((current >= cap, current), (current + amount >= cap, cap), else_=current + amount)


def _bulk_values(action: str, days: int, add_gb: float) -> list[tuple]:
    """The columns a bulk action sets, as SQL (the same results the per-user code gave), in the order to set them."""
    values: dict = {User.last_modified_time: datetime.datetime.now()}  # what the before_update listener would set
    gift = marking_gifts()  # the super admin: what it gives counts against nobody's quota (User.quota_free_*)
    if action in ("enable", "disable"):
        values[User.enable] = action == "enable"
        if action == "disable":  # off: on again counts (who turns it on and whether it is back on: set after the UPDATE)
            values[User.quota_free_active] = False
    elif action == "reset_usage":
        values[User.current_usage] = 0
        values[User.last_reset_time] = datetime.date.today()
    elif action == "reset_days":
        values[User.start_date] = None
    elif action == "add_days":
        values[User.package_days] = _capped_add(User.package_days, days, MAX_PACKAGE_DAYS)
    elif action == "add_limits":
        if add_gb:
            values[User.usage_limit] = _capped_add(User.usage_limit, int(add_gb * ONE_GIG), MAX_USAGE_GB * ONE_GIG)
            if gift:  # what it really added (a user at the cap gets nothing) is the super admin's gift, as User.free_after_limit
                values[User.quota_free_traffic] = User.free_after_limit_sql(values[User.usage_limit], gift=True)
        if days:
            values[User.package_days] = _capped_add(User.package_days, days, MAX_PACKAGE_DAYS)
    # In this order: MySQL / MariaDB give a later SET the values the earlier ones wrote, and the gift reads the old limit
    first = [User.quota_free_traffic]
    return [(c, values[c]) for c in first if c in values] + [(c, v) for c, v in values.items() if c not in first]


class UsersBulkApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def post(self):
        """Users page: one action on many users (enable, disable, delete, reset usage, reset days, add days, add limits)"""
        node_read_only.deny_write_on_node()
        body = request.get_json(silent=True) or {}
        action = str(body.get("action") or "")
        if action not in BULK_ACTIONS:
            abort(400, "Unknown action")
        uuids = [str(u) for u in body.get("uuids") or []]
        users = _users_query().filter(User.uuid.in_(uuids)).all() if uuids else []
        if not users:
            abort(400, "No users selected")
        if action == "delete":
            if User.query.filter(User.deleted.is_(False)).count() - len(users) < 1:
                abort(400, "At least one user must exist")
            for user in users:
                user.remove(commit=False, drivers=False)
            db.session.commit()
            # Out of the cores in one batch (per user it was ~50 xray calls each, one after the other)
            background = len(users) > BACKGROUND_AFTER
            user_driver.remove_clients(users, background=background)
            hutils.apply_users.quick_apply_users(users_only=True)
            hutils.node.parent.notify_childs_users_changed()
            return {"count": len(users), "activating": background}
        days = _number(body, "days", low=1, high=3650, integer=True) if action == "add_days" else 0
        add_gb = 0.0
        if action == "add_limits":
            # Data and / or days on top of what each user has; at least one of them.
            add_gb = _number({"gb": body.get("gb") or 0}, "gb", low=0, high=MAX_USAGE_GB, integer=False)
            days = _number({"days": body.get("days") or 0}, "days", low=0, high=3650, integer=True)
            if not add_gb and not days:
                abort(400, "Give some data (GB) or days to add")
        actor = g.account
        # More data given out: the added GB, or what a usage reset wipes (it stays given out)
        if action == "add_limits" and add_gb:
            need: dict[int, float] = {}
            for user in users:
                need[user.added_by] = need.get(user.added_by, 0.0) + add_gb
            _require_traffic(need)
        if action == "reset_usage":
            need = {}
            for user in users:
                need[user.added_by] = need.get(user.added_by, 0.0) + user.reset_cost() / ONE_GIG
            _require_traffic(need)
            for user in users:
                AdminUser.spend_traffic(user, user.current_usage or 0, regive=True)
        if action == "enable":
            # The active ceiling once for all of them (per user it counted every user again: minutes for thousands)
            turning_on = [user for user in users if not user.enable]
            if turning_on and len(AdminUser.activations_that_fit(turning_on)) < len(turning_on):
                abort(400, "Active user limit reached: disable another user or raise max active users")
        # One UPDATE per chunk of users, in SQL: per user it was an UPDATE each, and reading the users back after the
        # commit one SELECT each (20 000 queries for 10 000 users).
        values = _bulk_values(action, days, add_gb)
        ids = [user.id for user in users]
        # Not on now (ended, or off and being turned on): whether the change brings it back on is read after the UPDATE
        was_off = {user.id for user in users if not user.is_active and (user.enable or action == "enable")}
        for part in _chunks(ids):
            User.query.filter(User.id.in_(part)).update(values, synchronize_session=False, update_args={"preserve_parameter_order": True})
        back = [user for part in _chunks(list(was_off)) for user in User.query.filter(User.id.in_(part)).populate_existing().all()]
        # Users its days, data or reset brought back on: the super admin's gift, or counted again (the bulk UPDATE skips
        # the ORM, so as models.user._quota_marks does)
        gift = marking_gifts()
        for user in back:
            if user.is_active:
                user.quota_free_active = gift
        db.session.commit()
        # read back once more after the commit (it expires them): one query per chunk, not one per user
        users = [user for part in _chunks(ids) for user in User.query.filter(User.id.in_(part)).populate_existing().all()]
        background = _after_change(users)
        return {"count": len(users), "activating": background}


MAX_BULK_CREATE = 10000


def _bulk_user_name(prefix: str, index: int, count: int) -> str:
    """``prefix-01`` … when creating many; the bare prefix when ``count`` is 1."""
    if count == 1:
        return prefix[:512]
    width = len(str(count))
    suffix = f"-{index:0{width}d}"
    return f"{prefix[: max(1, 512 - len(suffix))]}{suffix}"


class UsersBulkCreateApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def post(self):
        """Users page: create many users with the same package; names are ``prefix-01`` … ``prefix-N``."""
        node_read_only.deny_write_on_node()
        body = request.get_json(silent=True) or {}
        actor: AdminUser = g.account
        prefix = str(body.get("name") or "").strip()
        if not prefix:
            abort(400, "Name is required")
        try:
            count = int(body.get("count") or 0)
        except (TypeError, ValueError):
            abort(400, "count must be a number")
        if not 1 <= count <= MAX_BULK_CREATE:
            abort(400, f"count must be between 1 and {MAX_BULK_CREATE}")
        try:
            wanted_tags = [int(i) for i in body.get("tag_ids") or []]
        except (TypeError, ValueError):
            abort(400, "Invalid tags")
        tag_ids = [t.id for t in Tag.query.filter(Tag.id.in_(wanted_tags)).order_by(Tag.position, Tag.id).all()] if wanted_tags else []

        template = {
            "comment": body.get("comment"),
            "usage_limit_GB": body.get("usage_limit_GB", 100),
            "package_days": body.get("package_days", 30),
            "enable": body.get("enable", True),
            "mode": body.get("mode", UserMode.no_reset),
            "owner_uuid": body.get("owner_uuid"),
            "preferred_outbound": body.get("preferred_outbound"),
            "additional_configs": body.get("additional_configs"),
            "extra_params": body.get("extra_params"),
        }
        # Drop keys the client did not send so _apply_fields keeps its "optional" behaviour.
        for key in ("comment", "owner_uuid", "preferred_outbound", "additional_configs", "extra_params"):
            if key not in body:
                template.pop(key, None)

        # The owner once for the batch (not looked up and checked again for every user).
        owner = actor
        if template.pop("owner_uuid", None):
            owner = AdminUser.by_uuid(str(body["owner_uuid"]))
            if not owner or owner.id not in _visible_admin_ids():
                abort(403, "The owner must be you or one of your sub-admins")
        # The limits once for the whole batch (per user it was a count query each time: slow for thousands).
        # The owner's chain: its own limits and those of the admins above it, the signed-in one among them.
        try:
            gb_each = max(0.0, float(template.get("usage_limit_GB") or 0))
        except (TypeError, ValueError):
            abort(400, "usage_limit_GB must be a number")
        if problem := AdminUser.placing_problem(owner):
            abort(400, problem)
        room = owner.room_for_users(count, gb_each)
        if room < count:
            abort(
                400,
                "User limit reached: you (or an admin above you) reached the max users, active users or total traffic"
                if room == 0
                else f"Not enough room for {count} users: {room} more fit",
            )

        created: list[User] = []
        try:
            for i in range(1, count + 1):
                user = User(uuid=str(uuid_lib.uuid4()), added_by=owner.id, enable=True, mode=UserMode.no_reset, current_usage=0)
                row = {**template, "name": _bulk_user_name(prefix, i, count)}
                _apply_fields(user, row, creating=True)
                db.session.add(user)
                created.append(user)
                # Tags with the users, in the same commit (the dialog used to send one request per user).
                for tag_id in tag_ids:
                    db.session.add(TagLink(tag_id=tag_id, kind="user", account_uuid=user.uuid))
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        if hconfig(ConfigEnum.first_setup):
            set_hconfig(ConfigEnum.first_setup, False)
        activating = _after_change(created, created=True)
        admins = _admins_map()
        tag_map = {u.uuid: tag_ids for u in created} if tag_ids else {}
        # The users of a batch share their owner, so they inherit the same rows (counted once per owner).
        inherited: dict[int | None, int] = {}
        for u in created:
            if u.added_by not in inherited:
                inherited[u.added_by] = len(user_configs.inherited_rows(u.uuid))
        # activating: the servers are still getting the users; their links work once that is done (a minute or two)
        return {"users": [_detail(u, admins, tag_map, inherited[u.added_by]) for u in created], "count": len(created), "activating": activating}

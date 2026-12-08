"""Admins page of the new dashboard: the admin tree with usage, create/edit/delete, passwords."""

from __future__ import annotations

import datetime
import secrets
import string
import uuid as uuid_lib

from apiflask import abort
from flask import request
from flask.views import MethodView

from hiddifypanel import admin_capabilities as caps
from hiddifypanel import admin_credentials as creds
from hiddifypanel import g, hutils
from hiddifypanel.auth import login_required
from hiddifypanel.database import db
from hiddifypanel import admin_overrides
from hiddifypanel.models.quota_notice import QuotaNotice, quota_snapshot, record_quota_changes
from hiddifypanel.models import AdminUser, ConfigEnum, Domain, DomainType, User, hconfig
from hiddifypanel.models.admin import AdminMode, acting_super
from hiddifypanel.models.config_enum import Lang
from hiddifypanel.models.reset_mode import UserMode
from hiddifypanel.models.role import Role
from hiddifypanel.panel import hiddify
from hiddifypanel.proxy_v3 import user_configs

from . import node_read_only

PASSWORD_LENGTH = 16
# Same window as the classic admin list: online = seen in the last 24 hours.
ONLINE_WINDOW = datetime.timedelta(days=1)
REQUIRED_LIMITS = ("max_users", "max_active_users")
OPTIONAL_LIMITS = ("max_online_users", "max_total_usage_GB")
ALL_ROLES = {Role.super_admin, Role.admin, Role.agent}


def _new_password() -> str:
    alphabet = string.ascii_letters + string.digits
    while True:
        password = "".join(secrets.choice(alphabet) for _ in range(PASSWORD_LENGTH))
        if any(c.islower() for c in password) and any(c.isupper() for c in password) and sum(c.isdigit() for c in password) >= 2:
            return password


def _is_super(admin: AdminUser) -> bool:
    return admin.mode == AdminMode.super_admin


def _can_create(actor: AdminUser) -> bool:
    return caps.has(actor, caps.ADD_SUB_ADMINS)


def _admin_link(admin: AdminUser) -> str:
    return hiddify.get_account_panel_link(admin, request.host)


def _login_link(admin: AdminUser) -> str:
    """With an alias: the sign-in page (username filled in), no UUID in it. Without: the UUID link."""
    if admin.alias:
        from urllib.parse import quote

        return f"https://{request.host}/{hconfig(ConfigEnum.proxy_path_admin)}/?user={quote(admin.alias)}"
    return _admin_link(admin)


def _outbound_options() -> list[dict]:
    """Outbounds an admin can make the default for its users (the Outbounds page's order)."""
    from hiddifypanel.proxy_v3 import outbounds as ob

    return [{"id": o.id, "name": o.name, "mode": str(o.mode), "enabled": bool(o.enabled)} for o in ob.ordered_rows(0)]


def _telegram_id_or_400(value, target: AdminUser | None) -> int | None:
    """A Telegram chat id, or None (cleared). One admin per Telegram account: the bot finds the admin by it."""
    if value in (None, "", 0, "0"):
        return None
    try:
        tid = int(value)
    except (TypeError, ValueError):
        abort(400, "Telegram ID is not valid")
    if tid <= 0:
        abort(400, "Telegram ID is not valid")
    other = AdminUser.query.filter(AdminUser.telegram_id == tid)
    if target is not None:
        other = other.filter(AdminUser.id != target.id)
    if other.first():
        abort(400, "This Telegram ID is already used by another admin")
    return tid


def _apply_default_outbound(admin: AdminUser, value) -> None:
    """Set (or clear, with null / 0 / "") the outbound this admin's users leave through by default."""
    from hiddifypanel.models.outbound import Outbound

    if value in (None, "", 0, False):
        admin.default_outbound_id = None
        return
    try:
        oid = int(value)
    except (TypeError, ValueError):
        abort(400, "Unknown outbound")
    if not Outbound.query.filter(Outbound.id == oid).first():
        abort(400, "Unknown outbound")
    admin.default_outbound_id = oid


def _inherited_outbound(admin: AdminUser) -> int | None:
    """The default the admin gets from the admins above (None: automatic)."""
    for parent in reversed(user_configs.admin_chain(admin)[:-1]):
        if parent.default_outbound_id:
            return int(parent.default_outbound_id)
    return None


def _apply_alias(admin: AdminUser, value) -> None:
    """Set (or clear, with an empty value) ``admin.alias``; 400 when it is not allowed."""
    alias = creds.normalize_alias(value)
    problem = creds.alias_problem(alias, admin)
    if problem:
        db.session.rollback()
        abort(400, creds.ALIAS_MESSAGES.get(problem, "This alias can not be used"))
    admin.alias = alias or None


def _link_domains(path_key: ConfigEnum = ConfigEnum.proxy_path_admin) -> list[dict]:
    """Domains a panel link can use: this panel's address first, then the panel's domains (as the classic user list).

    ``path_key``: ``proxy_path_admin`` for admin links, ``proxy_path_client`` for user links.
    """
    current = request.host
    out = [{"domain": current, "label": current, "kind": "current", "base": f"https://{current}/{hconfig(path_key)}/"}]
    seen = {current}
    for d in Domain.get_domains():
        name = d.domain.replace("*", hutils.random.get_random_string(5, 15)) if "*" in d.domain else d.domain
        if not name or name in seen:
            continue
        seen.add(name)
        kind = "direct"
        if d.mode == DomainType.cdn and not d.is_sub_link_only():
            kind = "auto" if bool(d.resolve_ip) or (d.cdn_ip and "MTN" in d.cdn_ip) else "cdn"
        # A node's domain opens that node's panel, which has its own admin path.
        out.append({"domain": name, "label": d.alias or name, "kind": kind, "base": f"https://{name}/{hconfig(path_key, d.child_id)}/"})
    return out


def _limits(admin: AdminUser) -> dict | None:
    """None for a super admin: no limits."""
    if _is_super(admin):
        return None
    return {
        "max_users": admin.max_users,
        "max_active_users": admin.max_active_users,
        "max_online_users": admin.max_online_users,
        "max_total_usage_GB": admin.max_total_usage_GB,
        # no traffic limit of its own as the super admin's gift (its parent pays only its share)
        "unlimited_gift": admin.unlimited_gift("max_total_usage_GB"),
        "unlimited_share_GB": round(admin.charge_limit("max_total_usage_GB") or 0, 3) if admin.unlimited_gift("max_total_usage_GB") else None,
        # of each limit, what the super admin gave it (not out of its parent's quota)
        "gifts": {key: _gift_of(admin, key) for key in ("max_users", "max_active_users", "max_total_usage_GB")},
    }


def _gift_of(admin: AdminUser, key: str) -> float:
    """The part of its ``key`` limit the super admin gave it (0 with no limit, or no limit as its gift: shown apart)."""
    limit = admin.quota_limit(key)
    if limit is None or admin.unlimited_gift(key):
        return 0
    # right under the super admin, what it set is the agent's limit, not a gift (it has no quota of its own either way)
    parent = admin.parent_admin
    if parent is not None and parent.id != admin.id and parent.mode == AdminMode.super_admin:
        return 0
    return round(min(float(limit), admin.quota_gift(key)), 3)


def _usage(admin: AdminUser) -> dict:
    """The admin's traffic counter: its reset period and the days to the next reset (null: never)."""
    return {"usage_mode": str(admin.usage_mode or UserMode.no_reset), "days_to_reset": admin.days_to_reset()}


SHARERS_SHOWN = 50


def _tree_stats(admins: list[AdminUser]) -> dict[int, dict]:
    """Users of each admin and all its sub-admins: total, active, online; traffic: what the admin gave out (its users'
    limits plus what was used before its resets and deletes: what max_total_usage_GB limits)."""
    ids = [a.id for a in admins]
    since = datetime.datetime.now() - ONLINE_WINDOW
    # "total"/"active"/"online": all its users; "q_users"/"q_active"/"given": what counts against its quotas (not what
    # the super admin gave or a reset freed: User.quota_free_*)
    direct = {a.id: {"total": 0, "active": 0, "online": 0, "q_users": 0, "q_active": 0, "given": a.spent_traffic or 0} for a in admins}
    for user in User.query.filter(User.added_by.in_(ids), User.deleted.is_(False)).all():
        row = direct.get(user.added_by)
        if row is None:
            continue
        row["total"] += 1
        row["active"] += 1 if user.is_active else 0
        row["online"] += 1 if user.last_online and user.last_online >= since else 0
        if not user.quota_free_user:
            row["q_users"] += 1
            row["q_active"] += 1 if user.is_active and not user.quota_free_active else 0
        row["given"] += user.counted_limit()

    children: dict[int, list[int]] = {}
    for a in admins:
        if a.parent_admin_id in direct and a.parent_admin_id != a.id:
            children.setdefault(a.parent_admin_id, []).append(a.id)

    totals: dict[int, dict] = {}

    def walk(admin_id: int, seen: set[int]) -> dict:
        if admin_id in totals:
            return totals[admin_id]
        seen.add(admin_id)
        out = dict(direct[admin_id])
        for child in children.get(admin_id, []):
            if child in seen:
                continue
            sub = walk(child, seen)
            for key in out:
                out[key] += sub[key]
        totals[admin_id] = out
        return out

    for admin_id in ids:
        walk(admin_id, set())

    # Quotas (reservation): what each admin used of its own (its own users, what it spent, and the quotas it gave its
    # sub-admins; a sub-admin without a limit of its own passes its use up) and what it has left.
    by_id = {a.id: a for a in admins}
    used: dict[int, dict[str, float]] = {}
    # the same, in two parts: its own (its users and what it spent) and what it gave its sub-admins
    own_part: dict[int, dict[str, float]] = {}
    # and what each sub-admin took of it (its limit, or its use where it has none)
    given_to: dict[int, list[dict]] = {}

    def quota_used(admin_id: int, seen: set[int]) -> dict[str, float]:
        if admin_id in used:
            return used[admin_id]
        seen.add(admin_id)
        own = direct[admin_id]
        out = {"max_users": own["q_users"], "max_active_users": own["q_active"], "max_total_usage_GB": own["given"] / 1024**3}
        own_part[admin_id] = dict(out)
        given_to[admin_id] = []
        for child in children.get(admin_id, []):
            if child in seen:
                continue
            child_used = quota_used(child, seen)
            share: dict = {"name": by_id[child].name, "by_use": {}}
            for key in out:
                limit = by_id[child].charge_limit(key)  # less what the super admin gave it
                part = limit if limit is not None else child_used[key]
                out[key] += part
                share[key] = round(part, 3)
                share["by_use"][key] = limit is None
            given_to[admin_id].append(share)
        used[admin_id] = out
        return out

    for admin in admins:
        quota_used(admin.id, set())
    for admin in admins:
        totals[admin.id]["usage_GB"] = round(totals[admin.id].pop("given") / 1024**3, 3)
        totals[admin.id].pop("q_users", None)
        totals[admin.id].pop("q_active", None)
        q = used[admin.id]
        totals[admin.id]["quota_used"] = {k: round(v, 3) for k, v in q.items()}
        # what is its own and what it gave its sub-admins (the list shows them apart), and its own users online
        totals[admin.id]["quota_own"] = {k: round(v, 3) for k, v in own_part[admin.id].items()}
        totals[admin.id]["quota_given"] = {k: round(q[k] - own_part[admin.id][k], 3) for k in q}
        totals[admin.id]["online_own"] = direct[admin.id]["online"]
        totals[admin.id]["quota_given_to"] = given_to.get(admin.id, [])
        totals[admin.id]["quota_left"] = {
            k: (None if (limit := admin.quota_limit(k)) is None else round(limit - q[k], 3)) for k in q
        }
    # The super admin has no quota, but it hands them out: to each agent right under it, its whole limit (none: no
    # limit, `null`); to each agent further down, what it gave it on top as a gift
    for admin in admins:
        if not _is_super(admin):
            continue
        keys = list(used[admin.id])
        given = {k: 0.0 for k in keys}
        unlimited = {k: False for k in keys}
        handed: list[dict] = []
        # its branch: the agents under it, not those under another super admin below it
        branch: set[int] = set()
        stack = [admin.id]
        while stack:
            for child in children.get(stack.pop(), []):
                if child not in branch and not _is_super(by_id[child]):
                    branch.add(child)
                    stack.append(child)
        for other in admins:
            if other.id not in branch:
                continue
            direct_child = other.parent_admin_id == admin.id
            share: dict = {"name": other.name, "by_use": {k: False for k in keys}, "gift": not direct_child}
            for k in keys:
                if direct_child:
                    limit = None if other.unlimited_gift(k) else other.quota_limit(k)
                    share[k] = None if limit is None else round(float(limit), 3)
                    if limit is None:
                        unlimited[k] = True
                    else:
                        given[k] += float(limit)
                elif other.unlimited_gift(k):
                    # no limit as its gift, further down
                    share[k] = None
                    unlimited[k] = True
                else:
                    part = _gift_of(other, k)
                    share[k] = part
                    given[k] += part
            if direct_child or any(share[k] is None or share[k] > 0 for k in keys):
                handed.append(share)
        totals[admin.id]["quota_given"] = {k: round(v, 3) for k, v in given.items()}
        totals[admin.id]["quota_given_unlimited"] = unlimited
        totals[admin.id]["quota_given_to"] = handed
    # An admin without a limit of its own spends the quota of the first one above it that has it: that is what it has
    # left (as the server checks it)
    sharing: dict[tuple[int, str], list[AdminUser]] = {}
    holders: dict[int, AdminUser] = {}
    for admin in admins:
        left = totals[admin.id]["quota_left"]
        for k in [k for k, v in left.items() if v is None and admin.quota_limit(k) is None]:
            if admin.unlimited_gift(k):
                continue  # no limit as the super admin's gift: beyond its share it spends nobody's quota
            holder = admin.quota_holder(k)
            if holder is not None:
                left[k] = totals[holder.id]["quota_left"][k] if holder.id in totals else round(holder.quota_limit(k) - holder.quota_used(k), 3)
                # whose quota it spends: shown as its limit, not as no limit
                totals[admin.id].setdefault("quota_shared_from", {})[k] = holder.name
                sharing.setdefault((holder.id, k), []).append(admin)
                holders[holder.id] = holder
            else:
                # no limit up to the super admin: it still spends the (unlimited) quota of the agents above it, the
                # topmost one under the super admin holding it (none above it: the super admin gave it no limit)
                root = None
                above = admin.parent_admin
                seen: set[int] = set()
                while above is not None and above.id not in seen and not _is_super(above):
                    seen.add(above.id)
                    root = above
                    if above.unlimited_gift(k):
                        break
                    above = above.parent_admin
                if root is not None:
                    totals[admin.id].setdefault("quota_shared_from", {})[k] = root.name
                    sharing.setdefault((root.id, k), []).append(admin)
                    holders[root.id] = root
    def own_shares(sharers: list[AdminUser], k: str) -> dict[int, float]:
        """What each sharer itself spends of the shared quota: its use, less that of its sub-agents that share it too
        (they are listed on their own). One pass over them."""
        below: dict[int, float] = {}
        for c in sharers:
            if c.parent_admin_id and c.parent_admin_id != c.id:
                below[c.parent_admin_id] = below.get(c.parent_admin_id, 0.0) + used[c.id][k]
        return {a.id: max(0.0, used[a.id][k] - below.get(a.id, 0.0)) for a in sharers}

    # Who spends each shared quota together: its holder (its limit and what is used of it) and every one without a limit
    # of its own that spends it (what each used)
    listed = set(by_id)
    for (holder_id, k), sharers in sharing.items():
        holder = holders[holder_id]
        unlimited = holder.quota_limit(k) is None
        limit = 0 if unlimited else holder.quota_limit(k)
        # an agent above the ones listed (above the viewer): not named, its limit and use not told (only what is left)
        seen_holder = holder_id in listed
        holder_used = used[holder_id][k] if holder_id in used else None
        # each one's part, once for all of them (the most first; the list is cut, each still finds itself in it)
        own = own_shares(sharers, k)
        parts = sorted(((a, round(own[a.id], 3)) for a in sharers), key=lambda x: -x[1])
        top = parts[:SHARERS_SHOWN]
        in_top = {a.id for a, _ in top}
        part_of = {a.id: part for a, part in parts}
        for admin in sharers:
            shown = top if admin.id in in_top else top[: SHARERS_SHOWN - 1] + [(admin, part_of[admin.id])]
            totals[admin.id].setdefault("quota_shared", {})[k] = {
                "holder": holder.name if seen_holder else None,
                "unlimited": unlimited,
                "limit": round(float(limit), 3) if seen_holder else None,
                "used": round(float(holder_used), 3) if seen_holder and holder_used is not None else None,
                "sharers": [{"name": a.name, "used": part, "self": a.id == admin.id} for a, part in shown],
                "more": max(0, len(parts) - len(shown)),
            }
            if not seen_holder:
                totals[admin.id]["quota_shared_from"][k] = ""
    return totals


def _sub_admin_counts(admins: list[AdminUser]) -> dict[int, int]:
    counts: dict[int, int] = {}
    for a in admins:
        if a.parent_admin_id and a.parent_admin_id != a.id:
            counts[a.parent_admin_id] = counts.get(a.parent_admin_id, 0) + 1
    return counts


def _row(admin: AdminUser, actor: AdminUser, stats: dict, sub_admins: int, visible_ids: set[int]) -> dict:
    is_me = admin.id == actor.id
    manageable = not is_me and admin.id != 1 and admin.id in visible_ids
    parent = admin.parent_admin
    return {
        "id": admin.id,
        "uuid": admin.uuid,
        "name": admin.name,
        "comment": admin.comment or "",
        "telegram_id": admin.telegram_id or None,
        "mode": str(admin.mode),
        "can_add_admin": caps.has(admin, caps.ADD_SUB_ADMINS),
        "capabilities": caps.of(admin),
        # The tree root (the signed-in admin) has no parent in this view.
        "parent_uuid": parent.uuid if parent and not is_me and parent.id in visible_ids else None,
        "parent_name": parent.name if parent else None,
        "is_me": is_me,
        "has_password": bool(admin.password),
        "alias": admin.alias or "",
        "admin_link": _admin_link(admin),
        "limits": _limits(admin),
        "stats": stats,
        **_usage(admin),
        "sub_admins": sub_admins,
        # Added to the subscription of every user of this admin and its sub-admins.
        "additional_configs": user_configs.clean_rows(admin.additional_configs or [])[0],
        **_override_info(admin),
        # Outbound id this admin's users use unless they choose another (null: automatic / inherited).
        "default_outbound": admin.default_outbound_id,
        "inherited_outbound": _inherited_outbound(admin),
        "can_edit": manageable and (not _is_super(admin) or _is_super(actor)) and not node_read_only.is_read_only(),
        "can_delete": manageable and (not _is_super(admin) or _is_super(actor)) and not node_read_only.is_read_only(),
    }


def _visible_admins(actor: AdminUser) -> list[AdminUser]:
    ids = actor.recursive_sub_admins_ids()
    return AdminUser.query.filter(AdminUser.id.in_(ids)).order_by(AdminUser.id).all()


def _managed_target(uuid) -> AdminUser:
    actor: AdminUser = g.account
    admin = AdminUser.by_uuid(str(uuid))
    # Out-of-tree (and owner id=1 for non-self) must look missing — same as the users page.
    if not admin or admin.id == 1 or admin.id not in actor.recursive_sub_admins_ids():
        abort(404, "Admin not found")
    if admin.id == actor.id:
        abort(403, "Your own account can not be changed here")
    if _is_super(admin) and not _is_super(actor):
        abort(403, "Only a super admin can manage a super admin")
    return admin


def _number(body: dict, key: str, *, integer: bool) -> float | int | None:
    value = body.get(key)
    if value is None or value == "":
        return None
    try:
        number = int(value) if integer else float(value)
    except (TypeError, ValueError):
        abort(400, f"{key} must be a number")
    if number < 0:
        abort(400, f"{key} can not be negative")
    return number


def _clean_payload(body: dict, *, target: AdminUser | None) -> dict:
    """Validated fields for create (target None) or edit. Never raises the caller's own power."""
    actor: AdminUser = g.account
    creating = target is None
    out: dict = {}

    if creating or "name" in body:
        name = str(body.get("name") or "").strip()
        if not name:
            abort(400, "Name is required")
        out["name"] = name[:512]
    if "comment" in body:
        out["comment"] = str(body.get("comment") or "")[:512]
    if "telegram_id" in body:
        out["telegram_id"] = _telegram_id_or_400(body.get("telegram_id"), target)

    if creating and body.get("uuid"):
        value = str(body["uuid"]).strip().lower()
        if not hutils.auth.is_uuid_valid(value):
            abort(400, "UUID is not valid")
        if AdminUser.by_uuid(value) or User.by_uuid(value):
            abort(400, "This UUID is already used")
        out["uuid"] = value

    # Capabilities (and legacy can_add_admin → add_sub_admins). Never raise own power; never grant what you lack.
    if "capabilities" in body or "can_add_admin" in body:
        proposed = dict(body.get("capabilities") or {})
        if "can_add_admin" in body and caps.ADD_SUB_ADMINS not in proposed:
            proposed[caps.ADD_SUB_ADMINS] = bool(body.get("can_add_admin"))
        merged = caps.merge_for_actor(actor, proposed, existing=None if creating else caps.own(target), creating=creating)
        if merged[caps.ADD_SUB_ADMINS] and not caps.has(actor, caps.ADD_SUB_ADMINS):
            abort(403, "You can not allow adding sub-admins")
        out["capabilities"] = merged
        out["can_add_admin"] = caps.sync_can_add_admin(merged)

    if not (target is not None and _is_super(target)):
        for key in (*REQUIRED_LIMITS, *OPTIONAL_LIMITS):
            if not creating and key not in body:
                continue
            value = _number(body, key, integer=key != "max_total_usage_GB")
            if key in REQUIRED_LIMITS:
                if value is None:
                    if not creating:
                        abort(400, f"{key} is required")
                    value = None  # set below from what the parent has left
            elif not value:
                value = 0  # 0 = no limit
            if key == "max_online_users":
                # Not a quota (never enforced): only never above the caller's own
                mine = None if _is_super(actor) else getattr(actor, key)
                if mine and (value == 0 or value > mine):
                    abort(400, f"{key} can be at most {mine:g} (your own limit)")
            out[key] = value
        if "usage_mode" in body:
            try:
                out["usage_mode"] = UserMode(str(body.get("usage_mode") or UserMode.no_reset))
            except ValueError:
                abort(400, "usage_mode is not valid")

    if creating or "parent_uuid" in body:
        parent_uuid = body.get("parent_uuid") or actor.uuid
        parent = AdminUser.by_uuid(str(parent_uuid)) or abort(400, "Parent admin not found")
        if parent.id not in actor.recursive_sub_admins_ids():
            abort(403, "The parent must be you or one of your sub-admins")
        if target is not None and parent.id in target.recursive_sub_admins_ids():
            abort(400, "An admin can not be moved under itself or its sub-admins")
        if not caps.has(parent, caps.ADD_SUB_ADMINS) and parent.id != actor.id:
            abort(400, "The parent admin is not allowed to have sub-admins")
        if (creating or target.parent_admin_id != parent.id) and (problem := AdminUser.placing_problem(parent)):
            abort(400, problem)
        out["parent_admin_uuid"] = parent.uuid
    else:
        parent = target.parent_admin if target is not None else None

    # Quotas (users, active users, traffic) leave the parent's at once: they must fit what it has left, and an existing
    # sub-admin's can not go below what it already uses. Checked for what changes, and for all of them on a move.
    # The super admin has no limits: what it raises is its gift (AdminUser.note_quota_change), out of nobody's quota.
    if parent is not None and not (target is not None and _is_super(target)):
        moved = target is not None and target.parent_admin_id != parent.id
        for key in AdminUser.QUOTA_KEYS:
            if creating and key in REQUIRED_LIMITS and out.get(key) is None:
                left = None if _is_super(actor) else parent.quota_left(key)
                out[key] = 100 if left is None else max(0, min(100, int(left)))
            if not (creating or moved or key in out):
                continue
            value = out[key] if key in out else getattr(target, key)
            value = value or None if key == "max_total_usage_GB" else value
            # What the super admin raises is its gift (it has no limits): only the rest must fit what the parent has left
            by_super = acting_super()
            gift = AdminUser.gift_if(target, key, value, by_super=by_super, moved=moved)
            problem = parent.sub_quota_problem(key, value, child=target, gift=gift, by_super=by_super)
            if problem:
                abort(400, problem)
    return out


def _configs_or_400(body: dict) -> list[list[str]]:
    rows, problems = user_configs.clean_rows(body.get("additional_configs"))
    if problems:
        abort(400, "Additional configs: " + "; ".join(problems[:5]))
    return rows


def _overrides_or_400(body: dict) -> dict[str, str]:
    values, problems = admin_overrides.clean(body.get("override_settings"))
    if problems:
        abort(400, "Invalid settings: " + ", ".join(problems))
    return values


def _override_info(admin: AdminUser) -> dict:
    """The user page's customization of ``admin`` and what its users see where it sets nothing (from above)."""
    parent = admin.parent_admin if admin.parent_admin_id != admin.id else None
    return {
        "override_settings": admin_overrides.clean(admin.override_settings)[0],
        "override_defaults": {str(k): str(getattr(v, "value", v) or "") for k in admin_overrides.OVERRIDABLE if (v := (admin_overrides.admin_value(parent, k) if parent else None) or hconfig(k)) is not None},
    }


def _credentials(admin: AdminUser, password: str) -> dict:
    # With an alias the admin signs in with username + password: the link carries no UUID.
    return {"password": password, "admin_link": _login_link(admin), "alias": admin.alias or ""}


class AdminsTreeApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def get(self):
        """Admins page: the signed-in admin and all its sub-admins with their users' usage"""
        actor: AdminUser = g.account
        admins = _visible_admins(actor)
        stats = _tree_stats(admins)
        subs = _sub_admin_counts(admins)
        visible = {a.id for a in admins}
        return {
            "me_uuid": actor.uuid,
            "can_create": _can_create(actor) and not node_read_only.is_read_only(),
            "read_only": node_read_only.is_read_only(),
            "my_limits": _limits(actor),
            "my_capabilities": caps.of(actor),
            "link_domains": _link_domains(),
            "outbounds": _outbound_options(),
            "admins": [_row(a, actor, stats[a.id], subs.get(a.id, 0), visible) for a in admins],
        }

    def post(self):
        """Admins page: create an agent with a generated password"""
        node_read_only.deny_write_on_node()
        actor: AdminUser = g.account
        if not _can_create(actor):
            abort(403, "You don't have permission to add admins")
        body = request.get_json(silent=True) or {}
        payload = _clean_payload(body, target=None)
        if "additional_configs" in body:
            caps.require(caps.ADD_EXTRA_SUBLINKS)
            configs = _configs_or_400(body)
        else:
            configs = []
        if "override_settings" in body:
            caps.require(caps.MODIFY_USER_EXTRA)
        if "default_outbound" in body:
            caps.require(caps.OVERRIDE_PREFERRED_OUTBOUND)
        if "capabilities" not in payload:
            payload["capabilities"] = caps.merge_for_actor(actor, {}, existing=None, creating=True)
            payload["can_add_admin"] = caps.sync_can_add_admin(payload["capabilities"])
        payload.setdefault("uuid", str(uuid_lib.uuid4()))
        payload["mode"] = AdminMode.agent
        admin = AdminUser.add_or_update(commit=False, **payload)
        admin.capabilities = payload.get("capabilities") or caps.own(admin)
        admin.can_add_admin = caps.sync_can_add_admin(admin.capabilities)
        admin.additional_configs = configs
        if "override_settings" in body:
            admin.override_settings = _overrides_or_400(body)
        if "default_outbound" in body:
            _apply_default_outbound(admin, body.get("default_outbound"))
        password = _new_password()
        admin.password = password
        if body.get("alias"):
            db.session.flush()
            _apply_alias(admin, body.get("alias"))
        admin.note_quota_change(None, by_super=acting_super())
        db.session.flush()
        # The new agent sees what it was given
        record_quota_changes(admin, None, actor)
        db.session.commit()
        hutils.node.parent.notify_childs_users_changed()
        if "default_outbound" in body:
            hutils.apply_users.quick_apply_users()
        return {"uuid": admin.uuid, "name": admin.name, **_credentials(admin, password)}


class AdminTreeItemApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def patch(self, uuid):
        """Admins page: update a sub-admin"""
        node_read_only.deny_write_on_node()
        admin = _managed_target(uuid)
        body = request.get_json(silent=True) or {}
        quota_before = quota_snapshot(admin)
        payload = _clean_payload(body, target=admin)
        if "additional_configs" in body:
            caps.require(caps.ADD_EXTRA_SUBLINKS)
            admin.additional_configs = _configs_or_400(body)
        if "override_settings" in body:
            caps.require(caps.MODIFY_USER_EXTRA)
            admin.override_settings = _overrides_or_400(body)
        if "alias" in body:
            _apply_alias(admin, body.get("alias"))
        if "default_outbound" in body:
            caps.require(caps.OVERRIDE_PREFERRED_OUTBOUND)
            _apply_default_outbound(admin, body.get("default_outbound"))
        if "capabilities" in payload:
            admin.capabilities = payload.pop("capabilities")
            admin.can_add_admin = caps.sync_can_add_admin(admin.capabilities)
            payload["can_add_admin"] = admin.can_add_admin
        if "comment" in payload:
            admin.comment = payload.pop("comment")  # upsert skips empty text
        if "telegram_id" in payload:
            admin.telegram_id = payload.pop("telegram_id")  # upsert skips None: set it here so it can be cleared
        parent_before = admin.parent_admin_id
        AdminUser.add_or_update(commit=False, old_uuid=admin.uuid, uuid=admin.uuid, **payload)
        by_super = acting_super()
        # moved by the super admin under another parent: all of its quotas are the super admin's gift there
        admin.note_quota_change(quota_before, by_super=by_super, whole=by_super and admin.parent_admin_id != parent_before)
        if body.get("reset_usage") and not _is_super(admin):
            # After the rest of the save (a new parent, a new traffic quota): what it gave out (its spent traffic and its
            # users' limits) is given again, out of its (new) parent's quota. Without a traffic limit of its own it
            # already spends its parent's: moving it up changes nothing. The super admin has no limits: nothing moves up.
            try:
                admin.reset_by_admin(by_super=by_super)
            except ValueError as e:
                abort(400, str(e))
        # The agent sees what was raised or lowered (only that agent: not its sub-agents)
        record_quota_changes(admin, quota_before, g.account)
        db.session.commit()
        hutils.node.parent.notify_childs_users_changed()
        if "default_outbound" in body:
            hutils.apply_users.quick_apply_users()
        return {"status": 200, "msg": "ok"}

    def delete(self, uuid):
        """Admins page: delete a sub-admin (its sub-admins too; their users move to its parent)"""
        node_read_only.deny_write_on_node()
        admin = _managed_target(uuid)
        admin.remove()
        hutils.node.parent.notify_childs_users_changed()
        return {"status": 200, "msg": "ok"}


class AdminResetPasswordApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def post(self, uuid):
        """Admins page: give a sub-admin a new generated password"""
        node_read_only.deny_write_on_node()
        admin = _managed_target(uuid)
        password = _new_password()
        admin.update_password(password)
        return _credentials(admin, password)


class MyAdminAccountApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def get(self):
        """My account: limits, usage and login of the signed-in admin"""
        actor: AdminUser = g.account
        admins = _visible_admins(actor)
        stats = _tree_stats(admins)
        parent = actor.parent_admin if actor.id != 1 else None
        return {
            "uuid": actor.uuid,
            "name": actor.name,
            "mode": str(actor.mode),
            "can_add_admin": _can_create(actor),
            "capabilities": caps.of(actor),
            "parent_name": parent.name if parent and parent.id != actor.id else None,
            "has_password": bool(actor.password),
            "strong_password": bool(actor.password and actor.password_strong),
            "telegram_connected": bool(actor.telegram_id),
            "alias": actor.alias or "",
            # My own interface language ("" = the panel's default admin language).
            "lang": str(getattr(actor.lang, "value", actor.lang)) if actor.lang else "",
            "default_lang": str(hconfig(ConfigEnum.admin_lang) or "en"),
            "languages": [lang.value for lang in Lang],
            "can_alias": actor.mode != AdminMode.super_admin,
            "login_link": _login_link(actor),
            "admin_link": _admin_link(actor),
            "limits": _limits(actor),
            "stats": stats[actor.id],
            **_usage(actor),
            "sub_admins": len(admins) - 1,
            "additional_configs": user_configs.clean_rows(actor.additional_configs or [])[0],
            **_override_info(actor),
            "default_outbound": actor.default_outbound_id,
            "inherited_outbound": _inherited_outbound(actor),
            "outbounds": _outbound_options(),
            # From the admins above: also added to this admin's users (read only here).
            "inherited_configs": len(user_configs.merge_rows(*[user_configs.clean_rows(a.additional_configs or [])[0] for a in user_configs.admin_chain(actor)[:-1]])),
        }


class MyAdminConfigsApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def put(self):
        """My account: additional configs for all users of the signed-in admin and its sub-admins"""
        node_read_only.deny_write_on_node()
        caps.require(caps.ADD_EXTRA_SUBLINKS)
        actor: AdminUser = g.account
        actor.additional_configs = _configs_or_400(request.get_json(silent=True) or {})
        db.session.commit()
        hutils.node.parent.notify_childs_users_changed()
        return {"additional_configs": actor.additional_configs}


class MyAdminOverridesApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def put(self):
        """My account: my users' page customization (title, support link and text, language, custom page); empty: from above"""
        node_read_only.deny_write_on_node()
        caps.require(caps.MODIFY_USER_EXTRA)
        actor: AdminUser = g.account
        actor.override_settings = _overrides_or_400(request.get_json(silent=True) or {})
        db.session.commit()
        return _override_info(actor)


class MyAdminOutboundApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def put(self):
        """My account: the default outbound of my users (and my sub-admins' users)"""
        caps.require(caps.OVERRIDE_PREFERRED_OUTBOUND)
        actor: AdminUser = g.account
        _apply_default_outbound(actor, (request.get_json(silent=True) or {}).get("default_outbound"))
        db.session.commit()
        hutils.node.parent.notify_childs_users_changed()
        hutils.apply_users.quick_apply_users()
        return {"default_outbound": actor.default_outbound_id}


class MyAdminAliasApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def put(self):
        """My account: set or clear my alias (sign-in username); needs a strong password, not for super admins"""
        actor: AdminUser = g.account
        _apply_alias(actor, (request.get_json(silent=True) or {}).get("alias"))
        db.session.commit()
        return {"alias": actor.alias or "", "login_link": _login_link(actor)}


class MyAdminLanguageApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def put(self):
        """My account: the language of my admin interface (empty: the panel's default)"""
        actor: AdminUser = g.account
        value = str((request.get_json(silent=True) or {}).get("lang") or "").strip()
        if value and value not in {lang.value for lang in Lang}:
            abort(400, "Unknown language")
        actor.lang = Lang(value) if value else None
        db.session.commit()
        return {"lang": value}


_UUID_CHARS = set("0123456789abcdef-")
_LAYOUT_MAX = 50_000


def _uuid_list(value: object) -> list[str]:
    """User uuids, in order, each once; anything else is dropped."""
    out: list[str] = []
    seen: set[str] = set()
    for item in value if isinstance(value, list) else []:
        u = str(item).strip().lower()
        if len(u) == 36 and set(u) <= _UUID_CHARS and u not in seen:
            seen.add(u)
            out.append(u)
    return out[:_LAYOUT_MAX]


def _users_layout(raw: object) -> dict:
    data = raw if isinstance(raw, dict) else {}
    pinned = _uuid_list(data.get("pinned"))
    return {
        "pinned": pinned,
        # a user is pinned or in the order, not both
        "order": [u for u in _uuid_list(data.get("order")) if u not in set(pinned)],
        "guide_seen": bool(data.get("guide_seen")),
    }


class MyAdminUsersLayoutApi(MethodView):
    """My account: how the Users page lists my users (pinned on top, then my order) and whether I saw its guide."""

    decorators = [login_required(ALL_ROLES)]

    def get(self):
        actor: AdminUser = g.account
        return _users_layout(actor.users_layout)

    def put(self):
        actor: AdminUser = g.account
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            abort(400, "Expected {pinned, order, guide_seen}")
        actor.users_layout = _users_layout(body)
        db.session.commit()
        return actor.users_layout


class MyAdminPasswordApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def put(self):
        """My account: change the signed-in admin's password"""
        actor: AdminUser = g.account
        body = request.get_json(silent=True) or {}
        current = str(body.get("current_password") or "")
        new = str(body.get("new_password") or "")
        if actor.password and not actor.check_password(current):
            return {"message": "The current password is wrong", "code": "wrong_current"}, 400
        problems = creds.password_problems(new, avoid=creds.admin_avoid(actor))
        if problems:
            return {"message": creds.PASSWORD_MESSAGE, "code": "weak", "problems": problems}, 400
        actor.update_password(new)
        return {"status": 200, "msg": "ok"}


class MyQuotaNoticesApi(MethodView):
    decorators = [login_required(ALL_ROLES)]

    def get(self):
        """The bell: changes to my quotas made by an admin above me (the last 30 days, newest first)"""
        actor: AdminUser = g.account
        if _is_super(actor):
            return {"notices": []}
        # (on a node only its super admin signs in: agents use the parent panel, where their quotas change)
        return {"notices": [n.to_dict() for n in QuotaNotice.recent_for(actor.id)]}


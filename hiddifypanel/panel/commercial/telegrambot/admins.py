"""Advanced mode: the admin's sub-admins and agents (resellers) in the bot.

The list shows everyone under the admin (the same tree as the panel's Admins page), each with their users. A card
shows one of them: their limits, users and traffic, and turns them off or on, raises their user limits, and copies
their panel link. An admin allowed to add sub-admins can make a new agent here (its panel link comes back to copy).
The panel's rules stay: nobody sees or changes an admin outside their tree, nor themselves, nor the owner.
"""

from __future__ import annotations

from loguru import logger

from hiddifypanel.database import db
from hiddifypanel.models import AdminMode, AdminUser

from . import accounts, advanced
from .texts import T
from .ui import RULE, Cb, Ctx, Screen, Style, btn, copy_btn, fmt_gb, h, keyboard, route

PAGE = 8
LIMIT_STEPS = (10, 50)
MAX_LIMIT = 100_000
# Two roles: the Super Admin (the owner) and agents (an old "admin" row reads as an agent).
_MODE_ICON = {AdminMode.super_admin: "👑"}
_MODE_TEXT = {AdminMode.super_admin: T.am_super_admin}


def allowed(ctx: Ctx) -> bool:
    """The Admins menu: the super admin, and agents allowed to have sub-agents."""
    from hiddifypanel import admin_capabilities as caps

    return advanced.is_on() and ctx.admin is not None and caps.has(ctx.admin, caps.ADD_SUB_ADMINS)


def can_create(ctx: Ctx) -> bool:
    from hiddifypanel import admin_capabilities as caps

    return ctx.admin is not None and caps.has(ctx.admin, caps.ADD_SUB_ADMINS)


def under(ctx: Ctx) -> list[AdminUser]:
    """Everyone under the admin (not the admin, not the owner)."""
    admin = ctx.admin
    assert admin
    ids = set(admin.recursive_sub_admins_ids()) - {admin.id}
    owner = AdminUser.get_super_admin()
    people = AdminUser.query.filter(AdminUser.id.in_(ids)).order_by(AdminUser.name).all() if ids else []
    # As the panel: the owner is nobody's to manage, and a super admin only a super admin's
    return [a for a in people if a.id != owner.id and (admin.mode == AdminMode.super_admin or a.mode != AdminMode.super_admin)]


def visible(ctx: Ctx, admin_id: int) -> AdminUser | None:
    return next((a for a in under(ctx) if a.id == admin_id), None)


def _users(a: AdminUser, *, active: bool = True) -> tuple[int, int]:
    """(all, active) users of ``a``; the list asks only the count (the database), the card the active ones too."""
    query = a.recursive_users_query()
    if not active:
        return query.order_by(None).count(), -1
    users = query.all()
    return len(users), sum(1 for u in users if u.is_active)


def list_screen(ctx: Ctx, page: int = 0) -> Screen:
    people = under(ctx)
    pages = max((len(people) + PAGE - 1) // PAGE, 1)
    page = min(max(page, 0), pages - 1)
    shown = people[page * PAGE : (page + 1) * PAGE]
    lines = [f"🧑‍💼 <b>{ctx.tr(T.am_title)}</b>", RULE, ctx.tr(T.am_count, n=len(people))]
    rows = []
    for a in shown:
        total, _ = _users(a, active=False)
        mark = "" if a.enable else "⛔️ "
        rows.append([btn(f"{mark}{_MODE_ICON.get(a.mode, '🧑‍💼')} {a.name[:28]} · 👥 {total}", Cb.admin_card, a.id)])
    if not people:
        lines += ["", ctx.tr(T.am_none)]
    if pages > 1:
        rows.append([btn("«", Cb.admins, max(page - 1, 0)), btn(f"{page + 1}/{pages}", Cb.admins, page), btn("»", Cb.admins, min(page + 1, pages - 1))])
    if can_create(ctx):
        rows.append([btn(ctx.tr(T.am_new_agent), Cb.agent_new, style=Style.success)])
    rows.append([btn(ctx.tr(T.back), Cb.back)])
    return Screen("\n".join(lines), keyboard(*rows))


def _panel_link(a: AdminUser) -> str:
    from hiddifypanel.panel import hiddify

    try:
        return hiddify.get_account_panel_link(a, accounts.user_host())
    except Exception as e:
        logger.debug(f"tgbot: admin link not made: {e}")
        return ""


def card_screen(ctx: Ctx, a: AdminUser, note: str | None = None) -> Screen:
    total, active = _users(a)
    parent = AdminUser.by_id(a.parent_admin_id) if a.parent_admin_id else None
    lines = [
        f"{_MODE_ICON.get(a.mode, '🧑‍💼')} <b>{h(a.name)}</b>  ·  {ctx.tr(_MODE_TEXT.get(a.mode, T.am_agent))}",
        RULE,
        f"{'🟢' if a.enable else '⛔️'} {ctx.tr(T.am_on if a.enable else T.am_off)}",
        f"👥 {ctx.tr(T.am_users, active=active, total=total)}",
        f"📏 {ctx.tr(T.am_limits, users=a.max_users, active=a.max_active_users)}",
        # With a traffic limit: the traffic given out, which is what the limit counts (as the panel's Admins page)
        f"📊 {ctx.tr(T.traffic_total)}: "
        + (f"{fmt_gb(a.given_traffic_GB(), ctx.lang)} / {fmt_gb(limit, ctx.lang)}" if (limit := a.quota_limit("max_total_usage_GB")) else fmt_gb(a.total_usage_GB(), ctx.lang)),
    ]
    if parent and ctx.admin and parent.id != ctx.admin.id:
        lines.append(f"↖️ {ctx.tr(T.am_under, name=h(parent.name))}")
    if a.telegram_id:
        lines.append(f"✈️ {ctx.tr(T.am_has_telegram)}")
    if note:
        lines += ["", f"✅ <i>{h(note)}</i>"]
    aid = a.id
    toggle = btn(ctx.tr(T.disable), Cb.admin_card, aid, "off", 0, style=Style.danger) if a.enable else btn(ctx.tr(T.enable), Cb.admin_card, aid, "on", 0, style=Style.success)
    rows = [
        [btn(f"👥 +{s}", Cb.admin_card, aid, "users", s) for s in LIMIT_STEPS] + [btn(f"🟢 +{s}", Cb.admin_card, aid, "active", s) for s in LIMIT_STEPS],
        [toggle, copy_btn(ctx.tr(T.am_copy_link), _panel_link(a))],
        [btn(ctx.tr(T.back), Cb.admins), btn(ctx.tr(T.refresh), Cb.admin_card, aid)],
    ]
    return Screen("\n".join(lines), keyboard(*rows))


def _up_to_left(parent: AdminUser, key: str, wanted: int) -> int:
    """``wanted``, or what ``parent`` has left of its ``key`` quota when that is less."""
    left = parent.quota_left(key)
    return wanted if left is None else max(0, min(wanted, int(left)))


def has_quota_left(admin: AdminUser) -> bool:
    """Whether ``admin`` has some of every quota left to give a new agent (users, active users, traffic)."""
    for key in AdminUser.QUOTA_KEYS:
        left = admin.quota_left(key)
        if left is not None and left < (0.01 if key == "max_total_usage_GB" else 1):
            return False
    return True


def create_agent(ctx: Ctx, name: str) -> AdminUser:
    admin = ctx.admin
    assert admin
    from hiddifypanel import admin_capabilities as caps

    # As the panel's Admins page: a new admin starts with no capability, and never one its creator lacks
    agent = AdminUser(
        name=name.strip()[:60] or "Agent",
        mode=AdminMode.agent,
        parent_admin_id=admin.id,
        can_add_admin=False,
        capabilities=caps.merge_for_actor(admin, {}, existing=None, creating=True),
        # Its quotas leave its creator's at once: at most what the creator has left
        max_users=_up_to_left(admin, "max_users", 100),
        max_active_users=_up_to_left(admin, "max_active_users", 100),
        # Under a traffic-limited creator it can not be unlimited (as the panel): it starts with up to 10 GB of what is left
        max_total_usage_GB=None if (left_GB := admin.quota_left("max_total_usage_GB")) is None else min(10.0, round(left_GB, 2)),
    )
    db.session.add(agent)
    from hiddifypanel.models.admin import acting_super

    agent.note_quota_change(None, by_super=acting_super())  # the super admin's quotas are its gift
    db.session.flush()
    from hiddifypanel.models.quota_notice import record_quota_changes

    record_quota_changes(agent, None, admin)  # the new agent sees what it was given
    db.session.commit()
    from hiddifypanel import hutils

    hutils.node.parent.notify_childs_users_changed()
    return agent


@route(Cb.admins, admin=True)
def show_admins(ctx: Ctx, args: list[str]) -> None:
    if not allowed(ctx):
        return ctx.toast(ctx.tr(T.not_allowed), alert=True)
    page = int(args[0]) if args[:1] and args[0].isdigit() else 0
    ctx.toast()
    ctx.show(list_screen(ctx, page))


@route(Cb.admin_card, admin=True)
def show_admin_card(ctx: Ctx, args: list[str]) -> None:
    """ac:<id> → the card · ac:<id>:<on|off|users|active>:<value> → change it."""
    if not allowed(ctx):
        return ctx.toast(ctx.tr(T.not_allowed), alert=True)
    a = visible(ctx, int(args[0])) if args[:1] and args[0].isdigit() else None
    if a is None:
        return ctx.toast(ctx.tr(T.gone), alert=True)
    if len(args) < 3:
        ctx.toast()
        return ctx.show(card_screen(ctx, a))
    if accounts.is_read_only():
        return ctx.toast(ctx.tr(T.read_only_node), alert=True)
    from .miniapp import needs_unlock

    if needs_unlock(ctx, "admin", ":".join([Cb.admin_card.value, *args])):
        return
    action, value = args[1], int(args[2]) if args[2].isdigit() else 0
    match action:
        case "on":
            a.enable = True
            note = ctx.tr(T.enabled)
        case "off":
            a.enable = False
            note = ctx.tr(T.disabled)
        case "users" | "active" if value in LIMIT_STEPS:
            key = "max_users" if action == "users" else "max_active_users"
            now = getattr(a, key) or 0
            # The raise leaves its parent's quota at once: at most what the parent has left. The super admin has no
            # limits: its raise is its gift (AdminUser.note_quota_change)
            from hiddifypanel.models.admin import acting_super

            by_super = acting_super()
            parent = a.parent_admin
            left = parent.quota_left(key) if parent is not None and not by_super else None
            new = min(now + value, MAX_LIMIT, now + int(left) if left is not None else MAX_LIMIT)
            if new <= now:
                return ctx.toast(ctx.tr(T.limit_reached), alert=True)
            from hiddifypanel.models.quota_notice import quota_snapshot, record_quota_changes

            before = quota_snapshot(a)
            setattr(a, key, new)
            a.note_quota_change(before, by_super=by_super)
            record_quota_changes(a, before, ctx.admin)  # the agent sees it in the panel's bell
            note = ctx.tr(T.am_limit_up, n=new - now)
        case _:
            return ctx.toast(ctx.tr(T.unknown))
    db.session.commit()
    from hiddifypanel import hutils

    hutils.node.parent.notify_childs_users_changed()
    ctx.toast(note)
    ctx.show(card_screen(ctx, a, note))


@route(Cb.agent_new, admin=True)
def ask_agent_name(ctx: Ctx, _args: list[str]) -> None:
    if not allowed(ctx) or not can_create(ctx):
        return ctx.toast(ctx.tr(T.not_allowed), alert=True)
    if accounts.is_read_only():
        return ctx.toast(ctx.tr(T.read_only_node), alert=True)
    ctx.state.update(awaiting="agent_name")
    ctx.toast()
    ctx.show(Screen(f"🧑‍💼 <b>{ctx.tr(T.am_new_agent)}</b>\n{RULE}\n✏️ {ctx.tr(T.am_name_prompt)}", keyboard([btn(ctx.tr(T.back), Cb.admins)])))


def on_name(ctx: Ctx, text: str) -> None:
    """The typed name of the new agent."""
    if not allowed(ctx) or not can_create(ctx) or accounts.is_read_only():
        return
    # Its quotas leave the creator's at once: nothing left to give, no new agent
    assert ctx.admin
    if not has_quota_left(ctx.admin):
        return ctx.toast(ctx.tr(T.limit_reached), alert=True)
    agent = create_agent(ctx, text)
    ctx.show(card_screen(ctx, agent, ctx.tr(T.am_created, name=agent.name)))

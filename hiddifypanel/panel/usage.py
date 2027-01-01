import datetime
import threading
import time
import uuid as uuidlib
from collections.abc import Callable
from typing import Any

from loguru import logger
from sqlalchemy import bindparam, func, update

from hiddifypanel import cache, hutils
from hiddifypanel.database import db
from hiddifypanel.drivers import user_driver
from hiddifypanel.models import AdminUser, AppliedUsageBatch, ConfigEnum, DailyUsage, UnsyncedUsage, UsageData, User, UserDailyUsage, UserMode, hconfig, set_hconfig

to_gig_d = 1024**3


def _user_package_end_date():
    """MySQL ``DATE + INT`` coerces to a number (e.g. 20260801+90 → 20260891).

    Use ``ADDDATE(start_date, package_days)`` so comparisons with ``today`` work.
    """
    return func.adddate(User.start_date, User.package_days)


USAGE_LOCK = "lock-update-local-usage"
USAGE_LOCK_WAIT = 60  # seconds a usage report waits for the running update before it is refused (409: sent again later)
BUSY = {"msg": "last run of this task is not finished yet."}


def update_local_usage(wait: float = 0):
    """The periodic accounting (the scheduler skips a minute when the last run still holds the lock); ``wait``: how long to
    wait for it instead (a manual run)."""
    return locked_execute(USAGE_LOCK, update_local_usage_not_lock, wait=wait)


LOCK_TTL = 60  # seconds; kept alive while the locked work runs, so it only runs out when the process died
LOCK_MAX_HOLD = 15 * 60  # seconds; a run that hangs longer (e.g. on the database) stops renewing, so usage is not blocked for good
_EXTEND_LOCK = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('expire', KEYS[1], ARGV[2]) end return 0"
_RELEASE_LOCK = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) end return 0"


def locked_execute(lock_key: str, func: Callable[..., Any], *args: Any, wait: float = 0, **kwargs: Any) -> Any:
    """Run ``func`` holding the redis lock ``lock_key``; when another run holds it, wait up to ``wait`` seconds for it,
    then give up with ``BUSY`` (nothing done). Not re-entrant: code already inside the lock calls the function directly.

    The lock is renewed while ``func`` runs (a report to the parent can take longer than the TTL), up to ``LOCK_MAX_HOLD``,
    and only its owner releases it, so a slow run can neither be overlapped nor delete the lock of the run that came after
    it, and a hung one does not hold it for ever."""
    token = uuidlib.uuid4().hex
    deadline = time.monotonic() + wait
    while not cache.redis_client.set(lock_key, token, nx=True, ex=LOCK_TTL):
        if time.monotonic() >= deadline:
            return dict(BUSY)
        time.sleep(0.5)
    done = threading.Event()

    def keep_alive() -> None:
        give_up = time.monotonic() + LOCK_MAX_HOLD
        while not done.wait(LOCK_TTL / 3):
            if time.monotonic() >= give_up:
                logger.error(f"{lock_key} is held for more than {LOCK_MAX_HOLD} s: no longer renewed, it ends in {LOCK_TTL} s")
                return
            try:
                cache.redis_client.eval(_EXTEND_LOCK, 1, lock_key, token, LOCK_TTL)
            except Exception as e:
                logger.warning(f"could not renew lock {lock_key}: {e}")

    threading.Thread(target=keep_alive, name=f"keep-{lock_key}", daemon=True).start()
    try:
        return func(*args, **kwargs)
    finally:
        done.set()
        try:
            cache.redis_client.eval(_RELEASE_LOCK, 1, lock_key, token)
        except Exception as e:  # it ends with its TTL; func's own result or error matters more
            logger.warning(f"could not release lock {lock_key}: {e}")


def run_once(lock_key: str, ttl: int, func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Run ``func`` in only one of the panel's workers for a scheduled time: the first to take the redis lock runs it,
    and the lock is kept for ``ttl`` seconds (not released at the end, unlike ``locked_execute``), so a worker whose
    timer fires a moment later does not run it again. ``BUSY`` when another worker had it."""
    if not cache.redis_client.set(lock_key, "locked", nx=True, ex=ttl):
        return dict(BUSY)
    return func(*args, **kwargs)


def update_local_usage_not_lock():
    if hutils.node.child.is_registering():
        return dict(BUSY)  # before the cores' counters are read: they keep the usage for the next run
    # The cores' counters are reset by this read: from here on, the usage exists only in ``usages`` until it is saved.
    res = user_driver.get_users_usage(reset=True)
    usages = [uinfo for uinfo in res.values() if uinfo and uinfo.usage > 0]
    if hutils.node.is_child():
        return hutils.node.child.sync_users_usage_with_parent(usages)
    # Usage that could not be saved in an earlier run waits in UnsyncedUsage and is added with this one (and cleared in
    # the same transaction).
    pending = UnsyncedUsage.all_as_usage_data()
    try:
        return _add_users_usage_new_impl([*pending, *usages], child_id=0, clear_unsynced=bool(pending))
    except Exception:
        db.session.rollback()
        try:
            UnsyncedUsage.add_usages(usages)
        except Exception:
            logger.exception(f"usage of {len(usages)} users could not be kept for the next run: it is lost")
        raise


def _reset_priodic_usage() -> bool:
    apply_changes = False
    last_usage_check: int = hconfig(ConfigEnum.last_priodic_usage_check) or 0

    current_time = int(time.time())
    if current_time - last_usage_check < 60 * 60 * 6:
        return apply_changes
    # reset as soon as possible in the day
    if datetime.datetime.now().hour > 5 and current_time - last_usage_check < 60 * 60 * 24:
        return apply_changes
    logger.debug("reseting user usage if needed")
    # for user in db.session.query(User).filter(User.mode != UserMode.no_reset).all():
    #     if user.user_should_reset():
    #         logger.info(f"reseting user usage for {user.uuid}")
    #         user.reset_usage(commit=False)

    today = datetime.date.today()

    db_change = False
    package_end = _user_package_end_date()
    for user in db.session.query(User).filter(User.mode != UserMode.no_reset, User.start_date != None, package_end >= today).all():
        if user.user_should_reset():
            logger.info(f"reseting user usage for {user.uuid}")
            old_active = user.is_active
            user.reset_usage(commit=False)
            db_change = True

            if not old_active and user.is_active:
                logger.info(f"adding enabled client {user.uuid} ")
                user_driver.add_client(user)
                apply_changes = True
                send_bot_message(user)

    # Admins: the traffic of their users and their sub-admins' users, on its own period (counted from its first traffic).
    # Deepest first: a sub-admin's last-period spending moves up to its parent before the parent's own reset (the same
    # day) clears that period, never into the parent's new one.
    due = [a for a in db.session.query(AdminUser).filter(AdminUser.usage_mode != UserMode.no_reset, AdminUser.start_date != None).all() if a.usage_should_reset()]
    for admin in sorted(due, key=lambda a: -len(a.limited_ancestors())):
        logger.info(f"reseting admin usage for {admin.uuid}")
        admin.reset_usage()
        db_change = True

    if db_change:
        db.session.commit()

    for user in db.session.query(User).filter(User.start_date != None, package_end < today).all():
        logger.info(f"Removing enabled client {user.uuid} ")
        if not user.is_active:
            user_driver.remove_client(user)
            apply_changes = True

    set_hconfig(ConfigEnum.last_priodic_usage_check, current_time, commit=True)
    return apply_changes


def reset_periods_ended_since(last_check: datetime.date, user_uuids: list[str]) -> int:
    """After a restore (not committed here): the traffic of the users and admins whose week or month ended after
    ``last_check``, the last day the backup's panel looked for ended periods, starts again from 0. The daily check finds
    a period only on the very day it ends (``should_reset``), and between the backup and the restore nobody looked."""
    from hiddifypanel.models.admin import quota_system_work
    from hiddifypanel.models.reset_mode import last_period_end

    def ended(mode: UserMode | None, start: datetime.date | None, last_reset: datetime.date | None) -> bool:
        end = last_period_end(mode, start)
        return end is not None and end > last_check and (last_reset is None or last_reset < end)

    today = datetime.date.today()
    count = 0
    with quota_system_work():  # as the periodic resets: nobody's gift
        for i in range(0, len(user_uuids), 500):
            for user in User.query.filter(User.uuid.in_(user_uuids[i : i + 500]), User.mode != UserMode.no_reset, User.start_date.isnot(None)).all():
                in_package = user.start_date + datetime.timedelta(days=user.package_days or 0) >= today
                if in_package and ended(user.mode, user.start_date, user.last_reset_time):
                    user.reset_usage(commit=False)
                    count += 1
        due = [a for a in AdminUser.query.filter(AdminUser.usage_mode != UserMode.no_reset, AdminUser.start_date.isnot(None)).all() if ended(a.usage_mode, a.start_date, a.last_reset_time)]
        for admin in sorted(due, key=lambda a: -len(a.limited_ancestors())):  # the deepest first (see _reset_priodic_usage)
            admin.reset_usage()
            count += 1
    return count


def add_users_usage_new(usages: list[UsageData], child_id: int, batch_id: str | None = None) -> dict[str, Any]:
    """Apply a node's usage deltas under the global usage lock. ``batch_id``: the node's id of this report; a report whose
    id was already applied is not added again (``AppliedUsageBatch``)."""
    # Wait for the running update instead of dropping the deltas (a node's report, or the parent's own run). A node's report
    # waits this long over HTTP: HAProxy's panel backend and the node's request time out later (USAGE_REPORT_TIMEOUT).
    return locked_execute(USAGE_LOCK, _add_users_usage_new_impl, usages, child_id, batch_id=batch_id, wait=USAGE_LOCK_WAIT)


def _merge_usages(usages: list[UsageData]) -> dict[str, UsageData]:
    """Deltas by uuid (one row per user, the same user twice is added up); empty ones are left out."""
    merged: dict[str, UsageData] = {}
    for use in usages:
        if use.uuid and use.usage > 0:
            merged[use.uuid] = merged[use.uuid].add(use) if use.uuid in merged else use
    return merged


def _daily_usage_rows(child_id: int, today: datetime.date) -> dict[int, DailyUsage]:
    """Today's DailyUsage row of every admin for ``child_id`` (created and committed when missing)."""
    daily_usage: dict[int, DailyUsage] = {}
    db_changes = False
    for adm in db.session.query(AdminUser).all():
        if du := db.session.query(DailyUsage).filter(DailyUsage.date == today, DailyUsage.admin_id == adm.id, DailyUsage.child_id == child_id).first():
            daily_usage[adm.id] = du
        else:
            logger.info(f"creating a new daily usage {today} admin={adm.id} child={child_id}")
            daily_usage[adm.id] = DailyUsage(date=today, admin_id=adm.id, child_id=child_id, usage=0)
            db.session.add(daily_usage[adm.id])
            db_changes = True
        if child_id == 0:  # a global count from the shared user table: per-node rows would multiply it when summed
            daily_usage[adm.id].online = db.session.query(User).filter(User.added_by == adm.id).filter(func.DATE(User.last_online) == today).count()
    if db_changes:
        db.session.commit()
    return daily_usage


def _save_usage(usage_map: dict[str, UsageData], child_id: int, batch_id: str | None, cur_time: datetime.datetime, daily_usage: dict[int, DailyUsage], clear_unsynced: bool) -> list[User]:
    """One transaction: the users' usage, the admins' and today's usage, and the report's id. A failure rolls all of it
    back, so the report can be sent again and is added once; after the commit it is applied and recorded together."""
    today = cur_time.date()
    if batch_id:
        AppliedUsageBatch.record(child_id, batch_id, cur_time)
    if clear_unsynced:
        UnsyncedUsage.query.delete()
    users: list[User] = []
    usage_by_admin: dict[int | None, int] = {}  # bytes per admin of the users: added to the admins (and those above) at once
    if usage_map:
        table = User.__table__
        db.session.execute(
            update(table)
            .where(table.c.uuid == bindparam("b_uuid"))
            .values(
                current_usage=table.c.current_usage + bindparam("b_usage"),
                last_online=cur_time,
                last_modified_time=cur_time,
                start_date=func.coalesce(table.c.start_date, today),
            ),
            [{"b_uuid": uuid, "b_usage": use.usage} for uuid, use in usage_map.items()],
        )
        # The update above is SQL: load the users again so is_active sees the new usage
        users = db.session.query(User).filter(User.uuid.in_(usage_map.keys())).populate_existing().all()
        for user in users:
            used = usage_map[user.uuid].usage
            daily_usage.get(user.added_by, daily_usage[1]).usage += used
            usage_by_admin[user.added_by] = usage_by_admin.get(user.added_by, 0) + used
        AdminUser.add_usages(usage_by_admin, today)
        # Each user's day, for their usage chart (the same transaction: kept with the usage or not at all)
        UserDailyUsage.add(today, {user.id: usage_map[user.uuid].usage for user in users})
    db.session.commit()
    _prune_user_daily(today)
    # The hour's traffic, for the bot's "last 24 hours" chart (after the commit: only usage that was kept)
    from hiddifypanel.hutils import hourly_usage

    hourly_usage.record(usage_by_admin, cur_time)
    return users


def _prune_user_daily(today: datetime.date) -> None:
    """Once a day, after the usage is saved: a failure here never touches it."""
    try:
        if cache.redis_client.set(f"usage:user-daily:pruned:{today}", 1, nx=True, ex=2 * 24 * 3600):
            UserDailyUsage.prune(today)
            db.session.commit()
    except Exception as e:
        db.session.rollback()
        logger.warning(f"usage: old daily usage not pruned: {e}")


def _sync_cores(users: list[User], usage_map: dict[str, UsageData], before_enabled_users: dict[str, int]) -> bool:
    """The cores follow the saved usage: users who reached their limit leave them, users active again come back. One
    user failing does not stop the others. True when the users have to be applied."""
    apply_changes = False
    for user in users:
        try:
            user_before_active = before_enabled_users.get(user.uuid, False)
            if not user_before_active and user.is_active:
                logger.info(f"Enabling disabled client {user.uuid} ")
                user_driver.add_client(user)
                send_bot_message(user)
                apply_changes = True
            elif user_before_active and not user.is_active:
                logger.info(f"Removing enabled client {user.uuid} ")
                user_driver.remove_client(user)
                send_bot_message(user)
                apply_changes = True
        except Exception:
            logger.exception(f"usage: updating client {user.uuid} in the cores failed")
            apply_changes = True  # the next apply puts the cores in step

    if len(users) != len(usage_map):
        # check for zombie-users
        check_users = set(before_enabled_users.keys()) - {u.uuid for u in users}
        all_db_users = {u.uuid for u in db.session.query(User).filter(User.uuid.in_(check_users)).all()}
        for uuid in check_users - all_db_users:
            logger.info(f"Remove zombiee users {uuid} ")
            try:
                user_driver.remove_client(User(uuid=uuid))
            except Exception:
                logger.exception(f"usage: removing zombie client {uuid} failed")
            apply_changes = True
    return apply_changes


def _add_users_usage_new_impl(usages: list[UsageData], child_id: int, batch_id: str | None = None, clear_unsynced: bool = False) -> dict[str, Any]:
    """Add usage deltas (call it holding USAGE_LOCK). It raises only when nothing was saved: the caller may then keep or
    resend the deltas without counting them twice. ``clear_unsynced``: UnsyncedUsage was merged into ``usages``."""
    cur_time = datetime.datetime.now()
    if batch_id and AppliedUsageBatch.is_applied(child_id, batch_id):
        logger.warning(f"usage report {batch_id} of node {child_id} was already applied: not adding it again")
        return {"status": "success", "comments": [], "duplicate": True, "date": hutils.convert.time_to_json(cur_time)}

    usage_map = _merge_usages(usages)
    before_enabled_users = user_driver.get_enabled_users()
    daily_usage = _daily_usage_rows(child_id, cur_time.date())
    from hiddifypanel.models.admin import quota_system_work

    with quota_system_work():  # the panel's periodic resets: nobody's gift, even in the super admin's request
        apply_changes = _reset_priodic_usage()
    try:
        users = _save_usage(usage_map, child_id, batch_id, cur_time, daily_usage, clear_unsynced)
    except Exception:
        db.session.rollback()
        raise

    # Saved. What follows must not fail the report: the node would send it again (it is answered as a repeat, but its
    # users would not be updated in the cores until their next usage).
    try:
        if usage_map:  # the commit hook of the ORM does not see the SQL update
            from hiddifypanel.live import changes

            changes.publish(["user"])
        apply_changes = _sync_cores(users, usage_map, before_enabled_users) or apply_changes
        if users and hconfig(ConfigEnum.telegram_bot_token) and any(u.telegram_id for u in users):
            from hiddifypanel.panel.commercial.telegrambot import notify

            notify.usage_alerts([u for u in users if u.telegram_id])
            from hiddifypanel.panel.commercial.telegrambot import widget

            widget.refresh_all([u for u in users if u.telegram_id])
        if apply_changes:
            hutils.apply_users.quick_apply_users(users_only=True)
    except Exception:
        logger.exception("usage is saved, but updating the cores failed")

    usage_payload = [{"uuid": uuid, "usage": use.usage} for uuid, use in usage_map.items()]
    return {"status": "success", "comments": usage_payload, "date": hutils.convert.time_to_json(cur_time)}


# def _add_users_usage(users_usage_data: Dict[User, Dict], child_id, sync=False):
#     '''
#     sync: when enabled, it means we have received usages from the parent panel
#     '''
#     res = {}
#     have_change = False
#     before_enabled_users = user_driver.get_enabled_users()
#     daily_usage = {}
#     today = datetime.date.today()
#     changes = False
#     for adm in db.session.query(AdminUser).all():
#         daily_usage[adm.id] = db.session.query(DailyUsage).filter(DailyUsage.date == today, DailyUsage.admin_id == adm.id, DailyUsage.child_id == child_id).first()
#         if daily_usage[adm.id] is None:
#             logger.info(f"creating a new daily usage {today} admin={adm.id} child={child_id}")
#             daily_usage[adm.id] = DailyUsage(date=today, admin_id=adm.id, child_id=child_id)
#             db.session.add(daily_usage[adm.id])
#             changes = True
#         daily_usage[adm.id].online = db.session.query(User).filter(User.added_by == adm.id).filter(func.DATE(User.last_online) == today).count()
#     if changes:
#         db.session.commit()
#     _reset_priodic_usage()

#     # userDetails = {p.user_id: p for p in UserDetail.query.filter(UserDetail.child_id == child_id).all()}
#     for user, uinfo in users_usage_data.items():
#         usage_bytes = uinfo['usage']

#         # UserDetails things
#         # detail = UserDetail(user_id=user.id, child_id=child_id)
#         # detail = userDetails.get(user.id)
#         # if not detail:
#         #     detail = UserDetail(user_id=user.id, child_id=child_id)
#         #     db.session.add(detail)
#         # if uinfo['devices'] != detail.connected_devices:
#         #     detail.connected_devices = uinfo['devices']

#         # Enable the user if isn't already
#         if not before_enabled_users[user.uuid] and user.is_active:
#             logger.info(f"Enabling disabled client {user.uuid} ")
#             user_driver.add_client(user)
#             send_bot_message(user)
#             have_change = True

#         # Check if there's new usage value
#         if not isinstance(usage_bytes, int) or usage_bytes == 0:
#             res[user.uuid] = "No usage"
#         else:
#             # Set new daily usage of the user
#             if sync and daily_usage.get(user.added_by, daily_usage[1]).usage != usage_bytes:
#                 daily_usage.get(user.added_by, daily_usage[1]).usage = usage_bytes
#             else:
#                 daily_usage.get(user.added_by, daily_usage[1]).usage += usage_bytes

#             # Set new current usage of the user
#             if sync and user.current_usage != usage_bytes:
#                 user.current_usage = usage_bytes
#                 # detail.current_usage_GB = in_gig
#             else:
#                 user.current_usage += usage_bytes
#                 # detail.current_usage = detail.current_usage or 0
#                 # detail.current_usage += usage_bytes

#             # Change last online time of the user
#             user.last_online = datetime.datetime.now()
#             # detail.last_online = datetime.datetime.now()

#             # Set start date of user to the current datetime if it hasn't been set already
#             if user.start_date is None:
#                 user.start_date = datetime.date.today()

#             res[user.uuid] = f'{usage_bytes/1000000:0.3f}MB'

#         # Remove user from drivers(singbox, xray, wireguard etc.) if they're inactive
#         # print(before_enabled_users[user.uuid], user.is_active)
#         if before_enabled_users[user.uuid] and not user.is_active:
#             logger.info(f"Removing enabled client {user.uuid} ")

#             user_driver.remove_client(user)
#             have_change = True
#             res[user.uuid] = f"{res[user.uuid]} !OUT of USAGE! Client Removed"

#     db.session.commit()  # type: ignore

#     # Remove invalid users
#     for uuid in before_enabled_users:
#         if uuid in res:
#             continue

#         user = db.session.query(User).filter(User.uuid == uuid).first()
#         if not user:
#             user_driver.remove_client(User(uuid=uuid))
#         elif not user.is_active:
#             user_driver.remove_client(user)

#     # print("------------------", res)
#     # Apply the changes to the drivers
#     if have_change:
#         hutils.apply_users.quick_apply_users()

#     # Sync the new data with the parent node if the data has not been set by the parent node itself and the current panel is a child panel
#     if not sync and hutils.node.is_child():
#         hutils.node.child.sync_users_usage_with_parent()

#     return {"status": 'success', "comments": res, "date": hutils.convert.time_to_json(datetime.datetime.now())}


def send_bot_message(user):
    """The user hears in Telegram that their account went on or off (in their language, with their card)."""
    if not user.telegram_id or not hconfig(ConfigEnum.telegram_bot_token):
        return
    from hiddifypanel.panel.commercial.telegrambot import notify

    notify.status_changed(user)

import json
import re
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from flask_babel import gettext as _
from loguru import logger

# region private
from hiddifypanel import g, hutils
from hiddifypanel.cache import cache, redis_client
from hiddifypanel.database import db
from hiddifypanel.models import AdminUser, Child, ChildMode, ConfigEnum, Domain, UnsyncedUsage, UsageBatchItem, UsageData, User, hconfig, set_hconfig
from hiddifypanel.panel import hiddify, usage
from hiddifypanel.panel.commercial.restapi.v2.admin.schema import UserSchema

# import schmeas
from hiddifypanel.panel.commercial.restapi.v2.parent.schema import (
    ChildStatusInputSchema,
    ChildStatusOutputSchema,
    PanelHostSchema,
    RegisterDataSchema,
    RegisterInputSchema,
    RegisterOutputSchema,
    RegisterUsersInputSchema,
    SyncInputSchema,
    SyncOutputSchema,
    UsageInputOutputSchema,
    UsageResponseSchema,
)

from . import async_job, endpoints, steplog, sync_status
from .api_client import DOWN_REASON, NodeApiClient, NodeApiErrorSchema
from .shared import without_secret_path
from .sync_status import SyncKind, SyncSource


def _only_unused_default_user() -> bool:
    """Whether this panel has only the "default" user its first setup made, as it was made (3000 GB, 3650 days) and used by
    nobody. It is not brought to the parent: each new node added one more such account there. The parent does not have it,
    so the sync that follows removes it here too. One the admin changed (and may have given out) goes along."""
    users = User.query.filter(User.deleted.is_(False)).limit(2).all()
    if len(users) != 1:
        return False
    u = users[0]
    as_made = u.name == "default" and u.usage_limit_GB == 3000 and u.package_days == 3650 and not u.comment and not u.telegram_id
    return as_made and not u.current_usage and u.start_date is None


_REGISTERING_KEY = "hiddify:node:registering"


@contextmanager
def registering() -> Iterator[None]:
    """While this panel registers with a parent, nothing else talks to that parent (in any process): its parent address is
    set already, and a sync or a usage report that came first would delete this panel's own users, which the parent gets
    only at the end of the registration."""
    redis_client.set(_REGISTERING_KEY, "1", ex=int(REGISTER_TIMEOUT) + 600)
    try:
        yield
    finally:
        redis_client.delete(_REGISTERING_KEY)
        from . import ws_client

        ws_client.wake()


def is_registering() -> bool:
    try:
        return bool(redis_client.exists(_REGISTERING_KEY))
    except Exception:  # noqa: BLE001  redis is away: as before the flag existed
        return False


def __get_register_data_for_api(name: str, mode: ChildMode, *, uuids_only: bool = True) -> RegisterInputSchema:
    """What the node says about itself. With ``uuids_only`` its users are only listed by uuid: the parent says which it lacks, and only
    those are sent (a parent that cannot do that is sent all of them)."""
    main_domains = Domain.get_domains()
    if not main_domains:
        raise ValueError(_("No main domains found, please add at least one domain with valid certificate"))
    # The parent calls the node on this address first: a direct domain, else a relay one, else a CDN one (it knows the others from the domains below).
    base_url, uuid = hutils.flask.extract_parent_info_from_url(hiddify.get_account_panel_link(g.account, endpoints.best_own_host() or main_domains[0].domain))
    bring_users = not _only_unused_default_user()
    register_data = RegisterInputSchema(
        unique_id=hconfig(ConfigEnum.unique_id),
        name=name,
        mode=mode,
        node_base_url=base_url,
        panel_hosts=[PanelHostSchema(domain=h.domain, mode=h.mode) for h in endpoints.own_hosts()],
        user_uuids=([str(u.uuid) for u in User.query.filter(User.deleted.is_(False)).with_entities(User.uuid).all()] if bring_users else []) if uuids_only else None,
        ws_sync=True,
        panel_data=RegisterDataSchema(
            admin_users=[admin_user.to_schema() for admin_user in AdminUser.query.all()],
            users=[] if uuids_only or not bring_users else [user.to_schema() for user in User.query.filter(User.deleted.is_(False)).all()],
            domains=[domain.to_schema(for_parent=True) for domain in Domain.query.all()],
            # proxies=[proxy.to_schema() for proxy in Proxy.query.all()],
            # hconfigs=[*[u.to_schema() for u in StrConfig.query.all()], *[u.to_schema() for u in BoolConfig.query.all()]],
        ),
    )

    return register_data


def __get_sync_data_for_api() -> SyncInputSchema:
    # Only domains go up; users and admins come back down. Proxies and hconfigs stay on the node.
    return SyncInputSchema(domains=[domain.to_schema() for domain in Domain.query.all()], panel_hosts=[PanelHostSchema(domain=h.domain, mode=h.mode) for h in endpoints.own_hosts()])


def _active_user_uuids() -> set[str]:
    """Users the proxy cores should accept (is_active covers enable, delete, expiry, usage limit)."""
    return {str(u.uuid) for u in User.query.filter(User.deleted.is_(False)).all() if u.is_active}


def _apply_users_if_changed(before: set[str]) -> None:
    """Users came from the parent: apply them to the proxy cores, like a local user change does.

    Only when the set of active users changed, so frequent usage syncs do not reload the cores.
    """
    after = _active_user_uuids()
    if after != before:
        logger.info(f"Users from parent changed ({len(after - before)} activated, {len(before - after)} deactivated): applying users")
        hutils.apply_users.quick_apply_users()


def _apply_outbounds(items) -> bool:
    """Outbounds are the parent's: copy them (with ids) so users' and admins' choices keep pointing at them.

    Returns whether they changed. ``None`` comes from an older parent that does not send them.
    """
    if items is None:
        return False
    from hiddifypanel.proxy_v3 import outbounds as ob

    return ob.import_rows(items)


def _apply_server_config() -> None:
    """New outbounds change the routing of the cores: regenerate the server configs."""
    from hiddifypanel.panel.run_commander import Command, commander

    logger.info("Outbounds from parent changed: applying configs")
    commander(Command.apply)


def __get_parent_panel_url() -> str:
    return hconfig(ConfigEnum.parent_panel, 0)


def _parent_base_url() -> str:
    """``https://host/<proxy_path>/`` of the parent.

    ``parent_panel`` is stored either as that base URL (settings page) or as a
    full admin link with a uuid (Node admin); accept both.
    """
    raw = (__get_parent_panel_url() or "").strip()
    base_url, _uuid = hutils.flask.extract_parent_info_from_url(raw)
    if base_url:
        return base_url
    match = re.match(r"^https?://[^/]+/[^/]+/", raw if raw.endswith("/") else raw + "/")
    return match.group(0) if match else ""


def parent_panel_host() -> str:
    """Host (and port) of the parent panel this node is connected to, or ""."""
    base_url = _parent_base_url()
    if not base_url:
        return ""
    return base_url.split("://", 1)[-1].split("/", 1)[0]


def parent_admin_dashboard_url(account_uuid: str | None, *, v2: bool = True) -> str:
    """The parent's admin dashboard for *this* admin, or "" without a parent.

    ``parent_panel`` may embed the uuid of the admin who linked the node, so it
    is never handed out as-is: the link is rebuilt with the viewer's own uuid
    (admins are synced from the parent, so it is the same account there).
    """
    base_url = _parent_base_url()
    if not base_url or not account_uuid:
        return ""
    return f"{base_url}{account_uuid}/" + ("admin/v2/" if v2 else "admin/")


# endregion


def is_registered() -> bool:
    """Checks if the current parent registered as a child"""
    try:
        logger.debug("Checking if current panel is registered with parent")
        base_url = __get_parent_panel_url()
        if not base_url:
            return False
        payload = ChildStatusInputSchema(
            child_unique_id=hconfig(ConfigEnum.unique_id),
        )

        res = NodeApiClient(base_url).post("/api/v2/parent/status/", payload, ChildStatusOutputSchema)
        if isinstance(res, NodeApiErrorSchema):
            logger.error(f"Error while checking if current panel is registered with parent: {res.msg}")
            return False

        if res.existance:
            return True
        return False
    except Exception as e:
        logger.error("Error while checking if current panel is registered with parent")
        logger.exception(e)
        return False


#: The parent stores this node's users, admins and domains before it has the answer: that can take long on a big panel (it is a job:
#: every request is short, this is how long the node waits for the job).
REGISTER_TIMEOUT = 600
#: How long after the answer (when it is not a job) the new configs are applied: applying restarts the web servers, which cuts the
#: connection the answer travels on ("SSL: UNEXPECTED_EOF_WHILE_READING" on the other side).
APPLY_DELAY_SECONDS = 5


def _after_answer(action: Callable[[], None]) -> None:
    """Do ``action`` once the answer of this registration has been read (see ``async_job.after_fetched``)."""
    async_job.after_fetched(action, fallback_delay=APPLY_DELAY_SECONDS)


@dataclass(frozen=True)
class RegisterFailure:
    """Why this panel (the node) could not register with its parent. Always the node's side tells it."""

    step: str  # what the node was doing
    kind: Literal["no_parent_url", "no_domain", "parent_timeout", "parent_connection", "parent_rejected", "parent_bad_answer", "node_data"]
    reason: str  # the technical detail
    parent_host: str = ""

    def text(self) -> str:
        where = f" ({self.parent_host})" if self.parent_host else ""
        return without_secret_path(f"{self.step}{where}: {self.reason}")


def _register_call(p_url: str, apikey: str, payload: RegisterInputSchema, headers: dict[str, str]) -> RegisterOutputSchema | NodeApiErrorSchema:
    """Send this node's data and get the parent's answer: as a job (the parent says 202 and a job id; short requests, nothing between
    the panels cuts them), or at once from a parent that is too old to know jobs."""
    # A parent that knows jobs answers at once; one that does not answers when it is done, so the first request may wait long
    # (and is not repeated: the first one may still be running).
    starter = NodeApiClient(p_url, apikey, max_retry=3, timeout=REGISTER_TIMEOUT, retry_on_timeout=False, extra_headers=headers)
    started = starter.put("/api/v2/parent/register/", payload, dict)
    if isinstance(started, NodeApiErrorSchema):
        return started
    job = started.get("job")
    if not isinstance(job, str):  # the old, one-request answer
        try:
            return RegisterOutputSchema.model_validate(started)
        except ValueError as e:
            return NodeApiErrorSchema(msg=f"Unexpected response: {e}", code=200, reason="bad_response")
    poller = NodeApiClient(p_url, apikey, max_retry=3, timeout=30, extra_headers=headers)
    state = async_job.wait(poller, f"/api/v2/parent/register-job/{job}/", REGISTER_TIMEOUT)
    if isinstance(state, NodeApiErrorSchema):
        return state
    if state["state"] == "failed":
        return async_job.failed_as_error(state)
    try:
        answer = RegisterOutputSchema.model_validate(state.get("result"))
    except ValueError as e:
        return NodeApiErrorSchema(msg=f"Unexpected response: {e}", code=200, reason="bad_response")
    if answer.users_total is None:  # the users are in the answer (a parent that does not page them)
        return answer
    users, failure = _read_users_pages(poller, f"/api/v2/parent/register-job/{job}/users/", answer.users_total)
    if failure is not None:
        return failure
    return answer.model_copy(update={"users": users})


#: Users of the parent are read in pages of this size: each response is small enough for any proxy or CDN in the way.
USERS_PAGE = 500


def _read_users_pages(client: NodeApiClient, path: str, total: int) -> tuple[list[UserSchema], NodeApiErrorSchema | None]:
    users: list[UserSchema] = []
    offset = 0
    while offset < total:
        page = client.get(f"{path}?offset={offset}&limit={USERS_PAGE}", dict)
        if isinstance(page, NodeApiErrorSchema):
            return users, page
        try:
            rows = page.get("users")
            got = [UserSchema.model_validate(u) for u in rows] if isinstance(rows, list) else []
        except ValueError as e:
            return users, NodeApiErrorSchema(msg=f"Unexpected response: {e}", code=200, reason="bad_response")
        if not got:  # fewer users than it said (some were removed meanwhile): that is all there is
            break
        users.extend(got)
        offset += len(got)
    return users, None


def _remember_parent_hosts(hosts: list[PanelHostSchema] | None) -> None:
    """The parent's domains came with its answer: kept, for the next time the one in use is down."""
    if hosts:
        endpoints.remember_parent_hosts(endpoints.PanelHost(h.domain, h.mode) for h in hosts)


def _send_register(payload: RegisterInputSchema, p_url: str, apikey: str, parent_host: str, reg: str, headers: dict[str, str]) -> RegisterOutputSchema | NodeApiErrorSchema:
    data = payload.panel_data
    with steplog.step(reg, "node", "send the data to the parent", parent=parent_host, admins=len(data.admin_users), users_in_call=len(data.users), user_uuids=len(payload.user_uuids or []), domains=len(data.domains), timeout=REGISTER_TIMEOUT):
        return _register_call(p_url, apikey, payload, headers)


#: Users go to the parent in chunks of this size: each request is short, and the parent stores them as they come.
USERS_CHUNK = 300


def _send_missing_users(p_url: str, apikey: str, uuids: list[str], parent_host: str, reg: str) -> RegisterFailure | None:
    """Send the node's users that the parent lacks (``None`` when all went)."""
    client = NodeApiClient(p_url, apikey, max_retry=3, timeout=120, retry_on_timeout=False, extra_headers={steplog.REG_HEADER: reg} if reg else None)
    step = "sending the users the parent did not have"
    with steplog.step(reg, "node", step, users=len(uuids), chunk=USERS_CHUNK, parent=parent_host):
        for i in range(0, len(uuids), USERS_CHUNK):
            chunk = User.query.filter(User.uuid.in_(uuids[i : i + USERS_CHUNK]), User.deleted.is_(False)).all()
            res = client.put("/api/v2/parent/register-users/", RegisterUsersInputSchema(users=[u.to_schema() for u in chunk]), dict)
            if isinstance(res, NodeApiErrorSchema):
                return _classify_parent_error(res, parent_host, step)
    return None


def _parent_said(res: NodeApiErrorSchema) -> str:
    """The parent's own message in its JSON answer ("" when the answer is not the parent's JSON: a CDN's page...)."""
    _, _, body = res.msg.partition(" | body=")
    try:
        said = json.loads(body) if body else None
    except ValueError:  # not JSON (or a long answer cut short in the error)
        said = None
    message = said.get("message") if isinstance(said, dict) else None
    return message if isinstance(message, str) else ""


def _parent_error_message(res: NodeApiErrorSchema) -> str:
    """What the parent said when it refused: its own message when its answer is JSON, else the HTTP error."""
    return _parent_said(res) or res.msg


def _classify_parent_error(res: NodeApiErrorSchema, parent_host: str, step: str = "sending this node's data to the parent") -> RegisterFailure:
    if res.reason == "ReadTimeout":
        return RegisterFailure(step, "parent_timeout", f"no answer within {REGISTER_TIMEOUT}s ({res.msg})", parent_host)
    if res.code == 0:  # no HTTP answer at all: ConnectTimeout, SSLError, ConnectionError...
        return RegisterFailure(step, "parent_connection", f"{res.reason or 'connection error'}: {res.msg}", parent_host)
    if res.reason == "bad_response" or res.msg == "Empty response":
        return RegisterFailure(step, "parent_bad_answer", res.msg, parent_host)
    return RegisterFailure(step, "parent_rejected", f"HTTP {res.code}: {_parent_error_message(res)}", parent_host)


def drop_usage_for_parent() -> None:
    """The usage kept for the parent's next report is dropped when this panel leaves it (not committed): it is counted in
    this panel's own users already, and a standalone panel or another parent would add it a second time."""
    UnsyncedUsage.query.delete()
    UsageBatchItem.query.delete()


def _drop_usage_of(user_uuids: list[str]) -> None:
    """The waiting usage of users just sent to the parent is dropped (not committed): they went with their own usage number,
    which has it already. The usage of the other users stays for the next report: the parent's number lacks it."""
    for model in (UnsyncedUsage, UsageBatchItem):
        model.query.filter(model.uuid.in_(user_uuids)).delete(synchronize_session=False)


def leave_parent() -> None:
    """Become a standalone panel (not committed): the parent's address, its way in and the usage kept for it go."""
    from .parent import delete_child_rows

    set_hconfig(ConfigEnum.parent_panel, "", commit=False)
    for parent in Child.query.filter(Child.mode == ChildMode.parent).all():
        delete_child_rows(parent)
    drop_usage_for_parent()


def _forget_other_parents(parent_unique_id: str) -> None:
    """A node has one parent. Its row here (mode=parent) is what lets a panel in, so the row of an earlier parent (or of
    the same panel before it was restored on a new server) would let that panel still order this node around."""
    from .parent import delete_child_rows

    ids = [c.id for c in Child.query.filter(Child.mode == ChildMode.parent, Child.unique_id != parent_unique_id).all()]
    for child_id in ids:
        try:  # each on its own: it may have been a node of this panel before, with rows of its own here
            delete_child_rows(Child.by_id(child_id))
            db.session.commit()
            logger.info(f"Earlier parent {child_id} of this node forgotten")
        except Exception:  # noqa: BLE001  registered already: a row that cannot go must not make that a failure
            db.session.rollback()
            logger.exception(f"Could not forget the earlier parent {child_id} of this node")


def is_earlier_parent(parent: Child) -> bool:
    """Whether ``parent`` is a parent this node had before the one it follows now (nodes linked again by an older
    version keep both rows). The change feed's cursor says whom the node follows; without one it is not known: False."""
    from . import sync_feed

    current = sync_feed.cursor_parent()
    if not current or current == parent.unique_id:
        return False
    return Child.query.filter(Child.mode == ChildMode.parent, Child.unique_id == current).first() is not None


def register_to_parent_detailed(name: str, apikey: str, mode: ChildMode = ChildMode.remote, *, defer_apply: bool = False, reg: str = "") -> RegisterFailure | None:
    """Register this panel with its parent; ``None`` when it worked. ``reg`` is the registration id of the log lines.

    ``defer_apply``: the caller answers a request next, so what needs a restart waits for that.
    """
    # get parent link its format is "https://panel.hiddify.com/<admin_proxy_path>/"
    p_url = __get_parent_panel_url()
    parent_host = steplog.host_of(p_url) if p_url else ""
    if not p_url:
        logger.error(f"[register {reg or '-'} node] the parent address is empty")
        return RegisterFailure("reading the parent address", "no_parent_url", "Parent url is empty")

    with steplog.step(reg, "node", "collect this node's data"):
        try:
            payload = __get_register_data_for_api(name, mode)
        except ValueError as e:  # no main domain
            return RegisterFailure("collecting this node's data", "no_domain", str(e))
    headers = {async_job.ASYNC_HEADER: "1", **({steplog.REG_HEADER: reg} if reg else {})}
    res = _send_register(payload, p_url, apikey, parent_host, reg, headers)
    if isinstance(res, NodeApiErrorSchema):
        failure = _classify_parent_error(res, parent_host)
        logger.error(f"[register {reg or '-'} node] the parent {parent_host} did not accept it: {failure.kind}: {failure.reason}")
        return failure
    if res.missing_user_uuids is None and payload.user_uuids:
        # An older parent does not know the list of uuids: it takes the users in the register call, as it always did.
        logger.info(f"[register {reg or '-'} node] the parent {parent_host} is an older version: sending it all the users in the register call")
        with steplog.step(reg, "node", "collect this node's data"):
            payload = __get_register_data_for_api(name, mode, uuids_only=False)
        res = _send_register(payload, p_url, apikey, parent_host, reg, headers)
        if isinstance(res, NodeApiErrorSchema):
            failure = _classify_parent_error(res, parent_host)
            logger.error(f"[register {reg or '-'} node] the parent {parent_host} did not accept it: {failure.kind}: {failure.reason}")
            return failure
    missing_users = res.missing_user_uuids or []
    _remember_parent_hosts(res.parent_hosts)

    if not res.parent_unique_id:
        return RegisterFailure("reading the parent's answer", "parent_bad_answer", "the parent did not return its unique id", parent_host)

    if missing_users:  # only the users the parent did not have: not the ones it just sent here. Before its data is saved: a failure leaves this panel as it was
        failure = _send_missing_users(p_url, apikey, missing_users, parent_host, reg)
        if failure is not None:
            logger.error(f"[register {reg or '-'} node] the parent {parent_host} did not take the node's own users: {failure.kind}: {failure.reason}")
            return failure
    # The parent has already stored this node; a failure here must not surface as a 500
    # (and re-registering must work), so upsert the parent row and report errors.
    active_before = _active_user_uuids()
    users_sent = [*missing_users, *(str(u.uuid) for u in payload.panel_data.users)]
    # Only a node counts its waiting usage in its own users too; what waits on a standalone panel is counted nowhere yet.
    had_parent = Child.query.filter(Child.mode == ChildMode.parent).first() is not None
    try:
        with steplog.step(reg, "node", "save what the parent sent", admins=len(res.admin_users), users=len(res.users)):
            # TODO: change the bulk_register and such methods to accept models instead of dict
            outbounds_changed = _apply_outbounds(res.outbounds)
            AdminUser.bulk_register(res.admin_users, commit=False)
            User.bulk_register(res.users, commit=False)

            parent = Child.by_unique_id(res.parent_unique_id)
            if parent is None:
                db.session.add(Child(unique_id=res.parent_unique_id, name=res.parent_unique_id, mode=ChildMode.parent))
            else:
                parent.mode = ChildMode.parent

            if had_parent and users_sent:
                _drop_usage_of(users_sent)
            db.session.commit()
    except Exception as e:  # noqa: BLE001
        db.session.rollback()
        logger.exception(f"[register {reg or '-'} node] saving the parent's data failed")
        return RegisterFailure("saving the data the parent sent", "node_data", f"{type(e).__name__}: {e}", parent_host)

    # Only now, with everything through: a registration that fails half way leaves the old parent as it was.
    _forget_other_parents(res.parent_unique_id)
    sync_status.record(SyncKind.admins, SyncSource.register, len(res.admin_users), items=res.admin_users)
    sync_status.record(SyncKind.users, SyncSource.register, len(res.users), items=res.users, via_ws=bool(res.users_via_ws), missing_sent=len(missing_users))
    sync_status.record(SyncKind.domains, SyncSource.register, len(payload.panel_data.domains), items=payload.panel_data.domains, direction="sent")
    via_ws = ": its users come over the WebSocket" if res.users_via_ws else ""
    logger.success(f"[register {reg or '-'} node] registered with the parent {parent_host}{via_ws}")
    from . import sync_feed, ws_client

    sync_feed.reset_cursor()  # registering (again) starts the parent's change feed from the beginning
    ws_client.wake()
    cache.invalidate_all_cached_functions()
    if defer_apply:
        logger.info(f"[register {reg or '-'} node] applying users and configs in {APPLY_DELAY_SECONDS}s, after the answer has gone out")
        _after_answer(lambda: _apply_registered(active_before, outbounds_changed))
    else:
        _apply_registered(active_before, outbounds_changed)
    return None


def register_to_parent(name: str, apikey: str, mode: ChildMode = ChildMode.remote, *, defer_apply: bool = False) -> tuple[bool, str]:
    """``register_to_parent_detailed`` as ``(worked, message)``."""
    failure = register_to_parent_detailed(name, apikey, mode, defer_apply=defer_apply)
    return (True, "") if failure is None else (False, failure.text())


def _apply_registered(active_before: set[str], outbounds_changed: bool) -> None:
    _apply_users_if_changed(active_before)
    if outbounds_changed:
        _apply_server_config()


def fetch_parent_outbounds() -> list | None | NodeApiErrorSchema:
    """The parent's outbounds alone (no users). None: the parent answered without them (an older parent). An error: no
    answer, or the parent refused (see parent_refusal)."""
    p_url = __get_parent_panel_url()
    if not p_url:
        return NodeApiErrorSchema(msg="This panel has no parent", code=0, reason=DOWN_REASON)
    # an admin waits on it: one try per address, a short timeout (the page gives up after 180 s)
    client = NodeApiClient(p_url, max_retry=1, timeout=10, fail_fast=True)
    res = client.put("/api/v2/parent/sync/?users=0&outbounds=1", __get_sync_data_for_api(), SyncOutputSchema)
    if isinstance(res, NodeApiErrorSchema):
        logger.error(f"Getting the parent's outbounds failed: {res.msg}")
        return res
    _remember_parent_hosts(res.parent_hosts)
    return res.outbounds


def parent_refusal(err: NodeApiErrorSchema) -> str:
    """What the parent said when it refused (a 4xx: a wrong key, an unknown node, ...): asking again later does not help.
    Empty when it may (no connection, a gateway's or CDN's page, a timeout, an error of the parent): try again later."""
    if not 400 <= err.code < 500 or err.code in (408, 429):  # 5xx, a gateway, too many requests: try again later
        return ""
    # only the parent's own JSON answer: a page of a CDN or proxy (a challenge) is not one; the request's URL is not shown
    message = _parent_said(err)
    return f"HTTP {err.code}: {message}"[:200] if message else ""


def sync_with_parent(pull_users: bool = True) -> bool:
    """Send this node's domains to the parent; with ``pull_users`` also take all its users/admins.

    ``pull_users=False`` is the cheap form used after local config changes: the parent only
    needs the domains (and drops its cache of this node's configs). Pulling and rewriting every
    user runs in the panel's own process and slows its requests down on panels with many users.
    """
    p_url = __get_parent_panel_url()
    if not p_url:
        logger.error("Error while syncing with parent: Parent url is empty")
        return False
    if is_registering():
        logger.info("Not syncing with the parent now: the registration with it still runs")
        return False
    payload = __get_sync_data_for_api()
    path = "/api/v2/parent/sync/" if pull_users else "/api/v2/parent/sync/?users=0"
    res = NodeApiClient(p_url).put(path, payload, SyncOutputSchema)
    if isinstance(res, NodeApiErrorSchema):
        logger.error(f"Error while syncing with parent: {res.msg}")
        sync_status.record(SyncKind.domains, SyncSource.http_sync, ok=False, items=payload.domains, error=without_secret_path(str(res.msg)))
        return False
    _remember_parent_hosts(res.parent_hosts)
    sync_status.record(SyncKind.domains, SyncSource.http_sync, len(payload.domains), items=payload.domains, direction="sent")
    if not pull_users:
        # An older parent may still send the users; they are not needed for this call.
        logger.success("Sent domains to parent")
        return True
    active_before = _active_user_uuids()
    outbounds_changed = _apply_outbounds(res.outbounds)
    AdminUser.bulk_register(res.admin_users, commit=False, remove=True)
    User.bulk_register(res.users, commit=False, remove=True)
    db.session.commit()
    sync_status.record(SyncKind.admins, SyncSource.http_sync, len(res.admin_users), items=res.admin_users)
    sync_status.record(SyncKind.users, SyncSource.http_sync, len(res.users), items=res.users)
    if res.outbounds is not None:
        sync_status.record(SyncKind.outbounds, SyncSource.http_sync, len(res.outbounds), items=res.outbounds)
    logger.success("Successfully synced with parent")
    cache.invalidate_all_cached_functions()
    _apply_users_if_changed(active_before)
    if outbounds_changed:
        _apply_server_config()
    return True


def _send_to_parent(payload: UsageInputOutputSchema) -> UsageResponseSchema | NodeApiErrorSchema:
    p_url = __get_parent_panel_url()
    if not p_url:
        logger.error("Parent url is empty")
        return NodeApiErrorSchema(msg="Parent url is empty")
    # The parent may wait up to usage.USAGE_LOCK_WAIT for its usage update: wait longer than that, and never resend on a
    # timeout (an older parent, without report ids, would count it twice). A failed report is sent again unchanged.
    client = NodeApiClient(p_url, timeout=usage.USAGE_LOCK_WAIT + 30, retry_on_timeout=False)
    res = client.put("/api/v2/parent/usage/", payload, UsageResponseSchema)
    return res


def sync_users_usage_with_parent(usages: list[UsageData]) -> bool:
    # Called holding usage.USAGE_LOCK. A report is one batch with an id, kept in the database and sent again unchanged until
    # the parent answers: it may have applied it already and only its answer got lost, so a changed or merged report
    # would be counted twice. New usage waits (UnsyncedUsage) for the next report.
    batch_id, to_send = UsageBatchItem.take(usages)
    last_sync = hconfig(ConfigEnum.last_users_sync)
    payload = UsageInputOutputSchema(
        usages=to_send,
        request_time=datetime.now(),
        last_users_sync=last_sync,
        batch_id=batch_id,
    )

    res = _send_to_parent(payload)
    if isinstance(res, NodeApiErrorSchema):
        logger.error(f"Error while syncing users usage with parent: {res.msg}")
        sync_status.record(SyncKind.usage, SyncSource.usage_report, len(to_send), ok=False, items=to_send, error=without_secret_path(str(res.msg)))
        # Counted here too, so the node enforces its users' limits while the parent is away (the parent's answer
        # replaces these numbers). This runs inside update_local_usage's lock: taking it again would do nothing.
        try:
            usage._add_users_usage_new_impl(usages, 0)
        except Exception:
            logger.exception("usage could not be counted on this node; it is kept for the parent")
        return False

    UsageBatchItem.answered(batch_id)
    active_before = _active_user_uuids()
    for u in res.users:
        data = u.model_dump()
        User.add_or_update(commit=False, **data)
    db.session.commit()
    _apply_users_if_changed(active_before)

    sync_time = hutils.convert.time_to_json(res.response_time)
    set_hconfig(ConfigEnum.last_users_sync, sync_time, commit=True)
    sync_status.record(SyncKind.usage, SyncSource.usage_report, len(to_send), items=to_send, users_back=len(res.users))
    logger.success(f"Successfully synced users usage with parent: {len(res.users)} users at {sync_time}")
    return True


# region notify parent about local config changes

_NOTIFY_PARENT_DELAY_SECONDS = 3.0
_notify_parent_lock = threading.Lock()
_notify_parent_timer: threading.Timer | None = None


def _notify_parent_now(app) -> None:
    global _notify_parent_timer
    with _notify_parent_lock:
        _notify_parent_timer = None
    with app.app_context():
        try:
            from . import shared

            if not shared.is_child() or not __get_parent_panel_url():
                return
            # The parent drops its cached copy of this node's configs on every sync.
            sync_with_parent(pull_users=False)
        except Exception:
            logger.exception("Error while notifying parent about config changes")


def schedule_notify_parent_config_changed() -> None:
    """Ask the parent (in the background) to refresh this node's configs.

    Safe to call from SQLAlchemy commit hooks: it emits no SQL here, and calls
    made within a few seconds of each other collapse into one sync.
    """
    global _notify_parent_timer
    from flask import current_app, has_app_context

    if not has_app_context():
        return
    app = current_app._get_current_object()  # type: ignore[attr-defined]
    with _notify_parent_lock:
        if _notify_parent_timer is not None:
            _notify_parent_timer.cancel()
        _notify_parent_timer = threading.Timer(_NOTIFY_PARENT_DELAY_SECONDS, _notify_parent_now, args=(app,))
        _notify_parent_timer.daemon = True
        _notify_parent_timer.start()


# endregion

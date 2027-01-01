import json
import threading
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from flask import has_request_context
from flask_babel import lazy_gettext as _
from loguru import logger
from pydantic import BaseModel

from hiddifypanel import g, hutils
from hiddifypanel.cache import cache
from hiddifypanel.database import db
from hiddifypanel.models import Child, ChildMode, ConfigEnum, Domain, hconfig
from hiddifypanel.panel.commercial.restapi.v2.child.schema import RegisterWithParentInputSchema
from hiddifypanel.panel.commercial.restapi.v2.parent.schema import PanelHostSchema

from . import async_job, endpoints, steplog
from .api_client import NodeApiClient, NodeApiErrorSchema
from .usage_report import forget_usage_report

if TYPE_CHECKING:
    from .sync_report import NodeSyncReport


def get_child_base_url(child: Child) -> str:
    return child.node_base_url


def request_childs_to_sync():
    # Only remote nodes can be asked (virtual ones live in this panel and have no address).
    for c in Child.query.filter(Child.id != 0, Child.mode == ChildMode.remote).all():
        from .ws_server import is_connected

        if is_connected(c.unique_id):
            continue  # it gets the changes over its WebSocket
        if not request_child_to_sync(c):
            logger.error(f"{c.name}: {_('parent.sync-req-failed')}")
            if has_request_context():
                hutils.flask.flash(f"{c.name}: " + _("parent.sync-req-failed"), "danger")  # just for debug


def notify_childs_users_changed() -> None:
    """After an admin creates/changes/deletes users or admins, ask every node to pull them (in the background)."""
    from . import shared

    if not shared.is_parent():
        return
    if has_request_context():
        shared.run_node_op_in_bg(request_childs_to_sync)
        return
    from flask import current_app, has_app_context

    if not has_app_context():
        return
    app = current_app._get_current_object()  # type: ignore[attr-defined]

    def _run() -> None:
        with app.app_context():
            request_childs_to_sync()

    threading.Thread(target=_run, daemon=True).start()


def request_child_to_sync(child: Child) -> bool:
    """Requests to a child to sync itself with the current panel"""
    base_url = get_child_base_url(child)
    if not base_url:
        logger.error(f"Child {child.name} has no node_base_url")
        return False

    path = "/api/v2/child/sync-parent/"
    # No retries: the node answers at once and syncs in the background; a retry would only
    # start another full sync there.
    # fail_fast: asked after every change of a user; a node that is gone must not hold a thread each time.
    res = NodeApiClient(base_url, max_retry=1, fail_fast=True).post(path, payload=None, output=dict)
    if isinstance(res, NodeApiErrorSchema):
        logger.error(f"Error while requesting child {child.name} to sync: {res.msg}")
        return False
    if res["msg"] == "ok":
        logger.success(f"Successfully requested child {child.name} to sync")
        child.mark_parent_to_node(commit=True)
        cache.invalidate_all_cached_functions()
        return True

    logger.error(f"Request to child {child.name} to sync failed")
    return False


def _panel_base_url_for_nodes() -> str:
    """``https://<host>/<admin proxy path>/`` a node can call back.

    Prefer the host the admin is using when it is one of our domains (it has a
    certificate); otherwise the first main domain.
    """
    from flask import has_request_context, request

    # A direct domain first, then a relay one, then a CDN one (the node tries the others when this one is down).
    host = endpoints.best_own_host() or ""
    if not host:
        host = request.host if has_request_context() else ""
        domains = Domain.get_domains()
        known = {endpoints.host_key(d.domain) for d in domains}
        if not host or endpoints.host_key(host) not in known:
            host = domains[0].domain if domains else host
    return f"https://{endpoints.url_host(host)}/{hconfig(ConfigEnum.proxy_path_admin)}/"


class _NodeName(BaseModel):
    name: str


class NodeRegisterError(Exception):
    """``code`` is stable for the UI to translate; ``detail`` is the technical reason.

    ``side`` says where it went wrong: ``parent`` (this panel), ``node`` (the panel being added) or ``between`` (the
    connection between them). ``reg`` is the registration id of the log lines on both sides.
    """

    def __init__(self, code: str, detail: str = "", side: str = "", reg: str = ""):
        from .shared import without_secret_path

        detail = without_secret_path(detail)
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail
        self.side = side
        self.reg = reg


def _node_said(res: NodeApiErrorSchema) -> dict[str, object]:
    """The structured failure a node of this version sends (``detail`` of its 400 answer); empty for anything else."""
    _, _, body = res.msg.partition(" | body=")
    try:
        said = json.loads(body) if body else None
    except ValueError:
        return {}
    detail = said.get("detail") if isinstance(said, dict) else None
    return detail if isinstance(detail, dict) and detail.get("where") == "node" else {}


def _node_message(res: NodeApiErrorSchema) -> str:
    """What the node said, without the "HTTP 500 | body=" wrapper and the JSON around its message."""
    head, _, body = res.msg.partition(" | body=")
    try:
        said = json.loads(body) if body else None
    except ValueError:
        said = None
    text = str((said.get("message") or said.get("msg") or "") if isinstance(said, dict) else "") or body or head
    return " ".join(text.split())[:300]


def _classify_node_error(res: NodeApiErrorSchema, node_host: str, reg: str) -> NodeRegisterError:
    """Which side failed, doing what, and why, from what came back when this panel asked the node to register."""
    said = _node_said(res)
    if said:  # the node answered and told what went wrong on its side
        kind = str(said.get("kind") or "other")
        host = str(said.get("parent_host") or "")
        detail = f"node {node_host}: {said.get('step')}{f' ({host})' if host else ''}: {said.get('reason')}"
        # the node could not talk to *this* panel: the fault is on the way to us or here
        side = "parent" if kind in ("parent_timeout", "parent_rejected", "parent_bad_answer") else ("between" if kind == "parent_connection" else "node")
        return NodeRegisterError(f"node_{kind}", detail, side, reg)
    if res.reason == "ReadTimeout":
        return NodeRegisterError("node_timeout", f"no answer from {node_host} within {NODE_REGISTER_TIMEOUT}s", "node", reg)
    if res.code == 0:
        return NodeRegisterError("node_connection", f"{res.reason or 'connection error'} to {node_host}: {res.msg}", "between", reg)
    if res.code in (401, 403):
        return NodeRegisterError("node_auth", f"{node_host} answered HTTP {res.code}", "node", reg)
    if res.code in (404, 405):
        return NodeRegisterError("node_old", f"{node_host} answered HTTP {res.code}: it does not know this call", "node", reg)
    if 500 <= res.code < 600:  # the node broke while registering: not a refusal, its log says why
        return NodeRegisterError("node_error", f"{node_host} answered HTTP {res.code}: {_node_message(res)}", "node", reg)
    return NodeRegisterError("rejected", f"{node_host} answered HTTP {res.code}: {res.msg[:300]}", "node", reg)


#: The node registers with us while we wait (it is a job on the node: short requests; this is how long we wait for it, the node itself
#: waits up to child.REGISTER_TIMEOUT for our side). Registering again is harmless, so a dropped connection is retried; a timeout is not
#: (the first call may still be running).
NODE_REGISTER_TIMEOUT = 900


def _ask_node_to_register(base_url: str, node_apikey: str, payload: RegisterWithParentInputSchema, headers: dict[str, str]) -> NodeApiErrorSchema | None:
    """Ask the node to register with this panel: as a job (the node says 202 and a job id; short requests, nothing between the panels
    cuts them), or at once from a node that is too old to know jobs. ``None`` when it worked."""
    starter = NodeApiClient(base_url, node_apikey, max_retry=3, timeout=NODE_REGISTER_TIMEOUT, retry_on_timeout=False, extra_headers=headers)
    started = starter.post("/api/v2/child/register-parent/", payload, dict)
    if isinstance(started, NodeApiErrorSchema):
        return started
    job = started.get("job")
    if not isinstance(job, str):  # the old, one-request answer: it is done
        return None
    poller = NodeApiClient(base_url, node_apikey, max_retry=3, timeout=30, extra_headers=headers)
    state = async_job.wait(poller, f"/api/v2/child/register-parent-job/{job}/", NODE_REGISTER_TIMEOUT)
    if isinstance(state, NodeApiErrorSchema):
        return state
    return async_job.failed_as_error(state) if state["state"] == "failed" else None


def register_node(node_admin_link: str, name: str = "") -> Child | None:
    """Add a panel as a node of this panel, given the node's full admin link.

    The node is asked to register itself here (``/api/v2/child/register-parent/``),
    which runs the normal node→parent registration. Raises ``NodeRegisterError``.
    """
    reg = steplog.new_id()  # the same id is in the node's log lines: they tell one registration
    link = (node_admin_link or "").strip()
    if link and not link.endswith("/"):
        link += "/"
    base_url, node_apikey = hutils.flask.extract_parent_info_from_url(link)
    if not base_url or not node_apikey:
        logger.warning(f"[register {reg} parent] the link is not an admin link")
        raise NodeRegisterError("invalid_link", side="parent", reg=reg)
    node_host = steplog.host_of(base_url)

    parent_base = _panel_base_url_for_nodes()
    if base_url.rstrip("/").lower() == parent_base.rstrip("/").lower():
        raise NodeRegisterError("self", side="parent", reg=reg)

    with steplog.step(reg, "parent", "check that the node is reachable", node=node_host):
        active, error = hutils.node.is_panel_active(base_url, node_apikey)
    if not active:
        logger.error(f"[register {reg} parent] node {node_host} is not reachable: {error}")
        raise NodeRegisterError("unreachable", f"{node_host}: {error}", "between", reg)

    before = {c.id for c in Child.query.filter(Child.mode == ChildMode.remote).all()}
    started = datetime.now() - timedelta(seconds=5)
    payload = RegisterWithParentInputSchema(
        parent_panel=parent_base,
        name=(name or "").strip() or base_url.split("://", 1)[-1].split("/", 1)[0],
        apikey=str(g.account.uuid),
        parent_hosts=[PanelHostSchema(domain=h.domain, mode=h.mode) for h in endpoints.own_hosts()],
    )
    # The node calls back while we wait (see NODE_REGISTER_TIMEOUT). Registering twice is harmless: a node of this parent just registers again.
    headers = {steplog.REG_HEADER: reg, async_job.ASYNC_HEADER: "1"}
    with steplog.step(reg, "parent", "ask the node to register with this panel", node=node_host, timeout=NODE_REGISTER_TIMEOUT):
        res = _ask_node_to_register(base_url, node_apikey, payload, headers)
    if isinstance(res, NodeApiErrorSchema):
        error = _classify_node_error(res, node_host, reg)
        logger.error(f"[register {reg} parent] the node did not register: {error.code} on the {error.side} side: {error.detail}")
        raise error

    db.session.expire_all()
    remotes = Child.query.filter(Child.mode == ChildMode.remote).order_by(Child.id.desc()).all()
    # The node's row: a new one, the one the node's registration just touched or the one at the node's address (it was a
    # node of this panel already). Not one with
    # just the same name: a node of the old servers restored from a backup may have it, while the node registered with
    # another panel (one its parent address leads to).
    host = node_host.lower()
    child = (
        next((c for c in remotes if c.id not in before), None)
        or next((c for c in remotes if c.last_node_to_parent_time and c.last_node_to_parent_time >= started), None)
        or next((c for c in remotes if steplog.host_of(c.node_base_url or "").lower() == host), None)
    )
    if child is None:
        logger.error(f"[register {reg} parent] node {node_host} answered, but did not register with this panel")
        raise NodeRegisterError("registered_elsewhere", f"{node_host}: no node row here after it registered with {parent_base}", "between", reg)
    cache.invalidate_all_cached_functions()
    logger.success(f"[register {reg} parent] node {payload.name} ({node_host}) registered")
    return child


def node_sync_report(child: Child) -> "NodeSyncReport | tuple[str, str]":
    """The node's own sync report (``sync_report.build`` there), or why it could not be read: ``contact_error``'s (code, detail)."""
    from .shared import contact_error
    from .sync_report import NodeSyncReport

    base_url = (child.node_base_url or "").strip()
    if not base_url:
        return contact_error("no_url")
    res = NodeApiClient(base_url, max_retry=1).get("/api/v2/child/sync-status/", NodeSyncReport)
    if isinstance(res, NodeApiErrorSchema):
        return contact_error(res)
    return res


def rename_node(child: Child, name: str) -> bool:
    """Rename a node here and on the node itself. Returns whether the node took the new name.

    The name is saved here even when the node cannot be reached (or is too old to
    know the call); it then shows again the next time the node registers.
    """
    child.name = name
    db.session.commit()
    base_url = (child.node_base_url or "").strip()
    if not base_url:
        return False
    res = NodeApiClient(base_url, max_retry=1).post("/api/v2/child/node-name/", _NodeName(name=name), dict)
    if isinstance(res, NodeApiErrorSchema):
        logger.warning(f"Node {child.id} renamed here but not on the node: {res.msg}")
        return False
    return True


def remove_node(child: Child) -> bool:
    """Remove a node: tell it to forget this parent, then delete it (and its domains) here.

    Returns whether the node confirmed; it is removed here either way (it may be offline).
    """
    unlinked = False
    base_url = (child.node_base_url or "").strip()
    # A node reinstalled with another id and added again has two rows at one address: removing the old one must not tell
    # the node (it is the same panel) to leave.
    twin = Child.query.filter(Child.id != child.id, Child.mode == ChildMode.remote, Child.node_base_url == child.node_base_url).first() if base_url else None
    if base_url and child.mode == ChildMode.remote and twin is None:
        res = NodeApiClient(base_url, max_retry=1, timeout=15).post("/api/v2/child/unregister-parent/", None, dict)
        unlinked = not isinstance(res, NodeApiErrorSchema)
        if not unlinked:
            logger.warning(f"Node {child.name} did not confirm leaving this parent: {res.msg}")
    node_id, unique_id = child.id, child.unique_id
    delete_child_rows(child)
    db.session.commit()
    endpoints.forget_node_hosts(unique_id)
    forget_usage_report(node_id)
    cache.invalidate_all_cached_functions()
    return unlinked


def delete_child_rows(child: Child) -> None:
    """Delete another panel's row here with everything that refers to it (not committed)."""
    from hiddifypanel.models import AppliedUsageBatch, CustomProxy, Domain, ProxyBaseConfig, ProxyTemplate, ServerIp, UserDetail

    # The node's domains (and their links) go with it; deleted one by one for the before_delete hook.
    for domain in Domain.query.filter(Domain.child_id == child.id).all():
        db.session.delete(domain)

    # Rows that reference the node without a cascade on the relationship.
    for model in (CustomProxy, ProxyTemplate, ProxyBaseConfig, ServerIp, UserDetail, AppliedUsageBatch):
        model.query.filter(model.child_id == child.id).delete(synchronize_session=False)
    db.session.delete(child)


def is_child_domain_active(child: Child, domain: Domain) -> bool:
    """Checks whether a child's domain is responsive"""
    if not domain.need_valid_ssl:
        return False
    child_admin_proxy_path = hconfig(ConfigEnum.proxy_path_admin, child.id)
    if not child_admin_proxy_path:
        return False

    # is_panel_active expects a full panel base URL and returns (ok, msg); a bare domain
    # raises MissingSchema, and returning the tuple was always truthy (#5596 follow-up).
    base_url = endpoints.base_url(domain.domain, child_admin_proxy_path)
    try:
        ok, _msg = hutils.node.is_panel_active(base_url)
    except Exception:
        return False
    return bool(ok)


def get_child_active_domains(child: Child) -> list[Domain]:
    actives = []
    for d in child.domains:  # type: ignore
        if is_child_domain_active(child, d):
            actives.append(d)
    return actives


def is_child_active(child: Child) -> bool:
    for d in child.domains:  # type: ignore
        if is_child_domain_active(child, d):
            return True
    return False

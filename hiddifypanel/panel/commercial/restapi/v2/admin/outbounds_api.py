"""Outbound manager API (super admins): where server traffic leaves (WARP, direct, block, SOCKS, Tor, Psiphon, and the admin's own
hiddify-core outbound / endpoint and xray outbound JSON).

Outbounds are rules in order; the last enabled one is the default (everything else goes there).
"""

from __future__ import annotations

import datetime
from typing import Any

from apiflask import abort
from flask import request
from flask.views import MethodView

from hiddifypanel import admin_capabilities as caps
from hiddifypanel import g
from hiddifypanel.auth import login_required
from hiddifypanel.database import db
from hiddifypanel.models import AdminUser, ConfigEnum, hconfig
from hiddifypanel.models.child import Child
from hiddifypanel.models.config_enum import ApplyMode
from hiddifypanel.models.outbound import BUILTIN_MODES, CONFIGURABLE_ENDPOINT_MODES, CUSTOM_CONFIG_MODES, ENDPOINT_MODES, LIST_FIELDS, MULTI_MODES, Outbound, OutboundMode
from hiddifypanel.models.role import Role
from hiddifypanel.proxy_v3 import outbound_custom as custom_config
from hiddifypanel.proxy_v3 import outbounds as ob

#: Tor / Psiphon / SOCKS / WARP changes rewrite hiddify-core and xray server routing — same as Domains.
APPLY = ApplyMode.apply_config.value
OUTBOUND_ROLES = {Role.super_admin, Role.admin, Role.agent}


class _RequireModifyOutbounds:
    """Outbounds page: any admin role may open the API, but only with ``modify_outbounds``."""

    def dispatch_request(self, *args, **kwargs):
        caps.require(caps.MODIFY_OUTBOUNDS)
        return super().dispatch_request(*args, **kwargs)


def _parent_only() -> None:
    """Outbounds are defined on the parent panel and copied to its nodes."""
    from hiddifypanel import hutils

    if hutils.node.is_child():
        abort(403, "Outbounds are managed by the parent panel")


def _changed() -> None:
    """Commit is done: refresh the user configs and ask the nodes to take the new outbounds.

    Server routing (Tor/Psiphon/WARP) still needs Apply Configs — responses include ``restart_mode``.
    """
    from hiddifypanel import hutils

    hutils.node.parent.notify_childs_users_changed()
    hutils.apply_users.quick_apply_users()


def _mutated(child_id: int, **extra: Any) -> dict[str, Any]:
    """List payload plus ``restart_mode`` so the admin UI shows Apply Configs."""
    return {"restart_mode": APPLY, **extra, **_list_out(child_id)}


def _child_id() -> int:
    return Child.current().id


def _custom_out(row: Outbound) -> dict[str, Any]:
    """Custom JSON outbounds: the text, the tag the panel gave it (its slug) and the local SOCKS bridge port the other core connects to."""
    if row.mode not in CUSTOM_CONFIG_MODES:
        return {}
    return {"config": row.config or "", "tag": custom_config.custom_tag(row), "bridge_port": custom_config.bridge_port(row.id), "runs_in": "xray" if row.mode == OutboundMode.xray_outbound else "hiddify-core"}


def _row_out(row: Outbound, default: Outbound | None) -> dict[str, Any]:
    builtin = row.builtin_lists or {}
    endpoint = ob.default_endpoint(row.mode)
    configurable = row.mode in CONFIGURABLE_ENDPOINT_MODES
    is_default = row is default
    return {
        "id": row.id,
        "slug": row.slug,
        "name": row.name,
        "mode": str(row.mode),
        "position": row.position,
        "enabled": bool(row.enabled),
        "is_default": is_default,
        "has_rules": ob.has_rules(row),
        # Routes something: the default, or an enabled outbound with sites / geosites / rule-sets.
        "active": bool(row.enabled) and (is_default or ob.has_rules(row)),
        "domestic": bool(row.domestic),
        "sites": list(row.sites or []),
        "geosites": list(row.geosites or []),
        "rule_sets": list(row.rule_sets or []),
        # SOCKS: the admin's endpoint. Tor / Psiphon: the fixed local port (read only).
        "host": (row.host or "") if configurable else str(endpoint.get("host") or ""),
        "port": row.port if configurable else endpoint.get("port"),
        "username": (row.username or "") if configurable else "",
        # The password is never sent back; `has_password` tells whether one is set.
        "has_password": bool(row.password) and configurable,
        **_custom_out(row),
        "is_builtin": bool(row.is_builtin),
        "lists_override": bool(row.lists_override),
        "builtin_lists": {field: list(builtin.get(field) or []) for field in LIST_FIELDS} | {"domestic": bool(builtin.get("domestic"))},
    }


def _list_out(child_id: int) -> dict[str, Any]:
    rows = ob.ordered_rows(child_id)
    default = ob.default_row(rows)
    used_single = {str(r.mode) for r in rows if r.mode not in MULTI_MODES}
    # (only the region: not the whole routing build, which reads every user and domain and may look the server's IPs up
    # on the internet; every list and every change waited for it)
    region = ob.REGION_BY_COUNTRY.get(str(hconfig(ConfigEnum.country, child_id) or ""), "cn")
    domestic = (ob.load_defaults().get("domestic") or {}).get(region) or {}
    from hiddifypanel import hutils

    return {
        # A node only shows the parent's outbounds.
        "managed_by_parent": hutils.node.is_child(),
        "outbounds": [_row_out(r, default) for r in rows],
        "region": region,
        "domestic": {k: list(domestic.get(k) or []) for k in ("sites", "geosites", "rule_sets")},
        "warp_mode": str(hconfig(ConfigEnum.warp_mode, child_id) or "disable"),
        # False until an admin accepts Cloudflare's terms. Routing and the WARP service stay off until then.
        "warp_tos_accepted": ob.warp_terms_accepted(child_id),
        # Modes that can still be added (single-instance ones only once).
        "addable_modes": [str(m) for m in OutboundMode if m not in BUILTIN_MODES and (m in MULTI_MODES or str(m) not in used_single)],
        "endpoints": {str(m): ob.default_endpoint(m) for m in ENDPOINT_MODES},
        # False: Tor outbound is on in the DB but left out of server configs (no `tor` binary).
        "tor_available": ob.tor_available(),
    }


def _note_warp_terms(child_id: int, body: dict[str, Any]) -> None:
    """``accept_warp_tos: true`` records acceptance in this same request, before the enable is checked."""
    if body.get("accept_warp_tos") is True:
        ob.accept_warp_terms(child_id)


def _block_warp_until_terms(child_id: int, row: Outbound, enabling: bool) -> None:
    if enabling and row.mode == OutboundMode.warp and not ob.warp_terms_accepted(child_id):
        abort(400, ob.WARP_TOS_MESSAGE)


def _finalize_or_400(child_id: int, rows: list[Outbound]) -> None:
    try:
        ob.finalize(child_id, rows)
    except ob.OutboundOrderError as e:
        db.session.rollback()
        abort(400, str(e))


def _clean_lists(body: dict[str, Any]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for field in LIST_FIELDS:
        if field not in body:
            continue
        values = ob.clean_list(field, body.get(field) or [])
        bad = ob.invalid_entries(field, values)
        if bad:
            abort(400, f"{field}: invalid entries: {', '.join(bad[:5])}")
        if len(values) > 5000:
            abort(400, f"{field}: too many entries")
        out[field] = values
    return out


def _apply_body(row: Outbound, body: dict[str, Any], *, creating: bool) -> None:
    if creating or "name" in body:
        name = str(body.get("name") or "").strip()[:100]
        if not name:
            abort(400, "Name is required")
        clash = Outbound.query.filter(Outbound.name == name, Outbound.id != (row.id or 0)).first()
        if clash:
            abort(400, "Another outbound has this name")
        row.name = name

    # The admin's own JSON: it must pass the checks (and the real core) or nothing is stored.
    if row.mode in CUSTOM_CONFIG_MODES and (creating or "config" in body):
        try:
            cfg = custom_config.validate(row.mode, body.get("config"))
        except custom_config.CustomOutboundError as e:
            abort(400, str(e))
        row.config = custom_config.normalized(cfg)

    if "enabled" in body:
        row.enabled = bool(body.get("enabled"))

    lists = _clean_lists(body)
    touched_lists = bool(lists) or "domestic" in body
    for field, values in lists.items():
        setattr(row, field, values)
    if "domestic" in body:
        row.domestic = bool(body.get("domestic"))
    if row.is_builtin and touched_lists and not creating:
        # Edited by the admin: upgrades keep these lists (unless they match the defaults file again).
        row.lists_override = ob.current_lists(row) != (row.builtin_lists or {})

    # Only SOCKS has an editable endpoint; Tor and Psiphon use their local port from the defaults file.
    if row.mode in CONFIGURABLE_ENDPOINT_MODES:
        endpoint = ob.default_endpoint(row.mode)
        if creating or "host" in body:
            row.host = str(body.get("host") or endpoint.get("host") or "").strip()[:255]
        if creating or "port" in body:
            raw = body.get("port") if body.get("port") not in (None, "") else endpoint.get("port")
            try:
                row.port = int(raw)
            except (TypeError, ValueError):
                abort(400, "Port must be a number")
        if not row.host:
            abort(400, "Host is required")
        if not row.port or not 1 <= int(row.port) <= 65535:
            abort(400, "Port must be between 1 and 65535")
        if "username" in body:
            row.username = str(body.get("username") or "").strip()[:255]
        # An empty or missing password keeps the current one; `clear_password` removes it.
        if body.get("password"):
            row.password = str(body["password"])[:255]
        if body.get("clear_password"):
            row.password = ""


class OutboundsApi(_RequireModifyOutbounds, MethodView):
    decorators = [login_required(OUTBOUND_ROLES)]

    def get(self):
        """Outbounds: list in rule order (the last enabled one is the default)"""
        child_id = _child_id()
        ob.sync_builtin_outbounds(child_id)
        return _list_out(child_id)

    def post(self):
        """Outbounds: add a SOCKS, Tor or Psiphon outbound (placed just before the default)"""
        _parent_only()
        child_id = _child_id()
        body = request.get_json(silent=True) or {}
        try:
            mode = OutboundMode(str(body.get("mode") or ""))
        except ValueError:
            abort(400, "Unknown outbound mode")
        if mode in BUILTIN_MODES:
            abort(400, "WARP, Direct and Block exist already")
        if mode not in MULTI_MODES and Outbound.query.filter(Outbound.mode == mode).first():
            abort(400, f"There can be only one {mode} outbound")
        row = Outbound(mode=mode, is_builtin=False, enabled=True)
        _apply_body(row, body, creating=True)
        row.slug = Outbound.make_slug(row.name, mode)
        db.session.add(row)
        db.session.flush()
        rows = ob.move_before_default(ob.ordered_rows(child_id), row)
        _finalize_or_400(child_id, rows)
        db.session.commit()
        _changed()
        return _mutated(child_id, created_id=row.id)


def _get_row(outbound_id: int) -> Outbound:
    row = Outbound.query.filter(Outbound.id == outbound_id).first()
    return row or abort(404, "Outbound not found")


class OutboundApi(_RequireModifyOutbounds, MethodView):
    decorators = [login_required(OUTBOUND_ROLES)]

    def patch(self, outbound_id: int):
        """Outbounds: update one"""
        _parent_only()
        child_id = _child_id()
        row = _get_row(outbound_id)
        body = request.get_json(silent=True) or {}
        _note_warp_terms(child_id, body)
        turning_on = row.mode == OutboundMode.warp and body.get("enabled") is True and not row.enabled
        _block_warp_until_terms(child_id, row, turning_on)
        _apply_body(row, body, creating=False)
        _finalize_or_400(child_id, ob.ordered_rows(child_id))
        db.session.commit()
        _changed()
        return _mutated(child_id)

    def delete(self, outbound_id: int):
        """Outbounds: delete a SOCKS, Tor or Psiphon outbound"""
        _parent_only()
        row = _get_row(outbound_id)
        if row.is_builtin or row.mode in BUILTIN_MODES:
            abort(400, "WARP, Direct and Block can not be deleted")
        child_id = _child_id()
        # Admins whose default it was go back to automatic.
        # A bulk update skips the ORM hooks: last_modified_time is set here, so the nodes get these admins again.
        AdminUser.query.filter(AdminUser.default_outbound_id == row.id).update({"default_outbound_id": None, "last_modified_time": datetime.datetime.now()})
        db.session.delete(row)
        db.session.flush()
        _finalize_or_400(child_id, ob.ordered_rows(child_id))
        db.session.commit()
        _changed()
        return _mutated(child_id)


class OutboundOrderApi(_RequireModifyOutbounds, MethodView):
    decorators = [login_required(OUTBOUND_ROLES)]

    def put(self):
        """Outbounds: set the order (ids, first checked first; the last enabled one is the default)"""
        _parent_only()
        child_id = _child_id()
        ids = (request.get_json(silent=True) or {}).get("ids")
        rows = ob.ordered_rows(child_id)
        by_id = {r.id: r for r in rows}
        if not isinstance(ids, list) or sorted(ids) != sorted(by_id):
            abort(400, "The order must list every outbound once")
        ordered = [by_id[i] for i in ids]
        ob.renumber(ordered)
        _finalize_or_400(child_id, ordered)
        db.session.commit()
        _changed()
        return _mutated(child_id)


class OutboundDefaultApi(_RequireModifyOutbounds, MethodView):
    decorators = [login_required(OUTBOUND_ROLES)]

    def post(self, outbound_id: int):
        """Outbounds: make one the default (turns it on and moves it to the end)"""
        _parent_only()
        child_id = _child_id()
        row = _get_row(outbound_id)
        if row.mode == OutboundMode.block:
            abort(400, "Block can not be the default: it would block everything")
        body = request.get_json(silent=True) or {}
        _note_warp_terms(child_id, body)
        _block_warp_until_terms(child_id, row, row.mode == OutboundMode.warp)
        row.enabled = True
        _finalize_or_400(child_id, ob.move_to_end(ob.ordered_rows(child_id), row))
        db.session.commit()
        _changed()
        return _mutated(child_id)


class OutboundWarpTermsApi(_RequireModifyOutbounds, MethodView):
    decorators = [login_required(OUTBOUND_ROLES)]

    def post(self):
        """Outbounds: record that an admin accepted Cloudflare's WARP terms. Only ``{"accepted": true}`` is stored.

        Also on a node, by its super admin (as its Settings): a node's admin can turn its WARP on there.
        """
        from hiddifypanel import hutils

        if hutils.node.is_child() and g.account.role != Role.super_admin:
            abort(403, "Only the super admin accepts WARP's terms on a node")
        child_id = _child_id()
        body = request.get_json(silent=True) or {}
        if body.get("accepted") is not True:
            abort(400, ob.WARP_TOS_MESSAGE)
        ob.accept_warp_terms(child_id)
        db.session.commit()
        _changed()
        return _mutated(child_id)


class OutboundResetApi(_RequireModifyOutbounds, MethodView):
    decorators = [login_required(OUTBOUND_ROLES)]

    def post(self, outbound_id: int):
        """Outbounds: put a built-in outbound's lists back to the defaults file (upgrades update them again)"""
        _parent_only()
        child_id = _child_id()
        row = _get_row(outbound_id)
        if not row.is_builtin:
            abort(400, "Only built-in outbounds have default lists")
        ob.reset_builtin_lists(row)
        db.session.commit()
        _changed()
        return _mutated(child_id)

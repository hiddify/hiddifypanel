"""Panel settings for Admin V2, described from (and saved through) the classic settings form.

The WTForms form in ``panel/settings_form.py`` stays the single source of
truth for which settings exist, their widgets, choices and validators; this API
only translates it to JSON and back.
"""

from __future__ import annotations

import functools
from typing import Any

import wtforms as wtf
from apiflask import abort
from bleach import clean as bleach_clean
from flask import request
from flask.views import MethodView
from flask_babel import gettext as _
from werkzeug.datastructures import MultiDict

from hiddifypanel.auth import login_required
from hiddifypanel.models import ConfigEnum, Role, hconfig, set_hconfig
from hiddifypanel.models.config_enum import ApplyMode, ConfigCategory, config_enum_members, is_protocol_switch

# Shown by default; everything else is "advanced" and only shown on request (search always finds it).
ESSENTIAL_KEYS = frozenset(
    {
        ConfigEnum.admin_lang,
        ConfigEnum.lang,
        ConfigEnum.node_name,
        ConfigEnum.parent_panel,
        ConfigEnum.branding_title,
        ConfigEnum.branding_site,
        ConfigEnum.country,
        ConfigEnum.auto_update,
        ConfigEnum.firewall,
        ConfigEnum.block_iran_sites,
        ConfigEnum.decoy_domain,
        ConfigEnum.telegram_bot_token,
        ConfigEnum.warp_mode,
        ConfigEnum.package_mode,
    }
)

_HTML_TAGS = frozenset({"a", "br", "strong", "b", "em", "i", "code", "p", "ul", "ol", "li", "span"})
_HTML_ATTRS = {"a": ["href", "target", "rel"]}
_APPLY_RANK = {ApplyMode.nothing: 0, ApplyMode.apply_config: 1, ApplyMode.reinstall: 2}
#: Edited inside another field's editor (the support box's HTML editor), not as rows of their own.
COMPANION_OF = {
    ConfigEnum.branding_support_title: ConfigEnum.branding_freetext,
    ConfigEnum.branding_support_title_show: ConfigEnum.branding_freetext,
    ConfigEnum.branding_support_more: ConfigEnum.branding_freetext,
    ConfigEnum.branding_support_more_show: ConfigEnum.branding_freetext,
    ConfigEnum.branding_freetext_full: ConfigEnum.branding_freetext,
}
_SKIP_FIELDS = frozenset({"description_for_fieldset", "csrf_token", "submit"})


def _html(text: Any) -> str:
    return bleach_clean(str(text or ""), tags=_HTML_TAGS, attributes=_HTML_ATTRS, strip=True)


def _apply_mode(key: ConfigEnum) -> ApplyMode:
    mode = key.apply_mode
    return mode if isinstance(mode, ApplyMode) else ApplyMode(mode)


def _field_type(field: wtf.Field) -> str:
    from hiddifypanel.panel.custom_widgets import CKTextAreaField

    if isinstance(field, wtf.BooleanField):
        return "bool"
    if isinstance(field, wtf.SelectField):
        return "select"
    if isinstance(field, CKTextAreaField):
        return "html"
    if isinstance(field, wtf.TextAreaField):
        return "textarea"
    return "text"


def _describe_field(field: wtf.Field) -> dict[str, Any]:
    key = ConfigEnum[field.short_name]
    kind = _field_type(field)
    render_kw = field.render_kw or {}
    row: dict[str, Any] = {
        "key": field.short_name,
        "label": str(field.label.text),
        "description": _html(field.description),
        "type": kind,
        "value": bool(field.data) if kind == "bool" else ("" if field.data is None else str(field.data)),
        "apply_mode": _apply_mode(key).value,
        "essential": key in ESSENTIAL_KEYS,
        "protocol_switch": kind == "bool" and is_protocol_switch(key),
        "required": "required" in render_kw,
    }
    if kind == "select":
        row["choices"] = [{"value": str(value), "label": str(label)} for value, label in field.choices]
    if pattern := render_kw.get("pattern"):
        row["pattern"] = pattern
        row["pattern_message"] = str(render_kw.get("title") or "")
    if maxlength := render_kw.get("maxlength"):
        row["maxlength"] = int(maxlength)
    if owner := COMPANION_OF.get(key):
        row["companion_of"] = str(owner)
    return row


def describe_settings(form) -> list[dict[str, Any]]:
    categories = []
    for cat_field in form:
        if not isinstance(cat_field, wtf.FormField):
            continue
        cat = cat_field.short_name
        fields = [_describe_field(f) for f in cat_field.form if f.short_name not in _SKIP_FIELDS]
        if not fields:
            continue
        categories.append(
            {
                "id": cat,
                "label": _(f"config.{cat}.label"),
                "description": _html(_(f"config.{cat}.description")),
                "fields": fields,
            }
        )
    return categories


def _formdata(current_form, values: dict[str, Any]) -> MultiDict:
    """Every field (current value unless overridden), named like the HTML form posts them."""
    data = MultiDict()
    for cat_field in current_form:
        if not isinstance(cat_field, wtf.FormField):
            continue
        for field in cat_field.form:
            if field.short_name in _SKIP_FIELDS:
                continue
            value = values[field.short_name] if field.short_name in values else field.data
            name = f"{cat_field.short_name}-{field.short_name}"
            if isinstance(field, wtf.BooleanField):
                if value:
                    data.add(name, "y")
            else:
                data.add(name, "" if value is None else str(value))
    return data


def _restart_mode(old_configs: dict) -> str:
    """Which apply the changed settings need (nothing, apply configs or reinstall), without running anything."""
    if old_configs.get(ConfigEnum.package_mode) != hconfig(ConfigEnum.package_mode):
        return "update"
    mode = ApplyMode.nothing
    for key, old in old_configs.items():
        key_mode = _apply_mode(key)
        if key_mode == ApplyMode.nothing or old == hconfig(key):
            continue
        if _APPLY_RANK[key_mode] > _APPLY_RANK[mode]:
            mode = key_mode
    return mode.value


def _field_errors(form) -> dict[str, list[str]]:
    errors: dict[str, list[str]] = {}
    for name, value in form.errors.items():
        if isinstance(value, dict):  # FormField: {field: [msgs]}
            for key, messages in value.items():
                errors.setdefault(key, []).extend(str(m) for m in messages)
        else:
            errors.setdefault(name, []).extend(str(m) for m in value)
    return errors


def _warp_terms_flag() -> dict[str, bool]:
    """Whether an admin has accepted Cloudflare's WARP terms (the field is hidden, so it is not in the form), and on a
    node whether its WARP is its own or follows the parent's (``warp_follows_parent`` is absent on a parent panel)."""
    from hiddifypanel.proxy_v3.outbounds import warp_follows_parent_flag, warp_terms_accepted

    return {"warp_tos_accepted": warp_terms_accepted(), **warp_follows_parent_flag()}


@functools.cache
def _form_settings() -> frozenset[str]:
    """Every setting that is in some panel's settings form: all but the hidden ones. Which of them a panel shows is
    get_config_form's to say (the Telegram Bot page's ones only on a node, the parent's address not on a parent, ...)."""
    return frozenset(c.name for c in config_enum_members() if c.category != ConfigCategory.hidden)


def _not_in_form(values: dict, known: set[str]) -> tuple[list[str], list[str]]:
    """The keys sent that are not in this panel's settings form: settings that are in the form elsewhere or were before (a
    tab opened before one moved to the Telegram Bot page, or before this panel became a node or a parent: skipped, the
    rest is saved and the admin is told to reload), and anything else, hidden settings included (refused, as before)."""
    extra = set(values) - known
    moved = sorted(extra & _form_settings())
    return moved, sorted(extra - set(moved))


def _not_saved_here(moved: list[str]) -> list[str]:
    """The warning for skipped settings, with their labels as the admin saw them."""
    if not moved:
        return []
    return [_("config.not-saved-here", names=", ".join(_(f"config.{k}.label") for k in moved))]


def _saved_body(form, moved: list[str], result, admin_lang: str | None = None, admin_path: str | None = None) -> dict:
    """The answer to a save: ``result`` is save_config_form's, or None when nothing was left to save (only skipped
    settings were sent)."""
    new_admin_path = hconfig(ConfigEnum.proxy_path_admin)
    return {
        "categories": describe_settings(form),
        # False: nothing was saved (the UI shows only the warning, no "saved")
        "saved": result is not None,
        "restart_mode": _restart_mode(result.old_configs) if result else ApplyMode.nothing.value,
        "warnings": [*(result.warnings if result else []), *_not_saved_here(moved)],
        # Settings that were sent but not saved: not in this panel's form (any more)
        "skipped": moved,
        # {"ok", "username", "error"} when the Telegram bot token changed or was sent again, else null.
        "telegram": result.telegram if result else None,
        "changed": sorted(str(k) for k in result.changed_configs) if result else [],
        # The UI language changed: the page must reload to pick it up.
        "reload": result is not None and hconfig(ConfigEnum.admin_lang) != admin_lang,
        # Takes effect after applying configs; the admin UI then lives here.
        "new_admin_path": f"/{new_admin_path}/admin/v2/" if result and new_admin_path != admin_path else None,
        **_warp_terms_flag(),
    }


class SettingsWarpFollowParentApi(MethodView):
    """A node: its WARP follows the parent's again (only WARP; the node's other settings stay)."""

    decorators = [login_required({Role.super_admin})]

    def post(self):
        """Settings: on a node, WARP follows the parent panel's again"""
        from hiddifypanel.panel.settings_form import get_config_form
        from hiddifypanel.proxy_v3.outbounds import follow_parents_warp

        result, refusal = follow_parents_warp()
        if result == "not_node":
            abort(400, _("config.warp-follow-not-node"))
        failures = {
            "unreachable": "config.warp-follow-unreachable",
            "refused": "config.warp-follow-refused",
            "old_parent": "config.warp-follow-old-parent",
            "busy": "config.warp-follow-busy",
            "failed": "config.warp-follow-failed",
        }
        if result in failures:
            # 424 (a dependency failed), not 5xx: a reverse proxy may put its own page over a 5xx answer
            abort(424, _(failures[result], reason=refusal))
        return {
            "categories": describe_settings(get_config_form(formdata=None, meta={"csrf": False})),
            "restart_mode": (ApplyMode.apply_config if result == "changed" else ApplyMode.nothing).value,
            "already": result == "already",
            **_warp_terms_flag(),
        }


class SettingsApi(MethodView):
    decorators = [login_required({Role.super_admin})]

    def get(self):
        """Settings: All panel settings grouped by category"""
        from hiddifypanel.panel.settings_form import get_config_form

        return {"categories": describe_settings(get_config_form(formdata=None, meta={"csrf": False})), **_warp_terms_flag()}

    def put(self):
        """Settings: Save changed settings (`{"values": {key: value}}`)"""
        from hiddifypanel.panel.settings_form import get_config_form, save_config_form

        body = request.get_json(silent=True) or {}
        values = body.get("values")
        if not isinstance(values, dict) or not values:
            return {"errors": ["values is required"], "field_errors": {}}, 400

        current = get_config_form(formdata=None, meta={"csrf": False})
        known = {f.short_name for c in current if isinstance(c, wtf.FormField) for f in c.form}
        moved, unknown = _not_in_form(values, known)
        if unknown:
            return {"errors": [f"Unknown settings: {', '.join(unknown)}"], "field_errors": {}}, 400
        values = {k: v for k, v in values.items() if k not in moved}
        if not values:
            # nothing else to save: the fresh form (the skipped field is gone from the tab) and the warning
            return _saved_body(current, moved, result=None)

        form = get_config_form(formdata=_formdata(current, values), meta={"csrf": False})
        if not form.validate():
            # Only what is being changed can fail the save. The form checks every setting each time, and a value that
            # was already saved (or that the checks of another setting now reject, like two fake domains that share a
            # name) must not block an unrelated change.
            stored = {f.short_name: f.data for c in current if isinstance(c, wtf.FormField) for f in c.form}

            def is_changed(key: str) -> bool:
                old, new = stored.get(key), values[key]
                return bool(old) != bool(new) if isinstance(old, bool) else str("" if old is None else old) != str("" if new is None else new)

            blocking = {key: msgs for key, msgs in _field_errors(form).items() if key in values and is_changed(key)}
            if blocking:
                return {"errors": [_("config.validation-error"), *_not_saved_here(moved)], "field_errors": blocking, "skipped": moved}, 422

        set_hconfig(ConfigEnum.first_setup, False)
        admin_lang = hconfig(ConfigEnum.admin_lang)
        admin_path = hconfig(ConfigEnum.proxy_path_admin)
        if "warp_mode" in values:
            # a node's admin sets its WARP (also to the value a sync already wrote, a form opened before it): the node's
            # own from now on, committed with the setting
            from hiddifypanel.proxy_v3.outbounds import make_warp_nodes_own

            make_warp_nodes_own()
        result = save_config_form(form, report_telegram=ConfigEnum.telegram_bot_token.name in values)
        if result.errors:
            return {"errors": [*result.errors, *_not_saved_here(moved)], "field_errors": {}, "skipped": moved}, 422

        return _saved_body(get_config_form(formdata=None, meta={"csrf": False}), moved, result, admin_lang=admin_lang, admin_path=admin_path)

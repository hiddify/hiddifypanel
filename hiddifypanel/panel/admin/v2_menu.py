"""Sidebar menu and panel notices for Admin V2 shell."""

from __future__ import annotations

from bleach import clean as bleach_clean
from flask_babel import get_locale
from flask_babel import gettext as _

from hiddifypanel import g, hutils
from hiddifypanel.hutils.flask import hurl_for
from hiddifypanel.models import ConfigEnum, Domain, User, hconfig
from hiddifypanel.panel import hiddify


def _item(label: str, url: str, icon: str, *, target: str = "_self", badge: str | None = None) -> dict:
    row: dict = {"label": label, "url": url, "icon": icon, "target": target}
    if badge:
        row["badge"] = badge
    return row


_DONATION_TAGS = frozenset({"a", "br", "ul", "ol", "li", "h5", "h6", "p", "strong", "b", "em", "div", "span"})
_DONATION_ATTRS = {"a": ["href", "target", "rel", "data-copy", "class"], "div": ["class"]}


def _donation_item() -> dict:
    """Opens the donation dialog in the shell (the classic UI shows it as a modal)."""
    html = bleach_clean(str(_("Donation.description")), tags=_DONATION_TAGS, attributes=_DONATION_ATTRS, strip=True)
    return {
        "label": _("Donation.title"),
        "icon": "pi pi-fw pi-heart",
        "action": "donation",
        "dialog_html": html,
        # The wallets are data, not translated text: the dialog shows them where the text has WALLETS_MARK.
        "dialog_wallets": hutils.donation.wallets(),
    }


def _wiki_support_url() -> str:
    """The tutorials and videos of Hiddify Manager on hiddify.com (the old GitHub wiki is no longer kept up to date)."""
    if get_locale() == "fa":
        return "https://hiddify.com/fa/manager/"
    return "https://hiddify.com/manager/"


# The shell shows exactly three groups, in this order. The frontend adds its own
# routes to them by id (useAdminMenu.ts): Dashboard/Node home and Utils to "manager",
# the Proxy Editor to the top of "settings"; it also sets the translated group titles.
MENU_GROUP_IDS = ("manager", "settings", "help")


def _group(group_id: str, label: str, items: list[dict]) -> dict:
    return {"id": group_id, "label": label, "items": items}


def _help_group() -> dict:
    return _group(
        "help",
        _("admin.menu.support"),
        [
            _item(_("admin.menu.support"), _wiki_support_url(), "pi pi-fw pi-question-circle", target="_blank"),
            _item(
                _("Bug"),
                hutils.github_issue.generate_github_issue_link_for_admin_sidebar(),
                "pi pi-fw pi-exclamation-circle",
                target="_blank",
            ),
            _donation_item(),
        ],
    )


def _settings_items(*, node: bool) -> list[dict]:
    from hiddifypanel import admin_capabilities as caps

    items: list[dict] = []
    if caps.has(g.account, caps.MODIFY_DOMAINS):
        items.append({"label": _("admin.menu.domain"), "to": "/domains", "icon": "pi pi-fw pi-link"})
    if g.account.mode == "super_admin":
        items.extend(
            [
                {"label": _("admin.menu.config"), "to": "/settings", "icon": "pi pi-fw pi-cog"},
                {"label": _("Backup"), "to": "/backup", "icon": "pi pi-fw pi-save"},
                {"label": _("admin.actions.title"), "to": "/apply", "icon": "pi pi-fw pi-bolt"},
            ]
        )
    if node:
        # A node only manages its own domains, proxies and server.
        return items
    # Linking the admin's Telegram to the bot. Not for the super admin: admin_v2's menu gives them the Telegram Bot page
    # (the bot's settings, with the same link on it), and two entries of the same name were confusing.
    if g.account.mode != "super_admin" and hconfig(ConfigEnum.telegram_bot_token) and getattr(g, "bot", None):
        items.append(
            _item(
                _("Telegram Bot"),
                # t.me: Admin V2 opens the app first (tg://) and this page when no app takes it (tg:// alone did
                # nothing without the app); a plain browser follows it as is
                f"https://t.me/{g.bot.username}?start=admin_{g.account.uuid}",
                "pi pi-fw pi-telegram",
                target="_blank",
            ),
        )
    if g.account.mode == "super_admin":
        items.append(_item(_("admin.menu.api"), hurl_for("openapi.docs"), "pi pi-fw pi-code"))
        # items.append(_item(_("admin.menu.proxy_stats"), get_proxy_stats_url(), "pi pi-fw pi-chart-bar"))
    return items


def _manager_items() -> list[dict]:
    if hutils.node.is_child():
        # Users, admins and the dashboard are managed on the parent; the node shows its users and admins read-only.
        # The shell adds the node's home page after this.
        parent_url = hutils.node.child.parent_admin_dashboard_url(g.account.uuid)
        items = [_item(_("Parent Panel"), parent_url, "pi pi-fw pi-home")] if parent_url else []
        return [
            *items,
            {"label": _("admin.menu.user"), "to": "/users", "icon": "pi pi-fw pi-users"},
            {"label": _("Admins"), "to": "/admins", "icon": "pi pi-fw pi-sitemap"},
        ]
    if hconfig(ConfigEnum.parent_panel, 0):
        items = [
            _item(_("admin.menu.user"), hconfig(ConfigEnum.parent_panel, 0) + "admin/user/", "pi pi-fw pi-users"),
            _item(_("Admins"), hconfig(ConfigEnum.parent_panel, 0) + "admin/adminuser/", "pi pi-fw pi-user-edit"),
        ]
    else:
        items = [
            {"label": _("admin.menu.user"), "to": "/users", "icon": "pi pi-fw pi-users"},
            {"label": _("Admins"), "to": "/admins", "icon": "pi pi-fw pi-sitemap"},
            {"label": _("admin.menu.inbox"), "to": "/inbox", "icon": "pi pi-fw pi-inbox"},
        ]
    if g.account.mode == "super_admin":
        items.append({"label": _("Nodes"), "to": "/nodes", "icon": "pi pi-fw pi-server"})
    return items


def build_admin_v2_menu() -> list[dict]:
    """The shell's menu groups (Manager, Settings, Help); the frontend adds its own routes to them."""
    return [
        _group("manager", _("master.page-title"), _manager_items()),
        _group("settings", _("admin.menu.config"), _settings_items(node=hutils.node.is_child())),
        _help_group(),
    ]


def build_admin_v2_notices() -> list[dict]:
    """Panel warnings mirrored from the classic dashboard (no flash session). Super admins only:
    they are about the server (domains, SSH, updates), which other admins can not change."""
    notices: list[dict] = []
    if g.account.mode != "super_admin":
        return notices

    if hutils.utils.is_panel_outdated():
        notices.append(
            {
                "severity": "warn",
                "summary": _("outdated_panel"),
                "toast": True,
            }
        )

    def_user = None if User.query.count() > 1 else User.query.filter(User.name == "default").first()  # not .all(): thousands of users
    domains = Domain.get_domains()
    sslip_domains = [d.domain for d in domains if "sslip.io" in d.domain]

    if def_user and sslip_domains:
        quick_setup = hurl_for("admin.admin_v2", subpath="quick-setup")  # admin_v2's own page (the classic one is debug-only)
        notices.append(
            {
                "severity": "warn",
                "summary": _("admin.incomplete_setup_warning", quick_setup=quick_setup),
            }
        )
    elif sslip_domains:
        notices.append(
            {
                "severity": "warn",
                "summary": _(
                    "It seems that you are using default domain (%(domain)s) which is not recommended.",
                    domain=sslip_domains[0],
                ),
            }
        )
    elif def_user:
        d = domains[0] if domains else None
        if d:
            notices.append(
                {
                    "severity": "info",
                    "summary": _(
                        "admin.no_user_warning",
                        default_link=hiddify.get_html_user_link(def_user, d),
                    ),
                }
            )

    core_load = _core_load_notice()
    if core_load:
        notices.append(core_load)

    if hutils.network.is_ssh_password_authentication_enabled():
        notices.append(
            {
                "severity": "warn",
                "summary": _("serverssh.password-login.warning"),
            }
        )

    return notices


def _core_load_notice() -> dict | None:
    """xray and hiddify-core keep every user in every inbound: warn before they need more RAM than the server has."""
    try:
        load = hutils.core_load.estimate()
    except Exception:  # never break the shell for an estimate
        return None
    if not load or not load.level:
        return None
    gb = 1024**3
    key = "admin.core_load.error" if load.level == "error" else "admin.core_load.warning"
    return {
        # the level in the id: a warning that becomes an error is news again
        "id": f"core-load:{load.level}",
        "severity": load.level,
        "summary": _(
            key,
            estimate=f"{load.estimate_bytes / gb:.1f} GB",
            ram=f"{load.ram_bytes / gb:.1f} GB",
            percent=round(load.ratio * 100),
            users=f"{load.users:,}",
            inbounds=load.inbounds,
        ),
        "toast": load.level == "error",
    }

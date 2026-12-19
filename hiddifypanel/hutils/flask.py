from __future__ import annotations

import ipaddress
import os
import re
from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass, field, fields
from typing import Any
from urllib.parse import urlparse

import user_agents
from apiflask import abort as apiflask_abort
from flask import abort as flask_abort
from flask import flash as flask_flash
from flask import request, url_for
from flask_babel import gettext as _
from flask_babel.speaklater import LazyString
from markupsafe import Markup
from strenum import StrEnum
from wtforms.validators import ValidationError

from hiddifypanel import current_app, g, hutils
from hiddifypanel.cache import STATIC, cache
from hiddifypanel.models import AdminUser, Child, ConfigEnum, Role, hconfig


def flash(message: str | Markup | LazyString, category: str = "message"):
    if not isinstance(message, str):
        message = str(message)
    return flask_flash(message, category)


def static_url_for(**values):
    orig = url_for("static", **values)
    return orig.split("user_secret")[0]


# The panel's own icons (static/images/app-icon-*.png and favicon-*.png). The proxy serves static images as immutable
# for a year, so a changed picture reaches browsers only under a new URL: raise this number with every change to them.
APP_ICON_VERSION = 7


# The app icons come in other colors too (hutils.app_icon): the color a browser chose (App Color) is in a cookie,
# one for the admin panel and one for the user page. The browser tab's icon (favicon-*.png) never follows it.
ICON_COOKIES = {"admin": "hiddify_admin_icon", "user": "hiddify_user_icon"}
ADMIN_ICON_COOKIE = ICON_COOKIES["admin"]


def icon_color(kind: str) -> str | None:
    """The color this browser chose for the app icon of `kind` ("admin" or "user"), or None for the stock icon."""
    color = hutils.app_icon.normalize(request.cookies.get(ICON_COOKIES[kind]))
    return color if color and color != hutils.app_icon.DEFAULT and hutils.app_icon.available() else None


def admin_icon_color() -> str | None:
    return icon_color("admin")


def app_icon_url(name: str, color: str | None = None) -> str:
    """The URL of one of the panel's own icons, e.g. `app-icon-admin-192.png` or `favicon-user-32.png`.

    An app icon (never the tab icon) comes in `color` when one is given (the manifest names it in its URL),
    else in the color this browser chose; the stock color is the plain file."""
    for kind, files in hutils.app_icon.STOCK.items():
        drawn = next((k for k, v in files.items() if v == name), None) if name.startswith(f"app-icon-{kind}-") else None
        if drawn:
            color = hutils.app_icon.normalize(color) if color else icon_color(kind)
            if color and color != hutils.app_icon.DEFAULT:
                return url_for("app_icon", proxy_path=g.proxy_path, kind=kind, color=color, name=drawn, version=APP_ICON_VERSION)
    return static_url_for(filename=f"images/{name}", version=APP_ICON_VERSION)


def app_icon_info(kind: str, proxy_path: str) -> dict:
    """What a page needs to offer its app icon in other colors (App Color; hutils.app_icon)."""
    icon = hutils.app_icon
    drawn = url_for("app_icon", proxy_path=proxy_path, kind=kind, color="COLOR", name="NAME", version=APP_ICON_VERSION)
    return {
        "enabled": icon.available(),
        "color": icon_color(kind) or icon.DEFAULT,
        # Picked by hand (also the stock color): the admin panel's icon stops following the theme's color
        "chosen": icon.normalize(request.cookies.get(ICON_COOKIES[kind])) is not None,
        "default": icon.DEFAULT,
        "cookie": ICON_COOKIES[kind],
        "cookie_path": f"/{proxy_path}/",
        # The drawn icon of a color: the page fills in {color} (RRGGBB) and {name}.
        "url": drawn.replace("COLOR", "{color}").replace("NAME", "{name}"),
        # The stock icon's files and manifest, for when the stock color is chosen again.
        "stock": {
            "apple-180": app_icon_url(f"app-icon-{kind}-apple-180.png", icon.DEFAULT),
            "tile-256": app_icon_url(f"favicon-{kind}-256.png"),
            "manifest": hurl_for("common_bp.LoginView:create_pwa_manifest", secret_uuid=g.account.uuid or ""),
        },
    }


def hurl_for(endpoint, **values):
    if Child.current().id != 0:
        new_endpoint = "child_" + endpoint
        if new_endpoint in current_app.view_functions:
            endpoint = new_endpoint
    return url_for(endpoint, **values)


@dataclass(slots=True)
class UserAgentInfo(Mapping[str, Any]):
    """Parsed client User-Agent. Supports ``.attr``, ``["attr"]``, and ``.get("attr")``."""

    v: int = 12
    is_bot: bool = False
    is_browser: bool = False
    os: str = ""
    os_version: list[int] = field(default_factory=list)
    is_clash: bool = False
    is_clash_meta: bool = False
    is_singbox: bool = False
    is_hiddify: bool = False
    is_hiddify_prefere_xray: bool = False
    is_streisand: bool = False
    is_shadowrocket: bool = False
    is_v2rayng: bool = False
    is_xray: bool = False
    is_foxray: bool = False
    is_v2ray: bool = False
    app: str = ""
    xray_version: list[int] | None = None
    v2rayng_version: list[int] | None = None
    singbox_version: list[int] | None = None
    hiddify_version: list[int] | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> UserAgentInfo:
        raw = dict(data or {})
        known = {f.name for f in fields(cls)}
        kwargs: dict[str, Any] = {}
        for name in known:
            if name not in raw:
                continue
            value = raw[name]
            if name.startswith("is_") or name == "is_bot":
                kwargs[name] = bool(value)
            elif name.endswith("_version") and name != "os_version":
                kwargs[name] = list(value) if value else None
            elif name == "os_version":
                kwargs[name] = list(value) if value else []
            elif name == "v":
                kwargs[name] = int(value or 0)
            else:
                kwargs[name] = value if value is not None else ""
        return cls(**kwargs)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def get(self, key: str, default: Any = None) -> Any:
        name = str(key)
        if name not in self:
            return default
        value = getattr(self, name)
        return default if value is None else value

    def __getitem__(self, key: str) -> Any:
        name = str(key)
        if name not in self:
            raise KeyError(name)
        return getattr(self, name)

    def __iter__(self) -> Iterator[str]:
        return (f.name for f in fields(self))

    def __len__(self) -> int:
        return len(fields(self))

    def __contains__(self, key: object) -> bool:
        return isinstance(key, str) and key in {f.name for f in fields(self)}


def get_user_agent() -> UserAgentInfo:
    return parse_user_agent(request.user_agent.string or "")


ua_version_pattern = re.compile(r"/(\d+\.\d+(\.\d+)?)")


def parse_user_agent(ua: str) -> UserAgentInfo:
    """Parse a client User-Agent string for template platform variables."""
    data = __parse_user_agent(ua)

    if data.get("v", 1) < 12:
        __parse_user_agent.invalidate_all()
        data = __parse_user_agent(request.user_agent.string)
    return UserAgentInfo.from_dict(data)


@cache.cache(modes=STATIC)
def __parse_user_agent(ua: str) -> dict:
    # Example: SFA/1.8.0 (239; sing-box 1.8.0)
    # Example: SFA/1.7.0 (239; sing-box 1.7.0)
    # Example: HiddifyNext/0.13.6 (android) like ClashMeta v2ray sing-box
    # Example: HiddifyNext/4.2.0 (android) like ClashMeta v2ray sing-box
    # Example: xray/26.3.27
    if ua == "v2rayNG/1.8.23":  # temporary fix for xray sub in hiddifynext
        ua = "HiddifyNextX/3.0.0 (android) like ClashMeta v2ray sing-box"
    uaa = user_agents.parse(ua)

    match = re.search(ua_version_pattern, ua)
    generic_version = list(map(int, match.group(1).split("."))) if match else [0, 0, 0]
    singbox_match = re.search(r"sing-box\s+(\d+\.\d+(?:\.\d+)?)", ua, re.IGNORECASE)
    res: dict[str, Any] = {}
    res["v"] = 12
    res["is_bot"] = bool(uaa.is_bot)
    res["is_browser"] = bool(re.match("^Mozilla", ua, re.IGNORECASE))
    res["os"] = uaa.os.family
    res["os_version"] = list(uaa.os.version or [])
    res["is_clash"] = bool(re.match("^(Clash|Stash)", ua, re.IGNORECASE))
    res["is_clash_meta"] = bool(re.match("^(Clash-verge|Clash[-.]?Meta|mihomo|Stash|NekoBox|NekoRay|Pharos|hiddify-desktop)", ua, re.IGNORECASE))
    res["is_singbox"] = bool(re.match("^(HiddifyNext|Dart|SFI|SFA)", ua, re.IGNORECASE))
    res["is_hiddify"] = bool(re.match("^(HiddifyNext)", ua, re.IGNORECASE))
    res["is_hiddify_prefere_xray"] = bool(re.match("^(HiddifyNextX)", ua, re.IGNORECASE))
    res["is_streisand"] = bool(re.match("^(Streisand)", ua, re.IGNORECASE))
    res["is_shadowrocket"] = bool(re.match("^(Shadowrocket)", ua, re.IGNORECASE))
    res["is_v2rayng"] = bool(re.match("^(v2rayNG)", ua, re.IGNORECASE))
    res["is_xray"] = bool(re.match(r"^xray/", ua, re.IGNORECASE))
    res["is_foxray"] = bool(re.match(r"^FoXray", ua, re.IGNORECASE))
    res["app"] = uaa.browser.family

    xray_match = re.match(r"^xray/(\d+\.\d+(?:\.\d+)?)", ua, re.IGNORECASE)
    if res["is_xray"] and xray_match:
        res["xray_version"] = list(map(int, xray_match.group(1).split(".")))

    if res["is_v2rayng"]:
        res["v2rayng_version"] = generic_version
    if res["is_singbox"]:
        if singbox_match:
            res["singbox_version"] = list(map(int, singbox_match.group(1).split(".")))
        else:
            res["singbox_version"] = generic_version

    if res["is_hiddify"]:
        res["hiddify_version"] = generic_version
        # Bundled sing-box approx for feature gates (snell, …) when UA has no "sing-box X.Y".
        if generic_version[0] == 0 and generic_version[1] <= 14:
            res["singbox_version"] = [1, 7, 0]
        elif generic_version[0] < 3:
            res["singbox_version"] = [1, 8, 0]
        elif generic_version[0] < 4:
            res["singbox_version"] = [1, 10, 0]
        elif generic_version[0] < 5:
            res["singbox_version"] = [1, 12, 0]
        else:
            res["singbox_version"] = [1, 14, 0]

    res["is_v2ray"] = bool(re.match("^(Hiddify|FoXray|Fair|v2rayNG|SagerNet|Shadowrocket|V2Box|Loon|Liberty|xray)", ua, re.IGNORECASE))

    if res["os"] == "Other":
        if re.match("^(FoXray|Fair|Shadowrocket|V2Box|Loon|Liberty)", ua, re.IGNORECASE):
            res["os"] = "iOS"
            # res['os_version']

    for a in ["Hiddify", "FoXray", "Fair", "v2rayNG", "SagerNet", "Shadowrocket", "V2Box", "Loon", "Liberty", "Clash", "Meta", "Stash", "SFI", "SFA", "HiddifyNext", "xray"]:
        if a.lower() in ua.lower():
            res["app"] = a
    if res["is_browser"]:
        res["app"] = uaa.browser.family
    return res


def get_proxy_path_from_url(url: str) -> str | None:
    url_path = urlparse(url).path
    proxy_path = url_path.lstrip("/").split("/")[0] or None
    return proxy_path


def is_api_call(req_path: str) -> bool:
    return "api/v1/" in req_path or "api/v2/" in req_path


def is_user_api_call() -> bool:
    if request.blueprint and request.blueprint == "api_user":
        return True
    user_api_call_format = "/api/v2/user/"
    if user_api_call_format in request.path:
        return True
    return False


def is_user_panel_call(deprecated_format=False) -> bool:
    if request.blueprint and request.blueprint == "client":
        return True
    if deprecated_format:
        user_panel_url = f"/{hconfig(ConfigEnum.proxy_path)}/"
    else:
        user_panel_url = f"/{hconfig(ConfigEnum.proxy_path_client)}/"
    if f"{request.path}".startswith(user_panel_url) and "admin" not in f"{request.path}":
        return True
    return False


def is_admin_panel_call(deprecated_format: bool = False) -> bool:
    if request.blueprint and request.blueprint == "admin":
        return True
    if deprecated_format:
        if f"{request.path}".startswith(f"/{hconfig(ConfigEnum.proxy_path)}/") and "admin" in f"{request.path}":
            return True
    elif f"{request.path}".startswith(f"/{hconfig(ConfigEnum.proxy_path_admin)}/"):
        return True
    return False


def is_api_v1_call(endpoint=None) -> bool:
    if request.blueprint and "api_v1" in request.blueprint:
        return True
    elif endpoint and "api_v1" in endpoint:
        return True
    elif request.endpoint and "api_v1" in request.endpoint:
        return True

    api_v1_path = f"{request.host}/{hconfig(ConfigEnum.proxy_path_admin)}/api/v1/{AdminUser.get_super_admin_uuid()}/"
    if f"{request.host}{request.path}".startswith(api_v1_path):
        return True
    return False


def is_login_call() -> bool:
    return request.blueprint == "common_bp"


def is_admin_role(role: Role) -> bool:
    if not role:
        return False
    if role in {Role.super_admin, Role.admin, Role.agent}:
        return True
    return False


def is_admin_proxy_path() -> bool:
    proxy_path = g.get("proxy_path") or get_proxy_path_from_url(request.url)
    return proxy_path in [hconfig(ConfigEnum.proxy_path_admin)] or (proxy_path in [hconfig(ConfigEnum.proxy_path)] and "/admin/" in request.path)


def is_client_proxy_path() -> bool:
    proxy_path = g.get("proxy_path") or get_proxy_path_from_url(request.url)
    return proxy_path in [hconfig(ConfigEnum.proxy_path_client)] or (proxy_path in [hconfig(ConfigEnum.proxy_path)] and "/admin/" not in request.path)


def __is_admin_api_call() -> bool:
    if request.blueprint and request.blueprint == "api_admin" or request.blueprint == "api_v1":
        return True
    admin_api_call_format = "/api/v2/admin/"
    if admin_api_call_format in request.path:
        return True
    return False


def proxy_path_validator(proxy_path: str) -> None:
    # DEPRECATED PROXY_PATH HANDLED BY BACKWARD COMPATIBILITY MIDDLEWARE
    # does not nginx handle proxy path validation?

    if not proxy_path:
        return apiflask_abort(400, "invalid request")

    dbg_mode = True if current_app.config["DEBUG"] else False
    admin_proxy_path = hconfig(ConfigEnum.proxy_path_admin)
    client_proxy_path = hconfig(ConfigEnum.proxy_path_client)
    deprecated_path = hconfig(ConfigEnum.proxy_path)
    if proxy_path == deprecated_path:
        return

    if proxy_path not in [admin_proxy_path, deprecated_path, client_proxy_path]:
        apiflask_abort(400, "invalid request")

    if is_admin_panel_call() and proxy_path != admin_proxy_path:
        apiflask_abort(400, "invalid request")
    if is_user_panel_call() and proxy_path != client_proxy_path:
        apiflask_abort(400, "invalid request")

    if is_api_call(request.path):
        if __is_admin_api_call() and proxy_path != admin_proxy_path:
            return flask_abort(400, Markup(f"Invalid Proxy Path <a href=/{admin_proxy_path}/admin>Admin Panel</a>")) if dbg_mode else apiflask_abort(400, "invalid request")
        if is_user_api_call() and proxy_path != client_proxy_path:
            return flask_abort(400, Markup(f"Invalid Proxy Path <a href=/{client_proxy_path}/admin>User Panel</a>")) if dbg_mode else apiflask_abort(400, "invalid request")


def list_dir_files(dir_path: str) -> list[str]:
    return sorted([f for f in os.listdir(dir_path) if os.path.isfile(os.path.join(dir_path, f))])


def validate_domain_exist(form, field):
    domain = field.data
    if not domain:
        return
    dip = hutils.network.get_domain_ip(domain)
    if dip is None:
        raise ValidationError(_("Domain can not be resolved! there is a problem in your domain"))  # type: ignore


def get_proxy_stats_url():
    proxy_stats_url = f"{request.host_url}{g.proxy_path}/proxy-stats/".replace("http://", "https://")
    params = f"hostname={proxy_stats_url}api/&port=443&secret=hiddify"
    return f"{proxy_stats_url}?{params}"


def extract_parent_info_from_url(url) -> tuple[str | None, str | None]:
    # the host: a name or an IPv4 address, or an IPv6 address in brackets (https://[2001:db8::1]/...)
    pattern = r"^https://(?P<domain>\[[0-9A-Fa-f:.]+\]|[^/:\[\]]+)(?::(?P<port>[0-9]+))?/(?P<proxy_path>[^/]+)/(?P<admin_uuid>[^/]+)/.*$"
    match = re.match(pattern, url)

    if match:
        from hiddifypanel.hutils.node.endpoints import url_host

        if match.group("domain").startswith("["):  # only an IPv6 address goes in brackets ([192.0.2.1], [::::] do not)
            try:
                ipaddress.IPv6Address(match.group("domain")[1:-1])
            except ValueError:
                return None, None
        domain = url_host(match.group("domain"))  # an IPv6 one in one form: the same panel, the same base URL
        port = match.group("port")
        proxy_path = match.group("proxy_path")
        admin_uuid = match.group("admin_uuid")
        host = f"{domain}:{port}" if port else domain
        baseurl = f"https://{host}/{proxy_path}/"
        return baseurl, admin_uuid
    else:
        return None, None


class ClientVersion(StrEnum):
    v2ryang = "v2rayng_version"
    hiddify_next = "hiddify_version"
    singbox = "singbox_version"


def is_client_version(client: ClientVersion, major_v: int = 0, minor_v: int = 0, patch_v: int = 0) -> bool:
    """If the user agent version be equals or higher than parameters returns True"""
    if raw_v := g.user_agent.get(client):
        # TODO: probably we don't need these checks and the compare_versions can handle it (need to be test)
        raw_v_len = len(raw_v)
        u_major_v = raw_v[0] if raw_v_len > 0 else 0
        u_minor_v = raw_v[1] if raw_v_len > 1 else 0
        u_patch_v = raw_v[2] if raw_v_len > 2 else 0

        user_agent_v = f"{u_major_v}.{u_minor_v}.{u_patch_v}"
        needed_version = f"{major_v}.{minor_v}.{patch_v}"

        res = hutils.utils.compare_versions(user_agent_v, needed_version)
        if res == 0 or res == 1:
            return True
    return False


# region not used


# def api_v1_auth(function):
#     def wrapper(*args, **kwargs):
#         a_uuid = kwargs.get('admin_uuid')
#         if not a_uuid or a_uuid != AdminUser.get_super_admin_uuid():
#             apiflask_abort(403, 'invalid request')
#         return function(*args, **kwargs)
#     return wrapper


# def current_account_api_key():
#     return g.account.uuid


# def current_account_user_pass() -> Tuple[str, str]:
#     return g.account.username, g.account.password


# def is_telegram_call() -> bool:
#     if request.endpoint and (request.endpoint == 'tgbot' or request.endpoint == 'send_msg'):
#         return True
#     if request.blueprint and request.blueprint == 'api_v1' and ('tgbot' in request.path or 'send_msg' in request.path):
#         return True
#     if '/tgbot/' in request.path or 'send_msg/' in request.path:
#         return True
#     return False


# def is_admin_home_call() -> bool:
#     admin_home = f'{request.host}/{hconfig(ConfigEnum.proxy_path_admin)}/admin/'
#     if f'{request.host}{request.path}' == admin_home:
#         return True
#     return False


# def asset_url(path) -> str:
#     return f"/{g.proxy_path}/{path}"
# endregion

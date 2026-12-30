from __future__ import annotations

import base64
import json
import os
import random
import re
import threading
import time
from collections import OrderedDict
from datetime import datetime, timedelta
from types import CodeType
from typing import Any
from urllib.parse import quote, urlencode

from flask_babel import force_locale, gettext
from jinja2 import Environment, pass_context
from jinja2.loaders import DictLoader
from jinja2.runtime import Undefined
from jinja2.utils import Namespace
from wcwidth import ljust

from hiddifypanel import hutils
from hiddifypanel.models.custom_proxy import ProxyTemplate
from hiddifypanel.proxy_v3.config_builder.rawhttp import safe_headers as rawhttp_headers
from hiddifypanel.proxy_v3.jinja_context import ConfigEnum, include_path, jsbool, skip_proxy
from hiddifypanel.proxy_v3.jinja_download import download
from hiddifypanel.proxy_v3.jinja_nodes_configs import get_nodes_configs, remote_endpoints, remote_proxy_outbounds
from hiddifypanel.proxy_v3.user_configs import user_additional_configs


def _namespace_attrs(value: Any) -> dict[str, Any] | None:
    if isinstance(value, Namespace):
        return object.__getattribute__(value, "_Namespace__attrs")
    try:
        raw = object.__getattribute__(value, "__dict__")
    except Exception:
        return None
    if isinstance(raw, dict) and "_Namespace__attrs" in raw:
        attrs = raw["_Namespace__attrs"]
        return attrs if isinstance(attrs, dict) else None
    return None


def _to_json_value(value: Any) -> Any:
    if isinstance(value, Undefined):
        return None
    if isinstance(value, dict):
        return {str(key): _to_json_value(val) for key, val in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_json_value(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    attrs = _namespace_attrs(value)
    if attrs is not None:
        return _to_json_value(attrs)
    # Use the type's method so Jinja Undefined does not raise on hasattr().
    for name in ("model_dump", "dict"):
        method = getattr(type(value), name, None)
        if not callable(method):
            continue
        try:
            dumped = method(value)
        except Exception:
            continue
        if dumped is not value:
            return _to_json_value(dumped)
    return value


def _jinja_tojson(value: Any) -> str:
    return json.dumps(_to_json_value(value), ensure_ascii=False)


def _jinja_choose_random(value: Any) -> str:
    """One of ``value``: a list, or a comma-separated string. (A list went through ``str()`` and split on commas:
    ``["Android", "macOS", "Windows"]|choose_random`` gave texts like ``'Windows']``.)"""
    if isinstance(value, (list, tuple, set)):
        parts = [str(part).strip() for part in value if str(part).strip()]
    else:
        parts = [part.strip() for part in str(value or "").split(",") if part.strip()]
    if not parts:
        return ""
    return random.choice(parts)


def _jinja_trim_no_line(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or ""))


def _omit_empty_json_values(value: Any) -> Any:
    """Drop null/empty-string/empty-container leaves before compact JSON emit."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            pruned = _omit_empty_json_values(item)
            if pruned is None or pruned == "" or pruned == [] or pruned == {}:
                continue
            out[key] = pruned
        return out
    if isinstance(value, list):
        out_list: list[Any] = []
        for item in value:
            pruned = _omit_empty_json_values(item)
            if pruned is None or pruned == "" or pruned == [] or pruned == {}:
                continue
            out_list.append(pruned)
        return out_list
    return value


def _jinja_compact_json(value: Any) -> str:
    """Serialize to minified JSON.

    Accepts dict/list/namespace objects, or a JSON text block (as produced by
    ``{% set x | compactjson %}...{% endset %}``) which is parsed then re-dumped.

    Never returns the JSON literal ``null`` (that became ``extra=null`` in sublink query
    strings when parse failed or the value was empty/Undefined). Empty / failed → ``""``
    so ``urlencoded`` omits the param.
    """
    from hiddifypanel.hutils.proxy.shared import ProxyJsonEncoder

    if isinstance(value, Undefined) or value is None:
        return ""

    if isinstance(value, str):
        text = value.strip()
        if not text:
            return ""
        from hiddifypanel.proxy_v3.config_builder.render import _parse_json5

        # ``_parse_json5`` returns ``(None, err)`` on failure instead of raising — do not
        # treat that as a successful parse of JSON null (that became ``extra=null`` in links).
        parsed, err = _parse_json5(text)
        if err is not None:
            if text.lstrip()[:1] in "{[":
                return ""  # broken JSON object/array: omit the param
            # Plain text block — collapse whitespace rather than double-encode.
            return re.sub(r"\s+", " ", text).strip()
        if parsed is None:
            return ""
        value = parsed

    value = _omit_empty_json_values(_to_json_value(value))
    if value is None or value == "" or value == [] or value == {}:
        return ""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), cls=ProxyJsonEncoder)


# Absolute path of the panel's static assets, e.g. for nginx `alias`.
PANEL_STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "static")


def _urlencode_pair(key: Any, val: Any) -> tuple[str, Any] | None:
    if val is None or val == "" or isinstance(val, Undefined):
        return None
    # compactjson used to emit the literal "null" on parse failure; never put that in a query.
    if isinstance(val, str) and val.strip().lower() == "null":
        return None
    if isinstance(val, bool):
        val = "true" if val else "false"
    elif isinstance(val, (dict, list)):
        val = json.dumps(val, ensure_ascii=False, separators=(",", ":"))
        if val in ("null", "{}", "[]"):
            return None
    return (str(key), val)


def _jinja_hex_b64url(value: Any) -> str:
    """Hex string -> unpadded base64url of its bytes (Telegram web-proxy secrets)."""
    return base64.urlsafe_b64encode(bytes.fromhex(str(value or ""))).decode().rstrip("=")


def _jinja_urlencode(value: Any) -> str:
    normalized = _to_json_value(value)
    if isinstance(normalized, dict):
        items = [pair for key, val in normalized.items() if (pair := _urlencode_pair(key, val))]
        return urlencode(items, quote_via=quote)
    if isinstance(normalized, list):
        items: list[tuple[str, Any]] = []
        for item in normalized:
            if not isinstance(item, (list, tuple)) or len(item) < 2:
                continue
            pair = _urlencode_pair(item[0], item[1])
            if pair:
                items.append(pair)
        return urlencode(items, quote_via=quote)
    if normalized is None:
        return ""
    return quote(str(normalized), safe="")


@pass_context
def _jinja_gettext(ctx: dict[str, Any], message: str, **kwargs: Any) -> str:
    user = ctx.get("user")
    if user is None:
        nested = ctx.get("ctx")
        if nested is not None:
            user = getattr(nested, "user", None)
            if user is None and hasattr(nested, "get"):
                user = nested.get("user")
    lang = None
    if user is not None:
        lang = getattr(user, "lang", None)
        if not lang and hasattr(user, "get"):
            lang = user.get("lang")
    child_id = int(ctx.get("child_id") or 0)
    if not child_id and ctx.get("ctx") is not None:
        nested = ctx["ctx"]
        child_id = int(getattr(nested, "get", lambda *_: 0)("child_id") or getattr(getattr(nested, "hconfig", None), "child_id", 0) or 0)
    if not lang:
        try:
            from hiddifypanel.models import hconfig

            lang = hconfig(ConfigEnum.lang, child_id)
        except Exception:
            lang = "en"
    # dump-client-configs / some CLI paths have an app context without flask-babel
    # registered — fall back to the msgid so xray/sublink still render.
    text = message
    try:
        with force_locale(lang or "en"):
            text = gettext(message)
    except Exception:
        pass
    if kwargs:
        try:
            return text % kwargs
        except Exception:
            return text
    return text


@pass_context
def _choose_random_filter(ctx: Any, value: Any) -> str:
    """``choose_random`` for the templates. With the context, Jinja does not work it out while compiling: a constant list
    would give the one value picked then to every user, for as long as the compiled template is kept."""
    del ctx
    return _jinja_choose_random(value)


class _CompiledTexts:
    """The compiled code of the template texts that come again, for every environment of this worker: they all have the
    filters of ``jinja_env`` (the code finds the filters and globals themselves in the environment it runs in).

    Not every text is a template that comes again: the finished proxies of one user are put into the client's shell and
    compiled with it (up to hundreds of KB, another text for every user and mostly every time). Kept, those filled the
    worker's memory until it was restarted, every few minutes on a busy panel. So a text is kept from its second time on,
    a long one never, and all of them have a limit in size: the ones not used for the longest go first, which are those of
    single users (the templates are used hundreds of times for each subscription)."""

    TEXT_MAX = 32 * 1024
    #: Characters of all the texts kept: ~130 KB for the panel's own templates, and as much code again per character or more
    TOTAL_MAX = 2 * 1024 * 1024
    SEEN_MAX = 20_000

    def __init__(self) -> None:
        self.codes: OrderedDict[tuple[str, str | None, str | None], CodeType] = OrderedDict()
        self.size = 0
        self._seen: set[int] = set()  # hashes of texts compiled once
        self._lock = threading.Lock()

    def get(self, key: tuple[str, str | None, str | None]) -> CodeType | None:
        with self._lock:
            code = self.codes.get(key)
            if code is not None:
                self.codes.move_to_end(key)
            return code

    def add(self, key: tuple[str, str | None, str | None], code: CodeType) -> None:
        with self._lock:
            seen = hash(key)
            if seen not in self._seen:
                if len(self._seen) >= self.SEEN_MAX:
                    self._seen.clear()
                self._seen.add(seen)
                return
            if key in self.codes:
                return
            self.codes[key] = code
            self.size += len(key[0])
            while self.size > self.TOTAL_MAX:
                old, _ = self.codes.popitem(last=False)
                self.size -= len(old[0])

    def clear(self) -> None:
        with self._lock:
            self.codes.clear()
            self._seen.clear()
            self.size = 0


_compiled = _CompiledTexts()


class _TemplateEnvironment(Environment):
    """Compiles each template text once. A subscription renders the same ~100 texts once per proxy and domain, and
    ``from_string`` compiles its text every time: that was almost half of the time of a subscription."""

    def compile(self, source: Any, name: str | None = None, filename: str | None = None, raw: bool = False, defer_init: bool = False) -> Any:
        if not isinstance(source, str) or raw or defer_init or len(source) > _CompiledTexts.TEXT_MAX:
            return super().compile(source, name, filename, raw, defer_init)
        key = (source, name, filename)
        code = _compiled.get(key)
        if code is None:
            code = super().compile(source, name, filename)
            _compiled.add(key, code)
        return code


_template_map_cache: dict[int, tuple[float, dict[str, str]]] = {}
_jinja_env_cache: dict[int, tuple[float, Environment]] = {}
_JINJA_CACHE_TTL = 60.0


def clear_jinja_template_caches() -> None:
    _template_map_cache.clear()
    _jinja_env_cache.clear()


def _template_map(child_id: int = 0) -> dict[str, str]:
    templates = ProxyTemplate.query.filter((ProxyTemplate.child_id == child_id) | (ProxyTemplate.child_id == 0)).all()
    return {template.slug: template.effective_content() for template in templates}


def _cached_template_map(child_id: int = 0) -> dict[str, str]:
    now = time.monotonic()
    cached = _template_map_cache.get(child_id)
    if cached and now - cached[0] < _JINJA_CACHE_TTL:
        return cached[1]
    mapping = _template_map(child_id)
    _template_map_cache[child_id] = (now, mapping)
    return mapping


def jinja_env(child_id: int = 0) -> Environment:
    now = time.monotonic()
    cached = _jinja_env_cache.get(child_id)
    if cached and now - cached[0] < _JINJA_CACHE_TTL:
        return cached[1]
    env = _TemplateEnvironment(
        loader=DictLoader(_cached_template_map(child_id)),
        keep_trailing_newline=True,
        extensions=[],
    )
    env.globals["skip"] = skip_proxy
    env.globals["include_path"] = include_path
    env.globals["download"] = download
    env.globals["rawhttp_headers"] = rawhttp_headers
    env.globals["get_nodes_configs"] = get_nodes_configs
    env.globals["user_additional_configs"] = user_additional_configs
    env.globals["remote_proxy_outbounds"] = remote_proxy_outbounds
    env.globals["remote_endpoints"] = remote_endpoints
    env.globals["enumerate"] = enumerate
    env.globals["len"] = len
    env.globals["panel_static_dir"] = PANEL_STATIC_DIR
    env.globals["now"] = datetime.now
    env.globals["timedelta"] = timedelta
    env.globals["ConfigEnum"] = ConfigEnum
    env.globals["_"] = _jinja_gettext
    env.filters["jsbool"] = jsbool
    env.filters["tojson"] = _jinja_tojson
    env.filters["asdict"] = _to_json_value
    env.filters["b64encode"] = hutils.encode.do_base_64
    env.filters["urlencoded"] = _jinja_urlencode
    env.filters["hex_b64url"] = _jinja_hex_b64url

    env.filters["trim_no_line"] = _jinja_trim_no_line
    env.filters["compactjson"] = _jinja_compact_json
    env.filters["choose_random"] = _choose_random_filter
    env.filters["ljust"] = ljust

    from slugify import slugify as _slugify

    env.filters["slugify"] = lambda value: _slugify(str(value or ""), lowercase=True)
    _jinja_env_cache[child_id] = (now, env)
    return env


def render_slug_template(slug: str, child_id: int, context: dict[str, Any]) -> str:
    mapping = _cached_template_map(child_id)
    if slug not in mapping:
        raise ValueError(f"Template slug not found: {slug!r}")
    return jinja_env(child_id).get_template(slug).render(**context)


def render_template_text(template_text: str, child_id: int, context: dict[str, Any]) -> str:
    return jinja_env(child_id).from_string(template_text).render(**context)

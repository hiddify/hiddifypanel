"""Jinja ``download()`` helper for parallel URL fetches with TTL cache."""

from __future__ import annotations

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any
from urllib.parse import urlparse

import requests
from jinja2 import pass_context
from jinja2.runtime import Context
from loguru import logger

from hiddifypanel.cache import redis_client
from hiddifypanel.proxy_v3.context_vars.builder.utils import parse_json_for_dump
from hiddifypanel.proxy_v3.context_vars.ctx_client import ClientContextVar

_CACHE_RE = re.compile(r"^(\d+)\s*([smhdSMHD])?$")
_DEFAULT_TIMEOUT = 30
#: Connecting is quick or not at all (a server that is gone drops the packets): the read may take the whole timeout.
_CONNECT_TIMEOUT = 5
_NEGATIVE_CACHE_TTL = 60 * 3  # 3 minutes
_MAX_WORKERS = 8
DOWNLOAD_CACHE_PREFIX = "h:jinja_download:"
_REDIS_PREFIX = DOWNLOAD_CACHE_PREFIX
_ALLOWED_METHODS = frozenset({"GET", "POST"})


def parse_cache_ttl(cache: str | int | None) -> int:
    """Parse cache duration like ``1h``, ``30m``, ``90s``, ``2d``, or bare seconds."""
    if cache is None:
        return 0
    if isinstance(cache, (int, float)):
        return max(0, int(cache))
    raw = str(cache).strip().lower()
    if not raw or raw in {"0", "no", "false", "none", "off"}:
        return 0
    match = _CACHE_RE.match(raw)
    if not match:
        return 300
    amount = int(match.group(1))
    unit = (match.group(2) or "s").lower()
    return amount * {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit]


def _normalize_content_type(content_type: str) -> str:
    raw = (content_type or "txt").strip().lower()
    if raw in {"json", "application/json"}:
        return "json"
    if raw in {"yaml", "yml", "text/yaml", "application/yaml", "application/x-yaml"}:
        return "yaml"
    return "txt"


def _normalize_method(method: str | None) -> str:
    raw = str(method or "GET").strip().upper()
    return raw if raw in _ALLOWED_METHODS else "GET"


def _caller_user_agent(context: Context | None) -> str:
    if context is None:
        return "HiddifyPanel/download"
    ctx = context.get("ctx")
    if isinstance(ctx, ClientContextVar):
        ua = ctx.platform.useragent
        if ua.strip():
            return ua.strip()
    return "HiddifyPanel/download"


def _normalize_headers(headers: dict[str, Any] | None) -> dict[str, str]:
    if not headers:
        return {}
    return {str(k): str(v) for k, v in headers.items() if k is not None and v is not None}


def _normalize_json_data(data: Any) -> Any | None:
    if data is None:
        return None
    if isinstance(data, (dict, list)):
        return data
    return None


def invalidate_download_cache() -> None:
    """Delete ``download()`` / ``get_nodes_configs()`` Redis entries (separate from function-cache keys)."""
    batch: list[Any] = []
    try:
        for key in redis_client.scan_iter(match=f"{DOWNLOAD_CACHE_PREFIX}*", count=500):
            batch.append(key)
            if len(batch) >= 500:
                redis_client.delete(*batch)
                batch.clear()
        if batch:
            redis_client.delete(*batch)
    except Exception:
        pass


def _cache_get(key: str) -> tuple[bool, Any]:
    try:
        cached = redis_client.get(key)
    except Exception:
        return False, None
    if cached is None:
        return False, None
    try:
        return True, json.loads(cached)
    except Exception:
        return False, None


def _cache_set(key: str, value: Any, ttl: int) -> None:
    if ttl <= 0:
        return
    try:
        redis_client.setex(key, ttl, json.dumps(value, ensure_ascii=False, default=str))
    except Exception:
        pass


def _cache_key(
    content_type: str,
    user_agent: str,
    url: str,
    headers: dict[str, str],
    method: str,
    data: Any | None,
) -> str:
    header_part = "\0".join(f"{k}={headers[k]}" for k in sorted(headers))
    data_part = json.dumps(data, ensure_ascii=False, sort_keys=True, default=str) if data is not None else ""
    digest = hashlib.sha256(f"{content_type}\0{user_agent}\0{method}\0{url}\0{header_part}\0{data_part}".encode()).hexdigest()
    return f"{_REDIS_PREFIX}{digest}"


def _is_http_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except Exception:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _parse_body(content_type: str, body: str) -> Any:
    text = body if isinstance(body, str) else str(body or "")
    if content_type == "json":
        text = text.lstrip("\ufeff")
        try:
            return parse_json_for_dump(text)
        except Exception:
            return text

    if content_type == "yaml":
        import yaml

        return yaml.safe_load(text)
    return text


def _fetch_url(
    url: str,
    *,
    user_agent: str,
    content_type: str,
    ttl: int,
    headers: dict[str, str] | None = None,
    method: str = "GET",
    data: Any | None = None,
) -> Any:
    if not url or not _is_http_url(url):
        return None

    method_name = _normalize_method(method)
    extra_headers = _normalize_headers(headers)
    json_data = _normalize_json_data(data)
    key = _cache_key(content_type, user_agent, url, extra_headers, method_name, json_data)
    if ttl > 0:
        hit, cached = _cache_get(key)
        if hit:
            return cached

    from hiddifypanel.hutils.node import endpoints

    # A host no worker could connect to in the last minute (e.g. a node of the old servers after a restore on new ones)
    # is not waited for: every subscription of every user asked it, each one waiting for the timeout.
    if endpoints.is_down(url):
        return None
    request_headers = {"User-Agent": user_agent, **extra_headers}
    try:
        response = requests.request(
            method_name, url, timeout=(_CONNECT_TIMEOUT, _DEFAULT_TIMEOUT), headers=request_headers, json=json_data if method_name == "POST" else None
        )
        response.raise_for_status()
        parsed = _parse_body(content_type, response.text)
    except (requests.ConnectionError, requests.ConnectTimeout) as exc:
        logger.warning(f"download(): {method_name} {url} could not be connected to: {exc}")
        endpoints.mark_down(url)
        return None
    except Exception as exc:
        logger.warning(f"download(): {method_name} {url} failed: {exc}")
        if ttl > 0:
            _cache_set(key, None, min(_NEGATIVE_CACHE_TTL, ttl))
        return None

    _cache_set(key, parsed, ttl)
    return parsed


@pass_context
def download(
    context: Any,
    content_type: str,
    cache: str | int,
    *urls: str,
    headers: dict[str, Any] | None = None,
    method: str = "GET",
    data: dict[str, Any] | list[Any] | None = None,
) -> list[Any]:
    """Fetch URLs in parallel and return one parsed response per URL.

    Jinja usage::

        {% set additional_configs = download(
             "json",
             "1h",
             "https://sublink1/" ~ ctx.user.uuid,
             "https://sublink2/" ~ ctx.user.uuid,
        ) %}

        {% set node_configs = download(
             "json",
             "1h",
             url1,
             url2,
             method="POST",
             headers={"Hiddify-API-Key": apikey},
             data={"core": "xray", "user_uuid": ctx.user.uuid, "raw": true},
        ) %}

    - ``content_type``: ``json`` | ``yaml`` | ``txt``
    - ``cache``: TTL such as ``1h``, ``30m``, ``90s`` (``0`` / ``none`` disables cache)
    - ``method``: ``GET`` (default) or ``POST``
    - ``headers``: optional extra request headers (merged with User-Agent)
    - ``data``: optional JSON body (sent only for ``POST``)
    - Uses the caller's ``ctx.platform.useragent`` as the request User-Agent
    - Failed URLs yield ``None`` so list length always matches ``urls``
    """
    normalized_type = _normalize_content_type(content_type)
    ttl = parse_cache_ttl(cache)
    user_agent = _caller_user_agent(context)
    extra_headers = _normalize_headers(headers)
    method_name = _normalize_method(method)
    json_data = _normalize_json_data(data)
    ordered_urls = [str(url or "").strip() for url in urls]
    if not ordered_urls:
        return []

    results: list[Any] = [None] * len(ordered_urls)
    workers = min(_MAX_WORKERS, len(ordered_urls))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_map = {
            executor.submit(
                _fetch_url,
                url,
                user_agent=user_agent,
                content_type=normalized_type,
                ttl=ttl,
                headers=extra_headers,
                method=method_name,
                data=json_data,
            ): index
            for index, url in enumerate(ordered_urls)
        }
        for future in as_completed(future_map):
            index = future_map[future]
            try:
                results[index] = future.result()
            except Exception:
                results[index] = None
    return results

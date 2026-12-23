from __future__ import annotations

import json
import re
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from loguru import logger

from hiddifypanel.hutils.core_load import CORES, LOAD_FILE, count_user_entries
from hiddifypanel.hutils.core_load import save as save_core_load
from hiddifypanel.proxy_v3.config_builder.dns_proxy.server import DnsProxyServerDriver
from hiddifypanel.proxy_v3.config_builder.firewall.server import FirewallServerDriver
from hiddifypanel.proxy_v3.config_builder.haproxy.server import HaproxyServerDriver
from hiddifypanel.proxy_v3.config_builder.hiddify_core.server import HiddifyCoreServerDriver
from hiddifypanel.proxy_v3.config_builder.models import ConfigBuilderModel, MessageModel
from hiddifypanel.proxy_v3.config_builder.rust_rpxy_l4.server import RustRpxyL4ServerDriver
from hiddifypanel.proxy_v3.config_builder.telemt.server import TelemtServerDriver
from hiddifypanel.proxy_v3.config_builder.wireguard.server import WireguardServerDriver
from hiddifypanel.proxy_v3.config_builder.xray.server import XrayServerDriver
from hiddifypanel.proxy_v3.context_vars.builder.server_builder import build_server_template_context
from hiddifypanel.proxy_v3.context_vars.builder.utils import parse_json_for_dump
from hiddifypanel.proxy_v3.context_vars.ctx_client import ClientContextVar
from hiddifypanel.proxy_v3.context_vars.ctx_server import ServerContextVar
from hiddifypanel.proxy_v3.jinja_context import HIDDIFY_MANAGER_ROOT

if TYPE_CHECKING:
    from hiddifypanel.models.user import User


SERVER_CONFIG_DRIVERS: dict[str, type] = {
    "hiddify-core": HiddifyCoreServerDriver,
    "xray": XrayServerDriver,
    "haproxy": HaproxyServerDriver,
    "rust-rpxy-l4": RustRpxyL4ServerDriver,
    "dns_proxy": DnsProxyServerDriver,
    "wireguard": WireguardServerDriver,
    "telemt": TelemtServerDriver,
    "firewall": FirewallServerDriver,
}

SERVER_CONFIG_FILES: tuple[tuple[str, str], ...] = (
    ("xray", "xray.json"),
    ("hiddify-core", "hiddify-core.json"),
    ("haproxy", "haproxy.cfg"),
    ("rust-rpxy-l4", "rust-rpxy-l4.toml"),
    ("dns_proxy", "dnstm.json"),
    ("wireguard", "wireguard.conf"),
    ("telemt", "telemt.toml"),
    ("firewall", "firewall.sh"),
)


@dataclass
class ServerConfigDumpResult:
    output_dir: Path
    child_id: int
    written: dict[str, int] = field(default_factory=dict)
    stats: dict[str, dict[str, int]] = field(default_factory=dict)
    messages: list[dict[str, Any]] = field(default_factory=list)

    @property
    def errors(self) -> list[dict[str, Any]]:
        return error_messages(self.messages)

    @property
    def ok(self) -> bool:
        return not self.errors


def error_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [message for message in messages if message.get("level") == "error"]


def serialize_message_data(data: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize builder message payloads for CLI / JSON (RenderErrorDetail → dict)."""
    if not data:
        return {}
    out: dict[str, Any] = dict(data)
    details = out.get("details")
    if details is not None and hasattr(details, "model_dump"):
        out["details"] = details.model_dump()
    return out


def format_message_detail_lines(data: dict[str, Any] | None) -> list[str]:
    """Human-readable detail lines for dump-* CLI error output."""
    data = serialize_message_data(data)
    if not data:
        return []
    lines: list[str] = []
    details = data.get("details")
    if isinstance(details, dict):
        loc: list[str] = []
        if details.get("phase"):
            loc.append(f"phase={details['phase']}")
        if details.get("line") is not None:
            loc.append(f"line={details['line']}")
        if details.get("column") is not None:
            loc.append(f"column={details['column']}")
        if details.get("label"):
            loc.append(f"label={details['label']}")
        if loc:
            lines.append("  " + ", ".join(loc))
        excerpt = details.get("excerpt") or details.get("template_excerpt") or ""
        if excerpt:
            for eline in str(excerpt).rstrip("\n").splitlines():
                lines.append(f"  | {eline}")
        elif details.get("message") and details["message"] not in (data.get("message") or ""):
            lines.append(f"  detail: {details['message']}")
    if data.get("block"):
        lines.append(f"  block={data['block']}")
    if data.get("stacktrace"):
        lines.append(str(data["stacktrace"]).rstrip("\n"))
    return lines


def _line_count(text: str) -> int:
    if not text:
        return 0
    return text.count("\n") + (0 if text.endswith("\n") else 1)


def summarize_dumped_config(core: str, rendered: str) -> dict[str, int]:
    """Return file stats used by dump-server-configs CLI output."""
    stats: dict[str, int] = {"lines": _line_count(rendered)}
    text = rendered or ""

    if core in ("xray", "hiddify-core", "dns_proxy"):
        try:
            data = json.loads(text) if text.strip() else {}
        except json.JSONDecodeError:
            data = {}
        if isinstance(data, dict):
            if core == "dns_proxy":
                tunnels = data.get("tunnels")
                stats["tunnels"] = len(tunnels) if isinstance(tunnels, list) else 0
            else:
                for key in ("inbounds", "outbounds", "endpoints"):
                    value = data.get(key)
                    stats[key] = len(value) if isinstance(value, list) else 0
                stats["user_entries"] = count_user_entries(data)
        else:
            if core == "dns_proxy":
                stats["tunnels"] = 0
            else:
                stats.update(inbounds=0, outbounds=0, endpoints=0)
    elif core == "haproxy":
        stats["frontends"] = len(re.findall(r"(?m)^\s*frontend\s+\S+", text))
        stats["backends"] = len(re.findall(r"(?m)^\s*backend\s+\S+", text))
    elif core == "rust-rpxy-l4":
        stats["services"] = len(re.findall(r"(?m)^\s*\[protocols\.[^\]]+\]", text))
    elif core == "wireguard":
        stats["peers"] = len(re.findall(r"(?m)^\[Peer\]", text))
    elif core == "telemt":
        stats["users"] = len(re.findall(r"(?m)^[0-9a-fA-F]{32} = ", text))
    elif core == "firewall":
        stats["ports"] = len(re.findall(r"(?m)^allow_port ", text))

    return stats


def format_dump_stats(filename: str, size: int, stats: dict[str, int] | None) -> str:
    stats = stats or {}

    def _n(count: int, singular: str, plural: str | None = None) -> str:
        label = singular if count == 1 else (plural or f"{singular}s")
        return f"{count} {label}"

    parts = [f"{size} bytes", _n(stats.get("lines", 0), "line")]
    if filename.endswith(".json"):
        if filename == "dnstm.json":
            parts.append(_n(stats.get("tunnels", 0), "tunnel"))
        else:
            parts.extend(
                [
                    _n(stats.get("inbounds", 0), "inbound"),
                    _n(stats.get("outbounds", 0), "outbound"),
                    _n(stats.get("endpoints", 0), "endpoint"),
                ]
            )
    elif filename == "haproxy.cfg":
        parts.extend(
            [
                _n(stats.get("frontends", 0), "frontend"),
                _n(stats.get("backends", 0), "backend"),
            ]
        )
    elif filename == "firewall.sh":
        parts.append(_n(stats.get("ports", 0), "port"))
    elif filename == "telemt.toml":
        parts.append(_n(stats.get("users", 0), "user"))
    elif filename.endswith(".toml"):
        parts.append(_n(stats.get("services", 0), "service"))
    elif filename == "wireguard.conf":
        parts.append(_n(stats.get("peers", 0), "peer"))
    return ", ".join(parts)


def build_server_config_for_core(child_id: int, core: str, ctx_cache: dict[int, ServerContextVar] | None = None) -> ConfigBuilderModel:
    """``ctx_cache`` shares one context between the cores of a dump (building it reads every user, ~1 s each time)."""
    driver_cls = SERVER_CONFIG_DRIVERS.get(core)
    if driver_cls is None:
        raise ValueError(f"Unsupported server core: {core}")
    if ctx_cache is None:
        ctx = build_server_template_context(child_id)
    else:
        if child_id not in ctx_cache:
            ctx_cache[child_id] = build_server_template_context(child_id)
        # Drivers add to client_proxy_tags (hiddify-core): each core gets its own list.
        ctx = ctx_cache[child_id].model_copy(update={"client_proxy_tags": []})
    return driver_cls().build(child_id, ctx)


def build_hiddify_core_server_config(child_id: int = 0) -> ConfigBuilderModel:
    return build_server_config_for_core(child_id, "hiddify-core")


def _is_empty_dump_value(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def _omit_empty_values(value: Any) -> Any:
    """Drop null/empty-string/empty-container leaves from dumped JSON/YAML trees."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            pruned = _omit_empty_values(item)
            if _is_empty_dump_value(pruned):
                continue
            out[key] = pruned
        return out
    if isinstance(value, list):
        out_list: list[Any] = []
        for item in value:
            pruned = _omit_empty_values(item)
            if _is_empty_dump_value(pruned):
                continue
            out_list.append(pruned)
        return out_list
    return value


def _pretty_json_config(rendered: str, *, pretty: bool) -> str:
    if not rendered.strip():
        return rendered
    try:
        parsed = _omit_empty_values(parse_json_for_dump(rendered))
    except Exception:
        return rendered
    if pretty:
        return json.dumps(parsed, indent=2, ensure_ascii=False)
    return json.dumps(parsed, ensure_ascii=False, separators=(",", ":"))


def dump_hiddify_core_server_config(
    child_id: int = 0,
    *,
    pretty: bool = True,
) -> tuple[str, ConfigBuilderModel]:
    result = build_hiddify_core_server_config(child_id)
    rendered = _pretty_json_config(result.config or "", pretty=pretty)
    return rendered, result


def invalidate_config_caches() -> None:
    """Drop Redis function caches and in-memory Jinja template maps before a dump."""
    from hiddifypanel.cache import cache
    from hiddifypanel.proxy_v3.config_builder.jinja_render import clear_jinja_template_caches

    cache.invalidate_all_cached_functions()
    clear_jinja_template_caches()


def _refresh_foreign_ports() -> None:
    """Clear the cached proxies when a program outside the panel took or freed an IKEv2 port since the last dump: no
    database change does it, and hiddify-core does not start with a port that is taken."""
    from hiddifypanel.cache import CacheMode, cache
    from hiddifypanel.hutils.node.child import schedule_notify_parent_config_changed
    from hiddifypanel.models.custom_proxy import foreign_ports

    now = json.dumps([sorted(foreign_ports(protocol).items()) for protocol in ("tcp", "udp")])
    try:
        # not under the cache's own prefix, which is cleared as a whole
        before = cache.client.getset("ikev2-foreign-ports", now)
    except Exception as err:
        logger.warning(f"Could not compare the ports of other programs with the last ones: {err}")
        before = None
    if before is None or (before.decode() if isinstance(before, bytes) else before) != now:
        cache.invalidate(CacheMode.proxies)
        schedule_notify_parent_config_changed()


def dump_all_server_configs(
    output_dir: str | Path,
    child_id: int = 0,
    *,
    pretty: bool = True,
    invalidate_cache: bool | None = None,
    cores: list[str] | tuple[str, ...] | None = None,
) -> ServerConfigDumpResult:
    # The caches are cleared when what they are built from changes (settings, domains, proxies, templates: see
    # models/cache_events.py), so a dump does not clear them; ``invalidate_cache=True`` still forces it.
    if invalidate_cache:
        invalidate_config_caches()
    _refresh_foreign_ports()
    # hiddify-core's OpenVPN endpoint needs the server certificate (of the child being dumped): made when it has none
    from hiddifypanel.hutils.crypto import ensure_openvpn_certificate

    ensure_openvpn_certificate(child_id)
    known = {name for name, _filename in SERVER_CONFIG_FILES}
    selected = None
    if cores:
        unknown = [core for core in cores if core not in known]
        if unknown:
            raise ValueError(f"Unsupported server core: {', '.join(unknown)}")
        selected = set(cores)
    target = Path(output_dir)
    target.mkdir(parents=True, exist_ok=True)

    dump = ServerConfigDumpResult(output_dir=target, child_id=child_id)
    if selected is None or "dns_proxy" in selected:
        _clear_dns_proxy_generated(target)

    ctx_cache: dict[int, ServerContextVar] = {}
    for core, filename in SERVER_CONFIG_FILES:
        if selected is not None and core not in selected:
            continue
        try:
            result = build_server_config_for_core(child_id, core, ctx_cache)
        except Exception as exc:
            dump.messages.append(
                {
                    "core": core,
                    "level": "error",
                    "message": str(exc),
                    "data": {"stacktrace": traceback.format_exc()},
                }
            )
            continue

        rendered = result.config or ""
        if core in ("xray", "hiddify-core", "dns_proxy"):
            rendered = _pretty_json_config(rendered, pretty=pretty)

        for message in result.messages:
            dump.messages.append(
                {
                    "core": core,
                    "level": message.level,
                    "message": message.message,
                    "data": serialize_message_data(message.data),
                }
            )

        out_path = target / filename
        with open(out_path, "w", encoding="utf-8") as fp:
            fp.write(rendered)
            if rendered and not rendered.endswith("\n"):
                fp.write("\n")
                rendered += "\n"
        dump.written[filename] = len(rendered.encode("utf-8"))
        dump.stats[filename] = summarize_dumped_config(core, rendered)

        if core == "dns_proxy":
            _collect_dns_proxy_sidecars(dump, target)

    # For the RAM notice (hutils/core_load.py): the user entries each core loads
    entries = {core: dump.stats[filename].get("user_entries", 0) for core, filename in SERVER_CONFIG_FILES if core in CORES and filename in dump.stats}
    if entries and child_id in ctx_cache:
        try:
            save_core_load(target, len(ctx_cache[child_id].users), entries)
        except OSError as exc:
            dump.messages.append({"core": "core-load", "level": "warning", "message": f"{LOAD_FILE} not written: {exc}", "data": {}})

    return dump


def _clear_dns_proxy_generated(target: Path) -> None:
    import shutil

    manager_gen = Path(HIDDIFY_MANAGER_ROOT) / "generated" / "dns_proxy"
    dump_gen = target / "dns_proxy"
    for path in {manager_gen, dump_gen}:
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True, exist_ok=True)


def _collect_dns_proxy_sidecars(dump: ServerConfigDumpResult, target: Path) -> None:
    """Record sizes of include_path sidecars under generated/dns_proxy/."""
    manager_gen = Path(HIDDIFY_MANAGER_ROOT) / "generated" / "dns_proxy"
    dump_gen = target / "dns_proxy"
    for gen_root in (manager_gen, dump_gen):
        if not gen_root.is_dir():
            continue
        for path in gen_root.rglob("*"):
            if not path.is_file():
                continue
            try:
                rel = str(path.relative_to(target))
            except ValueError:
                rel = str(path.relative_to(gen_root.parent))
            dump.written[rel] = path.stat().st_size


def format_builder_messages(result: ConfigBuilderModel) -> list[dict[str, Any]]:
    return [message.model_dump() for message in result.messages]


CLIENT_CONFIG_FILES: tuple[tuple[str, str], ...] = (
    ("hiddify-core", "hiddify-core.json"),
    ("xray", "xray.json"),
    ("sublink", "sublink.txt"),
    ("wireguard", "wireguard.conf"),
    ("openvpn", "openvpn.ovpn"),
    ("clash", "clash.yaml"),
    ("singbox", "singbox.json"),
)

# Client WireGuard .conf / OpenVPN .ovpn only exist when the user has such a client core; empty is not a failure.
_OPTIONAL_EMPTY_CLIENT_CORES = frozenset({"wireguard", "openvpn"})

DEFAULT_CLIENT_UA = "HiddifyNext/3.0.0 (android) like ClashMeta v2ray sing-box"


@dataclass
class ClientConfigDumpResult:
    output_dir: Path
    child_id: int
    user_uuid: str | None = None
    user_name: str | None = None
    written: dict[str, int] = field(default_factory=dict)
    stats: dict[str, dict[str, int]] = field(default_factory=dict)
    messages: list[dict[str, Any]] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)

    @property
    def errors(self) -> list[dict[str, Any]]:
        return error_messages(self.messages)

    @property
    def ok(self) -> bool:
        return not self.errors and not self.missing


def summarize_client_dumped_config(core: str, filename: str, rendered: str) -> dict[str, int]:
    stats: dict[str, int] = {"lines": _line_count(rendered)}
    text = rendered or ""

    if filename.endswith(".json"):
        try:
            data = json.loads(text) if text.strip() else {}
        except json.JSONDecodeError:
            data = {}
        if isinstance(data, dict):
            for key in ("inbounds", "outbounds", "endpoints"):
                value = data.get(key)
                stats[key] = len(value) if isinstance(value, list) else 0
        elif isinstance(data, list):
            stats["configs"] = len(data)
            inbounds = outbounds = endpoints = 0
            for item in data:
                if not isinstance(item, dict):
                    continue
                inbounds += len(item["inbounds"]) if isinstance(item.get("inbounds"), list) else 0
                outbounds += len(item["outbounds"]) if isinstance(item.get("outbounds"), list) else 0
                endpoints += len(item["endpoints"]) if isinstance(item.get("endpoints"), list) else 0
            stats.update(inbounds=inbounds, outbounds=outbounds, endpoints=endpoints)
        else:
            stats.update(inbounds=0, outbounds=0, endpoints=0)
    elif core == "clash":
        try:
            import yaml

            data = yaml.safe_load(text) if text.strip() else {}
        except Exception:
            data = {}
        proxies = data.get("proxies") if isinstance(data, dict) else None
        stats["proxies"] = len(proxies) if isinstance(proxies, list) else 0
    elif core == "sublink":
        stats["links"] = len([line for line in text.splitlines() if line.strip() and "://" in line])
    elif core == "wireguard":
        stats["peers"] = text.count("[Peer]")
    elif core == "openvpn":
        stats["profiles"] = text.count("<ca>")

    return stats


def format_client_dump_stats(filename: str, size: int, stats: dict[str, int] | None) -> str:
    stats = stats or {}

    def _n(count: int, singular: str, plural: str | None = None) -> str:
        label = singular if count == 1 else (plural or f"{singular}s")
        return f"{count} {label}"

    parts = [f"{size} bytes", _n(stats.get("lines", 0), "line")]
    if filename.endswith(".json"):
        if stats.get("configs"):
            parts.append(_n(stats["configs"], "config"))
        parts.extend(
            [
                _n(stats.get("inbounds", 0), "inbound"),
                _n(stats.get("outbounds", 0), "outbound"),
                _n(stats.get("endpoints", 0), "endpoint"),
            ]
        )
    elif filename.endswith(".yaml"):
        parts.append(_n(stats.get("proxies", 0), "proxy", "proxies"))
    elif filename.endswith(".txt"):
        parts.append(_n(stats.get("links", 0), "link"))
    return ", ".join(parts)


def _resolve_dump_user_obj(*, user_uuid: str | None) -> User:
    from hiddifypanel.models.user import User

    if user_uuid:
        user = User.by_uuid(user_uuid, create=False)
        if not isinstance(user, User):
            raise ValueError(f"User not found for uuid={user_uuid}")
        return user

    user = User.query.filter(User.enable.is_(True)).order_by(User.id).first()
    if not isinstance(user, User):
        raise ValueError("No enabled user found")
    return user


def _resolve_sublink_domain(child_id: int = 0) -> str:
    from hiddifypanel.models.domain import Domain, DomainType

    row = Domain.query.filter(Domain.child_id == child_id, Domain.mode == DomainType.sub_link_only).order_by(Domain.id).first()
    if row is None:
        row = Domain.query.filter(Domain.child_id == child_id).order_by(Domain.id).first()
    return row.domain if row else ""


@dataclass
class ClientConfigRenderResult:
    configs: dict[str, str] = field(default_factory=dict)
    messages: list[dict[str, Any]] = field(default_factory=list)
    user_uuid: str | None = None
    user_name: str | None = None

    @property
    def errors(self) -> list[dict[str, Any]]:
        return error_messages(self.messages)

    @property
    def ok(self) -> bool:
        return not self.errors


def _append_render_messages(result: ClientConfigRenderResult, core: str, messages: list[MessageModel]) -> None:
    for message in messages:
        result.messages.append(
            {
                "core": core,
                "level": message.level,
                "message": message.message,
                "data": serialize_message_data(message.data),
            }
        )


def render_client_configs(
    *,
    user: Any | None = None,
    user_uuid: str | None = None,
    child_id: int = 0,
    sublink_domain: str | None = None,
    domains: list[str] | None = None,
    user_agent: str | None = None,
    pretty: bool = True,
    cores: tuple[str, ...] | None = None,
    invalidate_cache: bool = False,
    for_parent: bool = False,
    include_telegram_links: bool | None = None,
) -> ClientConfigRenderResult:
    """Render client configs for one user via typed ``ClientContextVar`` (one ctx per proxy).

    ``domains`` renders an explicit list of domain names instead of the ones
    ``sublink_domain`` exposes; names with no matching domain are ignored.
    ``for_parent`` omits proxy groups and subscription status (the parent adds its own).
    ``include_telegram_links``: ``True`` = sublink is telegram-only (mtproxies API);
    ``False``/``None`` = all proxies except telegram.
    """
    from hiddifypanel.models.user import User
    from hiddifypanel.proxy_v3.context_vars.builder.client_builder import build_client_template_context

    if invalidate_cache:
        invalidate_config_caches()

    user_obj = user if isinstance(user, User) else _resolve_dump_user_obj(user_uuid=user_uuid)
    result = ClientConfigRenderResult(
        user_uuid=str(user_obj.uuid or ""),
        user_name=user_obj.name,
    )

    ua = (user_agent or "").strip() or DEFAULT_CLIENT_UA
    domain = (sublink_domain or "").strip()
    if not domain and not domains:
        domain = _resolve_sublink_domain(child_id)
    wanted = cores or tuple(core for core, _filename in CLIENT_CONFIG_FILES)

    try:
        contexts = build_client_template_context(user_obj, domain, ua, domains)
        for ctx in contexts:
            ctx.for_parent = for_parent
            if include_telegram_links is not None:
                ctx.include_telegram_links = include_telegram_links
    except Exception as exc:
        result.messages.append(
            {
                "core": "*",
                "level": "error",
                "message": str(exc),
                "data": {"stacktrace": traceback.format_exc()},
            }
        )
        return result

    if not contexts:
        result.messages.append(
            {
                "core": "*",
                "level": "error",
                "message": "No client proxies available for this user/domain",
            }
        )
        return result

    for core in ("hiddify-core", "xray", "singbox"):
        if core not in wanted:
            continue
        try:
            built = _build_merged_json_client_config(child_id, contexts, core=core)
        except Exception as exc:
            result.messages.append(
                {
                    "core": core,
                    "level": "error",
                    "message": str(exc),
                    "data": {"stacktrace": traceback.format_exc()},
                }
            )
            continue
        _append_render_messages(result, core, built.messages)
        result.configs[core] = _pretty_json_config(built.config or "", pretty=pretty)

    if "clash" in wanted:
        try:
            clash_text, clash_msgs = _build_clash_client_config(child_id, contexts)
            _append_render_messages(result, "clash", clash_msgs)
            result.configs["clash"] = clash_text
        except Exception as exc:
            result.messages.append(
                {
                    "core": "clash",
                    "level": "error",
                    "message": str(exc),
                    "data": {"stacktrace": traceback.format_exc()},
                }
            )

    for file_core in ("wireguard", "openvpn"):
        if file_core not in wanted:
            continue
        try:
            file_text, file_msgs = render_file_configs(child_id, contexts, file_core)
            _append_render_messages(result, file_core, file_msgs)
            result.configs[file_core] = file_text
        except Exception as exc:
            result.messages.append({"core": file_core, "level": "error", "message": str(exc), "data": {"stacktrace": traceback.format_exc()}})

    if "sublink" in wanted:
        try:
            sublink_text, sublink_msgs = _build_sublink_client_config(child_id, contexts)
            _append_render_messages(result, "sublink", sublink_msgs)
            result.configs["sublink"] = sublink_text
        except Exception as exc:
            result.messages.append(
                {
                    "core": "sublink",
                    "level": "error",
                    "message": str(exc),
                    "data": {"stacktrace": traceback.format_exc()},
                }
            )

    return result


def dump_all_client_configs(
    output_dir: str | Path,
    child_id: int = 0,
    *,
    user_uuid: str | None = None,
    pretty: bool = True,
    ip: str | None = None,
    user_agent: str | None = None,
) -> ClientConfigDumpResult:
    """Render client configs for one user and write them under ``output_dir``."""
    del ip  # reserved; domains are resolved by client_builder
    # The OpenVPN client configs carry the server certificate: made when this child has none yet
    from hiddifypanel.hutils.crypto import ensure_openvpn_certificate

    ensure_openvpn_certificate(child_id)

    target = Path(output_dir)
    target.mkdir(parents=True, exist_ok=True)

    rendered = render_client_configs(
        user_uuid=user_uuid,
        child_id=child_id,
        user_agent=user_agent,
        pretty=pretty,
        invalidate_cache=True,
    )
    dump = ClientConfigDumpResult(
        output_dir=target,
        child_id=child_id,
        user_uuid=rendered.user_uuid,
        user_name=rendered.user_name,
        messages=list(rendered.messages),
    )

    for core, filename in CLIENT_CONFIG_FILES:
        text = rendered.configs.get(core) or ""
        if not text.strip():
            # No wireguard / openvpn proxies → no .conf / .ovpn; do not treat that as a dump failure.
            if core not in _OPTIONAL_EMPTY_CLIENT_CORES:
                dump.missing.append(filename)
            continue
        out_path = target / filename
        with open(out_path, "w", encoding="utf-8") as fp:
            fp.write(text)
            if text and not text.endswith("\n"):
                fp.write("\n")
                text += "\n"
        dump.written[filename] = len(text.encode("utf-8"))
        dump.stats[filename] = summarize_client_dumped_config(core, filename, text)

    return dump


def _build_merged_json_client_config(child_id: int, contexts: list[ClientContextVar], *, core: str) -> ConfigBuilderModel:
    """Render each proxy with typed ClientContextVar, then compose one core config."""
    from hiddifypanel.proxy_v3.config_builder.hiddify_core.client import HiddifyCoreClientDriver
    from hiddifypanel.proxy_v3.config_builder.singbox.client import SingboxClientDriver
    from hiddifypanel.proxy_v3.config_builder.xray.client import XrayClientDriver

    drivers = {
        "hiddify-core": HiddifyCoreClientDriver(),
        "singbox": SingboxClientDriver(),
        "xray": XrayClientDriver(),
    }
    return drivers[core].build_all(child_id, contexts)


def _build_clash_client_config(child_id: int, contexts: list[ClientContextVar]) -> tuple[str, list[MessageModel]]:
    import yaml

    from hiddifypanel.models.custom_proxy import TemplateCore
    from hiddifypanel.models.proxy_base_config import BaseConfigSide
    from hiddifypanel.proxy_v3.config_builder.base_config import extract_base_config_shell, resolve_base_config_content
    from hiddifypanel.proxy_v3.config_builder.client_selection import select_client_config
    from hiddifypanel.proxy_v3.config_builder.models import MessageModel
    from hiddifypanel.proxy_v3.config_builder.render import render_section
    from hiddifypanel.proxy_v3.context_vars.builder.utils import load_json5, make_jinja_context
    from hiddifypanel.proxy_v3.outbound_tags import UniqueTags

    messages: list[MessageModel] = []
    if not contexts:
        return "", messages

    # Same as JSON client drivers: base shells are not gated on the client app version.
    from hiddifypanel.proxy_v3.context_vars.version import TemplateVersion

    base = resolve_base_config_content(child_id, BaseConfigSide.client, TemplateCore.clash, TemplateVersion("0.0.0"))
    base = extract_base_config_shell(base) or base
    base_section = render_section(base, child_id, make_jinja_context(contexts[0]), as_json_object=True)
    parsed = base_section.parsed if isinstance(base_section.parsed, dict) else {"proxies": []}
    proxies: list[dict[str, Any]] = list(parsed.get("proxies") or [])
    names = UniqueTags()  # Clash refuses two proxies with one name
    for proxy in proxies:
        if isinstance(proxy, dict) and proxy.get("name"):
            proxy["name"] = names.claim(str(proxy["name"]))

    for ctx in contexts:
        ctx.render_core = TemplateCore.clash.value
        client_config = select_client_config(ctx.proxy.client_configs, TemplateCore.clash, ctx.platform.app_version)
        if client_config is None or not (client_config.content or "").strip():
            continue
        section = render_section(client_config.content, child_id, make_jinja_context(ctx), as_json_object=False, parse_json=False)
        if section.error:
            messages.append(
                MessageModel(
                    level="error",
                    message=f"{ctx.proxy.tag or ctx.proxy.id}: {section.error}",
                    data={"details": section.error_detail.model_dump() if section.error_detail else {}},
                )
            )
            continue
        if section.skipped:
            reason = (section.skip_reason or "SKIP").strip()
            messages.append(
                MessageModel(
                    level="info",
                    message=f"{ctx.proxy.tag or ctx.proxy.id}: skipped — {reason}",
                    data={"skip_reason": reason},
                )
            )
            continue
        raw = (section.rendered or "").strip().rstrip(",")
        if not raw:
            continue
        try:
            items = load_json5(f"[{raw}]")
        except Exception as exc:
            messages.append(MessageModel(level="error", message=f"{ctx.proxy.tag or ctx.proxy.id}: {exc}"))
            continue
        for item in items:
            if isinstance(item, dict):
                if item.get("name") and not item.get("tag"):
                    item["tag"] = item["name"]
                if item.get("tag") and not item.get("name"):
                    item["name"] = item["tag"]
                if item.get("name"):
                    item["name"] = item["tag"] = names.claim(str(item["name"]))
                proxies.append(item)

    parsed["proxies"] = proxies
    parsed = _omit_empty_values(parsed)
    return yaml.dump(parsed, sort_keys=False, allow_unicode=True) or "", messages


def render_file_configs(child_id: int, contexts: list[ClientContextVar], core: str) -> tuple[str, list[MessageModel]]:
    """The client file of every proxy with a ``core`` client config, one after another: the WireGuard .conf (client core
    "wireguard") or the OpenVPN .ovpn ("openvpn")."""
    from hiddifypanel.models.custom_proxy import TemplateCore
    from hiddifypanel.proxy_v3.config_builder.client_selection import select_client_config
    from hiddifypanel.proxy_v3.config_builder.models import MessageModel
    from hiddifypanel.proxy_v3.config_builder.render import render_section
    from hiddifypanel.proxy_v3.context_vars.builder.utils import make_jinja_context

    messages: list[MessageModel] = []
    sections: list[str] = []
    for ctx in contexts:
        ctx.render_core = TemplateCore(core).value
        client_config = select_client_config(ctx.proxy.client_configs, TemplateCore(core), ctx.platform.app_version)
        if client_config is None or not (client_config.content or "").strip():
            continue
        section = render_section(client_config.content, child_id, make_jinja_context(ctx), as_json_object=False, parse_json=False)
        if section.error:
            messages.append(
                MessageModel(
                    level="error",
                    message=f"{ctx.proxy.tag or ctx.proxy.id}: {section.error}",
                    data={"details": section.error_detail.model_dump() if section.error_detail else {}},
                )
            )
            continue
        if not section.skipped and (text := "\n".join(line.rstrip() for line in (section.rendered or "").strip().splitlines())):
            sections.append(text)
    return ("\n\n".join(sections) + "\n") if sections else "", messages


def render_sublink_links(child_id: int, contexts: list[ClientContextVar]) -> tuple[list[str], list[MessageModel]]:
    """The share links of each proxy's sublink template, without the subscription's base config around them."""
    from hiddifypanel.models.custom_proxy import TemplateCore
    from hiddifypanel.models.proxy import ProxyProto
    from hiddifypanel.proxy_v3.config_builder.client_selection import select_client_config
    from hiddifypanel.proxy_v3.config_builder.models import MessageModel
    from hiddifypanel.proxy_v3.config_builder.render import render_section
    from hiddifypanel.proxy_v3.context_vars.builder.utils import make_jinja_context

    messages: list[MessageModel] = []
    links: list[str] = []
    for ctx in contexts:
        is_tg = ctx.proxy.proto == ProxyProto.telegram
        # True → telegram only (mtproxies); False → everything except telegram.
        if ctx.include_telegram_links:
            if not is_tg:
                continue
        elif is_tg:
            continue
        ctx.render_core = TemplateCore.sublink.value
        client_config = select_client_config(ctx.proxy.client_configs, TemplateCore.sublink, ctx.platform.app_version)
        if client_config is None or not (client_config.content or "").strip():
            continue
        section = render_section(client_config.content, child_id, make_jinja_context(ctx), as_json_object=False, parse_json=False)
        if section.error:
            messages.append(
                MessageModel(
                    level="error",
                    message=f"{ctx.proxy.tag or ctx.proxy.id}: {section.error}",
                    data={"details": section.error_detail.model_dump() if section.error_detail else {}},
                )
            )
            continue
        if section.skipped:
            continue
        for line in (section.rendered or "").splitlines():
            text = line.strip().strip('"')
            if text and "://" in text:
                links.append(text)
    return links, messages


def _build_sublink_client_config(child_id: int, contexts: list[ClientContextVar]) -> tuple[str, list[MessageModel]]:
    from hiddifypanel.proxy_v3.config_builder.models import MessageModel
    from hiddifypanel.proxy_v3.config_builder.render import render_section
    from hiddifypanel.proxy_v3.context_vars.builder.utils import make_jinja_context

    links, messages = render_sublink_links(child_id, contexts)
    links_text = "\n".join(links)
    if not contexts:
        return links_text, messages
    try:
        from hiddifypanel.models.custom_proxy import TemplateCore
        from hiddifypanel.models.proxy_base_config import BaseConfigSide
        from hiddifypanel.proxy_v3.config_builder.base_config import extract_base_config_shell, resolve_base_config_content
        from hiddifypanel.proxy_v3.context_vars.version import TemplateVersion

        base = resolve_base_config_content(
            child_id,
            BaseConfigSide.client,
            TemplateCore.sublink,
            TemplateVersion("0.0.0"),
        )
        base = extract_base_config_shell(base) or base
        base = re.sub(
            r"\{%\s*block\s+links\s*%\}.*?\{%\s*endblock\s*%\}",
            "{{ links }}",
            base or "",
            flags=re.DOTALL,
        )
        if "{{ links }}" in (base or "") or "{{links}}" in (base or ""):
            compose_ctx = make_jinja_context(contexts[0])
            compose_ctx["links"] = links_text
            wrapped = render_section(base, child_id, compose_ctx, as_json_object=False, parse_json=False)
            if wrapped.error:
                messages.append(
                    MessageModel(
                        level="error",
                        message=f"sublink base: {wrapped.error}",
                        data={"details": wrapped.error_detail.model_dump() if wrapped.error_detail else {}},
                    )
                )
            elif wrapped.rendered and not wrapped.skipped:
                return wrapped.rendered.strip(), messages
    except Exception as exc:
        messages.append(MessageModel(level="error", message=f"sublink base: {exc}", data={}))
    return links_text, messages

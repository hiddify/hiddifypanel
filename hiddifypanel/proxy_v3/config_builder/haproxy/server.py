from __future__ import annotations

import ipaddress
import re

from loguru import logger

from hiddifypanel.models.custom_proxy import TemplateCore
from hiddifypanel.models.proxy_base_config import BaseConfigSide
from hiddifypanel.proxy_v3.config_builder.models import ConfigBuilderModel
from hiddifypanel.proxy_v3.config_builder.text_server import TextServerDriver
from hiddifypanel.proxy_v3.context_vars.ctx_server import ServerContextVar
from hiddifypanel.proxy_v3.tls_store_sync import CERT_ROOT, DEFAULT_CERT

# Only data/cert is supported. Old templates/overrides that still say data/ssl are rewritten here.
_HAPROXY_CERT_DIR = str(CERT_ROOT).rstrip("/") + "/"
_SSL_CRT_LEGACY_RE = re.compile(
    r"(ssl\s+crt\s+)/opt/hiddify-manager/data/ssl/?",
    re.IGNORECASE,
)


# Every ``ssl crt <data/cert>`` bind also names the certificate for clients without SNI (acme/default_cert.py): HAProxy's
# own default is the first file in alphabetical order, which is not the one a browser opening the panel by an IP needs.
# ``default-crt`` goes BEFORE ``crt``: a ``crt`` declared first stays a default certificate too (HAProxy's manual), and
# then wins (the first default of a key type).
# The ``crt`` keyword anywhere on the bind (``ssl crt <dir>`` or ``ssl alpn h2 crt <dir>``), not ``ca-crt`` / ``crt-list``.
_SSL_CRT_DIR_RE = re.compile(rf"(?<![\w-])(crt\s+{re.escape(str(CERT_ROOT).rstrip('/'))}/?)(?=\s|$)", re.IGNORECASE)


def add_default_crt(config: str) -> str:
    """Put ``default-crt <data/cert/_default/default.crt>`` before ``crt <data/cert>`` on the binds that load it
    (templates and admins' overrides alike); not on a line that has one already, nor on comments."""
    out = []
    for line in config.splitlines(keepends=True):
        if line.lstrip().startswith("bind") and "default-crt" not in line:
            line = _SSL_CRT_DIR_RE.sub(rf"default-crt {DEFAULT_CERT} \1", line, count=1)
        out.append(line)
    return "".join(out)


def rewrite_haproxy_cert_paths(config: str, *, with_default: bool = True) -> str:
    """Force HAProxy ``ssl crt`` binds onto ``data/cert`` (never ``data/ssl``); ``with_default``: with the default
    certificate (a server with an IP address among its domains)."""
    if not config:
        return config
    config = _SSL_CRT_LEGACY_RE.sub(rf"\1{_HAPROXY_CERT_DIR}", config)
    return add_default_crt(config) if with_default else config


def serves_ip_addresses() -> bool:
    """An IP address is among the domains served here: then a browser may open the panel by it (no SNI) and HAProxy
    needs the default certificate. A server with names only keeps HAProxy's own default (no change for it: a
    self-signed stand-in there would be the same on every server, a fingerprint for an IP scan)."""
    try:
        from hiddifypanel.acme import default_cert

        return bool(default_cert.addresses())
    except Exception as e:
        logger.warning(f"haproxy: could not list this server's IP addresses ({e}); no default certificate in the config")
        return False


def ip_default_certs() -> dict[int, str]:
    """This server's IP certificates in data/cert, by IP version (4 / 6): the panel opened by IP sends no SNI, so HAProxy
    serves the bind's default certificate. Without one, that is the first file of the folder: the IPv4 certificate for a
    visitor who dialled the IPv6 address (or the other way round), and the browser says the name does not match."""
    out: dict[int, str] = {}
    for path in sorted(CERT_ROOT.glob("*.crt")):
        try:
            ip = ipaddress.ip_address(path.name[: -len(".crt")])
        except ValueError:
            continue
        if path.with_name(path.name + ".key").is_file():
            out.setdefault(ip.version, str(path))
    return out


class HaproxyServerDriver(TextServerDriver):
    core = TemplateCore.haproxy
    side = BaseConfigSide.server

    def extra_jinja(self, ctx: ServerContextVar) -> dict:
        return {"haproxy_cert_dir": _HAPROXY_CERT_DIR, "haproxy_ip_crt": ip_default_certs()}

    def build(self, child_id: int, ctx: ServerContextVar) -> ConfigBuilderModel:
        result = super().build(child_id, ctx)
        result.config = rewrite_haproxy_cert_paths(result.config or "", with_default=serves_ip_addresses())
        return result

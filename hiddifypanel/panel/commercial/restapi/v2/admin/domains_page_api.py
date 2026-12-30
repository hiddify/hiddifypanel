"""Domains page API (admin v2): list, add (with detection), edit, order, certificates and gateway port checks.

Saving uses the same rules as the classic page (panel/domain_rules.py). Core configs (certs inline) are
rebuilt immediately via ``apply-users``; HAProxy / full gateway still needs Apply Configs
(``restart_mode: apply_config``).
"""

from __future__ import annotations

import functools
import ipaddress
import json
import re
from typing import Any

from apiflask import abort
from flask import request
from flask.views import MethodView
from flask_babel import gettext as _
from loguru import logger
from sqlalchemy.orm import selectinload

from hiddifypanel import admin_capabilities as caps
from hiddifypanel import g, hutils
from hiddifypanel.acme import renew as acme_renew
from hiddifypanel.acme import state as acme_state
from hiddifypanel.acme import store as acme_store
from hiddifypanel.auth import login_required
from hiddifypanel.cache import cache
from hiddifypanel.database import db
from hiddifypanel.hutils.network.server_ip_sync import is_own_ip_row
from hiddifypanel.models import Child, ConfigEnum, CustomProxy, CustomProxyMode, Domain, DomainType, FakeMode, Role, hconfig, set_hconfig
from hiddifypanel.models.domain import normalize_domain_name
from hiddifypanel.models.tls_store import TlsStore
from hiddifypanel.panel import domain_rules
from hiddifypanel.proxy_v3.context_vars.ports import GATEWAY_CLIENT_HTTP_PORT, GATEWAY_CLIENT_TLS_PORT
from hiddifypanel.proxy_v3.domain_mode_filter import domain_modes_use_reality
from hiddifypanel.proxy_v3.domain_proxy_options import REALITY_TERMINATION_SLUG, list_domain_proxy_options, proxy_mode_group

APPLY = "apply_config"
ROLES = {Role.super_admin, Role.admin, Role.agent}
DOMAIN_RE = re.compile(r"^(\*\.)?([A-Za-z0-9\-\.]+\.[a-zA-Z]{2,})$")


class _RequireModifyDomains:
    """Domains page: any admin role may open the API, but only with ``modify_domains``."""

    def dispatch_request(self, *args, **kwargs):
        caps.require(caps.MODIFY_DOMAINS)
        return super().dispatch_request(*args, **kwargs)


def clean_host(value: str) -> str:
    """A domain as typed (lowercased), or an IPv4 / IPv6 address in its standard form ("[2001:DB8:0::1]" → "2001:db8::1")."""
    name = (value or "").strip().lower()
    try:
        return str(ipaddress.ip_address(name.strip("[]")))
    except ValueError:
        return name


def is_host(name: str) -> bool:
    """A domain name, or any IPv4 / IPv6 address (the regex only took IPv6 written out in full)."""
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return bool(DOMAIN_RE.match(name))
# A domain's own TLS / HTTP port is not served by anything: the firewall redirects it to 443 / 80
# (services/firewall). So no process may listen on it, not even haproxy or rpxy-l4.
#: Settings whose ports belong to other services (a domain gateway port must not take them).
# Shadowsocks 2022 is a custom proxy: its port is reserved with the proxy (below), not this old setting.
# Keeping the setting here locked the v12 port after the proxy had moved to another one.
OTHER_SERVICE_PORTS = (
    ConfigEnum.wireguard_port,
    ConfigEnum.reality_port,
    ConfigEnum.special_port,
    ConfigEnum.naive_port,
    ConfigEnum.mieru_tcp_ports,
    ConfigEnum.kcp_ports,
)
#: Ports no gateway may use (system services, the panel's own internal ports).
SYSTEM_PORTS = {22, 53, 3306, 6379, 9000}


def _child_id() -> int:
    return Child.current().id


def _ports(value: Any) -> set[int]:
    out: set[int] = set()
    for part in re.split(r"[\s,;]+", str(value or "")):
        if part.isdigit() and 0 < int(part) < 65536:
            out.add(int(part))
    return out


def _enum(value):
    return value.value if hasattr(value, "value") else value


# ---------------------------------------------------------------------------------------------- rows


_CURVES = {"secp256r1": "P-256", "secp384r1": "P-384", "secp521r1": "P-521"}


@functools.lru_cache(maxsize=256)
def _cert_facts(pem: str) -> dict[str, Any]:
    """What the Domains page shows of a stored certificate beyond issuer and expiry: when it was issued, the names it
    covers, its key and the organisation that issued it. Empty when the PEM does not read."""
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives.asymmetric import ec, rsa
        from cryptography.x509.oid import NameOID

        c = x509.load_pem_x509_certificate(pem.encode())
    except Exception:
        return {}
    try:
        san = c.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        names = [*san.get_values_for_type(x509.DNSName), *(str(ip) for ip in san.get_values_for_type(x509.IPAddress))]
    except x509.ExtensionNotFound:
        names = []
    key = c.public_key()
    if isinstance(key, ec.EllipticCurvePublicKey):
        key_name = f"ECDSA {_CURVES.get(key.curve.name, key.curve.name)}"
    elif isinstance(key, rsa.RSAPublicKey):
        key_name = f"RSA {key.key_size}"
    else:
        key_name = type(key).__name__.replace("PublicKey", "").lstrip("_")
    org = c.issuer.get_attributes_for_oid(NameOID.ORGANIZATION_NAME)
    return {
        "issued_at": c.not_valid_before_utc.replace(tzinfo=None).isoformat() + "Z",
        "names": names[:20],
        "key": key_name,
        "ca": str(org[0].value) if org else "",
    }


def _tls_out(d: Domain) -> dict[str, Any]:
    cert = d.certificate
    facts = _cert_facts(cert.certificate) if cert and cert.certificate else {}
    return {
        "issued_at": facts.get("issued_at"),
        "names": facts.get("names", []),
        "key": facts.get("key", ""),
        "ca": facts.get("ca", ""),
        "fingerprint": (cert.fingerprint if cert else "") or "",
        "auto_renew": bool(cert.auto_renew) if cert else False,
        "status": d.tls_status,
        "needs_valid": bool(d.need_valid_ssl),
        "issuer": (cert.issuer if cert else "") or "",
        "expires_at": cert.expires_at.isoformat() + "Z" if cert and cert.expires_at else None,
        "updated_at": cert.updated_at.isoformat() + "Z" if cert and cert.updated_at else None,
        "error": (cert.last_renewal_error if cert else "") or "",
        "job": _cert_job(d),
        "ip_default": _ip_default(d),
    }


def _ip_default(d: Domain) -> bool | None:
    """For an IP address: does the certificate HAProxy sends without SNI (a browser opening the panel by this address)
    cover it? None for a name, while there is no default certificate yet, or while a renewal runs (it makes the shared
    one at its end: an address that just got its own certificate is not a problem yet)."""
    from hiddifypanel.acme import default_cert, issue as acme_issue, state as acme_state

    if not d.domain or "*" in d.domain or acme_issue.ip_of(d.domain) is None:
        return None
    if acme_state.renewal_busy():
        return None
    return default_cert.covers(d.domain)


def _panel_link(d: Domain) -> str | None:
    if d.fake_mode in (FakeMode.fake, FakeMode.reality, FakeMode.dns) or not d.domain or not d.is_accessible():
        return None
    from hiddifypanel.panel import hiddify

    host = d.domain.replace("*", hutils.random.get_random_string(5, 15)) if "*" in d.domain else d.domain
    try:
        return hiddify.get_account_panel_link(g.account, host)
    except Exception:
        return None


def _row_out(d: Domain) -> dict[str, Any]:
    try:
        extra = json.loads(d.extra_params or "{}")
    except ValueError:
        extra = {}
    return {
        "id": d.id,
        "domain": d.domain or "",
        "alias": d.alias or "",
        "mode": _enum(d.mode),
        "fake_mode": _enum(d.fake_mode),
        "sort_order": d.sort_order,
        "custom_proxy_ids": [p.id for p in (d.custom_proxies or []) if p and p.slug != REALITY_TERMINATION_SLUG],
        "show_domain_ids": [x.id for x in (d.show_domains or [])],
        "server_domain_id": d.server_domain_id,
        "download_domain_id": d.download_domain_id,
        "cdn_ip": d.cdn_ip or "",
        "resolve_ip": bool(d.resolve_ip),
        "ech": bool(d.ech),
        "servernames": d.servernames or "",
        "extra_params": json.dumps(extra, indent=2, ensure_ascii=False) if extra else "{}",
        "tls_port": d.tls_port,
        "http_port": d.http_port,
        "tls": _tls_out(d),
        "panel_link": _panel_link(d),
    }


def _domains(child_id: int) -> list[Domain]:
    return (
        Domain.query.filter(Domain.child_id == child_id)
        .options(selectinload(Domain.certificate).defer(TlsStore.private_key), selectinload(Domain.show_domains))
        .order_by((Domain.mode != DomainType.sub_link_only), *Domain.ordering())  # sub-link domains always on top
        .all()
    )


#: Custom proxy modes a domain can pick, and how the page groups them.
_PROXY_KIND = {
    CustomProxyMode.domains_l7_gateway: "l7",
    CustomProxyMode.domains_sni_gateway: "sni",
    CustomProxyMode.domains_dns_gateway: "dns",
    CustomProxyMode.ip: "ip",
    CustomProxyMode.domains_auto_public_ports: "ip",
    CustomProxyMode.domains_single_public_port: "ip",
}


def ip_based_allowed(mode, fake_mode) -> bool:
    """IP-based custom proxies (SSH, Hysteria, TUIC, WireGuard, ...) are offered for valid direct and relay domains: a relay
    passes the traffic on to this server, and those proxies take relay-valid among their domain modes."""
    return mode in (DomainType.direct, DomainType.relay) and fake_mode == FakeMode.valid


def _proxies_list(child_id: int) -> list[dict[str, Any]]:
    """Custom proxies a domain can use."""
    rows = (
        CustomProxy.query.filter(
            CustomProxy.child_id == child_id,
            CustomProxy.slug != REALITY_TERMINATION_SLUG,
            CustomProxy.mode.in_(list(_PROXY_KIND)),
        )
        .order_by(CustomProxy.sort_order, CustomProxy.name)
        .all()
    )
    return [
        {
            "id": p.id,
            "name": p.name,
            "slug": p.slug,
            "kind": _PROXY_KIND[p.mode],
            "group": proxy_mode_group(p.mode),
            "enabled": bool(p.enable),
            "reality": domain_modes_use_reality(p.domain_modes),
        }
        for p in rows
    ]


def _compatible_proxies(child_id: int) -> dict[str, list[int]]:
    """Which custom proxies fit each kind of domain (only the edit dialog needs it)."""
    enabled = CustomProxy.query.filter(CustomProxy.enable == True, CustomProxy.child_id == child_id).all()
    enabled = [proxy for proxy in enabled if proxy.enable]  # once: list_domain_proxy_options takes them as they are
    compatible = {}
    for mode in DomainType:
        for fake in FakeMode:
            ids = [o["id"] for o in list_domain_proxy_options(child_id=child_id, mode=mode, fake_mode=fake, enabled_proxies=enabled) if ip_based_allowed(mode, fake) or o["group"] != "ip_based"]
            compatible[f"{mode.value}:{fake.value}"] = ids
    return compatible


def _show_options(child_id: int) -> list[dict[str, Any]]:
    """Domains whose configs a domain can show: this panel's and its nodes' (not subscription-only ones)."""
    rows = (
        Domain.query.filter(Domain.mode != DomainType.sub_link_only)
        .options(selectinload(Domain.download_domain))
        .order_by(Domain.child_id, Domain.domain)
        .all()
    )
    out = []
    for d in rows:
        node = None if d.child_id == child_id else (d.child.name if d.child else str(d.child_id))
        download = d.download_domain.domain if d.download_domain else ""
        out.append({"id": d.id, "domain": d.domain or "", "alias": d.alias or "", "mode": _enum(d.mode), "fake_mode": _enum(d.fake_mode), "node": node, "download": download})
    return out


def _server_ips(child_id: int) -> list[dict[str, Any]]:
    """Every public address of this server, to put in the DNS record of a new domain (A for IPv4, AAAA for IPv6)."""
    from hiddifypanel.hutils.network.server_ip_sync import server_addresses

    return [{"ip": str(a.ip), "version": a.ip.version, "label": a.label, "gone": a.gone} for a in server_addresses(child_id)]


def _follow_domains_page(child_id: int, removed: str = "") -> None:
    """The server's IPs shown elsewhere follow this page (``removed``: one that was deleted or renamed)."""
    from hiddifypanel.hutils.network.server_ip_sync import follow_domains_page

    try:
        follow_domains_page(child_id, removed)
    except Exception as e:
        db.session.rollback()
        logger.warning(f"the server's IPs do not follow the Domains page yet: {e}")


def _list_out(child_id: int) -> dict[str, Any]:
    domains = _domains(child_id)
    return {
        "domains": [_row_out(d) for d in domains],
        "meta": {
            "ech_enabled": bool(hconfig(ConfigEnum.tls_ech_enable)),
            "cloudflare": bool(hconfig(ConfigEnum.cloudflare)),
            "has_sublink": any(d.mode == DomainType.sub_link_only for d in domains),
            "default_tls_port": GATEWAY_CLIENT_TLS_PORT,
            "default_http_port": GATEWAY_CLIENT_HTTP_PORT,
            "is_super_admin": g.account.role == Role.super_admin,
            "proxies": _proxies_list(child_id),
            "server_ips": _server_ips(child_id),
        },
        # Whose configs a domain can show: with every list (it is quick), so a domain just added is offered at once;
        # the options call takes seconds (the proxies that fit each kind of domain)
        "show_options": _show_options(child_id),
    }


# ---------------------------------------------------------------------------------------------- ports


def reserved_ports(child_id: int, *, kind: str, domain_id: int | None = None) -> dict[int, str]:
    """Ports a domain's gateway ``kind`` (tls/http) port must not use, with who uses them."""
    used: dict[int, str] = {p: "system" for p in SYSTEM_PORTS}
    for key in OTHER_SERVICE_PORTS:
        for p in _ports(hconfig(key)):
            used.setdefault(p, f"setting:{key.name}")
    # The gateway ports the panel itself serves (443 / 80; the old tls_ports / http_ports settings are not read).
    used.setdefault(GATEWAY_CLIENT_TLS_PORT, "gateway:tls")
    used.setdefault(GATEWAY_CLIENT_HTTP_PORT, "gateway:http")
    # A TLS port of one domain can not be the HTTP port of another one (same server), and the other way round.
    for d in Domain.query.filter(Domain.child_id == child_id).all():
        if d.id == domain_id:
            continue
        p = d.http_port if kind == "tls" else d.tls_port
        if p:
            used[int(p)] = f"domain:{d.domain}"
    # Custom proxies listening on their own ports.
    for proxy in CustomProxy.query.filter(CustomProxy.child_id == child_id).all():
        if proxy.mode in (CustomProxyMode.domains_l7_gateway, CustomProxyMode.domains_sni_gateway, CustomProxyMode.domains_dns_gateway, CustomProxyMode.no_inbound):
            continue
        if not proxy.enable:
            continue
        for p in [*(proxy.server_inbound_tcp_ports or []), *(proxy.server_inbound_udp_ports or [])]:
            for port in _ports(p):
                used.setdefault(port, f"proxy:{proxy.name}")
    return used


def port_owners(port: int) -> list[str] | None:
    """Processes listening on ``port`` (via root ``lsof``; any of them, haproxy and rpxy-l4 too), or None when it can not be checked."""
    from hiddifypanel.panel.run_commander import Command, commander

    try:
        out = commander(Command.port_owner, run_in_background=False, port=port) or ""
    except Exception as e:
        logger.warning(f"port owner check failed for {port}: {e}")
        return None
    return [line.strip() for line in out.splitlines() if line.strip()]


def port_problem(port: int | None, *, kind: str, child_id: int, domain_id: int | None = None, check_owner: bool = True) -> dict[str, Any] | None:
    """None when ``port`` is fine as this domain's ``kind`` gateway port; otherwise ``{code, detail}``."""
    default = GATEWAY_CLIENT_TLS_PORT if kind == "tls" else GATEWAY_CLIENT_HTTP_PORT
    if port in (None, 0, default):
        return None
    if not isinstance(port, int) or not 1 <= port <= 65535:
        return {"code": "invalid", "detail": ""}
    used = reserved_ports(child_id, kind=kind, domain_id=domain_id)
    if port in used:
        return {"code": "reserved", "detail": used[port]}
    if check_owner:
        owners = port_owners(port)
        if owners is None:
            return {"code": "unknown", "detail": ""}
        if owners:
            return {"code": "busy", "detail": ", ".join(owners)}
    return None


# ---------------------------------------------------------------------------------------------- certificates


def _cert_job(d: Domain) -> dict[str, Any] | None:
    job = acme_state.get_job(d.id)
    return job.to_dict() if job else None


def start_certificate(d: Domain) -> bool:
    """Ask for a real certificate in the background (the panel's ACME client); its state is kept for the page to poll."""
    if not acme_renew.can_issue(d):
        return False
    return acme_renew.start(d.id)


# ---------------------------------------------------------------------------------------------- saving


def _get_domain(domain_id: int) -> Domain:
    d = Domain.query.filter(Domain.id == domain_id, Domain.child_id == _child_id()).first()
    if not d:
        abort(404, "Domain not found")
    return d


def _ref(domain_id, child_id: int, *, cross_child: bool = False) -> Domain | None:
    if domain_id in (None, "", 0):
        return None
    q = Domain.query.filter(Domain.id == int(domain_id))
    if not cross_child:
        q = q.filter(Domain.child_id == child_id)
    ref = q.first()
    if not ref:
        abort(400, "Unknown domain reference")
    return ref


def _port_value(body: dict, key: str) -> int | None:
    value = body.get(key)
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        abort(400, f"{key} must be a number")


def _apply_body(d: Domain, body: dict[str, Any], child_id: int) -> None:
    if "domain" in body:
        name = clean_host(str(body.get("domain") or ""))
        if name and not is_host(name):
            abort(400, _("Should be a valid domain"))
        d.domain = name
    if "alias" in body:
        d.alias = str(body.get("alias") or "").strip()[:200]
    if "mode" in body:
        try:
            d.mode = DomainType(str(body["mode"]))
        except ValueError:
            abort(400, "Unknown domain mode")
    if "fake_mode" in body:
        try:
            d.fake_mode = FakeMode(str(body["fake_mode"]))
        except ValueError:
            abort(400, "Unknown TLS mode")
    if "custom_proxy_ids" in body:
        ids = [int(i) for i in body.get("custom_proxy_ids") or []]
        rows = CustomProxy.query.filter(CustomProxy.child_id == child_id, CustomProxy.id.in_(ids)).all() if ids else []
        if len(rows) != len(set(ids)):
            abort(400, "Unknown custom proxy")
        by_id = {p.id: p for p in rows}
        d.custom_proxies = [by_id[i] for i in dict.fromkeys(ids)]
    if d.custom_proxies and not ip_based_allowed(d.mode, d.fake_mode):
        # Another mode: IP-based proxies do not apply (only valid direct and relay domains use them).
        d.custom_proxies = [p for p in d.custom_proxies if _PROXY_KIND.get(p.mode) != "ip"]
    if "show_domain_ids" in body:
        ids = [int(i) for i in body.get("show_domain_ids") or []]
        d.show_domains = Domain.query.filter(Domain.id.in_(ids)).all() if ids else []
    if "server_domain_id" in body:
        d.server_domain = _ref(body.get("server_domain_id"), child_id)
    if "download_domain_id" in body:
        d.download_domain = _ref(body.get("download_domain_id"), child_id)
    for key in ("cdn_ip", "servernames"):
        if key in body:
            setattr(d, key, str(body.get(key) or "").strip())
    for key in ("resolve_ip", "ech"):
        if key in body:
            setattr(d, key, bool(body.get(key)))
    if "extra_params" in body:
        raw = body.get("extra_params")
        try:
            parsed = json.loads(raw) if isinstance(raw, str) and raw.strip() else (raw or {})
        except ValueError:
            abort(400, "Extra params must be valid JSON")
        if not isinstance(parsed, dict):
            abort(400, "Extra params must be a JSON object")
        text = json.dumps(parsed, ensure_ascii=False) if parsed else "{}"
        if len(text) > 2000:
            abort(400, "Extra params are too long")
        d.extra_params = text
    for key, kind in (("tls_port", "tls"), ("http_port", "http")):
        if key in body:
            port = _port_value(body, key)
            if problem := port_problem(port, kind=kind, child_id=child_id, domain_id=d.id):
                abort(400, f"{key}: {problem['code']} {problem['detail']}".strip())
            default = GATEWAY_CLIENT_TLS_PORT if kind == "tls" else GATEWAY_CLIENT_HTTP_PORT
            setattr(d, key, None if port in (None, 0, default) else port)


def _cores_after_domain_change() -> None:
    """Dump + reload xray / hiddify-core / … so new or changed domains (and their certs) are live in the cores."""
    hutils.apply_users.quick_apply_users(domain=True)


def _save(d: Domain, *, is_created: bool) -> list[str]:
    try:
        warnings = domain_rules.validate_domain(d, is_created=is_created)
    except domain_rules.DomainRuleError as e:
        db.session.rollback()
        abort(400, str(e))
    if not d.alias:
        d.alias = d.domain
    db.session.commit()
    if hconfig(ConfigEnum.first_setup):
        set_hconfig(ConfigEnum.first_setup, False)
    _cores_after_domain_change()
    return warnings


class DomainsPageApi(_RequireModifyDomains, MethodView):
    decorators = [login_required(ROLES)]

    def get(self):
        """Domains page: every domain in order, with TLS status and what the page needs to edit them"""
        from hiddifypanel.panel.fake_proxy_domains import sync_all_configs_to_domains

        sync_all_configs_to_domains(_child_id())  # Telegram / ShadowTLS / SS FakeTLS rows follow their settings
        return _list_out(_child_id())

    def post(self):
        """Add a domain (and ask for its certificate when it needs a real one)"""
        body = request.get_json(silent=True) or {}
        child_id = _child_id()
        existing = _domains(child_id)
        for pos, row in enumerate(existing):  # number the current order, the new domain goes last
            row.sort_order = pos
        d = Domain(child_id=child_id, domain="", alias="", mode=DomainType.direct, fake_mode=FakeMode.valid, cdn_ip="", servernames="", extra_params="{}")
        d.sort_order = len(existing)
        _apply_body(d, body, child_id)
        db.session.add(d)
        warnings = _save(d, is_created=True)
        _follow_domains_page(child_id)
        cert = start_certificate(d)
        return {"created_id": d.id, "certificate_requested": cert, "warnings": warnings, "restart_mode": APPLY, **_list_out(child_id)}


class DomainsPageOptionsApi(_RequireModifyDomains, MethodView):
    decorators = [login_required(ROLES)]

    def get(self):
        """What only the edit dialog needs, loaded when it opens: which proxies fit each kind of domain, and the domains a sub-link domain can show"""
        child_id = _child_id()
        return {"compatible": _compatible_proxies(child_id), "show_options": _show_options(child_id)}


class DomainsPageItemApi(_RequireModifyDomains, MethodView):
    decorators = [login_required(ROLES)]

    def patch(self, domain_id: int):
        """Edit a domain; a real certificate is asked for again when the name or mode changed"""
        d = _get_domain(domain_id)
        before = (d.domain, d.mode, d.fake_mode)
        _apply_body(d, request.get_json(silent=True) or {}, d.child_id)
        warnings = _save(d, is_created=False)
        _follow_domains_page(d.child_id, before[0] if d.domain != before[0] and is_own_ip_row(*before) else "")
        cert = start_certificate(d) if before != (d.domain, d.mode, d.fake_mode) and d.tls_status != "valid" else False
        return {"certificate_requested": cert, "warnings": warnings, "restart_mode": APPLY, **_list_out(d.child_id)}

    def delete(self, domain_id: int):
        """Remove a domain (at least one domain stays)"""
        d = _get_domain(domain_id)
        child_id = d.child_id
        if Domain.query.filter(Domain.child_id == child_id).count() <= 1:
            abort(400, _("at least one domain should exist"))
        try:
            warnings = domain_rules.before_delete(d)
        except domain_rules.DomainRuleError as e:
            abort(400, str(e))
        for other in Domain.query.filter(Domain.child_id == child_id).all():
            if other.server_domain_id == d.id:
                other.server_domain = None
        name = d.domain or ""
        own_ip = is_own_ip_row(name, d.mode, d.fake_mode)
        db.session.delete(d)
        db.session.commit()
        _follow_domains_page(child_id, name if own_ip else "")
        try:
            acme_store.remove_domain(name)
        except Exception as e:
            logger.warning(f"certificate of the deleted domain {name} not removed yet: {e}")
        _cores_after_domain_change()
        return {"warnings": warnings, "restart_mode": APPLY, **_list_out(child_id)}


def domain_problems(child_id: int) -> list[dict[str, Any]]:
    """What the Domains page marks on a row, for the notifications: a domain that needs a real certificate and has none
    that works (failed, its renewal failed, rate limited, expired, self-signed, missing). Not while one is being asked for."""
    out: list[dict[str, Any]] = []
    for d in _domains(child_id):
        if not d.need_valid_ssl or not d.domain:
            continue
        tls = _tls_out(d)
        job = tls["job"] or {}
        if job.get("state") == "running":
            continue
        error = (job.get("state") == "failed" and job.get("error")) or tls["error"] or ""
        status = tls["status"]
        if job.get("rate_limited") or str(error).startswith("rate limited"):
            kind = "rate_limited"
        elif error:
            kind = "renew_failed" if status == "valid" else "failed"
        elif status in ("expired", "self_signed", "missing", "invalid"):
            kind = status
        elif status == "valid" and tls["ip_default"] is False:
            kind = "not_default"  # valid, but a browser opening the panel by this IP gets another certificate
        else:
            continue
        out.append({"id": d.id, "domain": d.domain, "kind": kind, "status": status, "error": str(error)[:300]})
    return out


class DomainsPageProblemsApi(_RequireModifyDomains, MethodView):
    decorators = [login_required(ROLES)]

    def get(self):
        """Domains with a certificate problem (for the notifications; light, unlike the page's own list)"""
        return {"problems": domain_problems(_child_id())}


def _own_addresses(child_id: int, *, wait: bool = True) -> set[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    """What a domain of this server may point to: the addresses it has now, and the ones added by hand (e.g. a floating
    IP, which it can not see itself). Not the other found ones: they may be from before the server moved.
    ``wait``: look the address up from outside when that is due (seconds), instead of taking the last known one."""
    from hiddifypanel.models.server_ip import ServerIp

    mine = set(hutils.network.get_ips() if wait else hutils.network.get_ips_lazy())
    for row in ServerIp.query.filter(ServerIp.child_id == child_id, ServerIp.enabled.is_(True), ServerIp.is_auto.is_(False)).all():
        try:
            mine.add(ipaddress.ip_address(str(row.address).strip()))
        except ValueError:
            continue
    return mine


def _needs_dns(d: Domain) -> bool:
    """Not a name that is only sent as SNI (Fake, Reality, DNS), nor a relay reached by an IP or by its server domain."""
    if not d.domain or d.fake_mode != FakeMode.valid:
        return False
    return d.mode != DomainType.relay or not ((d.cdn_ip or "").strip() or d.usable_server_domain())


def domain_dns_problems(child_id: int) -> dict[str, Any]:
    """Domains that do not work in DNS any more (expired, or a direct one that points to another server now), and the
    ids of the ones that could not be checked now (the page asks again)."""
    from hiddifypanel.hutils.network import domain_dns

    hosts = {d.id: (domain_dns.wildcard_probe(d.domain), d.mode == DomainType.direct) for d in _domains(child_id) if _needs_dns(d)}
    mine = _own_addresses(child_id)
    db.session.commit()  # gives the database connection back: DNS can take many seconds
    found = domain_dns.check_hosts(hosts, mine)
    return {
        "problems": [{"id": key, **f} for key, f in found.items() if f["kind"] != "unknown"],
        "unknown": [key for key, f in found.items() if f["kind"] == "unknown"],
    }


class DomainsPageDnsApi(_RequireModifyDomains, MethodView):
    decorators = [login_required(ROLES)]

    def get(self):
        """Domains that have no DNS record or point to another server (asks DNS: seconds, so not part of the list)"""
        return domain_dns_problems(_child_id())


class DomainsPageOrderApi(_RequireModifyDomains, MethodView):
    decorators = [login_required(ROLES)]

    def put(self):
        """Save the order (the first domain is the panel's main one and comes first in configs)"""
        child_id = _child_id()
        ids = [int(i) for i in (request.get_json(silent=True) or {}).get("ids") or []]
        rows = {d.id: d for d in _domains(child_id)}
        if set(ids) != set(rows) or len(ids) != len(rows):
            abort(400, "The order must list every domain once")
        for pos, domain_id in enumerate(ids):
            rows[domain_id].sort_order = pos
        db.session.commit()
        # Client config lists are cached; without this they keep the previous domain order.
        cache.invalidate_all_cached_functions()
        return {"restart_mode": APPLY, **_list_out(child_id)}


class DomainsPageIpsApi(_RequireModifyDomains, MethodView):
    decorators = [login_required(ROLES)]

    def get(self, domain_id: int):
        """Where connections of the domain go now (its server domain or clean IP, else itself), and whether that is this
        server. ``own_ips``: the domain's own addresses when they go somewhere else, since its DNS mark is about those"""
        from hiddifypanel.hutils.network import domain_dns

        d = _get_domain(domain_id)
        target = d.get_server() or d.domain
        if not target:
            return {"domain": d.domain, "target": "", "ips": []}
        domain = d.domain
        names = [target, domain] if target != domain and _needs_dns(d) else [target]
        mine = _own_addresses(d.child_id, wait=False)
        db.session.commit()  # gives the database connection back: DNS can take many seconds
        # The same lookup as the page's DNS marks (a domain whose name servers are gone took the system's one a minute)
        found = [
            [{"ip": str(ip), "version": ip.version, "is_server_ip": ip in mine} for ip in ips]
            for ips in domain_dns.lookup_now(*map(domain_dns.wildcard_probe, names))
        ]
        return {"domain": domain, "target": target, "ips": found[0], "own_ips": found[1] if len(found) > 1 else None}


class DomainsPageDetectApi(_RequireModifyDomains, MethodView):
    decorators = [login_required(ROLES)]

    def post(self):
        """Guess how a domain is set up (points here directly, behind which CDN, or another site for REALITY)"""
        from hiddifypanel.hutils.network.domain_detect import detect_domain

        name = clean_host(normalize_domain_name(str((request.get_json(silent=True) or {}).get("domain") or "")))
        if not name or not is_host(name):
            abort(400, _("Should be a valid domain"))
        result = detect_domain(name.lstrip("*."))
        used = Domain.query.filter(Domain.domain == name, Domain.child_id == _child_id()).first()
        return {**result, "domain": name, "already_added": bool(used)}


class DomainsPageCertificateApi(_RequireModifyDomains, MethodView):
    decorators = [login_required(ROLES)]

    def get(self, domain_id: int):
        """Certificate status, and the state of a running request"""
        d = _get_domain(domain_id)
        db.session.refresh(d)
        return _tls_out(d)

    def post(self, domain_id: int):
        """Ask for a real certificate now"""
        d = _get_domain(domain_id)
        if not d.need_valid_ssl:
            abort(400, "This domain uses a decoy certificate")
        if "*" in (d.domain or ""):
            abort(400, "Wildcard domains get their certificate from the CDN")
        start_certificate(d)
        return _tls_out(d)


class DomainsPagePortCheckApi(_RequireModifyDomains, MethodView):
    decorators = [login_required(ROLES)]

    def get(self):
        """Can this port be a domain's TLS / HTTP gateway port? (free, or only used by haproxy / rpxy-l4)"""
        kind = request.args.get("kind", "tls")
        if kind not in ("tls", "http"):
            abort(400, "kind must be tls or http")
        try:
            port = int(request.args.get("port", ""))
        except ValueError:
            abort(400, "port must be a number")
        domain_id = request.args.get("domain_id", type=int)
        problem = port_problem(port, kind=kind, child_id=_child_id(), domain_id=domain_id)
        return {"port": port, "kind": kind, "ok": problem is None, **(problem or {})}

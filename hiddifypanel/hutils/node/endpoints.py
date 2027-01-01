"""Which address of a panel (a node, or the parent) to call: a direct domain first, a relay domain if no direct one answers,
a CDN domain if no relay one does.

A panel has several domains. The parent knows the domains of each of its nodes (they come with the registration and every sync); a
node learns the parent's domains from the parent (``parent_hosts`` in what the parent answers). ``NodeApiClient`` asks ``alternates`` for
the addresses to try and moves on to the next one when an address cannot be connected to (and does not try a dead one again for a minute).
"""

from __future__ import annotations

import ipaddress
import json
import threading
import time
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import urlparse

from flask import has_app_context
from loguru import logger

from hiddifypanel.cache import redis_client
from hiddifypanel.models.child import Child
from hiddifypanel.models.config import hconfig
from hiddifypanel.models.config_enum import ConfigEnum
from hiddifypanel.models.domain import Domain, DomainType, FakeMode

#: The order of the domains to try: direct, relay, cdn, and the sub link only domains last. A worker domain does not serve the panel's API.
RANK: dict[DomainType, int] = {DomainType.direct: 0, DomainType.relay: 1, DomainType.cdn: 2, DomainType.sub_link_only: 3}
MODE_NAME: dict[DomainType, str] = {DomainType.direct: "direct", DomainType.relay: "relay", DomainType.cdn: "cdn", DomainType.sub_link_only: "sub_link_only"}
_RANK_BY_NAME: dict[str, int] = {MODE_NAME[m]: r for m, r in RANK.items()}

#: An address that could not be connected to is not tried first for this long.
DOWN_SECONDS = 60.0
PARENT_HOSTS_KEY = "node:parent-hosts"
NODE_HOSTS_KEY = "node:hosts"


@dataclass(frozen=True)
class PanelHost:
    domain: str
    mode: str  # "direct" | "relay" | "cdn" | "sub_link_only"


def usable_hosts(domains: Iterable[Domain]) -> list[PanelHost]:
    """The domains the panel's API can be reached on, best first (direct, relay, cdn, sub link only; inside each the admin's own order).
    Only a domain with a valid certificate (not self-signed, not expired, not missing) is one: the other side checks it."""
    rows = [d for d in domains if d.mode in RANK and d.fake_mode == FakeMode.valid and d.tls_status == "valid" and d.domain and "*" not in d.domain]
    rows.sort(key=lambda d: (RANK[d.mode], *Domain.panel_order_key(d)))
    seen: set[str] = set()
    hosts: list[PanelHost] = []
    for d in rows:
        name = d.domain.strip().lower()
        if name not in seen:
            seen.add(name)
            hosts.append(PanelHost(name, MODE_NAME[d.mode]))
    return hosts


def own_hosts(child_id: int | None = None) -> list[PanelHost]:
    """This panel's domains that the other side can call, best first."""
    cid = Child.current().id if child_id is None else child_id
    return usable_hosts(Domain.query.filter(Domain.child_id == cid).all())


def best_own_host() -> str | None:
    """The address a new node is given to call this panel back. A direct domain only when its DNS points at this
    server: after a restore on new servers, a domain still pointing at the old server has a valid certificate too, and a
    node given it registered with the old panel (or waited for a dead one). A relay or CDN domain cannot be checked.
    None when no domain fits (the caller then takes the address the admin is using)."""
    from hiddifypanel import hutils

    hosts = own_hosts()
    own = set(hutils.network.get_ips())
    for host in hosts:
        if host.mode != "direct":
            return host.domain
        try:
            if not own or hutils.network.get_domain_ips_cached(host.domain) & own:
                return host.domain
        except Exception:
            continue
        logger.warning(f"{host.domain} does not point at this server: not given to nodes as the panel's address")
    return None


def url_host(host: str) -> str:
    """``host`` as it goes into a URL: an IPv6 address in brackets and in its short form (``https://[2001:db8::1]/``),
    with or without brackets given, also with a port (``[2001:DB8:0::1]:8443`` -> ``[2001:db8::1]:8443``); an IPv4
    address without brackets; a name as it is. (A panel's addresses are public: an address with a zone, a link-local
    one, is left as it is.)"""
    name, port = host, ""
    if host.startswith("[") and "]:" in host:
        name, _, port = host.rpartition(":")
        port = f":{port}"
    try:
        ip = ipaddress.ip_address(name.strip("[]"))
    except ValueError:
        return host
    if ip.version == 4:
        return f"{ip}{port}"
    return f"[{ip}]{port}" if not getattr(ip, "scope_id", None) else host


def host_key(host_or_url: str) -> str:
    """One form of a host, to tell two writings of the same one apart: lower case, an IPv6 address short and without
    brackets, the port dropped. ``host_or_url``: a host (``[2001:db8:0::1]:443``, ``Panel.example.com``) or a URL.
    Never raises: what cannot be read is only lowercased."""
    text = host_or_url.strip()
    netloc = text.split("//", 1)[1] if "//" in text else text
    netloc = netloc.split("/", 1)[0]
    try:  # a bare address, IPv6 too (urlparse would take 2001:db8::1 for the host 2001 with a port)
        return str(ipaddress.ip_address(netloc.strip("[]")))
    except ValueError:
        pass
    try:
        name = urlparse(f"//{netloc}").hostname or netloc
    except ValueError:  # brackets around something that is no address
        name = netloc
    name = name.strip("[]").lower()
    try:
        return str(ipaddress.ip_address(name))
    except ValueError:
        return name


def _address_key(host_or_url: str) -> str:
    """host_key() and the port when it is not 443: https://panel.example.com:8443/ and https://panel.example.com/ are
    two addresses to try, https://[2001:db8:0::1]:443/ and https://[2001:db8::1]/ one."""
    text = host_or_url.strip()
    try:
        port: int | str | None = urlparse(text if "//" in text else f"//{text}").port
    except ValueError:  # an IPv6 address written without brackets (no port), or a port that is no number: never 443
        netloc = (text.split("//", 1)[1] if "//" in text else text).split("/", 1)[0]
        port = "?" if "]:" in netloc or netloc.count(":") == 1 else None
    # an IPv6 address in brackets: 2001:db8::1 on 8443 is not the address 2001:db8::1:8443
    return url_host(host_key(text)) + (f":{port}" if port is not None and port != 443 else "")


def base_url(host: str, admin_path: str) -> str:
    return f"https://{url_host(host)}/{admin_path.strip('/')}/"


def ordered_bases(primary: str, hosts: list[PanelHost], admin_path: str) -> list[str]:
    """``primary`` and the addresses of ``hosts``, best first. A primary on a host that is in ``hosts`` takes that host's place in the
    order; a primary that is not (an IP, an old address) is tried first: it is the one that worked when the panel was added."""
    primary = primary.rstrip("/") + "/"
    primary_host = _address_key(primary)
    keyed = [(_address_key(h.domain), h) for h in hosts]
    bases: list[str] = []
    if primary_host not in {key for key, _ in keyed}:
        bases.append(primary)
    for key, h in keyed:
        url = primary if key == primary_host else base_url(h.domain, admin_path)
        if url not in bases:
            bases.append(url)
    return bases or [primary]


# --------------------------------------------------------------------------- what the parent tells its nodes, and a node its parent


def remember_parent_hosts(hosts: Iterable[PanelHost]) -> None:
    """A node keeps the parent's domains, to move on to another one when the one it uses is down."""
    try:
        redis_client.set(PARENT_HOSTS_KEY, json.dumps([{"domain": h.domain, "mode": h.mode} for h in hosts]))
    except Exception:  # noqa: BLE001  the list is a help, never a reason to fail
        logger.warning("could not keep the parent's domains")


def _read_hosts(key: str) -> list[PanelHost]:
    try:
        raw = redis_client.get(key)
        rows = json.loads(raw) if raw else []
    except Exception:  # noqa: BLE001
        return []
    hosts = [PanelHost(str(r["domain"]), str(r["mode"])) for r in rows if isinstance(r, dict) and r.get("mode") in _RANK_BY_NAME and r.get("domain")]
    return sorted(hosts, key=lambda h: _RANK_BY_NAME[h.mode])


def parent_hosts() -> list[PanelHost]:
    return _read_hosts(PARENT_HOSTS_KEY)


def forget_node_hosts(node_unique_id: str) -> None:
    try:
        redis_client.delete(f"{NODE_HOSTS_KEY}:{node_unique_id}")
    except Exception:  # noqa: BLE001
        logger.warning("could not forget the domains of a removed node")


def remember_node_hosts(node_unique_id: str, hosts: Iterable[PanelHost]) -> None:
    """The parent keeps the domains a node says it can be called on (the node knows which of its certificates are valid)."""
    try:
        redis_client.set(f"{NODE_HOSTS_KEY}:{node_unique_id}", json.dumps([{"domain": h.domain, "mode": h.mode} for h in hosts]))
    except Exception:  # noqa: BLE001
        logger.warning("could not keep the domains of a node")


def node_hosts(node_unique_id: str) -> list[PanelHost]:
    return _read_hosts(f"{NODE_HOSTS_KEY}:{node_unique_id}")


# --------------------------------------------------------------------------- the addresses to call


def alternates(base: str) -> list[str]:
    """Every address of the panel at ``base`` to try, best first. Just ``base`` when it is not a panel this one knows more about."""
    primary = base.rstrip("/") + "/"
    if not has_app_context():
        return [primary]
    try:
        host = urlparse(primary).netloc.lower()
        child = _node_at(host)
        if child is not None:  # we are the parent: the domains the node said it can be called on
            hosts = node_hosts(child.unique_id)
            path = hconfig(ConfigEnum.proxy_path_admin, child.id) or urlparse(primary).path
            return ordered_bases(primary, hosts, path)
        parent = (hconfig(ConfigEnum.parent_panel, 0) or "").strip()
        if parent and _address_key(parent) == _address_key(primary):  # we are a node: the parent's domains
            return ordered_bases(primary, parent_hosts(), urlparse(primary).path)
    except Exception:  # noqa: BLE001  without the extra addresses it still works with the one it was given
        logger.exception("could not list the other addresses of a panel")
    return [primary]


def _node_at(host: str) -> Child | None:
    """The node (of this parent) that has ``host`` as its address or as one of its domains."""
    by_url = Child.query.filter(Child.node_base_url.like(f"https://{host}/%") | (Child.node_base_url == f"https://{host}")).first()
    if by_url is not None:
        return by_url
    # a domain row has no brackets: [2001:db8::1] is stored as 2001:db8::1. A host on another port than 443 is another
    # panel than the one with that domain, as before (a domain row has no port).
    if _address_key(host) != url_host(host_key(host)):
        return None
    domain = Domain.query.filter(Domain.domain.in_({host_key(host), host.strip("[]")}), Domain.child_id != 0).first()
    return Child.by_id(domain.child_id) if domain is not None else None


# --------------------------------------------------------------------------- what is down


_down_until: dict[str, float] = {}
_lock = threading.Lock()
#: Shared by every worker of the panel (each one used to find a dead node on its own, with a timeout of its own).
DOWN_KEY = "node:down:"


def _host(url: str) -> str:
    """The host:port an address is reached at (a panel's bases share it)."""
    return urlparse(url if "//" in url else f"https://{url}").netloc.lower() or url


def mark_down(base: str) -> None:
    with _lock:
        _down_until[_host(base)] = time.monotonic() + DOWN_SECONDS
    try:
        redis_client.set(DOWN_KEY + _host(base), "1", ex=int(DOWN_SECONDS))
    except Exception:  # Redis is only a hint here
        pass


def mark_up(base: str) -> None:
    with _lock:
        _down_until.pop(_host(base), None)
    try:
        redis_client.delete(DOWN_KEY + _host(base))
    except Exception:
        pass


def is_down(url: str) -> bool:
    """Whether ``url``'s host could not be connected to in the last DOWN_SECONDS (by any worker)."""
    host = _host(url)
    with _lock:
        if _down_until.get(host, 0.0) > time.monotonic():
            return True
    try:
        return bool(redis_client.exists(DOWN_KEY + host))
    except Exception:
        return False


def all_down(bases: list[str]) -> bool:
    return bool(bases) and all(is_down(b) for b in bases)


def live_first(bases: list[str]) -> list[str]:
    """``bases`` in their order, with the ones that failed in the last minute after the others."""
    down = {b for b in bases if is_down(b)}
    return [b for b in bases if b not in down] + [b for b in bases if b in down]

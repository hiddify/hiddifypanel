from __future__ import annotations

import ipaddress
import time
from collections.abc import Iterable
from typing import TypedDict

from pydantic import BaseModel, ConfigDict, Field, field_validator

from hiddifypanel.hutils import domain_label
from hiddifypanel import hutils
from hiddifypanel.hutils.network.auto_ip_selector import split_pattern
from hiddifypanel.hutils.network.domain_dns import wildcard_probe
from hiddifypanel.hutils.proxy import random_or_none
from hiddifypanel.models import Domain, DomainType, FakeMode
from hiddifypanel.models.config import hconfig
from hiddifypanel.models.config_enum import ConfigEnum
from hiddifypanel.models.domain import FAKE_PROXY_MODES
from hiddifypanel.proxy_v3 import tls_fragment as tls_fragment_mod

from .cert import CertVar
from .ip import IPVar
from .json_map import JsonMap

DEFAULT_MAX_PROXY_IPS_PER_VERSION = 3


class _ExtractedSniHost(TypedDict):
    sni: str
    host: str


class DomainIPVar(BaseModel):
    model_config = ConfigDict(extra="ignore", arbitrary_types_allowed=True)

    id: int | None = None
    name: str = ""
    ips: IPVar = Field(default_factory=IPVar.empty)
    host: str = ""
    sni: str = ""
    port: int = 443
    #: Gateway ports clients use for this domain's SNI / L7 proxies (Domains page → Advanced).
    tls_port: int = 443
    http_port: int = 80

    mode: DomainType
    fake_mode: FakeMode = FakeMode.valid
    alias: str = ""
    need_valid_ssl: bool = True
    child_id: int = 0
    ech: bool = False
    echinfo: str = ""
    resolve_ip: bool = False
    has_server_domain: bool = False
    has_cdn_ip: bool = False

    cert: CertVar = Field(default_factory=CertVar.empty)
    download: DomainIPVar | None = None
    dst_server: str | None = None
    extra_params: JsonMap = Field(default_factory=JsonMap)

    #: Resolved TLS fragment → FinalMask (CDN/worker); see ``proxy_v3.tls_fragment``.
    tls_fragment_mode: str = "inherit"
    tls_fragment_enable: bool = False
    tls_fragment_packets: str = tls_fragment_mod.DEFAULT_PACKETS
    tls_fragment_lengths: list[str] = Field(default_factory=lambda: list(tls_fragment_mod.DEFAULT_LENGTHS))
    tls_fragment_delays: list[str] = Field(default_factory=lambda: list(tls_fragment_mod.DEFAULT_DELAYS))
    tls_fragment_max_split: str = tls_fragment_mod.DEFAULT_MAX_SPLIT

    custom_proxy_ids: set[int] = Field(default_factory=set)

    @field_validator("extra_params", mode="before")
    @classmethod
    def _coerce_extra_params(cls, value: object) -> JsonMap:
        return JsonMap.from_any(value)

    @property
    def extra(self) -> JsonMap:
        """Alias for ``extra_params`` (legacy templates)."""
        return self.extra_params

    @property
    def tricks(self) -> JsonMap:
        """``extra_params.tricks`` (finalmask, tls_fragment, …)."""
        raw = self.extra_params.get("tricks") if isinstance(self.extra_params, dict) else None
        return JsonMap.from_any(raw if isinstance(raw, dict) else {})

    @property
    def finalmask(self) -> object:
        """FinalMaskObject for hiddify-core / xray clients (``tricks.finalmask``)."""
        return tls_fragment_mod.finalmask_of(self.extra_params, domain_mode=self.mode)

    @property
    def link_fragment(self) -> str | None:
        """The finalmask's TLS fragment as the share-link ``fragment=`` value, for apps that do not read ``fm``."""
        return tls_fragment_mod.link_fragment_of(self.finalmask)

    @property
    def special(self) -> bool:
        return self.fake_mode == FakeMode.reality

    def is_reality(self) -> bool:
        return self.fake_mode == FakeMode.reality

    def is_fake_tls(self) -> bool:
        return self.fake_mode == FakeMode.fake

    def is_sub_link_only(self) -> bool:
        return self.mode == DomainType.sub_link_only

    def is_fake_proxy(self) -> bool:
        return self.fake_mode in FAKE_PROXY_MODES

    def support_telegram_webproxy(self) -> bool:
        """Served by telemt's Telegram web proxy (HAProxy -> telemt, a vhost per host): a real (valid) domain name, not an IP."""
        if self.fake_mode != FakeMode.valid or not self.name:
            return False
        try:
            ipaddress.ip_address(self.name.strip("[]"))
            return False
        except ValueError:
            pass
        if self.cert.is_trusted:
            return True
        return False

    def uses_public_edge_tls(self) -> bool:
        """CDN/worker: the client sees the CDN edge cert, not the origin cert in tls_store."""
        return self.mode in (DomainType.cdn, DomainType.worker)

    def has_domain_fronting(self) -> bool:
        if not self.uses_public_edge_tls():
            return False
        return _is_fronting(self.sni, self.name)

    @property
    def allow_insecure(self) -> bool:
        if self.uses_public_edge_tls():
            # Pin only the probed edge cert when SNI is a fronting hostname.
            return self.has_domain_fronting()
        if self.cert is None:
            return False
        return (not self.cert.valid_cert) or self.cert.self_signed

    @classmethod
    def from_name(cls, name: str, *, child_id: int = 0) -> DomainIPVar:
        hostname = str(name or "example.com").strip().lower()
        return cls(
            name=hostname,
            host=hostname,
            sni=hostname,
            mode=DomainType.direct,
            fake_mode=FakeMode.valid,
            child_id=child_id,
        )

    @classmethod
    def from_domain(cls, domain_db: Domain) -> DomainIPVar:

        extracted_data = sni_host_ip_extractor(domain_db)
        hostname = str(domain_db.domain or "").lower()
        sni = extracted_data["sni"] or hostname
        extra = JsonMap.from_any(domain_db.extra_params_json())
        ips = get_ips(domain_db)
        server_host = domain_db.get_server()
        cert = _client_cert_for_domain(domain_db, hostname=hostname, sni=sni, connect_host=server_host or hostname)
        frag = tls_fragment_mod.resolve(domain_mode=domain_db.mode, extra=extra)
        var = cls(
            id=domain_db.id,
            name=hostname,
            host=extracted_data["host"] or hostname,
            sni=sni,
            dst_server=server_host,
            mode=domain_db.mode,
            fake_mode=domain_db.fake_mode,
            alias=domain_label.for_domain(domain_db),
            need_valid_ssl=bool(domain_db.need_valid_ssl),
            child_id=int(domain_db.child_id or 0),
            ech=bool(domain_db.ech) and domain_db.mode.is_cdn(),
            echinfo=_resolve_domain_ech(domain_db, sni="" if sni == extracted_data["host"] else sni),
            cert=cert,
            extra_params=extra,
            tls_fragment_mode=str(frag["mode"]),
            tls_fragment_enable=bool(frag["enable"]),
            tls_fragment_packets=str(frag["packets"]),
            tls_fragment_lengths=list(frag["lengths"]),
            tls_fragment_delays=list(frag["delays"]),
            tls_fragment_max_split=str(frag["maxSplit"]),
            resolve_ip=bool(domain_db.resolve_ip),
            has_server_domain=bool(domain_db.usable_server_domain()),
            has_cdn_ip=bool((domain_db.cdn_ip or "").strip()),
            custom_proxy_ids=set(domain_db.custom_proxy_ids),
            ips=ips,
            tls_port=int(domain_db.tls_port or 443),
            http_port=int(domain_db.http_port or 80),
        )
        if domain_db.download_domain:
            var.download = cls.from_domain(domain_db.download_domain)
        else:
            # Same-domain download without a self-reference (breaks pydantic model_dump).
            var.download = var.model_copy(update={"download": None})

        return var

    def server(self, force_ip: bool = False) -> str:
        """The client's address: the domain name, unless "Resolve IP" is on or the name can't be dialed (a fake/reality
        domain, or, with ``force_ip`` for the IP-mode proxies, a wildcard or empty name)."""
        dst_domain = self.dst_server if isinstance(self.dst_server, str) and self.dst_server else (self.host or self.name or "")
        if self.has_server_domain:
            return dst_domain
        if is_ip_address(dst_domain):
            return strip_ip_brackets(dst_domain)
        if self.resolve_ip or self.fake_mode != FakeMode.valid:
            return prefer_ipv4_server(self.ips, dst_domain)
        if force_ip and (not dst_domain or "*" in dst_domain):
            return prefer_ipv4_server(self.ips, dst_domain)
        return dst_domain

    def server_ip(self) -> str:
        """The client's address as an IP when one is known, for clients that fail when they cannot resolve the name
        (mieru in Hiddify <= 5.5.5)."""
        server = self.server(force_ip=True)
        return server if is_ip_address(server) else prefer_ipv4_server(self.ips, server)

    @property
    def keeps_dst_server(self) -> bool:
        return self.has_server_domain or self.has_cdn_ip

    @property
    def ip_version(self) -> str:
        """IP4/IP6 when this outbound's server is an address, else empty."""
        return ip_version_label(self.server())


def cap_ipvar(ips: IPVar, *, only_ipv4: bool = False, max_per_version: int = DEFAULT_MAX_PROXY_IPS_PER_VERSION) -> IPVar:
    limit = max(1, int(max_per_version or DEFAULT_MAX_PROXY_IPS_PER_VERSION))
    v4 = list(ips.ipsv4)[:limit]
    v6 = [] if only_ipv4 else list(ips.ipsv6)[:limit]
    return IPVar(ipsv4=set(v4), ipsv6=set(v6))


def prefer_ipv4_server(ips: IPVar | None, fallback: str) -> str:
    if ips:
        return random_or_none(list(ips.ipsv4)) or random_or_none(list(ips.ipsv6)) or fallback
    return fallback


def strip_ip_brackets(value: str) -> str:
    text = str(value or "").strip()
    if text.startswith("[") and text.endswith("]"):
        return text[1:-1]
    return text


def is_ip_address(value: str | None) -> bool:
    text = strip_ip_brackets(str(value or ""))
    if not text:
        return False
    try:
        ipaddress.ip_address(text)
        return True
    except ValueError:
        return False


#: The label of a host is asked for once per proxy of a subscription (hundreds of times), and the DNS answer behind it is
#: in Redis: each worker keeps the label for a moment instead of asking again.
_LABEL_TTL = 30.0
_labels: dict[str, tuple[float, str]] = {}


def ip_version_label(host: str) -> str:
    now = time.monotonic()
    kept = _labels.get(host)
    if kept is not None and now < kept[0]:
        return kept[1]
    if len(_labels) > 5000:
        _labels.clear()
    label = _ip_version_label(host)
    _labels[host] = (now + _LABEL_TTL, label)
    return label


def _ip_version_label(host: str) -> str:
    # Asked for one host after another while a subscription is written: it must not wait for DNS here
    ips = hutils.network.get_domain_ips_lazy(host)
    has_ipv4 = any(isinstance(ip, ipaddress.IPv4Address) for ip in ips)
    has_ipv6 = any(isinstance(ip, ipaddress.IPv6Address) for ip in ips)
    if has_ipv4 and has_ipv6:
        return "IP4/6"
    if has_ipv4:
        return "IP4"
    if has_ipv6:
        return "IP6"
    return ""


def server_ip_candidates(domain: DomainIPVar) -> list[tuple[str, str]]:
    ips = domain.ips or IPVar.empty()
    out: list[tuple[str, str]] = []
    for ip in sorted(ips.ipsv4):
        out.append(("ip4", ip))
    for ip in sorted(ips.ipsv6):
        out.append(("ip6", ip))
    return out


def _keeps_hostname(domain: DomainIPVar) -> bool:
    """A dialable hostname with ``resolve_ip`` off is left for the client to resolve."""
    if domain.resolve_ip or domain.fake_mode != FakeMode.valid:
        return False
    host = domain.dst_server or ""
    return bool(host) and "*" not in host and not is_ip_address(host)


def expand_sni_domain_servers(domain: DomainIPVar) -> list[DomainIPVar]:
    """One client domain per server IP when no ``server_domain`` or ``cdn_ip`` is bound
    and the domain's ``resolve_ip`` is on (or its name can't be dialed)."""
    if domain.keeps_dst_server or _keeps_hostname(domain):
        return [domain]

    candidates = server_ip_candidates(domain)
    if not candidates:
        return [domain]

    multi = len(candidates) > 1
    expanded: list[DomainIPVar] = []
    for version, ip in candidates:
        alias = (domain.alias or domain.name or "").strip()
        if multi and alias:
            alias = f"{alias} {version}"
        update: dict = {
            "dst_server": ip,
            "has_server_domain": False,
        }
        if alias:
            update["alias"] = alias
        if not domain.resolve_ip:
            update["ips"] = IPVar.from_strings(ip)
        expanded.append(domain.model_copy(update=update))
    return expanded


def _dns_names(domain_db: Domain) -> list[str]:
    """The names whose addresses ``get_ips`` may ask DNS for."""
    if sd := domain_db.usable_server_domain():
        return [str(sd.domain or "")]
    clean = split_pattern.split((domain_db.cdn_ip or "").strip())
    names = [part for part in clean if "." in part and "/" not in part and not is_ip_address(part)]  # the rest: addresses, ranges and operators' codes
    if names or any("/" in part or is_ip_address(part) for part in clean):
        return names
    name = str(domain_db.domain or "")
    return [name] if domain_db.fake_mode == FakeMode.valid and domain_db.mode.name_is_real() and "*" not in name else []


def _ech_names(domain_db: Domain) -> list[str]:
    """The names ``_resolve_domain_ech`` may ask for."""
    if not domain_db.ech or not domain_db.mode.is_cdn():
        return []
    return [wildcard_probe(str(domain_db.domain or "")), *split_pattern.split((domain_db.servernames or "").strip())]


def from_domains(rows: Iterable[Domain]) -> list[DomainIPVar]:
    """``DomainIPVar.from_domain`` of each row, with DNS asked for all of them at once."""
    rows = list(rows)
    asked = [d for row in rows for d in (row, row.download_domain) if d is not None]
    net = hutils.network
    net.warm_up(net.get_domain_ips_cached, [name for d in asked for name in _dns_names(d)], net.DOMAIN_IPS_SECONDS + 2)
    net.warm_up(net.get_domain_ech_info, [name for d in asked for name in _ech_names(d)], 20)
    return [DomainIPVar.from_domain(row) for row in rows]


def get_ips(domain_db: Domain) -> IPVar:
    ips = IPVar.empty()
    if sd := domain_db.usable_server_domain():
        ips.merge(hutils.network.get_domain_ips_cached(sd.domain))
    else:
        if cdn_ip := domain_db.auto_cdn_ip():
            ips.merge(_ips_for_host(cdn_ip[0]))
        elif domain_db.fake_mode != FakeMode.valid:
            ips.merge(hutils.network.get_ips())
        elif domain_db.mode.name_is_real():
            hostname = str(domain_db.domain or "")
            if hostname and "*" not in hostname:
                ips.merge(hutils.network.get_domain_ips_cached(hostname))
            if not ips.ips and domain_db.mode.is_direct():
                ips.merge(hutils.network.get_ips())
        elif domain_db.mode.is_direct():
            ips.merge(hutils.network.get_ips())

    return cap_ipvar(ips, only_ipv4=hconfig(ConfigEnum.only_ipv4) or not hutils.network.kernel_ipv6_available(), max_per_version=hconfig(ConfigEnum.max_proxy_ips_per_version))


def _ips_for_host(host: str) -> IPVar:
    parsed = IPVar.from_strings(host)
    if parsed.ips:
        return parsed
    ips = IPVar.empty()
    ips.merge(hutils.network.get_domain_ips_cached(host))
    return ips


def _is_fronting(sni: str, name: str) -> bool:
    """SNI differs from the domain; a wildcard name (*.example.com) matches its own random subdomain."""
    sni = (sni or "").strip().lower()
    name = (name or "").strip().lower()
    if not sni or sni == name:
        return False
    if name.startswith("*."):
        return not (sni.endswith(name[1:]) and len(sni) > len(name) - 1)
    return True


#: No further address of a CDN is tried after this long (the configs wait for it)
EDGE_SECONDS = 4


def _edge_pins(host: str, sni: str) -> tuple[str, str]:
    """``get_tls_peer_pins`` by address (a connection by name looks it up without a time limit): an IPv4 and an IPv6 one,
    since the server may have only one of them, then another IPv4 one."""
    ips = [] if "*" in host else sorted(hutils.network.get_domain_ips_cached(host.strip("[]")), key=lambda ip: (ip.version, ip))
    ipv4, ipv6 = [ip for ip in ips if ip.version == 4], [ip for ip in ips if ip.version == 6]
    start = time.monotonic()
    for ip in [*ipv4[:1], *ipv6[:1], *ipv4[1:2]]:
        if time.monotonic() - start > EDGE_SECONDS:
            break
        pin, spki = hutils.network.get_tls_peer_pins(str(ip), sni)
        if pin:
            return pin, spki
    return "", ""


def _client_cert_for_domain(domain_db: Domain, *, hostname: str, sni: str, connect_host: str) -> CertVar:
    """Client TLS material: origin cert, except CDN/worker which must not pin origin.

    Domain fronting (SNI != hostname) probes the edge leaf and pins that instead.
    """
    origin = CertVar.for_domain(domain_db)
    if domain_db.fake_mode != FakeMode.valid:
        return origin
    if domain_db.mode not in (DomainType.cdn, DomainType.worker):
        return origin

    if not _is_fronting(sni, hostname):
        return origin.model_copy(update={"pinnedPeerCertSha256": [], "public_key_sha256": ""})
    pin, spki = _edge_pins(connect_host, sni)
    if not pin:
        return origin.model_copy(update={"pinnedPeerCertSha256": [], "public_key_sha256": ""})
    return origin.model_copy(update={"pinnedPeerCertSha256": [pin], "public_key_sha256": spki or ""})


def sni_host_ip_extractor(domain_db: Domain) -> _ExtractedSniHost:
    sni = host = domain_db.domain.replace("*", hutils.random.get_random_string(5, 15))
    if all_snis := split_pattern.split((domain_db.servernames or "").strip()):
        if domain_db.fake_mode == FakeMode.reality:
            sni = all_snis[0]
        else:
            sni = random_or_none(all_snis) or sni

    return {"sni": sni, "host": host}


def _resolve_domain_ech(domain_db: Domain, *, sni: str = "") -> str:
    """ECH config for the domain toggle: try hostname then SNI (legacy attach_domain_ech uses SNI)."""
    if not domain_db.ech or not domain_db.mode.is_cdn():
        return ""

    hostname = wildcard_probe(str(domain_db.domain or ""))  # the same name each time: its answer is cached
    seen: set[str] = set()
    for candidate in (hostname, sni):
        name = str(candidate or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        if ech := hutils.network.get_domain_ech_info(name):
            return ech
    return ""

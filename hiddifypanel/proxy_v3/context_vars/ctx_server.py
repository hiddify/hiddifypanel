from __future__ import annotations

from collections.abc import Iterator

from pydantic import BaseModel, ConfigDict, Field

from hiddifypanel.models.custom_proxy import CustomProxyMode

from .cert import CertVar, vpn_certificate
from .domain import DomainIPVar
from .hconfig import HConfigVar
from ..outbounds import OutboundsVar
from ..torrent_block import TORRENT_BLOCK, TorrentBlockVar
from .ip import IPVar
from .proxy import ProxyDomainVar, ServerBuilderProxyVar
from .server_platform_var import ServerPlatformVar
from .user import UserVar


class ServerContextVar(BaseModel):
    """Typed server-side template context."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    child_id: int = 0
    users: list[UserVar]
    inactive_users: list[UserVar]
    domains: list[DomainIPVar]
    hconfig: HConfigVar
    proxies: list[ServerBuilderProxyVar]
    ips: IPVar
    platform: ServerPlatformVar | None = None
    client_proxy_tags: list[str] = Field(default_factory=list)
    shared_cert: CertVar = Field(default_factory=CertVar.empty)
    #: Outbound manager: outbounds in rule order and the default (final) tags.
    outbounds: OutboundsVar = Field(default_factory=OutboundsVar)

    @property
    def torrent_block(self) -> TorrentBlockVar:
        """Settings > General: Block BitTorrent: the tracker and DHT hosts both cores block (see torrent_block.py)."""
        return TORRENT_BLOCK

    def use_proxy(self, proxy: ServerBuilderProxyVar) -> ServerContextProxyVar:
        return ServerContextProxyVar(
            child_id=self.child_id,
            users=self.users,
            inactive_users=self.inactive_users,
            domains=proxy.domains,
            hconfig=self.hconfig,
            proxies=self.proxies,
            proxy=proxy,
            ips=self.ips,
            platform=self.platform,
            shared_cert=self.shared_cert,
            outbounds=self.outbounds,
        )

    @property
    def vpn_cert(self) -> CertVar:
        """The certificate of the SSTP, IKEv2 and MASQUE servers (see cert.vpn_certificate)."""
        return vpn_certificate(self.shared_cert, rsa_key=bool(self.hconfig.ikev2_enable))


class ServerContextProxyVar(ServerContextVar):
    """Typed server-side template context."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    proxy: ServerBuilderProxyVar

    @property
    def domain(self) -> DomainIPVar | None:
        return self.domains[0] if self.domains else None

    def iter_ctx_domains(self) -> Iterator[ServerContextDomainVar]:
        for domain in self.proxy.domains:
            yield ServerContextDomainVar(
                child_id=self.child_id,
                users=self.users,
                inactive_users=self.inactive_users,
                domains=self.domains,
                hconfig=self.hconfig,
                proxy=self.proxy.with_domain(domain),
                proxies=self.proxies,
                ips=self.ips,
                platform=self.platform,
                shared_cert=self.shared_cert,
            outbounds=self.outbounds,
            )


class ServerContextDomainVar(ServerContextProxyVar):
    """Server context bound to one domain."""

    proxy: ProxyDomainVar

    @property
    def domain(self) -> DomainIPVar:
        return self.proxy.domain

    @property
    def vpn_cert(self) -> CertVar:
        """Behind the SNI gateway: the domain's own certificate."""
        if self.proxy.mode != CustomProxyMode.domains_sni_gateway:
            return super().vpn_cert
        return self.domain.cert.model_copy(update={"server_name": self.domain.sni})

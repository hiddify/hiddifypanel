import ipaddress

from pydantic import BaseModel, ConfigDict
from sqlalchemy import func
from sqlalchemy.orm import selectinload

from hiddifypanel.cache import STATIC, CacheMode, cache
from hiddifypanel.hutils.network.auto_ip_selector import clean_ip_cache_token
from hiddifypanel.models.child import Child
from hiddifypanel.models.config import get_hconfigs, get_hconfigs_json
from hiddifypanel.models.config_enum import ConfigEnum
from hiddifypanel.models.custom_proxy import CustomProxy, CustomProxyMode
from hiddifypanel.models.domain import Domain, DomainType
from hiddifypanel.models.user import User
from hiddifypanel.proxy_v3.context_vars.builder.utils import normalize_common_proxy_core
from hiddifypanel.proxy_v3.context_vars.cert import CertVar, select_shared_certificate
from hiddifypanel.proxy_v3.context_vars.ctx_client import ClientContextVar
from hiddifypanel.proxy_v3.context_vars.domain import DomainIPVar
from hiddifypanel.proxy_v3.context_vars.hconfig import HConfigVar
from hiddifypanel.proxy_v3.context_vars.platform import PlatformVar
from hiddifypanel.proxy_v3.context_vars.proxy import ClientBuilderProxyVar, ProxyVar
from hiddifypanel.proxy_v3.context_vars.user import UserVar
from hiddifypanel.proxy_v3.domain_mode_filter import domain_ip_matches_modes, reality_allowed
from hiddifypanel.proxy_v3.domain_proxy_options import REALITY_TERMINATION_SLUG


def _common_proxy_core_cache_token() -> str:
    tokens: list[str] = []
    for child in Child.query.all():
        selected = get_hconfigs(child.id).get(ConfigEnum.common_proxy_core)
        tokens.append(f"{child.id}:{normalize_common_proxy_core(selected)}")
    return ",".join(tokens)


def build_client_template_context(user: User, sublink_domain: str, user_agent: str, domain_names: list[str] | None = None) -> list[ClientContextVar]:
    """One ``ClientContextVar`` per enabled proxy (domains already filtered on proxy).

    When ``domain_names`` is given, those domains are used instead of the ones the
    sublink domain would expose.
    """
    bases = get_bases(sublink_domain, _common_proxy_core_cache_token(), domain_names, child_id=Child.current().id, clean_ip_token=clean_ip_cache_token())
    user_var = UserVar.from_user(user)
    platform_var = get_platform_var(user_agent)
    # Telegram links only when the caller sets include_telegram_links (mtproxies API).
    return [
        ClientContextVar(
            user=user_var,
            platform=platform_var,
            hconfig=b.hconfig,
            proxy=b.proxy,
            shared_cert=b.shared_cert,
            include_telegram_links=False,
        )
        for b in bases
    ]


class BaseVar(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    proxy: ClientBuilderProxyVar
    hconfig: HConfigVar
    shared_cert: CertVar


@cache.cache(600)
def get_bases(sublink_domain: str, common_core_token: str = "", domain_names: list[str] | None = None, *, child_id: int, clean_ip_token: str = "") -> list[BaseVar]:
    """``child_id``: the panel whose proxies are served (the caller's Child.current()), a parameter so that two children
    never share one cached list. ``clean_ip_token``: cache key only (the domains' picked clean IPs depend on the user's
    operator, see clean_ip_cache_token)."""
    del common_core_token  # cache key only; selection is re-read from hconfig below
    # In the proxies' own order (it was the database's, whatever sort_order said)
    proxies: list[CustomProxy] = CustomProxy.query.options(selectinload(CustomProxy.client_cores)).filter(func.coalesce(CustomProxy.child_id, 0) == child_id, CustomProxy.enable == True).order_by(CustomProxy.sort_order, CustomProxy.id).all()
    child_hconfigs: dict[int, HConfigVar] = get_all_hconfigs()
    # ``domain_names is not None``: explicit list (including []) — never fall back to "all".
    domains: list[DomainIPVar] = get_domains_by_name(domain_names, clean_ip_token) if domain_names is not None else get_availble_domains(sublink_domain, child_id, clean_ip_token)
    shared_cert = select_shared_certificate()
    all_bases = []
    for p in proxies:
        if not p.enable:
            continue
        # Only this panel's own proxies, as the server builder does: another child's proxies (no-inbound
        # ones too, e.g. its node configs) are not served here and would come out twice ("tag §1").
        if int(p.child_id or 0) != child_id:
            continue
        proxy_var = ClientBuilderProxyVar.from_custom_proxy(p, child_hconfigs[child_id])
        reality_on = bool(child_hconfigs[child_id].reality_enable)
        proxy_var.domains = [d for d in domains if filter_domain_for_proxy(d, proxy_var, reality_enable=reality_on, child_id=child_id)]
        base = BaseVar(
            proxy=proxy_var,
            hconfig=child_hconfigs[child_id],
            shared_cert=shared_cert,
        )
        all_bases.append(base)

    return _domain_major([b for b in all_bases if filter_proxy(b)], domains)


def _is_ip_literal(name: str | None) -> bool:
    try:
        ipaddress.ip_address(str(name or "").strip("[]"))
        return True
    except ValueError:
        return False


def _domain_major(bases: list[BaseVar], domains: list[DomainIPVar]) -> list[BaseVar]:
    """The first domain's profiles first, as the Domains page says, then the next domain's: one base per (domain, proxy)
    for the domain gateways (the list was grouped by proxy, so reordering domains changed nothing visible). IP-mode
    proxies merge their domains (one profile per IP), so they stay whole: at the first IP address row of the page (they
    connect by address), else at their first domain. No-inbound proxies (the
    nodes' configs, user configs, Telegram web) belong to no one domain: after all the domains' profiles, in their order
    (at the first domain they came between it and the second one)."""
    rank = {d.id: i for i, d in enumerate(domains)}
    last = len(rank)
    keyed: list[tuple[tuple[int, int, int], BaseVar]] = []
    for index, base in enumerate(bases):
        doms = base.proxy.domains
        if base.proxy.mode == CustomProxyMode.no_inbound:
            keyed.append(((last + 1, 1, index), base))
        elif base.proxy.mode in (CustomProxyMode.domains_l7_gateway, CustomProxyMode.domains_sni_gateway) and len(doms) > 1:
            for d in doms:
                keyed.append(((rank.get(d.id, last), 0, index), BaseVar(proxy=base.proxy.model_copy(update={"domains": [d]}), hconfig=base.hconfig, shared_cert=base.shared_cert)))
        elif base.proxy.mode == CustomProxyMode.ip and any(_is_ip_literal(d.name) for d in doms):
            keyed.append(((min(rank.get(d.id, last) for d in doms if _is_ip_literal(d.name)), 1, index), base))
        else:
            keyed.append(((min((rank.get(d.id, last) for d in doms), default=last), 1, index), base))
    keyed.sort(key=lambda item: item[0])
    return [base for _, base in keyed]


def filter_domain_for_proxy(d: DomainIPVar, proxy: ProxyVar, *, reality_enable: bool = True, child_id: int | None = None) -> bool:
    """``reality_enable``: the REALITY setting; off, REALITY domains are left out. ``child_id``: the panel whose domains
    are served (default: Child.current())."""
    if proxy.mode == CustomProxyMode.no_inbound:
        # Keep available domains (all children) so get_nodes_configs can split by child_id.
        # Still drop sub-link-only hosts; never treat no_inbound as "ignore every filter".
        return not d.is_sub_link_only() and not d.is_fake_proxy()
    if d.is_sub_link_only() or d.is_fake_proxy():
        return False
    if d.child_id != (Child.current().id if child_id is None else child_id):
        return False
    if proxy.slug == REALITY_TERMINATION_SLUG:
        return False
    if not reality_allowed(d, reality_enable):
        return False

    if d.is_reality():
        if not domain_ip_matches_modes(d, proxy.domain_modes):
            return False
        if d.custom_proxy_ids:
            return proxy.id in d.custom_proxy_ids
        return _download_domain_ok(d, proxy)

    proxy_id = proxy.id

    if proxy.mode == CustomProxyMode.domains_sni_gateway:
        return proxy_id in d.custom_proxy_ids

    if d.custom_proxy_ids:
        return proxy_id in d.custom_proxy_ids
    if not domain_ip_matches_modes(d, proxy.domain_modes):
        return False
    return _download_domain_ok(d, proxy)


def _download_domain_ok(d: DomainIPVar, proxy: ProxyVar) -> bool:
    if not proxy.download_domain_modes:
        return True
    if d.download is None or d.download.name == d.name:
        return True
    return domain_ip_matches_modes(d.download, proxy.download_domain_modes)


def filter_proxy(base: BaseVar) -> bool:
    if base.proxy.mode == CustomProxyMode.no_inbound:
        return True

    if not base.proxy.domains and base.proxy.mode != CustomProxyMode.ip:
        return False

    return True


@cache.cache(600, modes=(CacheMode.settings, CacheMode.nodes))
def get_all_hconfigs():
    return {child.id: HConfigVar(get_hconfigs_json(child.id), server_side=False) for child in Child.query.all()}


@cache.cache(600, modes=STATIC)
def get_platform_var(user_agent: str) -> PlatformVar:
    return PlatformVar.from_user_agent(user_agent)


def normalize_domain_names(domain_names: list[str] | None) -> list[str]:
    """Trim/lowercase the given names, dropping blanks and duplicates but keeping order."""
    cleaned = (str(name or "").strip().lower() for name in (domain_names or []))
    return list({name for name in cleaned if name})


def find_domains_by_name(domain_names: list[str] | None) -> list[Domain]:
    """Db rows for the given names, in the requested order. Unknown names are ignored."""
    wanted = normalize_domain_names(domain_names)
    if not wanted:
        return []
    found = {str(d.domain or "").lower(): d for d in Domain.query.filter(Domain.domain.in_(wanted)).all()}
    return list(found.values())


@cache.cache(600)
def get_domains_by_name(domain_names: list[str] | None, clean_ip_token: str = "") -> list[DomainIPVar]:
    del clean_ip_token  # cache key only (see get_bases)
    return [DomainIPVar.from_domain(d) for d in _proxy_domain_rows(find_domains_by_name(domain_names))]


def _proxy_domain_rows(domains: list[Domain]) -> list[Domain]:
    return [d for d in domains if not d.is_sub_link_only() and not d.is_fake_proxy()]


@cache.cache(600)
def get_availble_domains(sublink_domain: str | None, child_id: int, clean_ip_token: str = ""):
    del clean_ip_token  # cache key only (see get_bases)
    only_allow_sub_link = Domain.child_has_sub_link_only(0)

    if not sublink_domain:
        if only_allow_sub_link:
            return []
        domains: list[Domain] = Domain.query.filter(Domain.child_id == child_id).order_by(*Domain.ordering()).all()
    else:
        db_domain: Domain = Domain.query.filter(Domain.domain == sublink_domain).first()

        if not db_domain:
            parts = sublink_domain.split(".")  # TODO fix bug domain maybe null
            parts[0] = "*"
            domain_new = ".".join(parts)
            db_domain = Domain.query.filter(Domain.domain == domain_new).first()

        if not db_domain:
            db_domain = Domain(domain=sublink_domain, show_domains=[])

        if only_allow_sub_link and not db_domain.is_sub_link_only():
            return []

        # Empty show_domains means "all" — still exclude sub_link_only hosts.
        # Include every child so parent can aggregate; per-proxy / get_nodes_configs filter by child_id.
        if db_domain.show_domains:
            domains = sorted(db_domain.show_domains, key=Domain.panel_order_key)
        else:
            domains = Domain.query.filter(Domain.mode != DomainType.sub_link_only).order_by(*Domain.ordering()).all()

    return [DomainIPVar.from_domain(d) for d in _proxy_domain_rows(domains)]

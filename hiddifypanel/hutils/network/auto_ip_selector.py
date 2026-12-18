import ipaddress
import random
import re

from flask import has_request_context, request
from flask_babel import gettext as _

from hiddifypanel import hutils
from hiddifypanel.database import db
from hiddifypanel.cache import STATIC, CacheMode, cache
from hiddifypanel.models.config import hconfig
from hiddifypanel.models.config_enum import ConfigEnum

from . import maxmind

#: Operator code of the CDN IP field for every operator that has no address of its own.
OTHER_OPERATOR = "OTHER"
#: An operator Hiddify has no name for, by its AS number ("AS12880").
AS_OPERATOR = re.compile(r"^AS\d+$")


def is_operator_code(token: str) -> bool:
    """Whether a token of the CDN IP field names who an address is for (a known operator, an AS number or OTHER)."""
    return token in maxmind.ASN_SHORT_NAMES or token == OTHER_OPERATOR or bool(AS_OPERATOR.match(token))


def operator_key(short_name: str, asn: str) -> str:
    """How the CDN IP field names this operator: its short name, else "AS<number>" ("" when neither is known)."""
    if short_name and short_name != "unknown":
        return short_name
    return f"AS{asn}" if asn and asn.isdigit() else ""

DEFAULT_IPs = """
mci.ircf.space		MCI
mcix.ircf.space		MCI
mtn.ircf.space		MTN
mtnx.ircf.space		MTN
mkh.ircf.space		MKH
mkhx.ircf.space		MKH
rtl.ircf.space		RTL
hwb.ircf.space		HWB
ast.ircf.space		AST
sht.ircf.space		SHT
prs.ircf.space		PRS
mbt.ircf.space		MBT
ask.ircf.space		ASK
rsp.ircf.space		RSP
afn.ircf.space		AFN
ztl.ircf.space		ZTL
psm.ircf.space		PSM
arx.ircf.space		ARX
smt.ircf.space		SMT
fnv.ircf.space		FNV
dbn.ircf.space		DBN
apt.ircf.space		APT
"""


def get_asn_short_name(user_ip: str = "") -> str:
    return maxmind.get_ip_info(user_ip or get_real_user_ip()).short_name


def get_asn_id(user_ip: str = "") -> str:
    return maxmind.get_ip_info(user_ip or get_real_user_ip()).asn


def get_country(user_ip: str = "") -> str:
    return maxmind.get_ip_info(user_ip or get_real_user_ip()).country


def get_real_user_ip_debug(user_ip: str = "") -> str:
    return __get_real_user_ip_debug_imp(user_ip or get_real_user_ip())


@cache.cache(modes=STATIC)
def __get_real_user_ip_debug_imp(user_ip: str) -> str:
    info = maxmind.get_ip_info(user_ip)
    default = __get_host_base_on_asn(DEFAULT_IPs, info.short_name).replace(".ircf.space", "")
    err = "ERROR" if info.short_name == "unknown" else ""
    return f"{info.ip} {info.country} {info.asn} {info.short_name} {err} fullname={info.asn_org} default:{default}"


def get_real_user_ip() -> str:
    if not has_request_context():
        return ""
    user_ip = request.remote_addr
    for header in ["CF-Connecting-IP", "ar-real-ip", "X-Forwarded-For", "X-Real-IP"]:
        if header in request.headers:
            user_ip = request.headers.get(header)
            break

    return str(user_ip)


def parse_operator_groups(text: str | list[str]) -> list[tuple[list[str], list[str]]]:
    """The CDN IP field as (addresses, operators) groups: addresses, then the codes they are for
    ("1.1.1.1,2606:4700::1111,104.16.0.0/24 MKH,AS254"). An address is an IP, a range (CIDR) or a host name.

    Line by line: on a line, a run of addresses then a run of codes is one group ("1.1.1.1 MCI 2.2.2.2 MTN" is two).
    Addresses without a code are for every operator without its own (OTHER). Addresses and codes never look alike.
    """
    lines = text.splitlines() if isinstance(text, str) else [" ".join(text)]
    groups: list[tuple[list[str], list[str]]] = []
    for line in lines:
        hosts: list[str] = []
        codes: list[str] = []
        for token in split_pattern.split(line.strip()):
            if not token:
                continue
            if is_operator_code(token):
                if hosts:
                    codes.append(token)
                continue
            if codes:  # an address after codes: the next group
                groups.append((hosts, codes))
                hosts, codes = [], []
            hosts.append(token)
        if hosts:
            groups.append((hosts, codes or [OTHER_OPERATOR]))
    return groups


def parse_operator_ips(text: str | list[str]) -> list[tuple[str, list[str]]]:
    """The CDN IP field as (address, operators) rows, one per address (see parse_operator_groups)."""
    return [(host, codes) for hosts, codes in parse_operator_groups(text) for host in hosts]


def pick_address(entry: str) -> str:
    """An entry of the CDN IP field as one address: a range (CIDR) gives a random address in it."""
    if "/" not in entry:
        return entry
    try:
        net = ipaddress.ip_network(entry, strict=False)
    except ValueError:
        return entry
    if net.num_addresses <= 2:
        return str(net.network_address)
    # not the network address, nor an IPv4 broadcast
    return str(net.network_address + random.randrange(1, net.num_addresses - (1 if net.version == 4 else 0)))


def _wanted_codes(asn_short: str, asn: str) -> list[str]:
    """The codes of the CDN IP field tried for an operator, in order: its AS number, its short name, then the "OTHER"
    rows (operators without their own); with none of them any address is used."""
    return [c for c in (f"AS{asn}" if asn and asn.isdigit() else "", asn_short, OTHER_OPERATOR) if c]


def __get_host_base_on_asn(ips: str | list[str], asn_short: str, asn: str = "") -> str:
    rows = parse_operator_ips(ips)
    valid_hosts = [host for host, _codes in rows if len(host) > 5]
    if not valid_hosts:
        hutils.flask.flash(_("Error! auto cdn ip can not be find, please contact admin."))
        return ""
    for wanted in _wanted_codes(asn_short, asn):
        hosts = [host for host, codes in rows if wanted in codes]
        if hosts:
            return pick_address(random.choice(hosts))
    return pick_address(random.choice(valid_hosts))


def get_clean_ip(ips: str | list[str], resolve: bool = False) -> tuple[str, str]:
    asn_short, asn = user_operator()
    return pick_clean_ip(ips if isinstance(ips, str) else "\n".join(ips), asn_short, asn)


def user_operator() -> tuple[str, str]:
    """(short name, AS number) of the operator this request's clean IPs are picked for: the user's; abroad (a VPN) the
    one the link asks for (?asn=); on a node rendering for its parent, the one the parent sent (set_sent_operator).

    Reduced to what the CDN IP fields can match: a short name or an AS number that no row lists is "" (such users all
    get the OTHER rows). So users with the same picks share one key in the caches, and a client cannot make a new entry
    per ?asn= value it sends (for the parent's requests to a node see operator_for_node). Worked out once per request (kept on the
    request itself: an app context, and so ``g``, can outlive one request in the CLI, jobs and tests)."""
    env = request.environ if has_request_context() else {}
    if (known := env.get(_OPERATOR_KEY)) is not None:
        return known
    found = _reduce(raw_user_operator(), _operator_codes_in_use())
    if has_request_context():
        env[_OPERATOR_KEY] = found
    return found


def operator_for_node(child_id: int) -> tuple[str, str]:
    """What the parent sends a node it asks for a user's configs: the user's operator reduced to the codes of that
    node's domains (the parent holds them), so the parent's 1 h cache of the node's answer is shared by the users with
    the same picks there, and a client cannot make a node request per ?asn= value."""
    return _reduce(raw_user_operator(), _operator_codes_in_use(child_id))


def _reduce(operator: tuple[str, str], codes: frozenset[str]) -> tuple[str, str]:
    asn_short, asn = operator
    return (asn_short if asn_short in codes else "", asn if f"AS{asn}" in codes else "")


def raw_user_operator() -> tuple[str, str]:
    """user_operator() before it is reduced to the codes the fields list: only a real operator code and a numeric AS
    (any other ?asn= text, or MaxMind's "unknown", is "")."""
    env = request.environ if has_request_context() else {}
    if sent := env.get(_SENT_OPERATOR_KEY):
        return sent
    if (known := env.get(_RAW_OPERATOR_KEY)) is not None:
        return known
    info = maxmind.get_ip_info(get_real_user_ip())
    default_asn = request.args.get("asn", "") if has_request_context() else ""
    if default_asn and str(info.country).lower() != panel_country_iso():
        found = _valid_operator(default_asn, "")
    else:
        found = _valid_operator(info.short_name, info.asn)
    if has_request_context():
        env[_RAW_OPERATOR_KEY] = found
    return found


def _valid_operator(asn_short, asn) -> tuple[str, str]:
    """Only a real operator code and a numeric AS number; anything else is ""."""
    asn_short, asn = str(asn_short or ""), str(asn or "")
    return (asn_short if is_operator_code(asn_short) else "", asn if asn.isdigit() else "")


_OPERATOR_KEY = "hiddify.clean_ip_operator"
_RAW_OPERATOR_KEY = "hiddify.clean_ip_operator_raw"
_SENT_OPERATOR_KEY = "hiddify.clean_ip_operator_sent"


def set_sent_operator(asn_short: str, asn: str) -> None:
    """On a node rendering configs for its parent: the request comes from the parent's address, so the clean IPs are
    picked for the user's operator the parent sent."""
    request.environ[_SENT_OPERATOR_KEY] = _valid_operator(asn_short, asn)
    request.environ.pop(_OPERATOR_KEY, None)


def clean_ip_cache_token() -> str:
    """What this request's clean IP picks depend on (user_operator). A cache of configs holding picked IPs must have it
    in its key, else every user gets the first user's operator for the cache's lifetime. "" when no domain lists its
    CDN IPs per operator: with only OTHER rows (addresses without a code) the pick does not depend on the user."""
    if not _operator_codes_in_use() - {OTHER_OPERATOR}:
        return ""
    return "|".join(user_operator())


@cache.cache(600, modes=(CacheMode.domains,))
def _operator_codes_in_use(child_id: int | None = None) -> frozenset[str]:
    """Every operator code the domains' CDN IP fields list (of one child's domains, or all), read as the picker reads
    them (parse_operator_ips)."""
    from hiddifypanel.models.domain import Domain

    query = db.session.query(Domain.cdn_ip).filter(Domain.cdn_ip != "")
    if child_id is not None:
        query = query.filter(Domain.child_id == child_id)
    rows = query.all()
    return frozenset(code for (text,) in rows for _host, codes in parse_operator_ips(text or "") for code in codes)


def panel_country_iso() -> str:
    """The panel's country (Settings) as the lowercase ISO code MaxMind gives for a user: the panel stores China as
    "zh"."""
    country = str(hconfig(ConfigEnum.country) or "").lower()
    return {"zh": "cn"}.get(country, country)


split_pattern = re.compile(r"[ \t\r\n;,]+")


@cache.cache(300)
def pick_clean_ip(ipliststr: str, asn_short: str, asn: str) -> tuple[str, str]:
    """One clean IP of the CDN IP field for the operator (user_operator), kept for 5 minutes."""
    ipliststr = ipliststr.strip()
    if not ipliststr:
        ipliststr = DEFAULT_IPs.strip()

    ips = split_pattern.split(ipliststr)
    if any(is_operator_code(x) for x in ips):
        # the text, not the split list: its lines group the addresses with their operators (parse_operator_groups)
        selected_server = __get_host_base_on_asn(ipliststr, asn_short, asn)
    else:
        # as for operator rows: a range (CIDR) gives one address in it, not the range itself as the server
        selected_server = pick_address(random.choice([ip for ip in ips if len(ip) > 5] or ips))
    return str(selected_server), asn_short

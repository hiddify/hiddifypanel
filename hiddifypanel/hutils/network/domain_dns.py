"""Do the panel's domains still work in DNS? An expired domain, or one that points to another server now, keeps its
certificate for weeks and looks fine otherwise.

DNS is asked directly, not through the system's resolver: that one also reads /etc/hosts, which often has the server's own
host name, so a domain that is gone would still "resolve". Only a clear answer is a problem: when DNS does not answer, or the
server's own address is not known, nothing is said about the domain.
"""

from __future__ import annotations

import hashlib
import ipaddress
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass

import dns.exception
import dns.name
import dns.rcode
import dns.resolver
from loguru import logger

from hiddifypanel.cache import STATIC, cache

IP = ipaddress.IPv4Address | ipaddress.IPv6Address

#: Longer than public DNS servers try a domain whose name servers are gone before they say so (4 s)
SERVER_SECONDS = 5
QUERY_SECONDS = 9
CACHE_SECONDS = 60
#: For all the domains together: what is not known by then is not marked
TOTAL_SECONDS = 30
#: Asked when the DNS server reports a failure for a domain: is it that domain, or is DNS down on this server?
CONTROL_NAME = "cloudflare.com"
_STUB = "127.0.0.53"
_STUB_UPSTREAMS = "/run/systemd/resolve/resolv.conf"


@dataclass(frozen=True)
class DnsAnswer:
    ips: frozenset[str] = frozenset()
    #: Both A and AAAA were answered: no other address exists.
    complete: bool = False
    #: The DNS server answered that it can not resolve the name (SERVFAIL: its name servers are gone, or DNS is down here).
    failed: bool = False


def _resolvers() -> list[dns.resolver.Resolver]:
    """The servers DNS goes to; systemd-resolved's stub last, since it answers from /etc/hosts too."""
    out = []
    try:
        system = dns.resolver.Resolver()
        if _STUB in map(str, system.nameservers):
            try:
                out.append(dns.resolver.Resolver(_STUB_UPSTREAMS))
            except (OSError, dns.exception.DNSException):
                pass
        out.append(system)
    except (OSError, dns.exception.DNSException) as e:
        logger.warning(f"no DNS server to check the domains with: {e}")
    return out


def _is_servfail(error: Exception) -> bool:
    """A server answered SERVFAIL, whatever the next ones did (NoNameservers and LifetimeTimeout keep every answer)."""
    responses = [e[4] for e in (getattr(error, "kwargs", None) or {}).get("errors") or () if len(e) > 4]
    return any(r is not None and r.rcode() == dns.rcode.SERVFAIL for r in responses)


def _ask(resolver: dns.resolver.Resolver, name: dns.name.Name) -> DnsAnswer:
    ips: set[str] = set()
    for kind in ("A", "AAAA"):
        try:
            answer = resolver.resolve(name, kind, lifetime=QUERY_SECONDS, raise_on_no_answer=False)
        except dns.resolver.NXDOMAIN:
            return DnsAnswer(complete=True)
        except (dns.exception.DNSException, OSError) as e:
            return DnsAnswer(frozenset(ips), failed=_is_servfail(e))
        ips.update(r.address for r in answer.rrset or ())
    return DnsAnswer(frozenset(ips), complete=True)


@cache.cache(ttl=CACHE_SECONDS, modes=STATIC)
def lookup(host: str) -> DnsAnswer:
    try:
        name = dns.name.from_text(host)  # absolute: the server's search domains are not tried
    except (dns.exception.DNSException, UnicodeError):
        return DnsAnswer()
    seen: frozenset[str] = frozenset()
    answer = DnsAnswer()
    for resolver in _resolvers():
        resolver.timeout = SERVER_SECONDS
        answer = _ask(resolver, name)
        if answer.complete or answer.failed:
            break
        seen |= answer.ips  # half an answer: the next server's failure does not undo it
    return DnsAnswer(answer.ips | seen, answer.complete, answer.failed)


def lookup_now(host: str) -> list[IP]:
    """The addresses of ``host`` right now (``check_host`` uses this answer from here on)."""
    try:
        return [ipaddress.ip_address(host)]
    except ValueError:
        lookup.invalidate(host)
        return [ipaddress.ip_address(ip) for ip in lookup(host).ips]


def wildcard_probe(name: str) -> str:
    """A name under ``*.example.com`` that has no record of its own (``www`` may), the same one every time (the cache)."""
    return name.replace("*", hashlib.sha256(name.encode()).hexdigest()[:10])


def _dns_works() -> bool:
    return bool(lookup(CONTROL_NAME).ips)


def check_host(host: str, server_ips: Iterable[IP], *, must_be_here: bool) -> dict | None:
    """What is wrong with ``host``: ``no_dns`` (it has no address), ``elsewhere`` (``must_be_here`` and none of its
    addresses is one of ``server_ips``), or None (it is fine, or that can not be told now)."""
    server_ips = set(server_ips)
    try:
        ips, complete, failed = {ipaddress.ip_address(host)}, True, False
    except ValueError:
        answer = lookup(host)
        ips, complete, failed = {ipaddress.ip_address(ip) for ip in answer.ips}, answer.complete, answer.failed
    if not ips:
        gone = complete or (failed and _dns_works())
        return {"kind": "no_dns", "ips": []} if gone else None
    if not must_be_here or not complete or ips & server_ips:
        return None
    asked, known = {ip.version for ip in ips}, {ip.version for ip in server_ips}
    # Not told: no family in common, or its A record may well be right: behind NAT the server's IPv4 is only known from
    # outside, and that can fail. (No IPv6 is just a server without IPv6.)
    if not asked & known or (4 in asked and 4 not in known):
        return None
    return {"kind": "elsewhere", "ips": [str(ip) for ip in sorted(ips, key=lambda ip: (ip.version, ip))]}


def check_hosts(hosts: dict[int, tuple[str, bool]], server_ips: Iterable[IP]) -> dict[int, dict]:
    """``check_host`` for many at once, ``{key: (host, must_be_here)}``; only the ones with a problem are returned."""
    if not hosts:
        return {}
    server_ips = set(server_ips)

    def check(item: tuple[str, bool]) -> dict | None:
        try:
            return check_host(item[0], server_ips, must_be_here=item[1])
        except Exception as e:
            logger.warning(f"DNS check of a domain failed: {e}")
            return None

    pool = ThreadPoolExecutor(max_workers=min(32, len(hosts)), thread_name_prefix="domain-dns")
    try:
        jobs = {key: pool.submit(check, item) for key, item in hosts.items()}
        wait(jobs.values(), timeout=TOTAL_SECONDS)
        return {key: job.result() for key, job in jobs.items() if job.done() and job.result()}
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

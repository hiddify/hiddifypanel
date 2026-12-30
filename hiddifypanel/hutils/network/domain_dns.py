"""Do the panel's domains still work in DNS? An expired domain, or one that points to another server now, keeps its
certificate for weeks and looks fine otherwise.

DNS is asked directly, not through the system's resolver: that one also reads /etc/hosts, which often has the server's own
host name, so a domain that is gone would still "resolve". Only a clear answer is a problem: when DNS does not answer, or the
server's own address is not known, the domain is "unknown": not marked, and asked about again.
"""

from __future__ import annotations

import hashlib
import ipaddress
import secrets
import threading
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass

import dns.exception
import dns.name
import dns.rcode
import dns.resolver
from loguru import logger

from hiddifypanel.cache import STATIC, cache, redis_client

IP = ipaddress.IPv4Address | ipaddress.IPv6Address

#: Longer than public DNS servers try a domain whose name servers are gone before they say so (4 s)
SERVER_SECONDS = 5
QUERY_SECONDS = 7
#: One name, with every resolver asked
LOOKUP_SECONDS = 15
CACHE_SECONDS = 60
#: For all the domains together: what is not known by then is "unknown"
TOTAL_SECONDS = 20
#: Another request is already asking: wait this long for its answers (they are cached), then say "unknown"
BUSY_SECONDS = 5
#: A failure (SERVFAIL, or no answer from any DNS server) may be an outage of minutes: it counts once a second lookup, at
#: least this long after the first (so not the cached answer), fails too. From then on it is remembered for a day.
CONFIRM_SECONDS = CACHE_SECONDS
FAILURE_MEMORY_SECONDS = 24 * 3600
#: The second one has to come this soon: two outages that have nothing to do with each other do not mark a domain. Longer
#: than between two scheduled checks (panel/domain_watch.py EVERY), or a second one could never come in time.
FIRST_FAILURE_SECONDS = 40 * 60
#: Asked when a domain fails: is it that domain, or is DNS down on this server?
CONTROL_ZONE = "cloudflare.com"
#: Asked when the server's own DNS gives no answer: some (Hetzner's) stay silent about a domain whose name servers are gone,
#: these say that it fails
_PUBLIC = ("1.1.1.1", "8.8.8.8", "2606:4700:4700::1111")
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
    """The servers DNS goes to, the public ones after the server's own; systemd-resolved's stub last, since it answers from
    /etc/hosts too."""
    public = dns.resolver.Resolver(configure=False)
    public.nameservers = list(_PUBLIC)
    out = [public]
    try:
        system = dns.resolver.Resolver()
        if _STUB in map(str, system.nameservers):
            try:
                out.insert(0, dns.resolver.Resolver(_STUB_UPSTREAMS))
            except (OSError, dns.exception.DNSException):
                pass
            out.append(system)
        else:
            out.insert(0, system)
    except (OSError, dns.exception.DNSException) as e:
        logger.warning(f"no DNS server to check the domains with: {e}")
    return out


def _is_servfail(error: Exception) -> bool:
    """A server answered SERVFAIL, whatever the next ones did (NoNameservers and LifetimeTimeout keep every answer)."""
    responses = [e[4] for e in (getattr(error, "kwargs", None) or {}).get("errors") or () if len(e) > 4]
    return any(r is not None and r.rcode() == dns.rcode.SERVFAIL for r in responses)


def _ask(resolver: dns.resolver.Resolver, name: dns.name.Name, deadline: float) -> DnsAnswer:
    ips: set[str] = set()
    for kind in ("A", "AAAA"):
        left = min(QUERY_SECONDS, deadline - time.monotonic())
        if left <= 0:
            return DnsAnswer(frozenset(ips))
        try:
            answer = resolver.resolve(name, kind, lifetime=left, raise_on_no_answer=False)
        except dns.resolver.NXDOMAIN:
            # Some name servers say so for AAAA although the name has an A record: what was found stays
            return DnsAnswer(frozenset(ips), complete=True)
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
    answer, failed = DnsAnswer(), False
    deadline = time.monotonic() + LOOKUP_SECONDS
    for resolver in _resolvers():
        resolver.timeout = SERVER_SECONDS
        answer = _ask(resolver, name, deadline)
        failed |= answer.failed
        # A failure of the server's own DNS may be its own: the public ones have the last word
        if answer.complete or (failed and resolver.nameservers == list(_PUBLIC)):
            break
        seen |= answer.ips  # half an answer: the next server's failure does not undo it
    return DnsAnswer(answer.ips | seen, answer.complete, failed and not answer.complete)


def lookup_now(*hosts: str) -> list[list[IP]]:
    """The addresses of each host right now, asked at once (``check_host`` uses these answers from here on)."""

    def ask(host: str) -> list[IP]:
        try:
            return [ipaddress.ip_address(host)]
        except ValueError:
            lookup.invalidate(host)
            return sorted((ipaddress.ip_address(ip) for ip in lookup(host).ips), key=lambda ip: (ip.version, ip))

    with ThreadPoolExecutor(max_workers=len(hosts), thread_name_prefix="domain-dns") as pool:
        return list(pool.map(ask, hosts))


def wildcard_probe(name: str) -> str:
    """A name under ``*.example.com`` that has no record of its own (``www`` may), the same one every time (the cache)."""
    return name.replace("*", hashlib.sha256(name.encode()).hexdigest()[:10])


def _dns_works() -> bool:
    """A new name each time: its answer is in no cache, so it has to come from outside. That it does not exist is an answer."""
    return lookup.__wrapped__(f"{secrets.token_hex(6)}.{CONTROL_ZONE}").complete


def _failed_before(host: str) -> bool:
    """Remember that ``host`` failed now; whether an earlier lookup of it failed too, with no good answer in between."""
    key = f"domain-dns-failed:{host}"
    try:
        redis_client.set(key, time.time(), nx=True, ex=FIRST_FAILURE_SECONDS)
        confirmed = time.time() - float(redis_client.get(key) or time.time()) >= CONFIRM_SECONDS
        if confirmed:
            redis_client.expire(key, FAILURE_MEMORY_SECONDS)
        return confirmed
    except Exception:
        return False


def _forget_failure(host: str) -> None:
    try:
        redis_client.delete(f"domain-dns-failed:{host}")
    except Exception:
        pass


def check_host(host: str, server_ips: Iterable[IP], *, must_be_here: bool, dns_works: Callable[[], bool] | None = None) -> dict | None:
    """What is wrong with ``host``: ``no_dns`` (it has no address), ``elsewhere`` (``must_be_here`` and none of its
    addresses is one of ``server_ips``), ``unknown`` (that can not be told now), or None (it is fine). ``dns_works``: the
    answer of ``_dns_works`` when it was asked already."""
    unknown = {"kind": "unknown", "ips": []}
    server_ips = set(server_ips)
    try:
        ips, complete = {ipaddress.ip_address(host)}, True
    except ValueError:
        answer = lookup(host)
        ips, complete = {ipaddress.ip_address(ip) for ip in answer.ips}, answer.complete
        if complete or ips:
            _forget_failure(host)
    if not ips:
        # No answer at all counts like a failure: the names of a working domain are answered, and others are right now
        gone = complete or ((dns_works or _dns_works)() and _failed_before(host))
        return {"kind": "no_dns", "ips": []} if gone else unknown
    if not must_be_here or ips & server_ips:
        return None
    if not complete:
        return unknown
    asked, known = {ip.version for ip in ips}, {ip.version for ip in server_ips}
    # Not told: no family in common, or its A record may well be right: behind NAT the server's IPv4 is only known from
    # outside, and that can fail. (No IPv6 is just a server without IPv6.)
    if not asked & known or (4 in asked and 4 not in known):
        return unknown
    return {"kind": "elsewhere", "ips": [str(ip) for ip in sorted(ips, key=lambda ip: (ip.version, ip))]}


_checking = threading.Lock()


def check_hosts(hosts: dict[int, tuple[str, bool]], server_ips: Iterable[IP]) -> dict[int, dict]:
    """``check_host`` for many at once, ``{key: (host, must_be_here)}``; only the ones that are not known to be fine are
    returned. One at a time: when DNS is slow, more pages asking would only hold more of the panel's request threads."""
    if not hosts:
        return {}
    server_ips = set(server_ips)
    unknown = {"kind": "unknown", "ips": []}

    def check(item: tuple[str, bool]) -> dict | None:
        try:
            return check_host(item[0], server_ips, must_be_here=item[1], dns_works=works.result)
        except Exception as e:
            logger.warning(f"DNS check of a domain failed: {e}")
            return unknown

    if not _checking.acquire(timeout=BUSY_SECONDS):
        return dict.fromkeys(hosts, unknown)
    pool = ThreadPoolExecutor(max_workers=min(32, len(hosts)) + 1, thread_name_prefix="domain-dns")
    try:
        works = pool.submit(_dns_works)  # next to the domains, not after them: both can take as long as TOTAL_SECONDS allows
        jobs = {key: pool.submit(check, item) for key, item in hosts.items()}
        wait(jobs.values(), timeout=TOTAL_SECONDS)
        results = {key: job.result() if job.done() else unknown for key, job in jobs.items()}
        return {key: found for key, found in results.items() if found}
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
        _checking.release()

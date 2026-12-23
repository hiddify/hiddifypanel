"""The certificate HAProxy sends when a client gives no name (SNI): a browser opening the panel by an IP address.

HAProxy loads every certificate of ``data/cert`` and, for a client without SNI, sends its *default* one. That was the
first file in alphabetical order, so a server with an IPv4 and an IPv6 address sent the IPv6 one to a browser that
opened the panel by the IPv4 address (or a domain's certificate, when its name sorted first): "not private".

Now every ``ssl crt`` bind names ``data/cert/_default/default.crt`` with ``default-crt`` before its ``crt`` (see
``proxy_v3/config_builder/haproxy/server.py``), and this module keeps that file right:

- one Let's Encrypt certificate for every IP address of this server that has a valid certificate of its own (an
  address Let's Encrypt can not validate, e.g. behind NAT, never blocks the others: it has no certificate of its own);
- issued again when that set of addresses changes (an address added or removed) or when it is due, like the
  addresses' own certificates (the ``shortlived`` profile, renewed 3 days before it expires);
- while it can not be issued (a failure, a rate limit, no network at apply): the valid certificate of one address
  (IPv4 first), or a self-signed one for all the addresses when none has a valid certificate.

The file always exists after ``ensure``: HAProxy does not start when a ``default-crt`` is missing (the manager's
HAProxy start makes a self-signed stand-in too, for a panel that has not written it yet).
"""

from __future__ import annotations

import functools
import ipaddress
from dataclasses import dataclass
from datetime import datetime, timedelta

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from loguru import logger

from hiddifypanel.acme import issue as acme_issue
from hiddifypanel.acme import selfsigned, state
from hiddifypanel.proxy_v3.tls_store_sync import DEFAULT_CERT

DEFAULT_DIR = DEFAULT_CERT.parent
DEFAULT_KEY = DEFAULT_DIR / f"{DEFAULT_CERT.name}.key"
# The failure / rate-limit record of the shared certificate (same store as the addresses' own)
FAILURE_HOST = "default-certificate"
RENEW_BEFORE = timedelta(days=3)  # as an IP address's own certificate (renew.RENEW_BEFORE_IP)


@dataclass(frozen=True)
class Current:
    ips: frozenset[str]
    expires_at: datetime | None
    self_signed: bool
    rsa_key: bool = False


def _norm(ip: str) -> str | None:
    found = acme_issue.ip_of((ip or "").strip().lower())
    return str(found) if found else None


def _ip_key(ip: str) -> tuple[bool, bytes]:
    """IPv4 first, then by address."""
    addr = ipaddress.ip_address(ip)
    return addr.version == 6, addr.packed


def addresses() -> dict[str, list]:
    """The IP addresses served from this machine (domains of this server and its virtual children), each with the
    domains that have it (an address can be added more than once, in different modes)."""
    from hiddifypanel.models import Child
    from hiddifypanel.models.child import ChildMode
    from hiddifypanel.models.domain import Domain

    child_ids = {Child.current().id} | {c.id for c in Child.query.filter(Child.mode == ChildMode.virtual).all()}
    out: dict[str, list] = {}
    for d in Domain.query.filter(Domain.child_id.in_(child_ids)).order_by(Domain.id).all():
        name = d.domain or ""
        if "*" in name or not (ip := _norm(name)):
            continue
        out.setdefault(ip, []).append(d)
    return out


def validated_addresses(found: dict[str, list] | None = None) -> dict[str, tuple[str, str, datetime | None]]:
    """The addresses with a valid (not self-signed) certificate of their own that still has a day: Let's Encrypt has
    validated them on this server. ip -> (certificate, key, expires_at)."""
    from hiddifypanel.acme import store
    from hiddifypanel.models.tls_store import TlsStore

    out: dict[str, tuple[str, str, datetime | None]] = {}
    for ip, domains in (addresses() if found is None else found).items():
        for d in domains:
            row = TlsStore.by_domain_id(d.id)
            if row is not None and not row.self_signed and store.is_usable(row, ip):
                out[ip] = (row.certificate, row.private_key, row.expires_at)
                break
    return out


def current() -> Current | None:
    """What the default certificate file holds now, or None when there is none / it can not be read (or its key is not
    the certificate's: e.g. a write cut between the two files; HAProxy would not start with that pair)."""
    try:
        stamp = tuple((s.st_mtime_ns, s.st_size, s.st_ino) for s in (DEFAULT_CERT.stat(), DEFAULT_KEY.stat()))
    except OSError:
        return None
    return _read_current(stamp)


@functools.lru_cache(maxsize=4)
def _read_current(stamp: tuple) -> Current | None:
    """``current`` for one version of the files (``stamp``): the Domains page asks for every IP row."""
    try:
        cert = x509.load_pem_x509_certificate(DEFAULT_CERT.read_bytes())
        key = serialization.load_pem_private_key(DEFAULT_KEY.read_bytes(), password=None)
    except (OSError, ValueError, TypeError):
        return None
    spki = (serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    if key.public_key().public_bytes(*spki) != cert.public_key().public_bytes(*spki):
        return None
    try:
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        ips = frozenset(str(ip) for ip in san.get_values_for_type(x509.IPAddress))
    except x509.ExtensionNotFound:
        ips = frozenset()
    return Current(ips=ips, expires_at=cert.not_valid_after_utc.replace(tzinfo=None), self_signed=cert.issuer == cert.subject, rsa_key=isinstance(key, rsa.RSAPrivateKey))


def covers(ip: str, cur: Current | None = None) -> bool | None:
    """Is ``ip`` in the default certificate (a browser opening the panel by this address gets a matching one)?
    None when there is no default certificate yet."""
    cur = current() if cur is None else cur
    if cur is None:
        return None
    norm = _norm(ip)
    return bool(norm and norm in cur.ips)


def real_pair_for(ip: str, *, rsa_key: bool) -> tuple[str, str] | None:
    """(certificate, key) of the default certificate when it is a real one, still valid, that has ``ip`` (and an RSA key
    with ``rsa_key``); None otherwise, also when ``ip`` is a name."""
    cur = current()
    if cur is None or cur.self_signed or not covers(ip, cur) or (rsa_key and not cur.rsa_key):
        return None
    if cur.expires_at is not None and cur.expires_at <= datetime.utcnow():
        return None
    return DEFAULT_CERT.read_text(encoding="utf-8"), DEFAULT_KEY.read_text(encoding="utf-8")


def _wants_rsa() -> bool:
    """With IKEv2 on (it serves this certificate, and Android's own client takes RSA keys only)."""
    from hiddifypanel.models import Child
    from hiddifypanel.models.config import hconfig
    from hiddifypanel.models.config_enum import ConfigEnum

    return bool(hconfig(ConfigEnum.ikev2_enable, Child.current().id))


def _write(cert_pem: str, key_pem: str, install: bool) -> bool:
    """Write the pair (only when it differs) and put it into the running HAProxy. True when the files changed."""
    from hiddifypanel.acme import store

    DEFAULT_DIR.mkdir(mode=0o2750, parents=True, exist_ok=True)
    cert_pem, key_pem = store.normalize_pem(cert_pem), store.normalize_pem(key_pem)
    with store._folder_lock():
        same = DEFAULT_CERT.is_file() and DEFAULT_KEY.is_file() and DEFAULT_CERT.read_text(encoding="utf-8") == cert_pem and DEFAULT_KEY.read_text(encoding="utf-8") == key_pem
        if same:
            return False
        store._write(DEFAULT_KEY, key_pem)  # the key first: HAProxy reads the pair
        store._write(DEFAULT_CERT, cert_pem)
    if install:
        store.haproxy_install_path(DEFAULT_CERT, cert_pem, key_pem, add_to_list=False)
    try:  # the Domains page shows per IP whether this certificate covers it
        from hiddifypanel.live import changes

        changes.publish(["cert"])
    except Exception as e:
        logger.debug(f"certificates: default certificate change not published: {e}")
    return True


def _waiting() -> str | None:
    from hiddifypanel.acme import renew

    return renew.waiting(FAILURE_HOST)


def _fallback(valid: dict[str, tuple[str, str, datetime | None]]) -> tuple[str, str, str] | None:
    """The valid certificate of one address (IPv4 first, then the one valid longest): (ip, certificate, key)."""
    if not valid:
        return None
    def rank(a: str) -> tuple[bool, float, bytes]:
        expires = valid[a][2]
        return _ip_key(a)[0], -(expires.timestamp() if expires else float("inf")), _ip_key(a)[1]

    ip = min(valid, key=rank)
    return ip, valid[ip][0], valid[ip][1]


def ensure(*, install: bool, allow_issue: bool, deadline: float | None = None, force: bool = False) -> str:
    """Keep the default certificate right (see the module's doc). ``allow_issue``: ask Let's Encrypt when the shared
    certificate is missing or due (the scheduled renewal; not at apply, which must not wait on the network).
    ``force``: also while it waits after a failure or a rate limit (as ``renew.run``'s). Returns what was done (for the log)."""
    found = addresses()
    valid = validated_addresses(found)
    want = sorted(valid, key=_ip_key)[: acme_issue.MAX_IPS]
    cur = current()
    now = datetime.utcnow()
    wants_rsa = _wants_rsa()

    if want:
        if len(want) == 1:
            # one address: its own certificate is the default (no second order for the same address); written each
            # time (only when it differs), so a renewed one replaces the old one at once
            ip = want[0]
            changed = _write(valid[ip][0], valid[ip][1], install)
            return f"the certificate of {ip} is the default" + ("" if changed else " (unchanged)")
        shared_ok = (
            cur is not None
            and not cur.self_signed
            and cur.ips == frozenset(want)
            and (cur.rsa_key or not wants_rsa)
            and (cur.expires_at is None or cur.expires_at - now > RENEW_BEFORE)
        )
        if shared_ok:
            return "the shared certificate is up to date"
        if allow_issue and (force or not (why := _waiting())):
            try:
                issued = acme_issue.issue_ips(want, deadline, rsa_key=wants_rsa)
                state.clear_failure(FAILURE_HOST)
                _write(issued.cert_pem, issued.key_pem, install)
                logger.info(f"certificates: one certificate for {', '.join(want)} is the default (opening the panel by any of them)")
                return f"issued one certificate for {', '.join(want)}"
            except acme_issue.IssueError as e:
                if not e.timed_out:  # out of time is not the CA's fault: no back-off (as renew._issue)
                    from hiddifypanel.acme.renew import RATE_LIMIT_WAIT

                    state.add_failure(FAILURE_HOST, str(e), (e.retry_after or RATE_LIMIT_WAIT) if e.rate_limited else None)
                logger.warning(f"certificates: the shared certificate for {', '.join(want)} could not be issued: {e}")
        elif allow_issue:
            logger.debug(f"certificates: shared certificate due but {why}")
        # Until the shared one is there: keep a still-good older shared certificate (it covers the address the fallback
        # would pick and more), else the certificate of one address (IPv4 first: not an IPv6 one left from before).
        pick = _fallback(valid)
        if pick is None:  # can not happen (want is not empty)
            return "nothing to do"
        if (
            cur is not None
            and not cur.self_signed
            and pick[0] in cur.ips
            and len(cur.ips & set(want)) > 1
            and (cur.expires_at is None or cur.expires_at > now + timedelta(days=1))
        ):
            return "kept the current default certificate until the shared one is issued"
        changed = _write(pick[1], pick[2], install)
        return f"the certificate of {pick[0]} is the default until the shared one is issued" + ("" if changed else " (unchanged)")

    # No address has a valid certificate: a self-signed one for all of them (a browser warns, as it would anyway), or
    # for localhost when the server has no address as a domain.
    hosts = sorted(found, key=_ip_key)[: acme_issue.MAX_IPS] or ["localhost"]
    want_ips = frozenset(h for h in hosts if _norm(h))
    if cur is not None and not cur.self_signed and cur.ips & want_ips and (cur.expires_at is None or cur.expires_at > now + timedelta(hours=1)):
        # a real certificate still covers an address while the addresses' own ones are (nearly) out, e.g. the CA was
        # unreachable for days: keep it to its end rather than make browsers warn earlier
        return "kept the current real default certificate (the addresses' own ones are not usable now)"
    if cur is not None and cur.self_signed and cur.ips == want_ips and (cur.expires_at is None or cur.expires_at - now > timedelta(days=7)):
        return "the self-signed default is up to date"
    cert_pem, key_pem = selfsigned.make_many(hosts)
    _write(cert_pem, key_pem, install)
    return f"self-signed default certificate for {', '.join(hosts)}"


def ensure_safely(**kwargs) -> bool:
    """``ensure`` that never raises (it runs inside the export and the renewal of every other certificate). True when the
    certificate changed."""
    before = current()
    try:
        logger.debug(f"certificates: default: {ensure(**kwargs)}")
    except Exception as e:
        logger.exception(f"certificates: the default certificate could not be made: {e}")
    return current() != before

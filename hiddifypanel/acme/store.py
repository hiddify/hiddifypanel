"""Certificates: tls_store (the source of truth) → files in data/cert → HAProxy.

HAProxy loads every ``data/cert/<name>.crt`` (+ ``.crt.key``) when it starts (``ssl crt /opt/hiddify-manager/data/cert/``).
The panel writes these files (the folder belongs to it: hiddify-panel, group hiddify-common, setgid; files 640), and
puts a new or renewed certificate into the running HAProxy through its API socket (``set ssl cert`` / ``commit``; a new
one is added to the folder's crt-list), so nothing needs a reload. A domain's files are removed with the domain.
"""

from __future__ import annotations

import fcntl
import os
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from loguru import logger
from redis import Redis

from hiddifypanel.acme import selfsigned
from hiddifypanel.acme.models import ExportStats
from hiddifypanel.database import db
from hiddifypanel.hutils import haproxy_api
from hiddifypanel.models import Child
from hiddifypanel.models.domain import Domain
from hiddifypanel.models.tls_store import TlsStore
from hiddifypanel.proxy_v3.tls_store_sync import CERT_ROOT, cert_paths_for_domain, domain_file_key, tls_payload

# One ssl transaction at a time in HAProxy (across processes too: a second "set ssl cert" while one is open fails).
_ssl_lock = threading.Lock()
_SSL_REDIS_LOCK = "hiddify:acme:haproxy-ssl-lock"
# A certificate that expires sooner than this is replaced by a self-signed one when nothing better is there.
USABLE_FOR = timedelta(days=1)


# ---------------------------------------------------------------------------------------------- files


def ensure_folder() -> bool:
    try:
        CERT_ROOT.mkdir(mode=0o2750, parents=True, exist_ok=True)
        return True
    except OSError as e:
        logger.error(f"certificates: can not create {CERT_ROOT}: {e}")
        return False


@contextmanager
def _folder_lock():
    """An exclusive lock on the folder while a certificate and its key are written or removed. HAProxy's run.sh takes it
    too before a reload / restart, so HAProxy never loads a certificate with the key of another one (it would not
    start). Without the lock (the folder can not be opened) the write goes on."""
    fd = None
    try:
        fd = os.open(CERT_ROOT, os.O_RDONLY)
        fcntl.flock(fd, fcntl.LOCK_EX)
    except OSError as e:
        logger.debug(f"certificates: no lock on {CERT_ROOT}: {e}")
    try:
        yield
    finally:
        if fd is not None:
            os.close(fd)  # releases the lock


def _write(path: Path, content: str) -> None:
    """Atomic write (HAProxy never reads half a file), mode 640; the group comes from the setgid folder."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=path.suffix)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content.strip() + "\n")
        os.chmod(tmp, 0o640)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def normalize_pem(pem: str) -> str:
    """PEM blocks without empty lines (ACME puts some between the certificates of a chain), one trailing newline: the
    same text in the folder and in the running HAProxy (whose API payload ends at an empty line)."""
    return "\n".join(line.strip() for line in (pem or "").splitlines() if line.strip()) + "\n"


def write_files(name: str, cert_pem: str, key_pem: str) -> bool:
    """Write ``<name>.crt`` and ``.crt.key`` when they differ (HAProxy loads them at a start or reload). True when
    something changed; raises OSError when they can not be written."""
    if not ensure_folder():
        raise OSError(f"{CERT_ROOT} can not be created")
    cert_path, key_path = cert_paths_for_domain(name)
    changed = False
    with _folder_lock():
        for path, content in ((key_path, key_pem), (cert_path, cert_pem)):  # the key first: HAProxy reads the pair
            want = normalize_pem(content)
            if path.is_file() and path.read_text(encoding="utf-8") == want:
                continue
            _write(path, want)
            changed = True
    if changed:
        logger.debug(f"certificates: wrote {cert_path}")
    return changed


def remove_files(name: str) -> None:
    with _folder_lock():
        for path in cert_paths_for_domain(name):
            try:
                path.unlink(missing_ok=True)
            except OSError as e:
                logger.warning(f"certificates: can not remove {path}: {e}")
    logger.debug(f"certificates: removed the files of {name}")


def file_names() -> set[str]:
    """Names (file stem) of the certificates in the folder. Not the ``.tmp-*`` files of a write in progress (another
    process's): they are not certificates yet, and removing one would break that write."""
    try:
        return {p.name[: -len(".crt")] for p in CERT_ROOT.glob("*.crt") if p.is_file() and not p.name.startswith(".")}
    except OSError:
        return set()


# ---------------------------------------------------------------------------------------------- HAProxy


class _SslLock:
    """The ssl transaction lock: this process (threads), and other processes through redis (the CLI, other workers)."""

    def __init__(self) -> None:
        self.redis: Redis | None = None

    def __enter__(self) -> _SslLock:
        _ssl_lock.acquire()
        try:
            from hiddifypanel.cache import redis_client

            deadline = time.monotonic() + 30
            while not redis_client.set(_SSL_REDIS_LOCK, "1", nx=True, ex=30) and time.monotonic() < deadline:
                time.sleep(0.2)  # past the deadline: a stale lock of a killed process (it expires anyway)
            self.redis = redis_client
        except Exception as e:
            logger.debug(f"certificates: redis lock unavailable ({e}); only this process is serialized")
        return self

    def __exit__(self, *exc: object) -> None:
        try:
            if self.redis is not None:
                self.redis.delete(_SSL_REDIS_LOCK)
        except Exception:
            pass
        finally:
            _ssl_lock.release()


def _ok(answer: str | None) -> bool:
    return answer is not None and any(ok in answer for ok in ("Success", "Transaction created", "Transaction updated", "New empty certificate store"))


def haproxy_install(name: str, cert_pem: str, key_pem: str) -> bool:
    """Put a certificate into the running HAProxy (no reload). False when it could not (the files are used at its
    next start anyway).

    A certificate is loaded (``show ssl cert``) and, to be served for its name, in the folder's crt-list (SNI picks from
    it). A loaded one missing from the list (e.g. left by an earlier failed install) is added to it: otherwise HAProxy
    keeps sending its default certificate for that name.
    """
    return haproxy_install_path(cert_paths_for_domain(name)[0], cert_pem, key_pem, add_to_list=True)


def haproxy_install_path(path: Path, cert_pem: str, key_pem: str, *, add_to_list: bool) -> bool:
    """``haproxy_install`` for the certificate file ``path``. ``add_to_list``: a certificate of the folder (served by its
    name: loaded when missing and added to the folder's crt-list). Without it (the ``default-crt`` file, loaded by its
    own bind option): only replaced when HAProxy has it loaded; else its next start loads it."""
    cert_path = str(path)
    name = path.name.removesuffix(".crt")
    with _SslLock():
        shown = haproxy_api.command("show ssl cert")
        listed_text = haproxy_api.command(f"show ssl crt-list {CERT_ROOT}") if add_to_list else ""
        if shown is None or listed_text is None:
            logger.debug(f"certificates: HAProxy not reachable; {name} is loaded at its next start")
            return False
        known = cert_path in shown.splitlines()
        if not known and not add_to_list:
            logger.debug(f"certificates: HAProxy has not loaded {cert_path} yet; its next start does")
            return False
        listed = not add_to_list or cert_path in listed_text.splitlines()
        steps: list[tuple[str, str | None]] = []
        if known:
            # Loaded from <name>.crt + <name>.crt.key: the key is updated under its own file name (in the same
            # transaction); a key inside the certificate's payload fails the commit ("unable to load SSL private key").
            steps += [(f"set ssl cert {cert_path}", normalize_pem(cert_pem)), (f"set ssl cert {cert_path}.key", normalize_pem(key_pem))]
        else:
            steps += [(f"new ssl cert {cert_path}", None), (f"set ssl cert {cert_path}", normalize_pem(cert_pem) + normalize_pem(key_pem))]
        steps.append((f"commit ssl cert {cert_path}", None))
        if not listed:
            steps.append((f"add ssl crt-list {CERT_ROOT} {cert_path}", None))
        for cmd, body in steps:
            answer = haproxy_api.command(cmd, body, timeout=10)
            if not _ok(answer):
                logger.warning(f"certificates: HAProxy refused '{cmd}' for {name}: {answer}")
                haproxy_api.command(f"abort ssl cert {cert_path}")
                if not known and not listed:  # the empty slot "new ssl cert" made: a retry starts clean
                    haproxy_api.command(f"del ssl cert {cert_path}")
                return False
    logger.info(f"certificates: HAProxy serves the new certificate of {name}")
    return True


def haproxy_remove(name: str) -> None:
    cert_path = str(cert_paths_for_domain(name)[0])
    with _SslLock():
        shown = haproxy_api.command("show ssl cert")
        if shown is None or cert_path not in shown.splitlines():
            return
        haproxy_api.command(f"del ssl crt-list {CERT_ROOT} {cert_path}")
        answer = haproxy_api.command(f"del ssl cert {cert_path}")
        logger.debug(f"certificates: removed {name} from HAProxy: {answer}")


# ---------------------------------------------------------------------------------------------- tls_store


def is_usable(row: TlsStore | None, host: str) -> bool:
    """The row has a certificate HAProxy can serve for ``host`` for at least a day (self-signed counts)."""
    if row is None or not (row.certificate or "").strip() or not (row.private_key or "").strip():
        return False
    payload = tls_payload(row.certificate, row.private_key, host)
    if not payload or not payload["valid_cert"]:
        return False
    return payload["expires_at"] is None or payload["expires_at"] > datetime.utcnow() + USABLE_FOR


def save(domain: Domain, cert_pem: str, key_pem: str, *, error: str | None = None, install: bool = True) -> bool:
    """Store a certificate of a domain (tls_store), write its files and put it into HAProxy. True when it changed."""
    host = domain_file_key(domain.domain or "")
    payload = tls_payload(cert_pem, key_pem, host)
    if not payload:
        raise ValueError(f"no certificate for {host}")
    row = TlsStore.by_domain_id(domain.id)
    changed = not row or (row.certificate or "").strip() != payload["certificate"]
    if not row:
        row = TlsStore(domain_id=domain.id)
        db.session.add(row)
    row.certificate = payload["certificate"]
    row.private_key = payload["private_key"]
    row.expires_at = payload["expires_at"]
    row.valid_cert = bool(payload["valid_cert"])
    row.self_signed = bool(payload["self_signed"])
    row.fingerprint = payload["fingerprint"] or ""
    row.issuer = payload["issuer"] or ""
    row.auto_renew = True
    row.last_renewal_error = error
    row.updated_at = datetime.utcnow()
    db.session.commit()
    # The files first: a reload / restart of HAProxy loads them. The running HAProxy gets it only once they are written,
    # so the two never differ (a reload would bring the old certificate back).
    try:
        files_changed = write_files(host, row.certificate, row.private_key)
    except OSError as e:
        logger.error(f"certificates: {host}: can not write its files ({e}); not put into the running HAProxy either")
        row.last_renewal_error = f"the certificate files could not be written: {e}"
        db.session.commit()
        return changed
    if install and (changed or files_changed):
        haproxy_install(host, row.certificate, row.private_key)
    return changed


def set_error(domain: Domain, error: str | None) -> None:
    row = TlsStore.by_domain_id(domain.id)
    if row is None:
        return
    row.last_renewal_error = error
    db.session.commit()


def ensure_self_signed(domain: Domain, *, error: str | None = None, install: bool = True) -> bool:
    """Give a domain a self-signed certificate when it has nothing usable. True when one was made."""
    host = domain_file_key(domain.domain or "")
    if not host or "*" in host:
        return False
    row = TlsStore.by_domain_id(domain.id)
    if is_usable(row, host):
        if error is not None:
            set_error(domain, error)
        return False
    cert_pem, key_pem = selfsigned.make(host)
    logger.info(f"certificates: self-signed certificate for {host}" + (f" ({error})" if error else ""))
    save(domain, cert_pem, key_pem, error=error, install=install)
    return True


def domains_of_this_server() -> list[Domain]:
    return Domain.query.filter(Domain.child_id == Child.current().id).order_by(Domain.id).all()


def names_in_use() -> set[str]:
    """File names of every domain served from this machine: this server's and its virtual children's (they share its
    HAProxy). A certificate file is removed only when no domain here uses its name, whichever child the caller is in."""
    from hiddifypanel.models.child import ChildMode

    child_ids = {Child.current().id} | {c.id for c in Child.query.filter(Child.mode == ChildMode.virtual).all()}
    rows = Domain.query.with_entities(Domain.domain).filter(Domain.child_id.in_(child_ids)).all()
    return {key for (name,) in rows if (key := domain_file_key(name or ""))}


def remove_unused(*, install: bool) -> int:
    """Remove the certificates no domain uses any more (and only those). Nothing is removed while no domain is found:
    an empty list is a wrong read, not "remove every certificate"."""
    used = names_in_use()
    if not used:
        logger.warning("certificates: no domain found; keeping every certificate file")
        return 0
    removed = 0
    for name in sorted(file_names() - used - {"localhost"}):
        logger.info(f"certificates: {name} is no longer a domain of this server; removing its certificate")
        if install:
            haproxy_remove(name)
        remove_files(name)
        removed += 1
    if "localhost" in file_names() and file_names() - {"localhost"}:
        # the stand-in of a server without domains: a real certificate is there now
        if install:
            haproxy_remove("localhost")
        remove_files("localhost")
    return removed


def export_all(*, install: bool = False) -> ExportStats:
    """Make data/cert match tls_store: every domain has a usable certificate (a self-signed one when it has none), a
    file is written only when its content differs, and only the files no domain uses any more are deleted.
    ``install``: also update the running HAProxy (the panel at runtime; at apply HAProxy is (re)started after this)."""
    stats = ExportStats()
    if not ensure_folder():
        return stats
    for d in domains_of_this_server():
        host = domain_file_key(d.domain or "")
        if not host:
            continue
        try:
            if "*" not in host and ensure_self_signed(d, install=install):
                stats.self_signed += 1
                continue
            row = TlsStore.by_domain_id(d.id)
            if row and (row.certificate or "").strip() and (row.private_key or "").strip():
                if write_files(host, row.certificate, row.private_key):  # OSError: logged below, the next domain goes on
                    stats.written += 1
                    if install:
                        haproxy_install(host, row.certificate, row.private_key)
        except Exception as e:
            logger.exception(f"certificates: export of {host} failed: {e}")
    stats.removed = remove_unused(install=install)
    if not file_names():
        # HAProxy does not start without a certificate (no domain at all yet)
        cert_pem, key_pem = selfsigned.make("localhost")
        write_files("localhost", cert_pem, key_pem)
        stats.self_signed += 1
    # The certificate sent to a client without SNI (the panel opened by an IP): from what is stored, no network here
    from hiddifypanel.acme import default_cert

    default_cert.ensure_safely(install=install, allow_issue=False)
    logger.debug(f"certificates: export done {stats}")
    return stats


def remove_domain(name: str) -> None:
    """A domain was deleted (its tls_store row goes with it): only its certificate leaves HAProxy and the folder, and
    only when no other domain here has the same file name. The other certificates are not touched."""
    host = domain_file_key(name)
    logger.debug(f"certificates: domain {host} deleted")
    if not host or host in names_in_use():
        return
    haproxy_remove(host)
    remove_files(host)

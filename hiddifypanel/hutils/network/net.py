import base64
import glob
import ipaddress
import json
import os
import random
import re
import socket
import ssl
import threading
import time
import urllib.request
from collections.abc import Callable, Iterable
from typing import Literal
from urllib.parse import urlparse

import dns.resolver
import psutil
import requests
from dns.rdtypes.svcbbase import ECHParam
from loguru import logger

from hiddifypanel.cache import STATIC, cache, redis_client
from hiddifypanel.hutils.network import maxmind
from hiddifypanel.models import *

from .fake_sites import FAKE_SITES


#: The longest wait for the addresses of one name (seconds). The system's resolver alone takes 20 s and more for a domain
#: whose name servers are gone, and building the configs or a subscription waits for it.
DOMAIN_IPS_SECONDS = 8
_DOMAIN_IPS_KEPT = 300
#: "There is no address" is asked for again sooner: that takes DNS no time, and the record may just have been added
_NO_DOMAIN_IPS_KEPT = 60
#: The last answer, for ``get_domain_ips_lazy``
_DOMAIN_IPS_LAST_KEPT = 24 * 3600
#: Names asked at once by ``warm_up``
_WARM_AT_ONCE = 32

type IPs = set[ipaddress.IPv4Address | ipaddress.IPv6Address]


#: What the resolver says when a name has no such address; any other error is no answer (DNS down, no memory, too many open files)
_NO_ADDRESS = {getattr(socket, name) for name in ("EAI_NONAME", "EAI_NODATA", "EAI_ADDRFAMILY") if hasattr(socket, name)}


def get_domain_ip(domain: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    ips, cached = _known_domain_ips(domain)
    if not ips and cached:  # asked again: the record may have been added since
        ips = get_domain_ips(domain)
    return random.choice(list(ips)) if ips else None


def get_domain_ips_cached(domain: str) -> IPs:
    return _known_domain_ips(domain)[0]


def get_domain_ips_lazy(domain: str) -> IPs:
    """The addresses of ``domain`` without waiting for DNS: the last known answer (also when that was none), asked for again in
    the background once it is old. Only a name never asked about is waited for."""
    try:
        # The last answer first: after a hiccup the other one is "no answer", which would change the configs' names
        if kept := redis_client.get(f"domain-ips-last:{domain}") or redis_client.get(f"domain-ips:{domain}"):
            if not redis_client.exists(f"domain-ips:{domain}"):
                _refresh_domain_ips(domain)
            return {ipaddress.ip_address(ip) for ip in json.loads(kept)}
    except Exception as e:
        logger.debug(f"last addresses of {domain} not read: {e}")
    return get_domain_ips_cached(domain)


def _refresh_domain_ips(domain: str) -> None:
    """Ask DNS in the background, once for all the workers."""
    if redis_client.set(f"domain-ips-asking:{domain}", "1", nx=True, ex=DOMAIN_IPS_SECONDS + 5):
        try:
            threading.Thread(target=get_domain_ips, args=(domain,), name="domain-ips-refresh", daemon=True).start()
        except RuntimeError:  # no thread to spare: a later call asks
            pass


def _known_domain_ips(domain: str) -> tuple[IPs, bool]:
    """The addresses of ``domain``, and whether they are from the cache."""
    try:
        if kept := redis_client.get(f"domain-ips:{domain}"):
            return {ipaddress.ip_address(ip) for ip in json.loads(kept)}, True
    except Exception:
        pass
    return get_domain_ips(domain), False


def get_domain_ips(domain: str, timeout: float = DOMAIN_IPS_SECONDS) -> IPs:
    """The addresses of ``domain`` by the system's resolver (/etc/hosts too), as many as it finds within ``timeout`` seconds.
    Asked now; the answer is kept for ``get_domain_ips_cached``."""
    ips, whole = _ask_domain_ips(domain, timeout)
    key = f"domain-ips:{domain}"
    try:
        kept, last = (json.loads(redis_client.get(k) or "[]") for k in (key, f"domain-ips-last:{domain}"))
        answer = json.dumps([str(ip) for ip in ips])
        if whole or not kept:  # half an answer does not replace addresses that are kept
            redis_client.set(key, answer, ex=_NO_DOMAIN_IPS_KEPT if whole and not ips else _DOMAIN_IPS_KEPT)
        if whole or not (kept or last):
            redis_client.set(f"domain-ips-last:{domain}", answer, ex=_DOMAIN_IPS_LAST_KEPT)
    except Exception:
        pass
    return ips


def _ask_domain_ips(domain: str, timeout: float) -> tuple[IPs, bool]:
    """``get_domain_ips``, and whether DNS answered for both IPv4 and IPv6."""
    try:
        return {ipaddress.ip_address(domain)}, True
    except ValueError:
        pass
    deadline = time.monotonic() + timeout
    found: dict[socket.AddressFamily, set] = {}

    def ask(family: socket.AddressFamily) -> None:
        for _ in range(3):
            if time.monotonic() >= deadline:
                return
            try:
                found[family] = {ipaddress.ip_address(row[4][0].split("%")[0]) for row in socket.getaddrinfo(domain, None, family, socket.SOCK_STREAM)}
                return
            except socket.gaierror as e:
                if e.errno in _NO_ADDRESS:
                    found[family] = set()
                    return
            except ValueError:  # not a name DNS can have
                found[family] = set()
                return
            except OSError:
                pass
            time.sleep(0.2)

    # A lookup can not be stopped, only left alone: daemon threads, which hold up neither the caller nor the end of a CLI command
    threads = [threading.Thread(target=ask, args=(family,), name="domain-ips", daemon=True) for family in (socket.AF_INET, socket.AF_INET6)]
    _run_until(threads, deadline)
    answers = dict(found)
    ips = set().union(*answers.values())
    whole = len(answers) == len(threads)
    if not whole:
        logger.warning(f"DNS gives no {'whole ' if ips else ''}answer for {domain}: went on with {', '.join(sorted(map(str, ips))) or 'no address'}")
    return ips, whole


def _run_until(threads: list[threading.Thread], deadline: float) -> None:
    started = []
    for thread in threads:
        try:
            thread.start()
        except RuntimeError:  # no thread to spare: as if it had not answered
            break
        started.append(thread)
    for thread in started:
        thread.join(max(0.0, deadline - time.monotonic()))


def warm_up(cached: Callable[[str], object], names: Iterable[str], timeout: float) -> None:
    """Call ``cached`` for all the names at once, for the calls that follow: one after another, several domains that do not
    answer added up."""
    todo = list(dict.fromkeys(name for name in names if name))

    def call(name: str) -> None:
        try:
            cached(name)
        except Exception as e:  # the call that follows shows it
            logger.debug(f"{getattr(cached, '__name__', cached)}({name}) failed: {e}")

    for start in range(0, len(todo), _WARM_AT_ONCE):
        threads = [threading.Thread(target=call, args=(name,), name="warm-up", daemon=True) for name in todo[start : start + _WARM_AT_ONCE]]
        _run_until(threads, time.monotonic() + timeout)


def kernel_ipv6_available() -> bool:
    """False when the kernel has IPv6 off (``ipv6.disable=1`` or ``disable_ipv6=1``): nothing can bind or reach IPv6."""
    try:
        if not os.path.isdir("/proc/sys/net/ipv6"):
            return False
        with open("/proc/sys/net/ipv6/conf/all/disable_ipv6") as f:
            return f.read().strip() != "1"
    except OSError:
        return False


def _warp_addresses() -> set[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    """Addresses on the WARP tunnel. They are not this server's addresses."""
    found: set[ipaddress.IPv4Address | ipaddress.IPv6Address] = set()
    try:
        for addr in psutil.net_if_addrs().get("warp", []):
            if addr.family not in (socket.AF_INET, socket.AF_INET6):
                continue
            found.add(ipaddress.ip_address(addr.address.split("%")[0]))
    except (OSError, ValueError):
        pass
    return found


def get_interface_public_ip(version: Literal[4, 6]) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    addresses = []
    try:
        interfaces = psutil.net_if_addrs()
        for name, interface_addresses in interfaces.items():
            if name == "warp":
                continue
            for addr in interface_addresses:
                if version == 4 and addr.family == socket.AF_INET:
                    ip = addr.address
                elif version == 6 and addr.family == socket.AF_INET6:
                    ip = addr.address
                else:
                    continue

                try:
                    ip_obj = ipaddress.ip_address(ip.split("%")[0])  # Remove scope_id for IPv6
                    if ip_obj.is_global:
                        addresses.append(ip_obj)
                except ValueError:
                    continue

        return addresses

    except (OSError, KeyError):
        return []


_IPS_MEMO_SECONDS = 5  # building the configs asks for the addresses once per domain
_local_memo: dict[int, tuple[float, str, list]] = {}


def _local_ips(version: Literal[4, 6]) -> tuple[str, list[ipaddress.IPv4Address | ipaddress.IPv6Address]]:
    """The public addresses this machine has right now, the one it goes out with first (no network request), and a key
    that changes with them. Behind NAT there is none; the private address it goes out with is in the key too."""
    if (memo := _local_memo.get(version)) and time.monotonic() - memo[0] < _IPS_MEMO_SECONDS:
        return memo[1], list(memo[2])
    source, found = _source_address(version), []
    if version == 4 or kernel_ipv6_available():
        warp = _warp_addresses()
        main = [source] if source and source.is_global else []
        found = [ip for ip in dict.fromkeys([*main, *get_interface_public_ip(version)]) if ip not in warp]
    key = f"{source or ''}|{','.join(sorted(map(str, found)))}"
    _local_memo[version] = (time.monotonic(), key, found)
    return key, list(found)


def _source_address(version: Literal[4, 6]) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    """The address this machine goes out with (private behind NAT), None without a route."""
    try:
        with socket.socket(socket.AF_INET6 if version == 6 else socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("2001:4860:4860::8888" if version == 6 else "8.8.8.8", 80))  # UDP: nothing is sent
            return ipaddress.ip_address(s.getsockname()[0].split("%")[0])
    except (OSError, ValueError):
        return None


def has_route(version: Literal[4, 6]) -> bool:
    """Whether this machine can send to the internet over this IP version (also behind NAT; no network request)."""
    return _source_address(version) is not None


def _known_external_ip(version: Literal[4, 6], local_key: str) -> tuple[str, float, bool]:
    """The last answer about the address the internet sees, its age in seconds and whether the last lookup worked.
    Only for the same local addresses: after the server's IP changes, the answer about the old one is not used."""
    try:
        kept = json.loads(redis_client.get(f"server-external-ip:{version}") or "{}")
        if kept.get("local") == local_key:
            return kept["ip"], max(0.0, time.time() - kept["at"]), bool(kept["ok"])
    except Exception:
        pass
    return "", float("inf"), False


def _external_ip(version: Literal[4, 6], local_key: str, max_age: float = 600) -> str:
    """The address the internet sees, "" if it was never known. A failed lookup keeps the last answer."""
    ip, age, ok = _known_external_ip(version, local_key)
    if age < (max_age if ok else min(max_age, 120)):
        return ip
    ok = False
    if local_key.split("|", 1)[0]:  # there is a route
        try:
            with urllib.request.urlopen(f"https://v{version}.ident.me/", timeout=2) as answer:
                ip, ok = str(ipaddress.ip_address(answer.read().decode("utf8").strip())), True
        except Exception:
            pass
    try:
        redis_client.set(f"server-external-ip:{version}", json.dumps({"local": local_key, "ip": ip, "at": time.time(), "ok": ok}))
    except Exception:
        pass
    return ip


def _with_external(local: list, external: str) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    if not external:
        return local
    ip = ipaddress.ip_address(external)
    return local if ip in local or ip in _warp_addresses() else [*local, ip]


def get_ips(version: Literal[4, 6] | None = None, max_age: float = 600) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    """The addresses of this server. ``max_age``: how old (seconds) the answer from outside may be."""
    if not version:
        return [*get_ips(4, max_age), *get_ips(6, max_age)]
    if version == 6 and not kernel_ipv6_available():
        return []
    key, local = _local_ips(version)
    return _with_external(local, _external_ip(version, key, max_age))


_ips_refreshing = threading.Lock()


def _refresh_external_ips() -> None:
    try:
        get_ips(max_age=60)  # may wait for ident.me: only ever runs in the background
    except Exception:
        pass
    finally:
        _ips_refreshing.release()


def get_ips_lazy(version: Literal[4, 6] | None = None) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    """Server IPs for a user request: never waits for the network.

    The address the internet sees is the last known one; it is looked up again in a background thread."""
    out, refresh = [], False
    for v in (version,) if version else (4, 6):
        if v == 6 and not kernel_ipv6_available():
            continue
        key, local = _local_ips(v)
        external, age, _ok = _known_external_ip(v, key)
        refresh = refresh or age >= 60
        out.extend(_with_external(local, external))
    if refresh and _ips_refreshing.acquire(blocking=False):
        try:
            threading.Thread(target=_refresh_external_ips, name="refresh-server-ips", daemon=True).start()
        except RuntimeError:  # no thread to spare
            _ips_refreshing.release()
    return out


def is_old_server_ip(address: str, live: list[ipaddress.IPv4Address | ipaddress.IPv6Address]) -> bool:
    """Whether an auto-detected address is not this server's now; ``live``: its addresses (get_ips or get_ips_lazy).

    Behind NAT the public address is only known from outside: with none found although there is a route, the lookup
    failed, and the address is kept."""
    try:
        ip = ipaddress.ip_address(str(address).strip())
    except ValueError:
        return False
    if ip in live:
        return False
    return any(known.version == ip.version for known in live) or _source_address(ip.version) is None


def get_ip_str(version: Literal[4, 6]) -> str | None:
    ip = get_ip(version)
    return str(ip) if ip else None


def get_server_ip_str() -> str | None:
    """The address to open this server by: its IPv4, or its IPv6 on a server without one."""
    return get_ip_str(4) or get_ip_str(6)


def get_ip(version: Literal[4, 6]) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    """The server's main address: the public one it goes out with, another one it has, or the one the internet sees."""
    key, local = _local_ips(version)
    if local:
        return local[0]
    return next(iter(_with_external([], _external_ip(version, key))), None)


def get_random_user_agent():
    try:
        uas = requests.get(
            "https://cdn.jsdelivr.net/gh/microlinkhq/top-user-agents@master/src/index.json",
            timeout=5,
        ).json()
        if uas:
            return random.sample(uas, 1)[0]
    except BaseException:
        pass
    return "Mozilla/5.0"


def random_fake_sites(count: int, exclude: set[str] = frozenset()) -> list[str]:
    """Distinct random fake domains (decoy / Telegram FakeTLS ...) from the checked list (fewer when it has fewer)."""
    pool = [d for d in FAKE_SITES if d not in exclude]
    return random.sample(pool, min(max(count, 0), len(pool)))


_FALLBACK_DOMAINS = [
    "fa.wikipedia.org",
    "en.wikipedia.org",
    "wikipedia.org",
    "yahoo.com",
    "en.yahoo.com",
    "msn.com",
    "fast.com",
    "speedtest.net",
    "flightradar24.com",
    "chess.com",
    "amazon.com",
    "google.com",
    "gstatic.com",
    "hcaptcha.com",
    "sourceforge.net",
    "github.com",
    "www.google.com",
    "dash.cloudflare.com",
    "cloudflare.com",
    "www.gstatic.com",
    "fonts.gstatic.com",
    "bbc.com",
    "www.wikipedia.org",
]


def get_random_domains(count: int = 1, retry: int = 2) -> list[str]:
    """Pick random domains for decoy/reality from OONI (sites reachable in Iran); FAKE_SITES when it fails.

    Network calls are hard-capped so a fresh ``init_db`` cannot hang for minutes
    when OONI/CDN is unreachable (common in Docker / restricted networks).
    """
    count = max(1, int(count))
    try:
        region = "CN" if retry < 2 else "IR"
        # measurements repeat domains: ask for a few times more than wanted (OONI answers at most 1000 per call)
        limit = min(max(100, count * 5), 1000)
        irurl = f"https://api.ooni.io/api/v1/measurements?probe_cc={region}&test_name=web_connectivity&anomaly=false&confirmed=false&failure=false&limit={limit}&offset={(2 - retry % 2) * 100}"
        data_ir = requests.get(irurl, timeout=5 if count <= 100 else 30).json()
        domains = [urlparse(d["input"]).netloc.lower() for d in data_ir.get("results", {}) if d.get("scores", {}).get("blocking_country") == 0.0]
        domains = list(dict.fromkeys(d for d in domains if d and not d.endswith(".ir") and ".gov" not in d))
        if len(domains) >= count:
            return random.sample(domains, count)
        if domains:
            return domains + random_fake_sites(count - len(domains), exclude=set(domains))
        raise ValueError("OONI returned no usable domains")
    except BaseException as e:
        print("Error, getting random domains... ", e, "retrying...", retry)
        if retry <= 0:
            print("Error, using the fake sites list")
            return random_fake_sites(count)
        return get_random_domains(count, retry - 1)


# not used
def is_domain_support_tls_13(domain: str) -> bool:
    context = ssl.create_default_context()
    port = 433
    with socket.create_connection((domain, port), timeout=2) as sock:
        with context.wrap_socket(sock, server_hostname=domain) as ssock:
            return ssock.version() == "TLSv1.3"


def is_domain_support_h2_tls13(sni: str, server: str = "") -> bool:
    try:
        context = ssl.create_default_context(purpose=ssl.Purpose.SERVER_AUTH)
        context.options |= ssl.OP_NO_SSLv2 | ssl.OP_NO_SSLv3 | ssl.OP_NO_TLSv1 | ssl.OP_NO_TLSv1_1
        context.options |= ssl.OP_NO_COMPRESSION
        context.set_ciphers("ECDHE+AESGCM:ECDHE+CHACHA20:DHE+AESGCM:DHE+CHACHA20")
        context.set_alpn_protocols(["h2"])
        start_time = time.monotonic()
        with socket.create_connection((server or sni, 443), timeout=2) as sock:
            with context.wrap_socket(sock, server_hostname=sni) as ssock:
                elapsed_time = time.monotonic() - start_time
                valid = ssock.version() == "TLSv1.3"
                if valid:
                    if int(max(1, elapsed_time * 1000)):
                        return True
                return False
    except Exception as e:
        print(f"{sni} {e}")
        return False


# A HelloRetryRequest is a ServerHello with this random (RFC 8446, 4.1.3)
_TLS13_HELLO_RETRY_RANDOM = bytes.fromhex("cf21ad74e59a6111be1d8c021e65b891c2a211167abb8c5e079e09e2c8a8339c")


def is_domain_support_x25519(sni: str, server: str = "") -> bool:
    """The domain answers a TLS 1.3 ClientHello that offers only the X25519 key exchange, which REALITY's handshake
    is built on: no alert and no HelloRetryRequest for another group (some sites accept only NIST curves)."""

    def ext(kind: int, body: bytes) -> bytes:
        return kind.to_bytes(2, "big") + len(body).to_bytes(2, "big") + body

    name = sni.encode()
    extensions = b"".join(
        [
            ext(0x0000, (len(name) + 3).to_bytes(2, "big") + b"\x00" + len(name).to_bytes(2, "big") + name),  # server_name
            ext(0x000A, b"\x00\x02\x00\x1d"),  # supported_groups: x25519
            ext(0x000D, b"\x00\x08\x04\x03\x08\x04\x04\x01\x05\x01"),  # signature_algorithms
            ext(0x0010, b"\x00\x03\x02h2"),  # ALPN: h2
            ext(0x002B, b"\x02\x03\x04"),  # supported_versions: TLS 1.3
            ext(0x0033, b"\x00\x24\x00\x1d\x00\x20" + os.urandom(32)),  # key_share: x25519
        ]
    )
    suites = b"\x00\x06\x13\x01\x13\x02\x13\x03"
    hello = b"\x03\x03" + os.urandom(32) + b"\x20" + os.urandom(32) + suites + b"\x01\x00" + len(extensions).to_bytes(2, "big") + extensions
    handshake = b"\x01" + len(hello).to_bytes(3, "big") + hello
    record = b"\x16\x03\x01" + len(handshake).to_bytes(2, "big") + handshake
    try:
        with socket.create_connection((server or sni, 443), timeout=3) as sock:
            sock.sendall(record)
            sock.settimeout(3)
            reply = b""
            while len(reply) < 5 + 4 + 2 + 32:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                reply += chunk
    except Exception as e:
        print(f"{sni} {e}")
        return False
    # a handshake record with a ServerHello (type 2) whose random is not the HelloRetryRequest one
    return len(reply) >= 43 and reply[0] == 0x16 and reply[5] == 0x02 and reply[11:43] != _TLS13_HELLO_RETRY_RANDOM


def is_domain_reality_friendly(domain: str) -> bool:
    return is_domain_support_h2_tls13(domain) and is_domain_support_x25519(domain)


def fallback_domain_compatible_with_servernames(fallback_domain: str, servername: str) -> bool:
    return is_domain_support_h2_tls13(servername, fallback_domain)


def get_random_decoy_domain() -> str:
    """Pick a Let's-Encrypt domain for decoy TLS.

    Prefer local fallbacks (bounded TLS probes) before calling OONI so ``_v1``
    init cannot stall ~10 minutes on a bad network.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    def _first_letsencrypt(domains: list[str]) -> str | None:
        if not domains:
            return None
        with ThreadPoolExecutor(max_workers=min(8, len(domains))) as executor:
            futures = {executor.submit(is_domain_use_letsencrypt, d): d for d in domains}
            for future in as_completed(futures):
                d = futures[future]
                try:
                    if future.result():
                        for f in futures:
                            f.cancel()
                        return d
                except BaseException:
                    continue
        return None

    try:
        found = _first_letsencrypt(get_random_domains(8, retry=1))
        if found:
            return found
    except BaseException:
        pass

    # OONI failed or had no Let's Encrypt site: the checked list (still on Let's Encrypt? offline: any of them).
    candidates = random_fake_sites(8)
    return _first_letsencrypt(candidates) or candidates[0]


def is_domain_use_letsencrypt(domain: str) -> bool:
    """
    This function is used to filter the payment and big companies to
    avoid phishing detection
    """
    try:
        with socket.create_connection((domain, 443), timeout=2) as sock:
            context = ssl.create_default_context()
            with context.wrap_socket(sock, server_hostname=domain) as ssock:
                certificate = ssock.getpeercert()

        issuer = dict(x[0] for x in certificate.get("issuer", []))

        return issuer.get("organizationName") == "Let's Encrypt"
    except BaseException:
        return False


def pick_reality_friendly_domain(fallback: str = "yahoo.com") -> str:
    """Fast reality SNI/fallback picker for migrations (no long OONI loops)."""
    candidates = random.sample(_FALLBACK_DOMAINS, min(10, len(_FALLBACK_DOMAINS)))
    for d in candidates:
        if is_domain_reality_friendly(d):
            return d
    try:
        for d in get_random_domains(10, retry=1):
            if is_domain_reality_friendly(d):
                return d
    except BaseException:
        pass
    return fallback


@cache.cache(ttl=300)
def get_direct_host_or_ip(prefer_version: int) -> str:
    from hiddifypanel.models import Domain

    direct = Domain.query.filter(Domain.mode == DomainType.direct).first()
    if direct:
        return direct.domain

    direct = get_ip_str(prefer_version)
    if direct:
        return direct

    return get_ip_str(4 if prefer_version == 6 else 6)


# not used
def get_warp_info() -> str:
    proxies = dict(http="socks5://127.0.0.1:3000", https="socks5://127.0.0.1:3000")
    res = requests.get("https://cloudflare.com/cdn-cgi/trace", proxies=proxies, timeout=1).text

    dicres = {line.split("=")[0]: line.split("=")[0] for line in res}
    return str(dicres)


def is_ssh_password_authentication_enabled() -> bool:
    def check_file(file_path: str) -> bool:
        if os.path.isfile(file_path):
            try:
                with open(file_path) as f:
                    for line in f.readlines():
                        line = line.strip()
                        if line.startswith("#"):
                            continue
                        if re.search(r"^PasswordAuthentication\s+no", line, re.IGNORECASE):
                            return False
            except Exception as e:
                print(e)

        return True

    for config_file in glob.glob("/etc/ssh/sshd*") + glob.glob("/etc/ssh/sshd*/*"):
        if not check_file(config_file):
            return False

    return True


def is_out_of_range_port(port: int) -> bool:
    return port < 1 or port > 65535


def add_number_to_ipv4(ip: str, number: int) -> str:
    octets = list(map(int, ip.split(".")))

    octets[2] = octets[2] + (octets[3] + number) // 256
    octets[3] = (octets[3] + number) % 256

    return f"{octets[0]}.{octets[1]}.{octets[2]}.{octets[3]}"


def add_number_to_ipv6(ip: str, number: int) -> str:
    segments = ip.split(":")

    # Increment the last segment by the specified number
    segments[-1] = hex(int(segments[-1] or "0", 16) + number)[2:]

    # Join the segments back together with colons
    modified_ipv6 = ":".join(segments)

    return modified_ipv6


@cache.cache(600, modes=STATIC)
def is_in_same_asn(domain_or_ip: str, domain_or_ip_target: str) -> bool:
    """Returns True if domain is in panel ASN"""
    try:
        ip = domain_or_ip if is_ip(domain_or_ip) else get_domain_ip(domain_or_ip)
        ip_target = domain_or_ip_target if is_ip(domain_or_ip_target) else get_domain_ip(domain_or_ip_target)

        if not ip or not ip_target:
            return False

        ip_asn = get_ip_asn(ip)
        ip_target_asn = get_ip_asn(ip_target)

        if not ip_asn or not ip_target_asn:
            return False

        return ip_asn == ip_target_asn
    except Exception as e:
        print(f"An error occurred: {e}")
        return False

        # hutils.flask.flash(_("domain.reality.asn_issue") +
        #                    f"<br> Server ASN={asn_ipv4.get('autonomous_system_organization','unknown')}<br>{domain}_ASN={asn_dip.get('autonomous_system_organization','unknown')}", "warning")


@cache.cache(600, modes=STATIC)
def get_ip_asn(ip: ipaddress.IPv4Address | ipaddress.IPv6Address | str) -> str:
    info = maxmind.get_ip_info(str(ip))
    if not info.db_available:
        return __get_ip_asn_api(ip)
    return "" if info.asn_org == "unknown" else info.asn_org


def __get_ip_asn_api(ip: ipaddress.IPv4Address | ipaddress.IPv6Address | str) -> str:
    ip = str(ip)
    if not is_ip(ip):
        return ""
    endpoint = f"https://ipapi.co/{ip}/asn/"
    return str(requests.get(endpoint).content)


@cache.cache(3600, modes=STATIC)
def is_ip(input: str):
    try:
        _ = ipaddress.ip_address(input)
        return True
    except:
        return False


def resolve_domain_with_api(domain: str) -> str:
    if not domain:
        return ""
    endpoint = f"http://ip-api.com/json/{domain}?fields=query"
    return str(requests.get(endpoint).json().get("query"))


@cache.cache(ttl=3600, modes=STATIC)
def get_tls_peer_pins(host: str, server_name: str, port: int = 443) -> tuple[str, str]:
    """Leaf cert SHA-256 hex and SPKI SHA-256 b64 as seen by a TLS client.

    Used for CDN domain-fronting pins (edge cert), not the origin cert on disk.
    """
    from hiddifypanel.proxy_v3.tls_store_sync import cert_sha256_hex_from_pem, public_key_sha256_from_pem

    connect_host = str(host or "").strip().strip("[]")
    sni = str(server_name or "").strip()
    if not connect_host or not sni or "*" in connect_host:
        return ("", "")
    try:
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        with socket.create_connection((connect_host, int(port or 443)), timeout=5) as sock:
            with context.wrap_socket(sock, server_hostname=sni) as ssock:
                der = ssock.getpeercert(binary_form=True)
    except Exception:
        return ("", "")
    if not der:
        return ("", "")
    pem = ssl.DER_cert_to_PEM_cert(der)
    return (cert_sha256_hex_from_pem(pem) or "", public_key_sha256_from_pem(pem) or "")


@cache.cache(600, modes=STATIC)
def get_ech_info(domain: str) -> str | None:
    try:
        resolver = dns.resolver.Resolver()
        resolver.nameservers = ["1.1.1.1"]  # Cloudflare DNS

        answers = resolver.resolve(domain, "HTTPS")
        for rdata in answers:
            for param in rdata.params.values():
                if isinstance(param, ECHParam):
                    ech_bytes = param.ech
                    return base64.b64encode(ech_bytes).decode()
    except BaseException:
        pass

    return None


CLOUDFLARE_ECH_DOMAIN = "cloudflare-ech.com"


@cache.cache(600, modes=STATIC)
def get_domain_ech_info(domain: str) -> str | None:
    """ECH config of the domain; Cloudflare-hosted domains fall back to the shared cloudflare-ech.com config."""
    if ech := get_ech_info(domain):
        return ech
    try:
        from hiddifypanel.hutils.network import domain_detect

        if (domain_detect.detect_domain(domain).get("cdn") or "").lower() != "cloudflare":
            return None
    except Exception:
        return None
    return get_ech_info(CLOUDFLARE_ECH_DOMAIN)


def get_ech_public_name(ech_b64: str) -> str:
    """Outer SNI (public_name) inside a base64 ECHConfigList; '' when it can't be parsed."""
    try:
        data = base64.b64decode(ech_b64)
        pos = 2  # ECHConfigList length
        while pos + 4 <= len(data):
            version, length = int.from_bytes(data[pos : pos + 2], "big"), int.from_bytes(data[pos + 2 : pos + 4], "big")
            body = data[pos + 4 : pos + 4 + length]
            pos += 4 + length
            if version != 0xFE0D:
                continue
            i = 3  # config_id(1) + kem_id(2)
            i += 2 + int.from_bytes(body[i : i + 2], "big")  # public_key
            i += 2 + int.from_bytes(body[i : i + 2], "big")  # cipher_suites
            i += 1  # maximum_name_length
            n = body[i]
            return body[i + 1 : i + 1 + n].decode()
    except Exception:
        pass
    return ""


def _port_list(value) -> list[str]:
    """A port setting as a list: one number, or comma / space separated numbers; nothing when it is not set."""
    return [p for p in re.split(r"[\s,;]+", str(value if value is not None else "")) if p]


def public_port_proxy_name(row) -> str:
    """The service name a custom proxy's ports are listed under in all_public_ports()."""
    return re.sub(r"[^A-Za-z0-9_-]+", "-", str(row.slug or row.name or f"proxy-{row.id}")).strip("-") or f"proxy-{row.id}"


def public_port_proxy_ids() -> dict[str, dict]:
    """Service name in all_public_ports() -> the custom proxy's id and display name, so a listed port can link to its proxy."""
    from hiddifypanel.models import Child
    from hiddifypanel.models.custom_proxy import CustomProxy

    rows = CustomProxy.query.filter(CustomProxy.child_id == Child.current().id).all()
    return {public_port_proxy_name(r): {"id": r.id, "name": r.name or ""} for r in rows}


def all_public_ports():
    """Every port the internet must reach on this server: the gateway, the panel's own services and the custom proxies' own ports.

    hysteria / tuic / naive / mieru / shadowsocks 2022 / ssh are custom proxies now: their ports are the proxies' (IP-based ones and
    those with their own public port), not settings or per-domain ports."""
    from hiddifypanel.models import Child
    from hiddifypanel.models.custom_proxy import CustomProxy, CustomProxyMode
    from hiddifypanel.proxy_v3.custom_proxy_ports import firewall_protocols_for_proxy, mode_uses_firewall_ports, ports_for_proxy_row
    from hiddifypanel.proxy_v3.proxy_render_matrix import _domains_for_proxy_row

    tcp_ports = {80: "http", 443: "tls"}
    udp_ports = {
        443: "quic",
    }

    def add(ports, setting, name):
        for p in _port_list(hconfig(setting)):
            ports[p] = name

    if hconfig(ConfigEnum.wireguard_enable):
        add(udp_ports, ConfigEnum.wireguard_port, "wireguard")

    # The gateway listens on 80 / 443 only (above); the old tls_ports / http_ports settings (hidden) would still open the
    # ports a server had in them. A domain's own ports are added below.

    child_id = Child.current().id
    domains = Domain.query.filter(Domain.child_id == child_id).all()
    # A domain can have its own gateway ports.
    for d in domains:
        if d.tls_port:
            tcp_ports[d.tls_port] = "tls"
            udp_ports[d.tls_port] = "quic"
        if d.http_port:
            tcp_ports[d.http_port] = "http"

    # Custom proxies that listen on their own public ports (IP based, single or automatic public ports).
    for row in CustomProxy.query.filter(CustomProxy.child_id == child_id).all():
        if not row.enable or not mode_uses_firewall_ports(row.mode):
            continue
        name = public_port_proxy_name(row)
        protocols = firewall_protocols_for_proxy(row)
        # Automatic ports are one per domain.
        resolved = [ports_for_proxy_row(row, domain_id=d.id) for d in _domains_for_proxy_row(row, domains)] if row.mode == CustomProxyMode.domains_auto_public_ports else [ports_for_proxy_row(row)]
        for r in resolved:
            if "tcp" in protocols:
                for p in r.tcp_ports:
                    tcp_ports[p] = name
            if "udp" in protocols:
                for p in r.udp_ports:
                    udp_ports[p] = name

    def to_int(ports):
        r = {}
        for p, v in ports.items():
            try:
                if ip := int(p):
                    r[ip] = v
            except:
                pass
        return {k: v for k, v in sorted(r.items())}

    return {"tcp": to_int(tcp_ports), "udp": to_int(udp_ports)}

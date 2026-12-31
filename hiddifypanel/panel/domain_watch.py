"""The panel's domains are checked in DNS every half an hour (sooner to make sure of a new problem), and what is wrong with them is kept: the Domains page shows a
domain that is gone as soon as it opens (asking DNS then takes many seconds), the bell and the Telegram bot tell about it.

Which domains and what counts as wrong: ``needs_dns`` and hutils/network/domain_dns.py."""

from __future__ import annotations

import ipaddress
import json
import time
from dataclasses import dataclass, field
from typing import Any, Literal, TypedDict

from loguru import logger

from hiddifypanel import hutils
from hiddifypanel.cache import redis_client
from hiddifypanel.database import db
from hiddifypanel.hutils.network import domain_dns
from hiddifypanel.models import Child, Domain, DomainType, FakeMode

_KEY = "domain-watch:{}"  # by child: json {domain id: Problem}
_BACK = "domain-watch:back:{}"  # by child: json {domain id: Back}
#: The bell tells that a domain works again for this long
BACK_KEEP = 3 * 24 * 3600
_KEEP = 24 * 3600  # not for ever: a panel that stopped checking does not go on marking
_NEXT = "domain-watch:next"  # json {"at": when to check again, "quick": quick checks in a row, "unsure": {about: when it had no answer}}
_RUNNING = "domain-watch:running"
#: A domain that got no answer is not news again for this long: some never get one, some only now and then
UNSURE_KEPT = 6 * 3600
#: Domains break rarely: with nothing new, DNS is asked this often. (Opening the Domains page asks too.)
EVERY = 30 * 60
#: ... and this soon after a new problem or a check without an answer: only a second look tells it from a hiccup
QUICK = 3 * 60
#: Then it has settled, one way or the other
MAX_QUICK = 3
#: Published when what is known changes: the open Domains page follows it (as it does "cert")
TAG = "domain-dns"


class Problem(TypedDict):
    domain: str
    kind: Literal["no_dns", "elsewhere"]
    ips: list[str]  # where it points now
    since: float  # when it stopped working (another kind of problem later changes nothing)
    about: str  # see ``_about``
    direct: bool
    confirmed: bool  # still wrong at a later check


class Back(TypedDict):
    domain: str
    about: str
    since: float  # when it had stopped
    at: float  # when it was seen to work again


@dataclass(frozen=True)
class State:
    problems: dict[int, Problem] = field(default_factory=dict)
    #: ids that could not be checked now (their last known problem stays)
    unknown: list[int] = field(default_factory=list)
    #: ``_about`` of every domain there is to check
    known: frozenset[str] = frozenset()
    #: ``_about`` of the ones in ``unknown``
    unsure: frozenset[str] = frozenset()
    own_ips: tuple[str, ...] = ()
    #: The check itself broke (the database): nothing is known about these domains now
    failed: bool = False


def own_addresses(child_id: int, *, wait: bool = True) -> set[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    """What a domain of this server may point to: the addresses it has now, and the ones added by hand (e.g. a floating
    IP, which it can not see itself). Not the other found ones: they may be from before the server moved.
    ``wait``: look the address up from outside when that is due (seconds), instead of taking the last known one."""
    from hiddifypanel.models.server_ip import ServerIp

    mine = set(hutils.network.get_ips() if wait else hutils.network.get_ips_lazy())
    for row in ServerIp.query.filter(ServerIp.child_id == child_id, ServerIp.enabled.is_(True), ServerIp.is_auto.is_(False)).all():
        try:
            mine.add(ipaddress.ip_address(str(row.address).strip()))
        except ValueError:
            continue
    return mine


def needs_dns(d: Domain) -> bool:
    """Not a name that is only sent as SNI (Fake, Reality, DNS), nor a relay reached by an IP or by its server domain."""
    if not d.domain or d.fake_mode != FakeMode.valid:
        return False
    return d.mode != DomainType.relay or not ((d.cdn_ip or "").strip() or d.usable_server_domain())


def _about(d: Domain) -> str:
    """What the answer is about: once this changes (another name, direct -> CDN), a kept problem is not about the domain any more."""
    return f"{d.id} {d.domain} {d.mode}"


def _domains(child_id: int) -> list[Domain]:
    return [d for d in Domain.query.filter(Domain.child_id == child_id).all() if needs_dns(d)]


def _load(child_id: int, key: str = _KEY) -> dict[int, Any]:
    try:
        return {int(k): v for k, v in json.loads(redis_client.get(key.format(child_id)) or "{}").items()}
    except Exception as e:
        logger.debug(f"domain watch: kept problems not read: {e}")
        return {}


def works_again(child_id: int, domains: list[Domain]) -> dict[int, Back]:
    """The domains that had a problem and work again since a short while, by id."""
    kept, now = _load(child_id, _BACK), time.time()
    return {d.id: kept[d.id] for d in domains if d.id in kept and kept[d.id]["about"] == _about(d) and now - kept[d.id]["at"] < BACK_KEEP and needs_dns(d)} if kept else {}


def _news(problems: dict[int, Problem]) -> dict[int, tuple]:
    return {i: (p["about"], p["kind"], p["ips"]) for i, p in problems.items()}


def _keep_back(child_id: int, before: dict[int, Problem], problems: dict[int, Problem], known: set[str]) -> None:
    now = time.time()
    back = {i: b for i, b in _load(child_id, _BACK).items() if i not in problems and b["about"] in known and now - b["at"] < BACK_KEEP}
    back |= {i: {"domain": p["domain"], "about": p["about"], "since": p["since"], "at": now} for i, p in before.items() if i not in problems and p["about"] in known and p.get("confirmed", True)}
    redis_client.set(_BACK.format(child_id), json.dumps(back), ex=BACK_KEEP)


def known_problems(child_id: int, domains: list[Domain]) -> dict[int, Problem]:
    """What was wrong at the last check, by domain id (no DNS is asked). Not for a domain changed since."""
    kept = _load(child_id)
    return {d.id: kept[d.id] for d in domains if d.id in kept and kept[d.id]["about"] == _about(d) and needs_dns(d)} if kept else {}


def check(child_id: int) -> State:
    """Ask DNS about the domains of ``child_id`` now (takes seconds) and keep what is wrong."""
    rows = {d.id: (d.domain, _about(d), d.mode == DomainType.direct) for d in _domains(child_id)}
    mine = own_addresses(child_id)
    db.session.commit()  # gives the database connection back: DNS can take many seconds
    found = domain_dns.check_hosts({i: (domain_dns.wildcard_probe(name), direct) for i, (name, _, direct) in rows.items()}, mine)
    before, now = _load(child_id), time.time()
    problems: dict[int, Problem] = {}
    unknown = []
    for i, f in found.items():
        name, about, direct = rows[i]
        old = before.get(i)
        old = old if old and old["about"] == about else None
        if f["kind"] == "unknown":
            unknown.append(i)
            if old:
                problems[i] = old
            continue
        since = old["since"] if old else now
        problems[i] = {"domain": name, "kind": f["kind"], "ips": f["ips"], "since": since, "about": about, "direct": direct, "confirmed": bool(old) and (old.get("confirmed", True) or now - since >= domain_dns.CACHE_SECONDS)}
    news = _news(problems) != _news(before)
    try:
        redis_client.set(_KEY.format(child_id), json.dumps(problems), ex=_KEEP)
        if news:
            _keep_back(child_id, before, problems, {about for _, about, _ in rows.values()})
    except Exception as e:
        logger.warning(f"domain watch: problems not kept: {e}")
    if news:
        logger.info(f"domains with a DNS problem: {', '.join(p['domain'] + ' ' + p['kind'] for p in problems.values()) or 'none'}")
        from hiddifypanel.live import changes

        changes.publish([TAG])
    if {(p["about"], p["kind"]) for p in problems.values()} != {(p["about"], p["kind"]) for p in before.values()}:
        _plan(0, 0)  # found by the page: the scheduled check, which tells about it, does not wait for its half an hour
    return State(problems, unknown, frozenset(about for _, about, _ in rows.values()), frozenset(rows[i][1] for i in unknown), tuple(str(ip) for ip in sorted(mine, key=lambda ip: (ip.version, ip))))


def _plan(at: float, quick: int, unsure: dict[str, float] | None = None) -> None:
    """``unsure``: the domains that could not be checked (None: as they were)."""
    try:
        kept = _planned()[2] if unsure is None else unsure
        redis_client.set(_NEXT, json.dumps({"at": at, "quick": quick, "unsure": kept}), ex=_KEEP)
    except Exception as e:
        logger.debug(f"domain watch: next check not planned: {e}")


def _planned() -> tuple[float, int, dict[str, float]]:
    try:
        plan = json.loads(redis_client.get(_NEXT) or "{}")
        return float(plan.get("at", 0)), int(plan.get("quick", 0)), dict(plan.get("unsure") or {})
    except Exception:
        return 0, 0, {}


def run_when_due() -> None:
    """Scheduled every few minutes (in one worker), where it mostly only looks at the time."""
    if time.time() < _planned()[0]:
        return
    # One at a time: with many children, or a slow Telegram, a run can outlast the time between two of the scheduler's
    if not redis_client.set(_RUNNING, "1", nx=True, ex=600):
        return
    try:
        _run_and_plan()
    finally:
        redis_client.delete(_RUNNING)


def _run_and_plan() -> None:
    states, all_told = run()
    _at, quick, unsure_before = _planned()  # quick: from 0 again when the check found something new
    now, unsure = time.time(), {about for s in states for about in s.unsure}
    known_unsure = {about: at for about, at in unsure_before.items() if now - at < UNSURE_KEPT}
    if unsure - set(known_unsure):  # one more without an answer: also while another one never gets any
        quick = 0
    new = unsure or not all_told or any(s.failed or any(now - p["since"] < QUICK * MAX_QUICK for p in s.problems.values()) for s in states)
    quick = quick + 1 if new else 0
    _plan(now + (QUICK - 30 if 0 < quick <= MAX_QUICK else EVERY - 30), quick, known_unsure | dict.fromkeys(unsure, now))  # 30: the scheduler's own ticks are not exact


def run() -> tuple[list[State], bool]:
    """Check this server's domains and its virtual children's now, and tell what is new. Whether all of it could be told."""
    from hiddifypanel.models import ConfigEnum, hconfig
    from hiddifypanel.models.child import ChildMode

    ids = list(dict.fromkeys([Child.current().id, *(c.id for c in Child.query.filter(Child.mode == ChildMode.virtual).all())]))
    states = []
    for i in ids:
        try:
            states.append(check(i))
        except Exception as e:  # the other children's go on
            db.session.rollback()
            logger.exception(f"domain watch: domains of child {i} not checked: {e}")
            states.append(State(failed=True))
    # Importing the bot loads telebot: only on panels that have one.
    if hconfig(ConfigEnum.telegram_bot_token):
        from hiddifypanel.panel.commercial.telegrambot import domain_alerts

        return states, domain_alerts.tell(states)
    return states, True

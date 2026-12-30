"""A domain that stopped working (gone from DNS, or a direct one that points to another server) is told to the super
admins: which one, what is wrong and what to do; and when it works again. See panel/domain_watch.py for the checks."""

from __future__ import annotations

import datetime
import json
import time
from collections.abc import Callable
from urllib.parse import urlsplit

from loguru import logger

from hiddifypanel.cache import redis_client
from hiddifypanel.panel.domain_watch import Problem, State

from .texts import T, t
from .ui import RULE, app_btn, h, keyboard, lang_of, tg_time

#: Told only once it was still wrong at a later check: a hiccup is not news.
SETTLED = 120
#: One domain with one problem at most this often (one that comes and goes does not fill the chat).
AGAIN_AFTER = 6 * 3600
#: Telegram takes 4096 characters
MAX_TEXT = 3900

_TOLD = "tgbot:domains:told"  # json {about: {"domain", "kind", "since"}}
_SAID = "tgbot:domains:said:{}:{}"
_KEEP = 30 * 24 * 3600

_KIND = {"no_dns": (T.da_no_dns, T.da_no_dns_hint, T.da_fix_no_dns), "elsewhere": (T.da_elsewhere, T.da_elsewhere_hint, T.da_fix_elsewhere)}


def _load() -> dict[str, dict]:
    try:
        return dict(json.loads(redis_client.get(_TOLD) or "{}"))
    except (TypeError, ValueError):
        return {}


def _ips(ips: list[str] | tuple[str, ...]) -> str:
    return "  ".join(f"<code>{h(ip)}</code>" for ip in ips[:4])


def _fit(title: str, cards: list[str], gap: str) -> str:
    """The message with as many of ``cards`` as Telegram takes in one; the rest is counted."""
    text, shown = f"{title}\n{RULE}\n", 0
    for card in cards:
        more = (gap if shown else "") + card
        if len(text) + len(more) > MAX_TEXT:
            break
        text, shown = text + more, shown + 1
    return text + (f"\n\n➕ {len(cards) - shown}" if shown < len(cards) else "")


def problem_text(problems: list[tuple[Problem, tuple[str, ...]]], lang: str) -> str:
    """A card for each domain: its name (a tap copies it), what is wrong, where it points and should point
    (``problems``: with this server's addresses), what to do."""
    cards = []
    for p, own_ips in problems:
        title, hint, fix = _KIND[p["kind"]]
        lines = [f"🌐 <code>{h(p['domain'])}</code>", f"🔴 <b>{t(title, lang)}</b>", f"<blockquote>{h(t(hint, lang))}</blockquote>"]
        if p["ips"]:
            lines.append(f"📍 {t(T.da_points, lang)}: {_ips(p['ips'])}")
        if p["direct"] and own_ips:
            lines.append(f"🎯 {t(T.da_should, lang)}: {_ips(own_ips)}")
        lines.append(f"🛠 <b>{t(T.da_fix, lang)}</b>: {h(t(fix, lang))}")
        cards.append("\n".join(lines))
    return _fit(f"🚨 <b>{t(T.da_title, lang)}</b>", cards, "\n\n")


def back_text(rows: list[dict], lang: str) -> str:
    cards = []
    for r in rows:
        since = datetime.datetime.fromtimestamp(r["since"])
        cards.append(f"🌐 <code>{h(r['domain'])}</code>\n🕘 {t(T.da_since, lang)}: {tg_time(since, 'r', since.strftime('%Y-%m-%d %H:%M'))}")
    return _fit(f"✅ <b>{t(T.da_back, lang)}</b>", cards, "\n\n")


def _page_url(broken: set[str]) -> str | None:
    """The Domains page as a Mini App; None when its address has one of the ``broken`` domains (the button would not open)."""
    from .ops import app_url

    url = app_url("domains")
    return url if url and urlsplit(url).hostname not in broken else None


def _send_all(text_for: Callable[[str], str], url: str | None = None) -> bool:
    """To every super admin, each in their language, with a button to ``url``. Whether one of them got it."""
    from .outage import _send
    from .servers import _operators

    sent = False
    for admin in _operators():
        lang = lang_of(admin, admin=True)
        markup = keyboard([app_btn(f"🌐 {t(T.op_open_page, lang)}", url)]) if url else None
        sent = _send(admin.telegram_id, text_for(lang), markup, lang) or sent
    return sent


def tell(states: list[State]) -> None:
    now, told = time.time(), _load()
    problems = {p["about"]: (p, s.own_ips) for s in states for p in s.problems.values()}
    known: frozenset[str] = frozenset().union(*(s.known for s in states))
    unsure: frozenset[str] = frozenset().union(*(s.unsure for s in states))  # could not be checked now: no news about them

    # One kept back by ``AGAIN_AFTER`` is not in ``told``, so it is told once that time is over, if it is still wrong then
    due = [
        (p, own)
        for about, (p, own) in problems.items()
        if about not in unsure and now - p["since"] >= SETTLED and told.get(about, {}).get("kind") != p["kind"] and not redis_client.get(_SAID.format(p["kind"], about))
    ]
    # Not sent to anybody (Telegram is not reachable now): the next check tries again, for both messages
    if due and _send_all(lambda lang: problem_text(due, lang), _page_url({p["domain"] for p, _ in problems.values()})):
        for p, _ in due:
            redis_client.set(_SAID.format(p["kind"], p["about"]), 1, ex=AGAIN_AFTER)
            told[p["about"]] = {"domain": p["domain"], "kind": p["kind"], "since": p["since"]}
        logger.info(f"tgbot domains: told problems of {[p['domain'] for p, _ in due]}")

    told = {about: r for about, r in told.items() if about in known}  # the deleted and the changed ones are forgotten
    back = {about: r for about, r in told.items() if about not in problems and about not in unsure}
    if back and _send_all(lambda lang: back_text(list(back.values()), lang)):
        told = {about: r for about, r in told.items() if about not in back}
        logger.info(f"tgbot domains: told that {[r['domain'] for r in back.values()]} work again")
    redis_client.set(_TOLD, json.dumps(told), ex=_KEEP)

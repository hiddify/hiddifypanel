"""A domain that stopped working (gone from DNS, or a direct one that points to another server) is told to the super
admins: which one, what is wrong and what to do; and when it works again. See panel/domain_watch.py for the checks."""

from __future__ import annotations

import datetime
import json
import time
from collections.abc import Callable
from urllib.parse import urlsplit

from loguru import logger
from requests.exceptions import ReadTimeout

from hiddifypanel.cache import redis_client
from hiddifypanel.panel.domain_watch import Problem, State

from .texts import T, t
from .ui import RULE, app_btn, h, keyboard, lang_of, tg_time

#: Told only once it was still wrong at a later check: a hiccup is not news.
SETTLED = 120
#: Up to this many at once get a message each, with its picture; more come in one message
MAX_SINGLE = 3
#: Names in one message (for each kind of problem); the rest is counted. Telegram takes 4096 characters.
MAX_NAMES = 5

_TOLD = "tgbot:domains:told"  # json {about: {"domain", "since"}}
_KEEP = 30 * 24 * 3600

type Item = tuple[Problem, tuple[str, ...]]  # a problem, and this server's addresses

_KIND = {
    "no_dns": (T.da_no_dns, T.da_why_no_dns, (T.da_no_dns_1, T.da_no_dns_2, T.da_no_dns_3)),
    "elsewhere": (T.da_elsewhere, T.da_why_elsewhere, (T.da_elsewhere_1, T.da_elsewhere_2)),
}
_NUMBERS = ("1️⃣", "2️⃣", "3️⃣")


def _load() -> dict[str, dict]:
    try:
        return dict(json.loads(redis_client.get(_TOLD) or "{}"))
    except (TypeError, ValueError):
        return {}


def _ips(ips: list[str] | tuple[str, ...]) -> str:
    return "  ".join(f"<code>{h(ip)}</code>" for ip in ips[:2])


def _more(n: int) -> list[str]:
    return [f"➕ {n}"] if n > 0 else []


def _name(domain: str, many: bool) -> str:
    if many and len(domain) > 80:
        return h(domain[:79] + "…")  # not to be copied by a tap: it is not the whole name
    return f"<code>{h(domain)}</code>"


def _section(kind: str, items: list[Item], lang: str, many: bool) -> str:
    """The domains with one kind of problem: which ones (a tap copies the name), why that happens and what to do now."""
    title, why, steps = _KIND[kind]
    lines = [f"🔴 <b>{t(title, lang)}</b>"]
    for p, own_ips in items[:MAX_NAMES]:
        lines += ["", f"🌐 {_name(p['domain'], many)}"]
        if p["ips"]:
            lines.append(f"📍 {t(T.da_points, lang)}: {_ips(p['ips'])}")
        if p["direct"] and own_ips:
            lines.append(f"🎯 {t(T.da_should, lang)}: {_ips(own_ips)}")
    lines += _more(len(items) - MAX_NAMES)
    lines += ["", f"❓ <b>{t(T.da_why, lang)}</b>", f"<blockquote>{h(t(why, lang))} {h(t(T.da_effect, lang))}</blockquote>"]
    lines += ["", f"🛠 <b>{t(T.da_fix, lang)}</b>", *(f"{n} {h(t(step, lang))}" for n, step in zip(_NUMBERS, steps, strict=False))]
    return "\n".join(lines)


def problem_text(problems: list[Item], lang: str) -> str:
    kinds = [(kind, items) for kind in _KIND if (items := [i for i in problems if i[0]["kind"] == kind])]
    head = [f"🚨 <b>{t(T.da_title, lang)}</b>\n{RULE}"] if len(problems) > 1 else []
    return "\n\n".join([*head, *(_section(kind, items, lang, len(problems) > 1) for kind, items in kinds), f"🔔 <i>{h(t(T.da_after, lang))}</i>"])


def back_text(rows: list[dict], lang: str) -> str:
    lines = [f"✅ <b>{t(T.da_back, lang)}</b>"]
    for r in rows[: 2 * MAX_NAMES]:
        since = datetime.datetime.fromtimestamp(r["since"])
        lines += ["", f"🌐 {_name(r['domain'], len(rows) > 1)}", f"🕘 {t(T.da_since, lang)}: {tg_time(since, 'r', since.strftime('%Y-%m-%d %H:%M'))}"]
    return "\n".join([*lines, *_more(len(rows) - 2 * MAX_NAMES), "", h(t(T.da_back_hint, lang))])


def _page_url(broken: set[str]) -> str | None:
    """The Domains page as a Mini App; None when its address has one of the ``broken`` domains (the button would not open)."""
    from .ops import app_url

    url = app_url("domains")
    return url if url and urlsplit(url).hostname not in broken else None


def _reachable() -> bool:
    from . import bot

    try:
        return bool(bot.get_me())
    except Exception:
        return False


def _send_card(chat_id: int, text: str, markup, lang: str, png: bytes) -> bool:
    """With its picture on top; False when it did not go (the caller then sends the text alone)."""
    from . import rich, topics

    try:
        return topics.deliver(chat_id, "alerts", lang, lambda x: rich.send_card(chat_id, text, markup.to_dict() if markup else None, png, thread=x.get("message_thread_id"))) is not None
    except ReadTimeout:
        # Mostly sent, with only the answer missing: the text too would tell it twice. But where Telegram is filtered, the
        # connection itself ends like this (its TLS handshake), and nothing was sent.
        sent = _reachable()
        logger.info(f"tgbot domains: {chat_id}: no answer to the picture's message, taken as {'sent' if sent else 'not sent'}")
        return sent
    except Exception as e:
        logger.debug(f"tgbot domains: {chat_id}: not sent with its picture: {e}")
        return False


def _send_all(text_for: Callable[[str], str], url: str | None = None, picture: Callable[[], bytes | None] = lambda: None) -> bool:
    """To every super admin, each in their language, with a button to ``url``. Whether one of them got it."""
    from .outage import _send
    from .servers import _operators

    sent = False
    for admin in _operators():
        lang = lang_of(admin, admin=True)
        text, png = text_for(lang), picture()
        markup = keyboard([app_btn(f"🌐 {t(T.op_open_page, lang)}", url)]) if url else None
        sent = bool(png and _send_card(admin.telegram_id, text, markup, lang, png)) or _send(admin.telegram_id, text, markup, lang) or sent
    return sent


def _messages[X](rows: list[X]) -> list[list[X]]:
    return [[r] for r in rows] if len(rows) <= MAX_SINGLE else [rows]  # none for no rows


def tell(states: list[State]) -> bool:
    """Tell the news. False when some of it reached nobody: it is told again at the next check."""
    from .domain_card import render

    def keep() -> None:  # after each message: a restart in between does not send it again
        redis_client.set(_TOLD, json.dumps(told), ex=_KEEP)

    now, told = time.time(), _load()
    problems = {p["about"]: (p, s.own_ips) for s in states for p in s.problems.values()}
    known: frozenset[str] = frozenset().union(*(s.known for s in states))
    unsure: frozenset[str] = frozenset().union(*(s.unsure for s in states))  # could not be checked now: no news about them

    # Once from the time it stops working until it works again, also when the kind of problem changes meanwhile.
    due = [(p, own) for about, (p, own) in problems.items() if about not in unsure and about not in told and now - p["since"] >= SETTLED]
    url = _page_url({p["domain"] for p, _ in problems.values()}) if due else None
    all_told = True
    for items in _messages(due):
        first, one = items[0][0], len(items) == 1
        if not _send_all(lambda lang, items=items: problem_text(items, lang), url, lambda first=first, one=one: render(first["domain"], first["kind"]) if one else None):
            all_told = False
        else:
            told |= {p["about"]: {"domain": p["domain"], "since": p["since"]} for p, _ in items}
            keep()
            logger.info(f"tgbot domains: told problems of {[p['domain'] for p, _ in items]}")

    if not any(s.failed for s in states):
        told = {about: r for about, r in told.items() if about in known}  # the deleted and the changed ones are forgotten
    for rows in _messages([(about, r) for about, r in told.items() if about in known and about not in problems and about not in unsure]):
        name, one = rows[0][1]["domain"], len(rows) == 1
        if not _send_all(lambda lang, rows=rows: back_text([r for _, r in rows], lang), picture=lambda name=name, one=one: render(name, "back") if one else None):
            all_told = False
        else:
            told = {about: r for about, r in told.items() if about not in dict(rows)}
            keep()
            logger.info(f"tgbot domains: told that {[r['domain'] for _, r in rows]} work again")
    keep()
    return all_told

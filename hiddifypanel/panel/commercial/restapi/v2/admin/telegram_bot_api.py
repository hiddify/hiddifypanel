"""The Telegram bot page (owner only): is the bot alive and reachable by Telegram, a test message to oneself, setting
the webhook again, and the animated button icons."""

from __future__ import annotations

import datetime

from apiflask import abort
from flask import Response, request
from flask.views import MethodView
from loguru import logger

from hiddifypanel import g
from hiddifypanel.auth import login_required
from hiddifypanel.cache import redis_client
from hiddifypanel.database import db
from hiddifypanel.models import AdminUser, ConfigEnum, Role, User, hconfig, set_hconfig

ROLES = {Role.super_admin}


def _call(method: str, **params) -> dict:
    """One Bot API call with the panel bot's token and a short timeout."""
    from hiddifypanel.panel.commercial.telegrambot import panel_api

    return panel_api.call(method, **params)


def _safe(e: Exception) -> str:
    """The error for the log, without the bot token."""
    from hiddifypanel.panel.commercial.telegrambot import panel_api

    return panel_api.safe(e)


def _error_kind(e: Exception) -> str:
    """What went wrong, as a key the page translates: the token is wrong, or Telegram is out of reach."""
    from hiddifypanel.panel.commercial.telegrambot import panel_api

    return "token_rejected" if panel_api.token_rejected(e) else "unreachable"


def _expected_webhook() -> tuple[str | None, str]:
    from hiddifypanel.panel.commercial.restapi.v1.tgbot import panel_domain_name

    domain = panel_domain_name()
    return domain, f"https://{domain}/{hconfig(ConfigEnum.proxy_path_admin)}/api/v1/tgbot/" if domain else ""


def _when(unix: object) -> str | None:
    return datetime.datetime.fromtimestamp(unix).isoformat() if isinstance(unix, int) and unix > 0 else None


def _refused() -> bool:
    from hiddifypanel.panel.commercial.telegrambot import icons

    try:
        return bool(redis_client.get(icons._REFUSED_KEY))
    except Exception:  # redis out of reach: not known, the page shows no refusal
        return False


def _icons(load: bool) -> dict:
    from hiddifypanel.panel.commercial.telegrambot import icons, texts

    state = {
        "enabled": bool(hconfig(ConfigEnum.telegram_bot_animated_icons)),
        "refused": _refused(),
        "sets": str(hconfig(ConfigEnum.telegram_bot_icon_sets) or ""),
        "default_sets": list(icons.DEFAULT_SETS),
        "found": None,
        "needed": None,
        "missing": [],
    }
    if load and state["enabled"] and (found := icons.icon_map()) is not None:
        # How many of the emoji the bot's buttons start with have an animated icon in the sets, and which do not
        # (Telegram not asked: left unknown, not "none found")
        needed = sorted({icons._norm(m.group(1)) for text in texts._table("en").values() if (m := icons._LEADING_EMOJI.match(text))})
        missing = [emoji for emoji in needed if not icons.icon_for(emoji, found)]
        state["needed"] = len(needed)
        state["found"] = len(needed) - len(missing)
        state["missing"] = missing
    return state


def _state(load_icons: bool = True) -> dict:
    configured = bool(hconfig(ConfigEnum.telegram_bot_token))
    account = g.account
    state: dict = {
        "configured": configured,
        "bot": None,
        "error": None,
        "webhook": None,
        "me_connected": bool(getattr(account, "telegram_id", None)),
        "admins_connected": AdminUser.query.filter(AdminUser.telegram_id.isnot(None), AdminUser.telegram_id != 0, AdminUser.deleted.is_(False)).count(),
        "users_connected": User.query.filter(User.telegram_id.isnot(None), User.telegram_id != 0, User.deleted.is_(False)).count(),
        "icons": _icons(load=False),
    }
    if not configured:
        return state
    try:
        me = _call("getMe")
    except Exception as e:
        logger.info(f"tgbot page: getMe failed: {_safe(e)}")
        state["error"] = _error_kind(e)
        return state
    state["bot"] = {
        "id": me.get("id"),
        "name": me.get("first_name") or "",
        "username": me.get("username") or "",
        "groups": bool(me.get("can_join_groups")),
        "main_app": bool(me.get("has_main_web_app")),
    }
    domain, expected = _expected_webhook()
    try:
        info = _call("getWebhookInfo")
        state["webhook"] = {
            "set": bool(info.get("url")),
            "matches": bool(expected) and info.get("url") == expected,
            "domain": domain or "",
            "pending": int(info.get("pending_update_count") or 0),
            "last_error": info.get("last_error_message") or None,
            "last_error_at": _when(info.get("last_error_date")),
        }
    except Exception as e:
        logger.info(f"tgbot page: getWebhookInfo failed: {_safe(e)}")
        state["error"] = _error_kind(e)
    try:
        state["icons"] = _icons(load=load_icons)
    except Exception as e:
        logger.info(f"tgbot page: icons not checked: {_safe(e)}")
    return state


def _forget(*keys: ConfigEnum) -> None:
    for key in keys:
        hconfig.invalidate(key)  # this request's child


class TelegramBotApi(MethodView):
    decorators = [login_required(ROLES)]

    def get(self):
        return _state()


class TelegramBotPhotoApi(MethodView):
    decorators = [login_required(ROLES)]

    def get(self):
        """The bot's profile photo; empty (204) when it has none, 424 when Telegram did not give it: the page keeps what it shows"""
        from hiddifypanel.panel.commercial.telegrambot import panel_api

        photo = None
        if hconfig(ConfigEnum.telegram_bot_token):
            try:
                photo = panel_api.profile_photo()
            except Exception as e:
                logger.info(f"tgbot page: no profile photo: {_safe(e)}")
                abort(424, "Telegram did not give the bot's photo")  # not a 5xx: HAProxy would ask three more times
        headers = {"Cache-Control": "no-store"}  # a new photo shows with the next check
        return Response(photo, mimetype="image/jpeg", headers=headers) if photo else Response(status=204, headers=headers)


class TelegramBotTestApi(MethodView):
    """A message to this admin's own chat: the whole path (token, network, the chat link) works."""

    decorators = [login_required(ROLES)]

    def post(self):
        if not hconfig(ConfigEnum.telegram_bot_token):
            abort(400, "The Telegram bot is not set up")
        chat_id = getattr(g.account, "telegram_id", None)
        if not chat_id:
            return {"ok": False, "error": "not_connected"}
        from hiddifypanel.panel.commercial.restapi.v1.tgbot import bot
        from hiddifypanel.panel.commercial.telegrambot.texts import T, t
        from hiddifypanel.panel.commercial.telegrambot.ui import Cb, btn, celebrate, keyboard, lang_of

        lang = lang_of(g.account, admin=True)
        try:
            celebrate(bot.send_message, chat_id, f"✅ <b>{t(T.test_title, lang)}</b>\n{t(T.test_body, lang)}", reply_markup=keyboard([btn(t(T.menu, lang), Cb.home)]))
        except Exception as e:
            logger.info(f"tgbot page: test message failed: {_safe(e)}")
            code = getattr(e, "error_code", None)
            return {"ok": False, "error": "blocked" if code in (400, 403) else _error_kind(e)}
        return {"ok": True, "error": None}


class TelegramBotWebhookApi(MethodView):
    """Point Telegram at this panel again (the domain or the admin path changed, or the webhook was lost)."""

    decorators = [login_required(ROLES)]

    def post(self):
        if not hconfig(ConfigEnum.telegram_bot_token):
            abort(400, "The Telegram bot is not set up")
        from hiddifypanel.panel.commercial.restapi.v1.tgbot import register_bot

        result = register_bot(set_hook=True, agents=True)
        if not result.get("ok"):
            logger.info(f"tgbot page: webhook not set: {result.get('error')}")
        return {"ok": bool(result.get("ok")), "state": _state(load_icons=False)}


class TelegramBotIconsApi(MethodView):
    """The animated icons option and their sets; saving also lifts a refusal, so the icons are tried again."""

    decorators = [login_required(ROLES)]

    def put(self):
        from hiddifypanel.panel.commercial.telegrambot import icons

        body = request.get_json(silent=True) or {}
        enabled = body.get("enabled")
        sets = body.get("sets")
        if enabled is not None:
            if not isinstance(enabled, bool):
                abort(400, "enabled must be true or false")
            set_hconfig(ConfigEnum.telegram_bot_animated_icons, enabled, commit=False)
        if sets is not None:
            try:
                cleaned = icons.clean_sets(sets)
            except icons.BadSets as e:
                abort(400, {"type": "Invalid icon sets", "long": f"The icon sets are {icons.MAX_SETS_LENGTH} characters at most"}.get(e.reason, "An icon set name has only letters, digits and _"))
            set_hconfig(ConfigEnum.telegram_bot_icon_sets, cleaned, commit=False)
        db.session.commit()
        # set_hconfig clears the cache before the commit: a request in between (the bot answering someone) would keep
        # the old value for the cache's whole life, so it is cleared again now that the new one is in the database.
        _forget(ConfigEnum.telegram_bot_animated_icons, ConfigEnum.telegram_bot_icon_sets)
        # Saved. What follows is extra and never turns the save into an error: the refusal mark lifted, and how many icons
        # the sets have (from redis, or asked within a short time; Telegram not answering leaves it unknown, see
        # icons._load_map). A failed check from before is kept: only a new token lifts it, so a blocked Telegram is not
        # waited on at every save.
        try:
            icons.settings_changed()
            return _icons(load=True)
        except Exception as e:
            logger.info(f"tgbot page: icons not checked: {_safe(e)}")
            return _icons(load=False)

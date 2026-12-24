"""Bot API calls made with the panel bot's saved token and a short timeout (the Telegram Bot page, the icon sets): not
through this worker's bot object, which may still hold an old token (a token changed in another worker), nor an agent's
bot."""

from __future__ import annotations

import re

from hiddifypanel.models import ConfigEnum, hconfig

#: Seconds for each of connecting and reading (telebot uses the one value for both)
TIMEOUT = 8


def token() -> str:
    return str(hconfig(ConfigEnum.telegram_bot_token) or "")


def call(method: str, timeout: float = TIMEOUT, **params) -> dict:
    """One Bot API call (through the same path as the bot, so its request hooks apply)."""
    from telebot import apihelper

    return apihelper._make_request(token(), method, params={**params, "timeout": timeout})


def download(file_path: str, timeout: float = TIMEOUT) -> bytes:
    """A file of the bot. Its address has the token in it, so the panel fetches it: a browser must never get the address."""
    from telebot import apihelper

    url = (apihelper.FILE_URL or "https://api.telegram.org/file/bot{0}/{1}").format(token(), file_path)
    result = apihelper._get_req_session().get(url, proxies=apihelper.proxy, timeout=timeout)
    result.raise_for_status()
    return result.content


def profile_photo(min_width: int = 320) -> bytes | None:
    """The bot's own profile photo (JPEG): its smallest size at least ``min_width`` wide. None when it has none."""
    photos = call("getUserProfilePhotos", user_id=token().partition(":")[0], limit=1).get("photos") or []
    if not photos or not photos[0]:
        return None
    sizes = sorted(photos[0], key=lambda size: size["width"])
    size = next((s for s in sizes if s["width"] >= min_width), sizes[-1])
    return download(call("getFile", file_id=size["file_id"])["file_path"])


def token_rejected(e: Exception) -> bool:
    """Telegram does not know the token (Unauthorized / Not Found)."""
    return getattr(e, "error_code", None) in (401, 404)


_TOKEN_IN_URL = re.compile(r"bot\d+:[A-Za-z0-9_-]+")


def safe(e: object) -> str:
    """An error as text for the log, without the bot token (a request's error carries its URL, and the URL the token)."""
    return _TOKEN_IN_URL.sub("bot<token>", str(e))

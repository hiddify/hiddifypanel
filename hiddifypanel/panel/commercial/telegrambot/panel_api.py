"""Bot API calls made with the panel bot's saved token and a short timeout (the Telegram Bot page, the icon sets): not
through this worker's bot object, which may still hold an old token (a token changed in another worker), nor an agent's
bot."""

from __future__ import annotations

import re
import time

from hiddifypanel.models import ConfigEnum, hconfig

#: Seconds for each of connecting and reading (telebot uses the one value for both)
TIMEOUT = 8


def token() -> str:
    return str(hconfig(ConfigEnum.telegram_bot_token) or "")


def call(method: str, timeout: float = TIMEOUT, **params) -> dict:
    """One Bot API call (through the same path as the bot, so its request hooks apply)."""
    from telebot import apihelper

    return apihelper._make_request(token(), method, params={**params, "timeout": timeout})


class _Deadline:
    """One time limit for several requests: each gets what is left."""

    def __init__(self, seconds: float):
        self.end = time.monotonic() + seconds

    def timeout(self) -> float:
        """For the next request, which spends it twice at most: to connect, and to read."""
        if (left := self.end - time.monotonic()) <= 0:
            raise TimeoutError("Telegram took too long")
        return left / 2


def download(file_path: str, deadline: _Deadline) -> bytes:
    """A file of the bot. Its address has the token in it, so the panel fetches it: a browser must never get the address.
    Not telebot's ``apihelper.download_file``: that one has no time limit."""
    from telebot import apihelper

    url = (apihelper.FILE_URL or "https://api.telegram.org/file/bot{0}/{1}").format(token(), file_path)
    with apihelper._get_req_session().get(url, proxies=apihelper.proxy, timeout=deadline.timeout(), stream=True) as result:
        result.raise_for_status()
        data = bytearray()
        for chunk in result.iter_content(64 * 1024):  # the read timeout is for each piece: a slow file could take forever
            data += chunk
            deadline.timeout()
    return bytes(data)


def profile_photo(min_width: int = 320, seconds: float = 15) -> bytes | None:
    """The bot's own profile photo (JPEG): its smallest size at least ``min_width`` wide. None when it has none. Its three
    requests take ``seconds`` together at most: they hold one of the panel's threads."""
    deadline = _Deadline(seconds)
    photos = call("getUserProfilePhotos", timeout=deadline.timeout(), user_id=token().partition(":")[0], limit=1).get("photos") or []
    if not photos or not photos[0]:
        return None
    sizes = sorted(photos[0], key=lambda size: size["width"])
    size = next((s for s in sizes if s["width"] >= min_width), sizes[-1])
    return download(call("getFile", timeout=deadline.timeout(), file_id=size["file_id"])["file_path"], deadline)


def token_rejected(e: Exception) -> bool:
    """Telegram does not know the token (Unauthorized / Not Found)."""
    return getattr(e, "error_code", None) in (401, 404)


_TOKEN_IN_URL = re.compile(r"bot\d+:[A-Za-z0-9_-]+")


def safe(e: object) -> str:
    """An error as text for the log, without the bot token (a request's error carries its URL, and the URL the token)."""
    return _TOKEN_IN_URL.sub("bot<token>", str(e))

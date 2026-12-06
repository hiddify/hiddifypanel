"""Bot API calls made with the panel bot's saved token and a short timeout (the Telegram Bot page, the icon sets): not
through this worker's bot object, which may still hold an old token (a token changed in another worker), nor an agent's
bot."""

from __future__ import annotations

from hiddifypanel.models import ConfigEnum, hconfig

#: Seconds for each of connecting and reading (telebot uses the one value for both)
TIMEOUT = 8


def token() -> str:
    return str(hconfig(ConfigEnum.telegram_bot_token) or "")


def call(method: str, timeout: float = TIMEOUT, **params) -> dict:
    """One Bot API call (through the same path as the bot, so its request hooks apply)."""
    from telebot import apihelper

    return apihelper._make_request(token(), method, params={**params, "timeout": timeout})


def token_rejected(e: Exception) -> bool:
    """Telegram does not know the token (Unauthorized / Not Found)."""
    return getattr(e, "error_code", None) in (401, 404)

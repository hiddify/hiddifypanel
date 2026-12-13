"""The Telegram bot's design system: button colours, animated icons from custom emoji sets, and the fallback to
plain emoji when Telegram refuses the icons (telegrambot/icons.py, ui.py)."""

import json
import unittest
from types import SimpleNamespace
from unittest import mock

import requests
from telebot.apihelper import ApiTelegramException

from hiddifypanel.models import ConfigEnum
from hiddifypanel.panel.commercial.telegrambot import icons, ui

MAP = {"👥": "111", "🔄": "222", "➕": "333", "♻": "444", "🚫": "555"}


class FakeRedis:
    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value, ex=None, nx=False):
        if nx and key in self.data:
            return None
        self.data[key] = value
        return True

    def delete(self, *keys):
        for key in keys:
            self.data.pop(key, None)


class IconsTestCase(unittest.TestCase):
    def setUp(self):
        self.redis = FakeRedis()
        self.config = {"telegram_bot_animated_icons": True, "telegram_bot_icon_sets": ""}
        patches = [
            mock.patch.object(icons, "redis_client", self.redis),
            mock.patch.object(icons, "hconfig", lambda key: self.config.get(key.name)),
            mock.patch.object(icons, "icon_map", lambda: MAP),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)


class TextIconTests(IconsTestCase):
    def test_the_texts_emoji_are_animated_with_the_emoji_inside(self):
        out = icons.animate_html("👥 <b>Users</b> 12\n♻️ Renew")
        self.assertEqual(out, '<tg-emoji emoji-id="111">👥</tg-emoji> <b>Users</b> 12\n<tg-emoji emoji-id="444">♻️</tg-emoji> Renew')

    def test_not_in_code_nor_twice_nor_an_unknown_one(self):
        once = icons.animate_html("<code>👥</code> 📷 🔄")
        self.assertEqual(once, '<code>👥</code> 📷 <tg-emoji emoji-id="222">🔄</tg-emoji>')
        self.assertEqual(icons.animate_html(once), once)  # already animated: as it is

    def test_at_most_the_limit_and_nothing_when_off(self):
        self.assertEqual(icons.animate_html("👥 👥 👥", limit=2).count("<tg-emoji"), 2)
        self.config["telegram_bot_animated_icons"] = False
        self.assertEqual(icons.animate_html("👥 Users"), "👥 Users")

    def test_a_rich_buttons_icon_is_inside_the_pill(self):
        from hiddifypanel.panel.commercial.telegrambot import rich

        html = rich.button_html({"text": "Users", "icon_custom_emoji_id": "111", "callback_data": "u"})
        self.assertIn('<tg-emoji emoji-id="111">👥</tg-emoji> Users</tg-button>', html)

    def test_a_menu_key_with_its_icon_is_known_by_its_bare_text(self):
        from hiddifypanel.panel.commercial.telegrambot import menukey
        from hiddifypanel.panel.commercial.telegrambot.texts import T, t

        key = menukey._key(T.btn_users, "en").to_dict()
        self.assertEqual((key.get("icon_custom_emoji_id"), key["text"]), ("111", menukey._bare(t(T.btn_users, "en"))))
        self.assertEqual(menukey.action(key["text"], admin=True), menukey.action(t(T.btn_users, "en"), admin=True))


class SplitTests(IconsTestCase):
    def test_a_known_leading_emoji_becomes_the_icon(self):
        self.assertEqual(icons.split("👥 Users"), ("111", "Users"))

    def test_the_variation_selector_does_not_matter(self):
        self.assertEqual(icons.split("♻️ Renew"), ("444", "Renew"))

    def test_an_emoji_no_set_has_stays_in_the_label(self):
        self.assertEqual(icons.split("📷 QR"), (None, "📷 QR"))

    def test_an_emoji_no_set_has_borrows_a_close_one(self):
        # 🗑 is in no set: ❌ is not either, 🚫 is
        self.assertEqual(icons.split("🗑 Delete"), ("555", "Delete"))

    def test_a_label_without_an_emoji_is_unchanged(self):
        self.assertEqual(icons.split("‹ Back"), (None, "‹ Back"))
        self.assertEqual(icons.split("Users"), (None, "Users"))

    def test_icons_off_keep_every_label(self):
        self.config["telegram_bot_animated_icons"] = False
        self.assertEqual(icons.split("👥 Users"), (None, "👥 Users"))

    def test_a_refusal_turns_them_off(self):
        self.redis.set(icons._REFUSED_KEY, "1")
        self.assertEqual(icons.split("👥 Users"), (None, "👥 Users"))

    def test_sets_come_from_the_setting_in_order(self):
        self.assertEqual(icons.sets(), icons.DEFAULT_SETS)
        self.config["telegram_bot_icon_sets"] = " PremiumIcons , RestrictedEmoji\nMajorEmojis "
        self.assertEqual(icons.sets(), ("PremiumIcons", "RestrictedEmoji", "MajorEmojis"))


def telegram_error(code):
    return ApiTelegramException("getStickerSet", None, {"error_code": code, "description": "x"})


class LoadMapTests(unittest.TestCase):
    """icons._load_map with the sets asked through a fake getStickerSet (``self.sets``: name -> stickers or an error)."""

    def setUp(self):
        self.redis = FakeRedis()
        self.sets = {}
        self.asked = []
        self.timeouts = []
        self.panel_bot = "panel-bot"
        icons._memo.clear()

        def fetch(name, timeout):
            self.asked.append((self.panel_bot, name))
            self.timeouts.append(timeout)
            result = self.sets.get(name, telegram_error(400))
            if isinstance(result, Exception):
                raise result
            return [{"emoji": e, "custom_emoji_id": cid} for e, cid in result]

        for p in (
            mock.patch.object(icons, "redis_client", self.redis),
            mock.patch.object(icons, "_fetch_set", fetch),
            mock.patch.object(icons, "hconfig", lambda key: None),
            mock.patch("hiddifypanel.panel.commercial.telegrambot.panel_api.token", lambda: self.panel_bot),
        ):
            p.start()
            self.addCleanup(p.stop)

    def test_the_first_set_that_has_an_emoji_wins_and_the_map_is_kept(self):
        self.sets = {"A": [("👥", "a1"), ("⭐️", "a2")], "B": [("👥", "b1"), ("🔄", "b2")]}
        found = icons._load_map(("Missing", "A", "B"))
        self.assertEqual(found, {"👥": "a1", "⭐": "a2", "🔄": "b2"})
        self.asked.clear()
        self.assertEqual(icons._load_map(("Missing", "A", "B")), found)
        self.assertEqual(self.asked, [])

    def test_an_unreachable_telegram_stops_at_once_and_is_not_kept_as_no_icons(self):
        self.sets = {n: requests.ConnectionError("blocked") for n in "ABC"}
        self.assertIsNone(icons._load_map(("A", "B", "C")))
        self.assertEqual(len(self.asked), 1)  # one timeout, not one per set
        self.assertIsNone(self.redis.get(icons._MAP_KEY.format("A,B,C")))
        self.asked.clear()
        self.assertIsNone(icons._load_map(("A", "B", "C")))  # not asked again for a while
        self.assertEqual(self.asked, [])
        icons.settings_changed()  # saving the icon settings does not wait on a blocked Telegram again
        self.assertIsNone(icons._load_map(("A", "B", "C")))
        self.assertEqual(self.asked, [])
        icons.token_changed()  # a new token tries again
        self.sets = {}
        self.assertEqual(icons._load_map(("A", "B", "C")), {})

    def test_a_rejected_token_is_not_no_such_set(self):
        self.sets = {"A": telegram_error(401), "B": [("👥", "b1")]}
        self.assertIsNone(icons._load_map(("A", "B")))
        self.assertEqual(len(self.asked), 1)

    def test_a_set_failing_for_a_while_skips_only_that_set_and_is_kept_briefly(self):
        self.sets = {"A": telegram_error(500), "B": [("👥", "b1")], "C": ValueError("unreadable reply")}
        ttl = {}
        plain_set = self.redis.set
        self.redis.set = lambda key, value, ex=None, nx=False: ttl.__setitem__(key, ex) or plain_set(key, value, ex, nx)
        self.assertEqual(icons._load_map(("A", "B", "C")), {"👥": "b1"})
        self.assertEqual(ttl[icons._MAP_KEY.format("A,B,C")], icons._PARTIAL_TTL)
        self.assertIsNone(self.redis.get(icons._FAILED_KEY))

    def test_a_rate_limit_stops(self):
        self.sets = {"A": telegram_error(429), "B": [("👥", "b1")]}
        self.assertEqual(icons._load_map(("A", "B")), {})
        self.assertEqual([n for _, n in self.asked], ["A"])
        self.assertIsNone(self.redis.get(icons._LOADING_KEY))

    def test_one_load_at_a_time(self):
        self.redis.set(icons._LOADING_KEY, "1")
        self.assertIsNone(icons._load_map(("A",)))
        self.assertEqual(self.asked, [])

    def test_each_request_gets_at_most_half_of_the_time_left(self):
        self.sets = {"A": [("👥", "a1")], "B": [("🔄", "b1")]}
        clock = iter([0, 0, icons._FETCH_BUDGET - 4])
        with mock.patch.object(icons.time, "monotonic", lambda: next(clock)):
            icons._load_map(("A", "B"))
        self.assertEqual(self.timeouts, [8, 2.0])

    def test_no_token_asks_nothing(self):
        self.panel_bot = ""
        self.assertIsNone(icons._load_map(("A",)))
        self.assertEqual(self.asked, [])

    def test_the_time_runs_out(self):
        self.sets = {"A": [("👥", "a1")], "B": [("🔄", "b1")]}
        clock = iter([0, 0, icons._FETCH_BUDGET + 1])
        with mock.patch.object(icons.time, "monotonic", lambda: next(clock)):
            self.assertEqual(icons._load_map(("A", "B")), {"👥": "a1"})
        self.assertEqual([n for _, n in self.asked], ["A"])


class PanelTokenTest(unittest.TestCase):
    def test_the_sets_are_asked_with_the_panels_token_and_a_short_timeout(self):
        from hiddifypanel.panel.commercial.telegrambot import panel_api

        with mock.patch.object(panel_api, "hconfig", lambda key: "saved-bot" if key == ConfigEnum.telegram_bot_token else None), mock.patch("telebot.apihelper._make_request", return_value={"stickers": []}) as request:
            icons._fetch_set("A", 3)
        self.assertEqual(request.call_args.args[:2], ("saved-bot", "getStickerSet"))
        self.assertEqual(request.call_args.kwargs["params"], {"name": "A", "timeout": 3})


class SafeLogTest(unittest.TestCase):
    def test_the_token_never_reaches_the_log(self):
        from hiddifypanel.panel.commercial.telegrambot import panel_api

        err = "HTTPSConnectionPool(host='api.telegram.org'): url: /bot123456:AAbb-cc_DD/getStickerSet?name=A (timed out)"
        self.assertEqual(panel_api.safe(err), "HTTPSConnectionPool(host='api.telegram.org'): url: /bot<token>/getStickerSet?name=A (timed out)")


class CleanSetsTests(unittest.TestCase):
    def test_names_are_trimmed_and_joined(self):
        self.assertEqual(icons.clean_sets(" PremiumIcons , ,RestrictedEmoji\nMajorEmojis "), "PremiumIcons,RestrictedEmoji,MajorEmojis")
        self.assertEqual(icons.clean_sets(""), "")

    def test_a_name_telegram_cannot_have_or_too_long(self):
        for bad, reason in (("my set", "name"), ("foo/bar", "name"), ("a" * 65, "name"), ("a," * 600, "long"), (["A"], "type"), (5, "type")):
            with self.assertRaises(icons.BadSets) as caught:
                icons.clean_sets(bad)
            self.assertEqual(caught.exception.reason, reason)


class ButtonTests(IconsTestCase):
    def test_style_and_icon_go_on_the_button(self):
        button = ui.btn("➕ New user", ui.Cb.new, 0, 0, 0, style=ui.Style.success).to_dict()
        self.assertEqual(button["text"], "New user")
        self.assertEqual(button["icon_custom_emoji_id"], "333")
        self.assertEqual(button["style"], "success")
        self.assertEqual(button["callback_data"], "nw:0:0:0")

    def test_blue_only_inside_a_rich_message(self):
        # A classic keyboard draws blue as blue text on light blue (unreadable); buttons inside a rich message draw it
        # well. The button keeps it, and rich.classic() takes it off whatever stays a classic keyboard.
        import json

        from hiddifypanel.panel.commercial.telegrambot import rich

        button = ui.btn("Open", ui.Cb.me, style=ui.Style.primary).to_dict()
        self.assertEqual(button["style"], "primary")
        keys = json.dumps({"inline_keyboard": [[button, ui.url_btn("Open", "https://panel.example.com/x", ui.Style.primary).to_dict()]]})
        classic = json.loads(rich.classic({"reply_markup": keys})["reply_markup"])["inline_keyboard"][0]
        self.assertTrue(all("style" not in b for b in classic))

    def test_without_icons_or_style_the_button_is_as_before(self):
        self.config["telegram_bot_animated_icons"] = False
        button = ui.btn("➕ New user", ui.Cb.new, 0, 0, 0).to_dict()
        self.assertEqual(button, {"text": "➕ New user", "callback_data": "nw:0:0:0"})

    def test_url_and_app_buttons_take_style_too(self):
        self.assertEqual(ui.url_btn("🔗 Links", "https://example.com", ui.Style.success).to_dict()["style"], "success")
        app = ui.app_btn("🔄 Open", "https://panel.example.com/x", ui.Style.danger).to_dict()
        self.assertEqual((app["text"], app["icon_custom_emoji_id"], app["style"]), ("Open", "222", "danger"))


class RefusalTests(IconsTestCase):
    def test_strip_icons_puts_the_emoji_back(self):
        markup = {"inline_keyboard": [[{"text": "Users", "icon_custom_emoji_id": "111", "callback_data": "ul"}, {"text": "‹ Back", "callback_data": "h"}]]}
        stripped = json.loads(icons.strip_icons(json.dumps(markup)))
        self.assertEqual(stripped["inline_keyboard"][0][0], {"text": "👥 Users", "callback_data": "ul"})
        self.assertEqual(stripped["inline_keyboard"][0][1], {"text": "‹ Back", "callback_data": "h"})

    def test_a_borrowed_icon_gives_its_own_emoji_back(self):
        markup = {"inline_keyboard": [[{"text": "Delete", "icon_custom_emoji_id": "555", "callback_data": "x"}]]}
        self.assertEqual(json.loads(icons.strip_icons(json.dumps(markup)))["inline_keyboard"][0][0]["text"], "🗑 Delete")

    def test_no_alias_is_a_label_emoji(self):
        from hiddifypanel.panel.commercial.telegrambot import accounts, texts

        labels = {icons._norm(m.group(1)) for text in texts._table("en").values() if (m := icons._LEADING_EMOJI.match(text))}
        labels |= {icons._norm(e) for e in accounts.STATUS_ICON.values()}
        borrowed = {icons._norm(a) for options in icons.ALIASES.values() for a in options}
        self.assertEqual(borrowed & labels, set())

    def _guard(self, original):
        from telebot import apihelper

        with mock.patch.object(apihelper, "_make_request", original):
            icons.install_refusal_guard()
            return apihelper._make_request

    def test_a_refused_icon_is_sent_again_without_it_and_icons_go_off(self):
        from telebot import apihelper

        calls = []

        def original(token, method_name, method="get", params=None, files=None):
            calls.append(params)
            if "icon_custom_emoji_id" in params["reply_markup"]:
                raise apihelper.ApiTelegramException(method_name, None, {"error_code": 400, "description": "Bad Request: BUTTON_ICON_CUSTOM_EMOJI_INVALID"})
            return {"ok": True}

        markup = json.dumps({"inline_keyboard": [[{"text": "Users", "icon_custom_emoji_id": "111", "callback_data": "ul"}]]})
        guarded = self._guard(original)
        self.assertEqual(guarded("T", "sendMessage", "post", {"chat_id": 1, "reply_markup": markup}), {"ok": True})
        self.assertEqual(len(calls), 2)
        self.assertNotIn("icon_custom_emoji_id", calls[1]["reply_markup"])
        self.assertIn("👥 Users", calls[1]["reply_markup"])
        self.assertTrue(self.redis.get(icons._REFUSED_KEY))
        self.assertFalse(icons.enabled())

    def test_icons_dropped_silently_get_the_emoji_back_and_go_off(self):
        calls = []

        def original(token, method_name, method="get", params=None, files=None):
            calls.append((method_name, params))
            if method_name == "sendMessage":  # accepted, but the icons are gone (no Premium)
                return {"message_id": 5, "chat": {"id": 1}, "reply_markup": {"inline_keyboard": [[{"text": "Users", "callback_data": "ul"}]]}}
            return {"ok": True}

        markup = json.dumps({"inline_keyboard": [[{"text": "Users", "icon_custom_emoji_id": "111", "callback_data": "ul"}]]})
        self._guard(original)("T", "sendMessage", "post", {"chat_id": 1, "reply_markup": markup})
        self.assertEqual([c[0] for c in calls], ["sendMessage", "editMessageReplyMarkup"])
        self.assertEqual((calls[1][1]["chat_id"], calls[1][1]["message_id"]), (1, 5))
        self.assertIn("👥 Users", calls[1][1]["reply_markup"])
        self.assertFalse(icons.enabled())

    def test_icons_kept_by_telegram_change_nothing(self):
        calls = []

        def original(token, method_name, method="get", params=None, files=None):
            calls.append(method_name)
            return {"message_id": 5, "chat": {"id": 1}, "reply_markup": {"inline_keyboard": [[{"text": "Users", "icon_custom_emoji_id": "111", "callback_data": "ul"}]]}}

        markup = json.dumps({"inline_keyboard": [[{"text": "Users", "icon_custom_emoji_id": "111", "callback_data": "ul"}]]})
        self._guard(original)("T", "sendMessage", "post", {"chat_id": 1, "reply_markup": markup})
        self.assertEqual(calls, ["sendMessage"])
        self.assertTrue(icons.enabled())

    def test_other_errors_are_not_retried(self):
        from telebot import apihelper

        def original(token, method_name, method="get", params=None, files=None):
            raise apihelper.ApiTelegramException(method_name, None, {"error_code": 403, "description": "Forbidden: bot was blocked by the user"})

        guarded = self._guard(original)
        with self.assertRaises(apihelper.ApiTelegramException):
            guarded("T", "sendMessage", "post", {"chat_id": 1, "reply_markup": json.dumps({"inline_keyboard": [[{"text": "x", "icon_custom_emoji_id": "1"}]]})})
        self.assertIsNone(self.redis.get(icons._REFUSED_KEY))


if __name__ == "__main__":
    unittest.main()

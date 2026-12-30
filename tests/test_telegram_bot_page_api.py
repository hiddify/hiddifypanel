"""The admin's Telegram bot page API (restapi/v2/admin/telegram_bot_api.py): the bot's state from Telegram, a test
message, and the icons option."""

import contextlib
import inspect
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest import mock

import requests
from apiflask import APIFlask
from apiflask.exceptions import HTTPError
from telebot import apihelper
from telebot.apihelper import ApiTelegramException

from hiddifypanel.panel.commercial.restapi.v2.admin import telegram_bot_api as api
from hiddifypanel.panel.commercial.telegrambot import panel_api

EXPECTED = "https://panel.example.com/adminpath/api/v1/tgbot/"


class FakeRedis:
    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value, ex=None):
        self.data[key] = value

    def delete(self, *keys):
        for key in keys:
            self.data.pop(key, None)


def telegram_error(code):
    return ApiTelegramException("getMe", None, {"error_code": code, "description": "x"})


class PageApiTestCase(unittest.TestCase):
    def setUp(self):
        self.config = {"telegram_bot_token": "1:abc", "telegram_bot_animated_icons": False, "telegram_bot_icon_sets": "", "proxy_path_admin": "adminpath"}
        self.calls = {"getMe": {"id": 7, "first_name": "Hiddify", "username": "hiddify_bot"}, "getWebhookInfo": {"url": EXPECTED, "pending_update_count": 0}}
        self.redis = FakeRedis()
        model = mock.MagicMock()
        model.query.filter.return_value.count.return_value = 3

        def call(method, **params):
            result = self.calls[method]
            if isinstance(result, Exception):
                raise result
            return result

        self.account = SimpleNamespace(telegram_id=None, lang=None)
        patches = [
            mock.patch.object(api, "hconfig", lambda key: self.config.get(key.name)),
            mock.patch.object(api, "_call", call),
            mock.patch.object(api, "_expected_webhook", lambda: ("panel.example.com", EXPECTED)),
            mock.patch.object(api, "redis_client", self.redis),
            mock.patch.object(api, "AdminUser", model),
            mock.patch.object(api, "User", model),
            mock.patch.object(api, "g", SimpleNamespace(account=self.account)),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)


class PhotoTests(PageApiTestCase):
    """The bot's own profile photo, or an empty answer: the page shows the first letter of its name then."""

    def setUp(self):
        super().setUp()
        self.asked = []
        self.files = {"photos/m.jpg": b"jpeg"}
        sizes = [{"file_id": name, "width": width} for name, width in (("l", 640), ("s", 160), ("m", 320))]
        self.calls.update(getUserProfilePhotos={"total_count": 1, "photos": [sizes]})

        def call(method, **params):
            self.asked.append((method, params))
            result = self.calls.get(method, {"file_path": f"photos/{params.get('file_id')}.jpg"})
            if isinstance(result, Exception):
                raise result
            return result

        for p in (
            mock.patch.object(panel_api, "token", lambda: self.config["telegram_bot_token"]),
            mock.patch.object(panel_api, "call", call),
            mock.patch.object(panel_api, "download", lambda path, deadline: self.files[path]),
        ):
            p.start()
            self.addCleanup(p.stop)

    def photo(self):
        with APIFlask("photo-test").test_request_context():
            return inspect.unwrap(api.TelegramBotPhotoApi.get)(None)

    def test_the_bots_own_photo_in_a_small_size(self):
        res = self.photo()
        self.assertEqual((res.status_code, res.mimetype, res.data), (200, "image/jpeg", b"jpeg"))
        method, params = self.asked[0]
        self.assertEqual((method, params["user_id"], params["limit"]), ("getUserProfilePhotos", "1", 1))
        self.assertLessEqual(params["timeout"], 7.5)  # to connect and to read: 15 s for the three requests together

    def test_a_small_photo_has_no_bigger_size(self):
        self.calls["getUserProfilePhotos"] = {"photos": [[{"file_id": "s", "width": 160}]]}
        self.files["photos/s.jpg"] = b"small"
        self.assertEqual(self.photo().data, b"small")

    def test_no_photo_or_no_token_is_empty(self):
        self.calls["getUserProfilePhotos"] = {"total_count": 0, "photos": []}
        self.assertEqual((self.photo().status_code, self.photo().data), (204, b""))
        self.config["telegram_bot_token"] = ""
        self.asked.clear()
        self.assertEqual((self.photo().status_code, self.asked), (204, []))

    def test_no_telegram_is_an_error_without_the_token(self):
        """Not "no photo": the page keeps the one it shows."""
        self.calls["getUserProfilePhotos"] = ConnectionError("https://api.telegram.org/bot1:abc/x timed out")
        with mock.patch.object(api, "logger") as log, self.assertRaises(HTTPError) as error:
            self.photo()
        self.assertEqual(error.exception.status_code, 424)
        said = str(log.mock_calls) + str(vars(error.exception))
        self.assertIn("timed out", said)
        self.assertNotIn("1:abc", said)


class DownloadTests(unittest.TestCase):
    """A file of the bot, from a server of our own in Telegram's place."""

    def setUp(self):
        class Files(BaseHTTPRequestHandler):
            def do_GET(self):
                found = self.path == "/file/bot1:abc/photos/m.jpg"
                self.send_response(200 if found or "slow" in self.path else 404)
                self.end_headers()
                if found:
                    self.wfile.write(b"jpeg" * 50_000)
                elif "slow" in self.path:
                    with contextlib.suppress(OSError):  # piece by piece, each within the read timeout
                        for _ in range(100):
                            self.wfile.write(b"x" * 70_000)
                            time.sleep(0.05)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Files)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        for p in (
            mock.patch.object(panel_api, "token", lambda: "1:abc"),
            mock.patch.object(apihelper, "FILE_URL", f"http://127.0.0.1:{server.server_port}/file/bot{{0}}/{{1}}"),
        ):
            p.start()
            self.addCleanup(p.stop)

    def test_the_whole_file(self):
        self.assertEqual(panel_api.download("photos/m.jpg", panel_api._Deadline(10)), b"jpeg" * 50_000)

    def test_a_missing_file_is_an_error_and_its_text_can_be_logged(self):
        with self.assertRaises(requests.HTTPError) as error:
            panel_api.download("photos/gone.jpg", panel_api._Deadline(10))
        self.assertIn("1:abc", str(error.exception))
        self.assertNotIn("1:abc", panel_api.safe(error.exception))

    def test_a_slow_file_stops_at_the_deadline(self):
        start = time.monotonic()
        with self.assertRaises(TimeoutError):
            panel_api.download("slow", panel_api._Deadline(0.5))
        self.assertLess(time.monotonic() - start, 2)


class StateTests(PageApiTestCase):
    def test_no_token_asks_telegram_nothing(self):
        self.config["telegram_bot_token"] = ""
        self.calls["getMe"] = AssertionError("called")
        state = api._state()
        self.assertEqual((state["configured"], state["bot"], state["error"]), (False, None, None))

    def test_a_working_bot(self):
        state = api._state()
        self.assertEqual(state["bot"]["username"], "hiddify_bot")
        self.assertEqual(state["webhook"]["matches"], True)
        self.assertEqual(state["webhook"]["domain"], "panel.example.com")
        self.assertEqual((state["admins_connected"], state["users_connected"]), (3, 3))
        self.assertNotIn("adminpath", str(state))  # the admin path never reaches the page

    def test_a_webhook_elsewhere_or_missing(self):
        self.calls["getWebhookInfo"] = {"url": "https://other.example.com/hook", "pending_update_count": 4, "last_error_message": "Connection refused", "last_error_date": 1700000000}
        hook = api._state()["webhook"]
        self.assertEqual((hook["set"], hook["matches"], hook["pending"], hook["last_error"]), (True, False, 4, "Connection refused"))
        self.assertTrue(hook["last_error_at"].startswith("2023-11-1"))
        self.calls["getWebhookInfo"] = {"url": ""}
        self.assertEqual(api._state()["webhook"]["set"], False)

    def test_a_rejected_token_and_an_unreachable_telegram(self):
        self.calls["getMe"] = telegram_error(401)
        self.assertEqual(api._state()["error"], "token_rejected")
        self.calls["getMe"] = ConnectionError("timed out")
        state = api._state()
        self.assertEqual((state["error"], state["bot"]), ("unreachable", None))


class TestMessageTests(PageApiTestCase):
    def setUp(self):
        super().setUp()
        self.app = APIFlask(__name__)
        self.fake_bot = mock.MagicMock()
        p = mock.patch("hiddifypanel.panel.commercial.restapi.v1.tgbot.bot", self.fake_bot)
        p.start()
        self.addCleanup(p.stop)
        for p in (
            mock.patch("hiddifypanel.panel.commercial.telegrambot.icons.enabled", lambda: False),
            mock.patch("hiddifypanel.panel.commercial.telegrambot.ui.hconfig", lambda key: "en"),
        ):
            p.start()
            self.addCleanup(p.stop)

    def post(self):
        with self.app.test_request_context():
            # login_required is in ``decorators``: only the routed view has it
            return api.TelegramBotTestApi().post()

    def test_not_connected(self):
        self.assertEqual(self.post(), {"ok": False, "error": "not_connected"})
        self.fake_bot.send_message.assert_not_called()

    def test_sent_and_blocked(self):
        self.account.telegram_id = 99
        self.assertEqual(self.post(), {"ok": True, "error": None})
        self.assertEqual(self.fake_bot.send_message.call_args.args[0], 99)
        self.fake_bot.send_message.side_effect = telegram_error(403)
        self.assertEqual(self.post(), {"ok": False, "error": "blocked"})


class IconsApiTests(PageApiTestCase):
    def setUp(self):
        super().setUp()
        self.app = APIFlask(__name__)
        self.saved = {}
        patches = [
            mock.patch.object(api, "set_hconfig", lambda key, value, commit=True: self.saved.__setitem__(key.name, value) or self.config.__setitem__(key.name, value)),
            mock.patch.object(api, "db"),
            mock.patch.object(api, "_forget", lambda *keys: self.saved.__setitem__("forgotten", [k.name for k in keys])),
            mock.patch.object(api, "_icons", lambda load: self.saved.__setitem__("load", load) or {"enabled": self.config["telegram_bot_animated_icons"], "sets": self.config["telegram_bot_icon_sets"]}),
            mock.patch("hiddifypanel.panel.commercial.telegrambot.icons.redis_client", self.redis),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def put(self, body):
        with self.app.test_request_context(json=body):
            return api.TelegramBotIconsApi().put()

    def test_saving_turns_on_and_lifts_a_refusal(self):
        from hiddifypanel.panel.commercial.telegrambot import icons

        self.redis.set(icons._REFUSED_KEY, "1")
        self.assertEqual(self.put({"enabled": True})["enabled"], True)
        self.assertIsNone(self.redis.get(icons._REFUSED_KEY))
        self.assertEqual(self.saved["forgotten"], ["telegram_bot_animated_icons", "telegram_bot_icon_sets"])

    def test_the_save_never_asks_getme_and_a_failed_check_is_still_saved(self):
        with mock.patch.object(api, "_call") as telegram:
            self.assertEqual(self.put({"enabled": True})["enabled"], True)
        telegram.assert_not_called()  # how many icons the sets have comes from icons._load_map (short, bounded)
        self.assertTrue(self.saved["load"])

        def broken(load):
            if load:
                raise RuntimeError("redis down")
            self.saved["load"] = load
            return {"enabled": True, "sets": ""}

        with mock.patch.object(api, "_icons", broken):
            self.assertEqual(self.put({"enabled": True}), {"enabled": True, "sets": ""})
        self.assertFalse(self.saved["load"])
        self.assertTrue(self.config["telegram_bot_animated_icons"])

    def test_set_names_are_cleaned_and_checked(self):
        self.assertEqual(self.put({"sets": " PremiumIcons ,\nRestrictedEmoji ,"})["sets"], "PremiumIcons,RestrictedEmoji")
        from apiflask.exceptions import HTTPError as HTTPException

        for bad in ({"sets": "bad name!"}, {"enabled": "yes"}, {"sets": "a" * 2000}, {"sets": ["A"]}):
            with self.assertRaises(HTTPException):
                self.put(bad)


if __name__ == "__main__":
    unittest.main()

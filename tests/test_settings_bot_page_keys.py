"""The Telegram Bot page's settings (the animated icons and their sets): out of the settings form where that page is,
in it on a node, and a save from a Settings tab opened before they left it still saves the rest."""

import unittest
from unittest import mock

import wtforms as wtf
from apiflask import APIFlask
from flask_wtf import FlaskForm

from hiddifypanel.models import ConfigCategory, ConfigEnum
from hiddifypanel.models.config_enum import TELEGRAM_BOT_PAGE_SETTINGS
from hiddifypanel.panel import settings_form
from hiddifypanel.panel.commercial.restapi.v2.admin import settings_api
from hiddifypanel.panel.commercial.restapi.v2.admin.settings_api import _not_in_form

ICON_KEYS = {ConfigEnum.telegram_bot_animated_icons, ConfigEnum.telegram_bot_icon_sets}


class BotPageKeysTest(unittest.TestCase):
    def test_the_page_settings(self):
        self.assertEqual(TELEGRAM_BOT_PAGE_SETTINGS, ICON_KEYS)

    def test_in_the_telegram_section(self):
        # still real Telegram settings: a node (no Telegram Bot page) shows them in its settings form
        for key in ICON_KEYS:
            self.assertEqual(key.category, ConfigCategory.telegram)

    def test_not_in_the_form_where_the_bot_page_is(self):
        with mock.patch("hiddifypanel.hutils.node.is_child", return_value=False):
            self.assertEqual(settings_form.on_telegram_bot_page(), ICON_KEYS)

    def test_in_the_form_on_a_node(self):
        with mock.patch("hiddifypanel.hutils.node.is_child", return_value=True):
            self.assertEqual(settings_form.on_telegram_bot_page(), frozenset())


class NotInFormTest(unittest.TestCase):
    def test_a_setting_that_can_leave_the_form_is_skipped_and_anything_else_refused(self):
        # parent_panel leaves the form when this panel becomes a parent; first_setup is hidden (never in the form)
        values = {"telegram_bot_icon_sets": "a", "branding_title": "x", "no_such_setting": 1, "parent_panel": "https://p.example/", "first_setup": True}
        self.assertEqual(_not_in_form(values, {"branding_title"}), (["parent_panel", "telegram_bot_icon_sets"], ["first_setup", "no_such_setting"]))

    def test_all_in_the_form(self):
        self.assertEqual(_not_in_form({"branding_title": "x"}, {"branding_title"}), ([], []))


class _Branding(FlaskForm):
    class Meta:
        csrf = False

    branding_title = wtf.StringField()


class _Settings(FlaskForm):
    class Meta:
        csrf = False

    branding = wtf.FormField(_Branding)


class PutTest(unittest.TestCase):
    """SettingsApi.put with a one-field form (branding_title), the save itself mocked."""

    def setUp(self):
        self.app = APIFlask(__name__)
        self.app.config["SECRET_KEY"] = "test"
        self.saved = []
        result = settings_form.SettingsSaveResult()
        patches = [
            mock.patch.object(settings_form, "get_config_form", lambda formdata=None, **kw: _Settings(formdata=formdata, meta={"csrf": False})),
            mock.patch.object(settings_form, "save_config_form", lambda form, **_: self.saved.append(form.data) or result),
            mock.patch.object(settings_api, "describe_settings", lambda form: ["fresh"]),
            mock.patch.object(settings_api, "set_hconfig", lambda *a, **kw: None),
            mock.patch.object(settings_api, "hconfig", lambda key, *a: None),
            mock.patch.object(settings_api, "_restart_mode", lambda old: "nothing"),
            mock.patch.object(settings_api, "_warp_terms_flag", lambda: {}),
            mock.patch.object(settings_api, "_", lambda text, **kw: f"{text}|{kw.get('names', '')}" if kw else f"[{text}]"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def put(self, values):
        with self.app.test_request_context(json={"values": values}):
            res = settings_api.SettingsApi().put()
        return res if isinstance(res, tuple) else (res, 200)

    def test_the_rest_is_saved_with_a_warning_naming_the_label(self):
        body, status = self.put({"branding_title": "x", "telegram_bot_icon_sets": "A"})
        self.assertEqual(status, 200)
        self.assertEqual((body["saved"], body["skipped"]), (True, ["telegram_bot_icon_sets"]))
        self.assertEqual(self.saved[0]["branding"]["branding_title"], "x")
        self.assertEqual(body["warnings"], ["config.not-saved-here|[config.telegram_bot_icon_sets.label]"])

    def test_only_a_moved_setting_saves_nothing_and_refreshes_the_form(self):
        body, status = self.put({"telegram_bot_animated_icons": True})
        self.assertEqual(status, 200)
        self.assertEqual(self.saved, [])
        self.assertEqual((body["categories"], body["changed"], body["saved"]), (["fresh"], [], False))
        self.assertEqual(len(body["warnings"]), 1)

    def test_a_failed_save_names_the_skipped_settings_too(self):
        failed = settings_form.SettingsSaveResult()
        failed.errors.append("boom")
        with mock.patch.object(settings_form, "save_config_form", lambda form, **_: failed):
            body, status = self.put({"branding_title": "x", "telegram_bot_icon_sets": "A"})
        self.assertEqual(status, 422)
        self.assertEqual(body["skipped"], ["telegram_bot_icon_sets"])
        self.assertEqual(len(body["errors"]), 2)

    def test_a_made_up_or_hidden_key_is_refused(self):
        for key in ("no_such_setting", "first_setup"):
            body, status = self.put({"branding_title": "x", key: "y"})
            self.assertEqual(status, 400)
        self.assertEqual(self.saved, [])


if __name__ == "__main__":
    unittest.main()

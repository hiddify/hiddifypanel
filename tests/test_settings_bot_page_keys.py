import unittest
from unittest import mock

from hiddifypanel.models import ConfigCategory, ConfigEnum
from hiddifypanel.panel import settings_form
from hiddifypanel.panel.commercial.restapi.v2.admin.settings_api import _not_in_form

ICON_KEYS = {ConfigEnum.telegram_bot_animated_icons, ConfigEnum.telegram_bot_icon_sets}


class BotPageKeysTest(unittest.TestCase):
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
    def test_a_moved_setting_is_skipped_and_a_made_up_key_refused(self):
        values = {"telegram_bot_icon_sets": "a", "branding_title": "x", "no_such_setting": 1}
        self.assertEqual(_not_in_form(values, {"branding_title"}), (["telegram_bot_icon_sets"], ["no_such_setting"]))

    def test_all_in_the_form(self):
        self.assertEqual(_not_in_form({"branding_title": "x"}, {"branding_title"}), ([], []))


if __name__ == "__main__":
    unittest.main()

import datetime
import unittest
from unittest import mock

from quota_db import GB, QuotaDb

from hiddifypanel.database import db
from hiddifypanel.panel.commercial.telegrambot import admin as bot_admin


class UserActionActiveLimitTests(QuotaDb, unittest.TestCase):
    """The user card buttons that turn a user on keep to its agent's max_active_users."""

    def run_action(self, action, *, enable, room):
        self.new_user("other")  # one active user already
        user = self.new_user("u", enable=enable)
        user.start_date = datetime.date.today()
        self.agent.max_active_users = 1 + enable + room
        db.session.commit()
        ctx = mock.MagicMock(admin=self.agent)
        ctx.tr.side_effect = lambda key, **kw: key
        with (
            mock.patch.object(bot_admin, "_visible_user", return_value=user),
            mock.patch.object(bot_admin.accounts, "is_read_only", return_value=False),
            mock.patch.object(bot_admin.accounts, "apply") as apply,
            mock.patch.object(bot_admin, "card_screen"),
        ):
            bot_admin.user_action(ctx, [str(user.id), action])
        db.session.rollback()  # only what was saved counts
        return user, ctx, apply

    def test_renew_does_not_turn_on_a_user_past_the_limit(self):
        user, ctx, apply = self.run_action("renew", enable=False, room=False)
        self.assertFalse(user.enable)
        self.assertEqual(user.current_usage, 5 * GB)
        apply.assert_not_called()
        ctx.toast.assert_called_with(bot_admin.T.limit_reached, alert=True)

    def test_renew_turns_on_a_user_when_there_is_room(self):
        user, _, apply = self.run_action("renew", enable=False, room=True)
        self.assertTrue(user.enable)
        self.assertEqual(user.current_usage, 0)
        apply.assert_called_once()

    def test_renew_of_an_enabled_user_is_allowed_at_the_limit(self):
        # Not one more active user: the limit does not block it
        user, _, apply = self.run_action("renew", enable=True, room=False)
        self.assertTrue(user.enable)
        self.assertIsNone(user.start_date)
        self.assertEqual(user.current_usage, 0)
        apply.assert_called_once()

    def test_on_does_not_turn_on_a_user_past_the_limit(self):
        user, ctx, apply = self.run_action("on", enable=False, room=False)
        self.assertFalse(user.enable)
        apply.assert_not_called()
        ctx.toast.assert_called_with(bot_admin.T.limit_reached, alert=True)

    def test_on_turns_on_a_user_when_there_is_room(self):
        user, _, apply = self.run_action("on", enable=False, room=True)
        self.assertTrue(user.enable)
        apply.assert_called_once()


if __name__ == "__main__":
    unittest.main()

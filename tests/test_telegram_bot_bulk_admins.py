"""Advanced mode: bulk actions on users and the admins' screens."""

import json
import unittest
from types import SimpleNamespace
from unittest import mock

from quota_db import GB, QuotaDb

from hiddifypanel import admin_capabilities as caps
from hiddifypanel.database import db
from hiddifypanel.panel.commercial.telegrambot import admins, bulk, ui
from hiddifypanel.panel.commercial.telegrambot.accounts import Filter
from hiddifypanel.panel.commercial.telegrambot.texts import T, t

ADV = "hiddifypanel.panel.commercial.telegrambot.advanced.is_on"


class FakeUser(SimpleNamespace):
    def reset_usage(self):
        self.current_usage = 0

    def remove(self, commit=True):
        self.deleted = True


def user(i, enable=True):
    return FakeUser(id=i, name=f"u{i}", enable=enable, is_active=enable, package_days=30, usage_limit_GB=10, usage_limit=10, current_usage=5, remaining_days=10, start_date=None, deleted=False)


class FakeState(dict):
    def update(self, **values):
        for k, v in values.items():
            if v is None:
                self.pop(k, None)
            else:
                self[k] = v


class FakeRedis(dict):
    def get(self, key):
        return dict.get(self, key)

    def set(self, key, value, **_kw):
        self[key] = value

    def delete(self, *keys):
        for k in keys:
            self.pop(k, None)

    def pipeline(self):
        store, calls = self, []

        class Pipe:
            def get(self, key):
                calls.append(("get", key))

            def delete(self, key):
                calls.append(("delete", key))

            def execute(self):
                return [store.get(k) if op == "get" else store.delete(k) for op, k in calls]

        return Pipe()


class Base(unittest.TestCase):
    def setUp(self):
        self.state = FakeState()
        self.redis = FakeRedis()
        for p in (
            mock.patch("hiddifypanel.cache.redis_client", self.redis),
            mock.patch.object(ui.Ctx, "state", property(lambda _s: self.state)),
            mock.patch("hiddifypanel.panel.commercial.telegrambot.icons.enabled", lambda: False),
            mock.patch(ADV, lambda: True),
            mock.patch.object(bulk.accounts, "is_read_only", lambda: False),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.admin = SimpleNamespace(id=1, name="Ann", mode="admin", telegram_id=5, room_to_activate=lambda n: min(n, 1))
        self.ctx = ui.Ctx(5, "en", admin=self.admin)
        self.toasts = []
        self.shown = []
        for p in (
            mock.patch.object(ui.Ctx, "toast", lambda s, text=None, alert=False: self.toasts.append(text)),
            mock.patch.object(ui.Ctx, "show", lambda s, screen: self.shown.append(screen)),
        ):
            p.start()
            self.addCleanup(p.stop)

    def data(self, screen):
        return [b.callback_data for row in screen.markup.keyboard for b in row if b.callback_data]


class BulkTests(Base):
    def setUp(self):
        super().setUp()
        self.users = [user(1), user(2, enable=False), user(3, enable=False)]
        self.admin.recursive_users_query = lambda: mock.MagicMock(**{"filter.return_value.order_by.return_value.all.return_value": list(self.users)})
        for p in (
            mock.patch.object(bulk, "targets", lambda ctx, f: list(self.users)),
            mock.patch.object(bulk.db, "session", mock.MagicMock()),
            mock.patch.object(bulk.accounts, "apply", lambda users: None),
        ):
            p.start()
            self.addCleanup(p.stop)

    def test_steps_pick_confirm_do(self):
        self.admin.room_to_activate = lambda n: n  # room for everyone here
        bulk.show_bulk(self.ctx, ["a"])
        self.assertIn("bu:a:days:30", self.data(self.shown[-1]))
        bulk.show_bulk(self.ctx, ["a", "days", "30"])
        self.assertIn("bu:a:days:30:1", self.data(self.shown[-1]))
        self.assertIn("u1, u2, u3", self.shown[-1].text)
        self.assertEqual(self.users[0].package_days, 30)  # nothing before the confirm
        bulk.show_bulk(self.ctx, ["a", "days", "30", "1"])
        self.assertEqual([u.package_days for u in self.users], [60, 60, 60])
        self.assertIn(t(T.bu_done, "en", what="+30 " + t(T.unit_d, "en"), n=3), self.shown[-1].text)

    def test_only_the_offered_values(self):
        bulk.show_bulk(self.ctx, ["a", "days", "999", "1"])
        self.assertEqual(self.users[0].package_days, 30)

    def test_the_panel_keeps_one_user(self):
        with mock.patch.object(bulk.User, "query", mock.MagicMock(**{"filter.return_value.count.return_value": 3})), mock.patch("hiddifypanel.hutils.apply_users.quick_apply_users"), mock.patch(
            "hiddifypanel.hutils.node.parent.notify_childs_users_changed"
        ):
            bulk.confirm_screen(self.ctx, Filter.all, "del", 0)
            done, skipped = bulk.run(self.ctx, Filter.all, "del", 0)
        self.assertEqual((done, skipped), (2, 1))
        self.assertEqual([u.deleted for u in self.users], [True, True, False])

    def test_more_days_do_not_wait_for_room_for_switched_off_users(self):
        bulk.confirm_screen(self.ctx, Filter.all, "days", 30)  # u2, u3 off: more days do not turn them on
        done, skipped = bulk.run(self.ctx, Filter.all, "days", 30)
        self.assertEqual((done, skipped), (3, 0))

    def test_the_confirmed_users_are_the_ones_changed(self):
        bulk.confirm_screen(self.ctx, Filter.all, "days", 30)
        self.assertEqual(json.loads(self.redis["tgbot:bulk:5"])["ids"], [1, 2, 3])
        shown = [self.users[0]]  # the list changed after the confirm: only the shown ones still there
        query = mock.MagicMock(**{"filter.return_value.order_by.return_value.all.return_value": shown})
        self.admin.recursive_users_query = lambda: query
        done, _ = bulk.run(self.ctx, Filter.all, "days", 30)
        self.assertEqual(done, 1)
        self.assertNotIn("tgbot:bulk:5", self.redis)  # read once

    def test_nothing_without_its_confirm_screen(self):
        self.assertEqual(bulk.run(self.ctx, Filter.all, "del", 0), (0, -1))  # pressed twice, or an old confirm
        self.assertEqual([u.deleted for u in self.users], [False, False, False])

    def test_off_while_advanced_is_off(self):
        with mock.patch(ADV, lambda: False):
            bulk.show_bulk(self.ctx, [])
            self.assertEqual(bulk.list_row(self.ctx), [])
        self.assertEqual(self.shown, [])


class BulkActiveLimitTests(QuotaDb, Base):
    """What turns users on keeps to their agent's max_active_users: the first ones that fit are changed."""

    def setUp(self):
        super().setUp()
        self.ctx = ui.Ctx(5, "en", admin=self.agent)
        p = mock.patch.object(bulk.accounts, "apply", lambda users: None)
        p.start()
        self.addCleanup(p.stop)

    def run_bulk(self, users, action, value=0, *, limit):
        self.agent.max_active_users = limit
        db.session.commit()
        with mock.patch.object(bulk, "targets", lambda ctx, f: users):
            bulk.confirm_screen(self.ctx, Filter.all, action, value)
            result = bulk.run(self.ctx, Filter.all, action, value)
        db.session.rollback()  # only what was saved counts
        return result

    def test_turning_on_stops_at_the_limit(self):
        users = [self.new_user("u1"), self.new_user("u2", enable=False), self.new_user("u3", enable=False)]
        self.assertEqual(self.run_bulk(users, "on", limit=2), (1, 1))
        self.assertEqual([u.enable for u in users], [True, True, False])

    def test_more_days_for_ended_packages_keep_the_active_limit(self):
        users = [self.new_user("u1"), self.new_user("u2", ended=True), self.new_user("u3", ended=True)]
        self.assertEqual(self.run_bulk(users, "days", 30, limit=2), (2, 1))  # room for 1 of the 2 ended
        self.assertEqual([u.package_days for u in users], [60, 60, 30])

    def test_renew_keeps_the_active_limit(self):
        users = [self.new_user("u1"), self.new_user("u2", enable=False), self.new_user("u3", enable=False)]
        self.assertEqual(self.run_bulk(users, "renew", limit=2), (2, 1))  # room for 1 of the 2 disabled
        self.assertEqual([u.enable for u in users], [True, True, False])
        self.assertEqual([u.current_usage for u in users], [0, 0, 5 * GB])

    def test_a_usage_reset_keeps_the_active_limit(self):
        users = [self.new_user(f"u{i}", out_of_data=True) for i in range(3)]
        self.assertEqual(self.run_bulk(users, "reset", limit=1), (1, 2))
        self.assertEqual([u.current_usage for u in users], [0, 20 * GB, 20 * GB])


class AdminsTests(Base):
    def test_a_super_admin_is_only_a_super_admins(self):
        owner = SimpleNamespace(id=1, mode="super_admin")
        people = [SimpleNamespace(id=2, mode="super_admin"), SimpleNamespace(id=3, mode="agent")]
        model = mock.MagicMock()
        model.get_super_admin.return_value = owner
        model.query.filter.return_value.order_by.return_value.all.return_value = people
        actor = SimpleNamespace(id=5, mode="admin", recursive_sub_admins_ids=lambda: [5, 2, 3])
        with mock.patch.object(admins, "AdminUser", model):
            self.assertEqual([a.id for a in admins.under(ui.Ctx(5, "en", admin=actor))], [3])
            actor.mode = "super_admin"
            self.assertEqual([a.id for a in admins.under(ui.Ctx(5, "en", admin=actor))], [2, 3])


class AgentQuotaTests(QuotaDb, Base):
    """The Admins menu on real quotas: what an agent gives a sub-agent leaves its own at once."""

    def setUp(self):
        super().setUp()
        self.agent.capabilities = {caps.ADD_SUB_ADMINS: True}
        self.shop = self.new_admin("Shop", parent=self.agent, users=10, active=10)
        self.ctx = ui.Ctx(5, "en", admin=self.agent)
        p = mock.patch.object(admins, "card_screen", lambda ctx, a, note=None: note)
        p.start()
        self.addCleanup(p.stop)

    def press(self, *args):
        admins.show_admin_card(self.ctx, [str(self.shop.id), *map(str, args)])
        db.session.rollback()  # only what was saved counts

    def test_only_with_the_sub_admins_capability(self):
        self.assertTrue(admins.allowed(self.ctx))
        self.assertTrue(admins.allowed(ui.Ctx(6, "en", admin=self.owner)))
        self.assertFalse(admins.allowed(ui.Ctx(7, "en", admin=self.shop)))
        self.agent.capabilities = {caps.MODIFY_DOMAINS: True}
        self.assertFalse(admins.allowed(self.ctx))
        self.press("off", 0)
        self.assertTrue(self.shop.enable)
        self.assertEqual(self.toasts[-1], t(T.not_allowed, "en"))

    def test_card_outside_the_tree_is_gone(self):
        other = self.new_admin("Other", parent=self.owner)
        admins.show_admin_card(self.ctx, [str(other.id), "off", "0"])
        self.assertTrue(other.enable)
        self.assertEqual(self.shown, [])
        self.assertEqual(self.toasts[-1], t(T.gone, "en"))

    def test_limit_steps_only(self):
        self.press("users", 50)
        self.assertEqual(self.shop.max_users, 60)
        self.press("users", 5000)
        self.assertEqual(self.shop.max_users, 60)
        self.press("off", 0)
        self.assertFalse(self.shop.enable)

    def test_no_more_than_the_parent_has_left(self):
        self.agent.max_users, self.agent.max_active_users = 30, 10
        db.session.commit()
        self.press("users", 50)  # 20 left
        self.assertEqual(self.shop.max_users, 30)
        self.press("users", 10)
        self.press("active", 10)
        self.assertEqual((self.shop.max_users, self.shop.max_active_users), (30, 10))
        self.assertEqual(self.toasts[-2:], [t(T.limit_reached, "en")] * 2)

    def test_the_super_admin_has_no_such_limit(self):
        self.agent.max_users = 10
        db.session.commit()
        self.acts(self.owner)
        self.ctx = ui.Ctx(6, "en", admin=self.owner)
        self.press("users", 50)
        self.assertEqual(self.shop.max_users, 60)

    def test_a_new_agent_gets_no_more_than_its_creator_has_left(self):
        self.agent.max_users, self.agent.max_active_users = 30, 15
        db.session.commit()
        new = admins.create_agent(self.ctx, "New")
        self.assertEqual((new.max_users, new.max_active_users), (20, 5))
        self.assertEqual(new.parent_admin_id, self.agent.id)
        self.assertFalse(admins.has_quota_left(self.agent))

    def test_a_new_agent_starts_with_no_capability(self):
        self.assertFalse(any(caps.of(admins.create_agent(self.ctx, "New")).values()))


if __name__ == "__main__":
    unittest.main()

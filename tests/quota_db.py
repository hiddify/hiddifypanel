"""A panel database in memory with an owner, an agent under it and the agent's users, for tests of the quota rules."""

from __future__ import annotations

import datetime
import uuid
from unittest import mock

from flask import Flask, g

from hiddifypanel.database import db
from hiddifypanel.models import AdminUser, User
from hiddifypanel.models.admin import AdminMode

GB = 1024**3


class QuotaDb:
    """Mixin for a ``unittest.TestCase``: ``self.owner`` (the super admin) and ``self.agent`` (100 users, 100 active)."""

    def setUp(self):
        super().setUp()
        import hiddifypanel.hutils.node as node

        for p in (mock.patch.object(node, "is_child", lambda: False), mock.patch("hiddifypanel.hutils.node.parent.notify_childs_users_changed")):
            p.start()
            self.addCleanup(p.stop)
        app = Flask("quota-test")
        app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
        db.init_app(app)
        context = app.app_context()
        context.push()
        self.addCleanup(context.pop)
        db.create_all()
        self.addCleanup(db.drop_all)
        self.addCleanup(db.session.remove)
        self.owner = self.new_admin("Owner", mode=AdminMode.super_admin)
        self.agent = self.new_admin("Ann", parent=self.owner)
        self.acts(self.agent)

    def acts(self, admin: AdminUser) -> None:
        """``admin`` makes the changes from here on (the bot sets the same before it handles a message)."""
        g.quota_actor = admin

    def new_admin(self, name, *, mode=AdminMode.agent, parent=None, users=100, active=100, **values) -> AdminUser:
        a = AdminUser(uuid=str(uuid.uuid4()), name=name, mode=mode, max_users=users, max_active_users=active, spent_traffic=0, **values)
        db.session.add(a)
        db.session.flush()
        a.parent_admin_id = parent.id if parent else a.id
        db.session.commit()
        return a

    def new_user(self, name, *, enable=True, ended=False, out_of_data=False) -> User:
        """A user of the agent: 10 GB, 30 days."""
        u = User(uuid=str(uuid.uuid4()), name=name, added_by=self.agent.id, usage_limit=10 * GB, current_usage=(20 if out_of_data else 5) * GB, enable=enable, package_days=30)
        if ended:
            u.start_date = datetime.date.today() - datetime.timedelta(days=40)
        db.session.add(u)
        db.session.commit()
        return u

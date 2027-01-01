"""Registering with a parent, leaving it and being removed by it: no user is lost, no usage counted twice, no list sent on."""

from __future__ import annotations

from unittest import mock

import pytest
from apiflask import APIFlask

from hiddifypanel.database import db
from hiddifypanel.hutils.node import child


class FakeRedis(dict):
    def set(self, key, value, **_):
        self[key] = value

    def exists(self, key):
        return key in self

    def delete(self, key):
        self.pop(key, None)


@pytest.fixture
def redis():
    with mock.patch.object(child, "redis_client", FakeRedis()) as fake, mock.patch("hiddifypanel.hutils.node.ws_client.wake"):
        yield fake


@pytest.fixture
def panel(redis):
    app = APIFlask("node-link-test")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    with app.test_request_context(), mock.patch("hiddifypanel.cache.cache.invalidate", return_value=True), mock.patch.object(child, "schedule_notify_parent_config_changed"):
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


def test_nothing_talks_to_the_parent_while_registering(redis):
    from hiddifypanel.hutils.node import shared, ws_client
    from hiddifypanel.panel import usage

    with mock.patch.object(shared, "is_child", return_value=True), mock.patch.object(usage.user_driver, "get_users_usage") as counters, child.registering():
        assert ws_client._target() is None
        assert usage.update_local_usage_not_lock() == usage.BUSY
        assert not counters.called  # the cores keep their counters for the next run
    assert not child.is_registering()


def test_the_flag_goes_when_registering_fails(redis):
    with pytest.raises(RuntimeError), child.registering():
        raise RuntimeError
    assert not child.is_registering()


def test_a_deleted_user_is_never_sent_to_the_parent(panel):
    from hiddifypanel.models import User

    db.session.add_all([User(id=1, uuid="11111111-1111-4111-8111-111111111111", name="a"), User(id=2, uuid="22222222-2222-4222-8222-222222222222", name="b", deleted=True)])
    db.session.commit()
    with mock.patch.object(child, "NodeApiClient") as client, mock.patch.object(User, "to_schema", lambda self: {"uuid": self.uuid, "name": self.name}), mock.patch.object(child, "RegisterUsersInputSchema", lambda users: users):
        client.return_value.put.return_value = {}
        child._send_missing_users("https://p/x/", "key", ["11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"], "p", "")
        sent = client.return_value.put.call_args.args[1]
    assert [u["name"] for u in sent] == ["a"]


def test_leaving_the_parent_drops_its_row_and_the_usage_kept_for_it(panel):
    from hiddifypanel.models import Child, ChildMode, UnsyncedUsage, UsageBatchItem

    db.session.add_all([Child(id=5, unique_id="p", name="p", mode=ChildMode.parent), UnsyncedUsage(uuid="a", upload=1, download=1), UsageBatchItem(uuid="a", batch_id="b", upload=1, download=1)])
    db.session.commit()
    with mock.patch.object(child, "set_hconfig") as saved:
        child.leave_parent()
        db.session.commit()
    assert saved.call_args.args[1] == ""
    assert not Child.query.filter(Child.mode == ChildMode.parent).count()
    assert not UnsyncedUsage.query.count() and not UsageBatchItem.query.count()


def test_registering_with_the_same_parent_keeps_the_waiting_usage(panel):
    from hiddifypanel.models import Child, ChildMode, UnsyncedUsage

    db.session.add_all([Child(id=5, unique_id="p", name="p", mode=ChildMode.parent), UnsyncedUsage(uuid="a", upload=1, download=1)])
    db.session.commit()
    child._forget_other_parents("p")
    assert UnsyncedUsage.query.count() == 1
    child._forget_other_parents("another")
    assert UnsyncedUsage.query.count() == 0


@pytest.mark.parametrize(("mode", "stays"), [("remote", True), ("parent", False), (None, False)])
def test_a_removed_node_is_not_heard_any_longer(panel, mode, stays):
    from hiddifypanel.hutils.node import ws_server
    from hiddifypanel.models import Child, ChildMode

    if mode:
        db.session.add(Child(id=6, unique_id="n", name="n", mode=ChildMode(mode)))
        db.session.commit()
    with mock.patch.object(ws_server, "_mark_connected") as marked, mock.patch.object(Child, "mark_node_to_parent"):
        assert ws_server._heard_from("n") is stays
    marked.assert_called_once_with("n", stays)

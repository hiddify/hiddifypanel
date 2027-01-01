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


USER_A, USER_B = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"


@pytest.mark.parametrize(("was_node", "left"), [(True, [USER_B]), (False, [USER_A, USER_B])])
def test_only_the_waiting_usage_of_the_users_just_sent_is_dropped(panel, was_node, left):
    """The new parent (e.g. the old one restored on a new server) has user B and its own number for it, which lacks the waiting
    usage. A standalone panel's waiting usage is in no user's number yet, so all of it stays."""
    from types import SimpleNamespace

    from hiddifypanel.models import AdminUser, Child, ChildMode, UnsyncedUsage, User

    if was_node:
        db.session.add(Child(id=5, unique_id="old", name="old", mode=ChildMode.parent))
    db.session.add_all([UnsyncedUsage(uuid=u, upload=1, download=1) for u in (USER_A, USER_B)])
    db.session.commit()
    payload = SimpleNamespace(user_uuids=[USER_A, USER_B], panel_data=SimpleNamespace(admin_users=[], users=[], domains=[]))
    answer = child.RegisterOutputSchema(users=[], admin_users=[], parent_unique_id="new", missing_user_uuids=[USER_A], users_via_ws=True)
    with (
        mock.patch.object(child, "__get_parent_panel_url", return_value="https://p/x/"),
        mock.patch.object(child, "__get_register_data_for_api", return_value=payload),
        mock.patch.object(child, "_register_call", return_value=answer),
        mock.patch.object(child, "_send_missing_users", return_value=None),
        mock.patch.object(child, "_active_user_uuids", return_value=set()),
        mock.patch.object(child, "_apply_registered"),
        mock.patch.object(child, "sync_status"),
        mock.patch.object(child, "cache"),
        mock.patch.object(AdminUser, "bulk_register"),
        mock.patch.object(User, "bulk_register"),
        mock.patch("hiddifypanel.hutils.node.sync_feed.reset_cursor"),
    ):
        assert child.register_to_parent_detailed("n", "key") is None
    assert sorted(u.uuid for u in UnsyncedUsage.query.all()) == left
    assert [c.unique_id for c in Child.query.filter(Child.mode == ChildMode.parent).all()] == ["new"]


OLD, NEW = "https://old.example.com/path/", "https://new.example.com/path/"


@pytest.mark.parametrize(
    ("parent", "typed", "name", "registers", "after"),
    [
        (OLD, "", "renamed", False, ""),  # left and renamed in one save: it stays left
        (OLD, OLD, "renamed", True, OLD),  # a rename the parent did not take
        (OLD, NEW, "n", True, OLD),
        ("", NEW, "n", True, ""),
        ("", "", "renamed", False, ""),  # a standalone panel has nobody to tell
    ],
)
@pytest.mark.parametrize("error", [None, RuntimeError("x")])
def test_a_failed_registration_from_the_settings(panel, parent, typed, name, registers, after, error):
    from types import SimpleNamespace

    from hiddifypanel import hutils
    from hiddifypanel.models import ConfigEnum
    from hiddifypanel.panel import settings_form

    saved = dict.fromkeys(ConfigEnum, "") | {ConfigEnum.parent_panel: parent, ConfigEnum.node_name: "n", ConfigEnum.proxy_path: "a", ConfigEnum.proxy_path_client: "b", ConfigEnum.proxy_path_admin: "c"}
    form = SimpleNamespace(data={"admin": {"parent_panel": typed, "node_name": name}})
    when_flag_goes = []

    def save(key, value, *_, **__):
        saved[key] = value

    with (
        mock.patch.object(settings_form, "get_hconfigs", lambda: dict(saved)),
        mock.patch.object(settings_form, "hconfig", lambda key, *_: saved[key]),
        mock.patch.object(settings_form, "set_hconfig", save),
        mock.patch.object(child, "set_hconfig", save),
        mock.patch.object(settings_form, "Child"),
        mock.patch.object(settings_form, "BoolConfig"),
        mock.patch.object(settings_form, "cache"),
        mock.patch.object(settings_form, "flask_babel"),
        mock.patch.object(settings_form, "_", str),
        mock.patch.object(hutils.flask, "extract_parent_info_from_url", return_value=(NEW, "key")),
        mock.patch.object(hutils.node, "is_panel_active", return_value=(True, "")),
        mock.patch.object(hutils.node, "is_child", lambda: bool(saved[ConfigEnum.parent_panel])),
        mock.patch.object(child, "register_to_parent", return_value=(False, "no"), side_effect=error) as register,
        mock.patch("hiddifypanel.hutils.node.ws_client.wake", lambda: when_flag_goes.append(saved[ConfigEnum.parent_panel])),
        mock.patch("hiddifypanel.panel.commercial.telegrambot.register_bot"),
    ):
        result = settings_form.save_config_form(form)
    assert not result.errors
    assert saved[ConfigEnum.parent_panel] == after
    assert register.called is registers and bool(result.warnings) is registers
    assert when_flag_goes == ([after] if registers else [])  # the change feed starts again with the right parent


def test_the_parent_is_put_back_before_the_flag_goes_when_the_parent_asked(panel):
    from types import SimpleNamespace

    from hiddifypanel.panel.commercial.restapi.v2.child import register_parent_api as api

    saved = {"parent": OLD}
    when_flag_goes = []

    def register(*_):
        saved["parent"] = NEW
        raise RuntimeError

    with (
        mock.patch.object(api, "hconfig", lambda *_: saved["parent"]),
        mock.patch.object(api, "set_hconfig", lambda _, value: saved.update(parent=value)),
        mock.patch.object(api.RegisterWithParentApi, "_register", side_effect=register),
        mock.patch("hiddifypanel.hutils.node.ws_client.wake", lambda: when_flag_goes.append(saved["parent"])),
        pytest.raises(RuntimeError),
    ):
        api.RegisterWithParentApi()._run(SimpleNamespace(name="n"), "", "p")
    assert when_flag_goes == [OLD]


def test_a_failure_does_not_show_the_parents_secret_path():
    reason = "Max retries exceeded with url: /SecretPath/api/v2/parent/register/"
    assert "SecretPath" not in child.RegisterFailure("sending", "parent_connection", reason, "p").text()

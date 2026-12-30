"""A node linked to its panel again (the panel was restored on a new server and has a new id, or a new address): only the
panel it follows now may order it around. And the restore page says when a backup's nodes know another panel id."""

from __future__ import annotations

import json
from unittest import mock

import pytest
from flask import Flask

from hiddifypanel.database import db


@pytest.fixture
def node():
    from hiddifypanel.models import Child, ChildMode

    app = Flask("node-relink-test")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    with app.app_context(), mock.patch("hiddifypanel.cache.cache.invalidate", return_value=True), mock.patch("hiddifypanel.hutils.node.child.schedule_notify_parent_config_changed"):
        db.create_all()
        db.session.add_all(
            [
                Child(id=1, unique_id="me", name="me", mode=ChildMode.virtual),
                Child(id=2, unique_id="old", name="old", mode=ChildMode.parent),
                Child(id=3, unique_id="new", name="new", mode=ChildMode.parent),
                Child(id=4, unique_id="mine", name="mine", mode=ChildMode.remote),
            ]
        )
        db.session.commit()
        yield Child
        db.session.remove()
        db.drop_all()


def cursor(parent: str):
    from hiddifypanel.hutils.node import sync_feed

    return mock.patch.object(sync_feed, "hconfig", return_value=json.dumps({"parent": parent}) if parent else "")


def test_registering_forgets_only_the_other_parents(node):
    from hiddifypanel.hutils.node.child import _forget_other_parents

    _forget_other_parents("new")
    assert sorted(c.unique_id for c in node.query.all()) == ["me", "mine", "new"]
    _forget_other_parents("new")  # the same panel again, e.g. at a new address: its row stays
    assert node.by_unique_id("new") is not None


@pytest.mark.parametrize(("follows", "caller", "earlier"), [("new", "old", True), ("new", "new", False), ("", "old", False), ("gone", "old", False)])
def test_an_earlier_parent_is_told_from_the_current_one(node, follows, caller, earlier):
    from hiddifypanel.hutils.node.child import is_earlier_parent

    with cursor(follows):
        assert is_earlier_parent(node.by_unique_id(caller)) is earlier


@pytest.mark.parametrize(
    ("childs", "differs"),
    [
        ([{"id": 0, "unique_id": "old"}, {"id": 2, "unique_id": "n", "mode": "remote"}], True),
        ([{"id": 2, "unique_id": "n", "mode": "remote"}, {"id": 0, "unique_id": "old"}], True),  # a node listed first
        ([{"id": 0, "unique_id": "here"}, {"id": 2, "unique_id": "n", "mode": "remote"}], False),  # this panel's own backup
        ([{"id": 0, "unique_id": "self"}], False),  # a very old backup
        ([], False),
    ],
)
def test_a_backup_of_another_panel_id_is_noticed(childs, differs):
    from hiddifypanel.panel.commercial.restapi.v2.admin import backup_api

    with mock.patch.object(backup_api, "hconfig", return_value="here"):
        assert backup_api._panel_id_differs({"childs": childs}) is differs


def test_an_earlier_parent_with_rows_of_its_own_is_forgotten_too(node):
    """It was a node of this panel before it became its parent: its domains are still here."""
    from hiddifypanel.hutils.node.child import _forget_other_parents
    from hiddifypanel.models import Domain, DomainType

    db.session.execute(db.text("PRAGMA foreign_keys=ON"))
    db.session.add(Domain(domain="old.example.com", child_id=2, mode=DomainType.direct))
    db.session.commit()
    _forget_other_parents("new")
    assert node.by_unique_id("old") is None and node.by_unique_id("mine") is not None
    assert Domain.query.count() == 0


@pytest.mark.parametrize(
    ("backup_id", "backup_nodes", "is_child", "says"),
    [("gone", ["mine"], False, ""), ("old", ["mine"], False, ""), ("mine", ["x"], False, "Remove that node"), ("gone", ["x"], False, "not in the backup"), ("gone", ["mine"], True, "is a node")],
)
def test_taking_the_backups_id_is_refused_when_it_would_cut_something_off(node, backup_id, backup_nodes, is_child, says):
    from hiddifypanel.panel.commercial.restapi.v2.admin import backup_api

    data = {"childs": [{"id": 0, "unique_id": backup_id}, *({"id": i + 2, "unique_id": n, "mode": "remote"} for i, n in enumerate(backup_nodes))]}
    with mock.patch.object(backup_api.hutils.node, "is_child", return_value=is_child):
        problem = backup_api._keep_panel_id_problem(data)
    assert (says in problem) if says else problem == ""


@pytest.mark.parametrize(("body", "code"), [('{"message": "Unauthorized"}', "auth"), ("<html>Attention Required</html>", "not_panel")])
def test_only_the_nodes_own_answer_means_it_refuses_the_key(body, code):
    from hiddifypanel.hutils.node.api_client import NodeApiErrorSchema
    from hiddifypanel.hutils.node.shared import contact_error

    assert contact_error(NodeApiErrorSchema(msg=f"HTTP 403 | body={body}", code=403, reason="Forbidden"))[0] == code


def test_what_waits_for_the_answer_runs_with_the_database(node):
    import threading

    from hiddifypanel.hutils.node import async_job

    done, seen = threading.Event(), []

    def action():
        from flask import has_app_context

        seen.append(has_app_context())
        done.set()

    async_job.after_fetched(action, fallback_delay=0)
    assert done.wait(5) and seen == [True]


OWNER, AGENT, NODE_OWNER = ("11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222", "33333333-3333-4333-8333-333333333333")
ADMINS = [
    {"uuid": NODE_OWNER, "parent_admin_uuid": "gone", "mode": "agent"},
    {"uuid": OWNER, "parent_admin_uuid": OWNER, "mode": "super_admin"},
    {"uuid": AGENT, "parent_admin_uuid": OWNER, "mode": "agent"},
]


def test_the_owner_of_a_backup_is_its_super_admin():
    from hiddifypanel.panel.hiddify import backup_owner_uuid

    assert backup_owner_uuid(ADMINS) == OWNER
    assert backup_owner_uuid([{"uuid": OWNER}]) == OWNER  # an old backup, without modes
    assert backup_owner_uuid([]) == ""


@pytest.mark.parametrize(("here", "asked"), [([], True), ([OWNER], False)])
def test_who_the_owner_is_is_asked_only_when_its_account_is_not_here(node, here, asked):
    from hiddifypanel.models import AdminMode, AdminUser
    from hiddifypanel.panel.commercial.restapi.v2.admin import backup_api

    db.session.add(AdminUser(id=1, uuid=NODE_OWNER, name="me", mode=AdminMode.super_admin))
    db.session.add_all([AdminUser(uuid=u, name="old", mode=AdminMode.agent) for u in here])
    db.session.commit()
    assert backup_api._owner_differs({"admin_users": ADMINS}) is asked
    assert backup_api._owner_differs({"admin_users": []}) is False

"""Who the owner is after a restore: with "I am the owner" this panel's owner takes the backup owner's account, without it
that owner is an agent at once, with its own agents and users."""

from __future__ import annotations

import copy
from unittest import mock

import pytest
from flask import Flask

from hiddifypanel.database import db

ME, OWNER, SECOND, AGENT, USER, AGENTS_USER = (f"{n}{n}{n}{n}{n}{n}{n}{n}-1111-4111-8111-111111111111" for n in "123456")
#: What the two owners sign in with (made up)
THEN, NOW = "then", "now"
BACKUP = {
    "childs": [{"id": 0, "unique_id": "old", "name": "Root", "mode": "virtual"}],
    "admin_users": [
        {"uuid": OWNER, "name": "old owner", "mode": "super_admin", "parent_admin_uuid": OWNER, "password": THEN},
        {"uuid": SECOND, "name": "second", "mode": "super_admin", "parent_admin_uuid": OWNER},
        {"uuid": AGENT, "name": "agent", "mode": "agent", "parent_admin_uuid": OWNER},
    ],
    "users": [{"uuid": USER, "name": "u", "added_by_uuid": OWNER}, {"uuid": AGENTS_USER, "name": "au", "added_by_uuid": AGENT}],
}


@pytest.fixture()
def panel(monkeypatch):
    import hiddifypanel.hutils.node as node
    from hiddifypanel import g
    from hiddifypanel.cache import redis_client
    from hiddifypanel.models import AdminMode, AdminUser, Child, ChildMode

    monkeypatch.setattr(node, "is_child", lambda: False)
    monkeypatch.setattr(redis_client, "get", lambda *a, **k: None)
    monkeypatch.setattr(redis_client, "execute_command", lambda *a, **k: None)
    app = Flask("restore-owner-test")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    with app.app_context(), mock.patch("hiddifypanel.panel.hiddify._reapply_restore_data_fixes"):
        db.create_all()
        db.session.add(Child(id=0, unique_id="here", name="Root", mode=ChildMode.virtual))
        db.session.add(AdminUser(id=1, uuid=ME, name="me", mode=AdminMode.super_admin, password=NOW))
        db.session.commit()
        g.child = db.session.get(Child, 0) or Child.query.first()
        g.account = db.session.get(AdminUser, 1)
        yield
        g.account = None
        db.session.remove()
        db.drop_all()


def restore(*, owner: bool, data=BACKUP):
    from hiddifypanel.models import AdminUser
    from hiddifypanel.panel import hiddify

    hiddify.set_db_from_json(copy.deepcopy(data), set_settings=False, set_domains=False, override_unique_id=False, replace_owner_admin=owner)
    db.session.expire_all()
    return {a.uuid: a for a in AdminUser.query.all()}


def supers(admins):
    return [u for u, a in admins.items() if str(a.mode) == "super_admin"]


def owner_of(uuid):
    from hiddifypanel.models import AdminUser, User

    return db.session.get(AdminUser, User.by_uuid(uuid).added_by).uuid


def test_no_the_backups_owner_is_an_agent_at_once_with_its_own_branch(panel):
    admins = restore(owner=False)
    assert supers(admins) == [ME]
    assert admins[ME].id == 1 and admins[ME].check_password(NOW)
    assert admins[OWNER].parent_admin_id == 1
    assert admins[AGENT].parent_admin_id == admins[OWNER].id
    assert owner_of(USER) == OWNER and owner_of(AGENTS_USER) == AGENT
    assert admins[OWNER].max_users >= 100


def test_yes_this_panels_owner_has_the_old_account(panel):
    admins = restore(owner=True)
    assert supers(admins) == [OWNER] and ME not in admins
    assert admins[OWNER].id == 1 and admins[OWNER].name == "old owner" and admins[OWNER].check_password(THEN)
    assert admins[AGENT].parent_admin_id == 1 and owner_of(USER) == OWNER


def test_a_backup_without_passwords_keeps_this_panels(panel):
    data = copy.deepcopy(BACKUP)
    del data["admin_users"][0]["password"]
    assert restore(owner=True, data=data)[OWNER].check_password(NOW)


@pytest.mark.parametrize("deleted", [False, True])
def test_yes_after_a_mistaken_no_makes_the_two_accounts_one(panel, deleted):
    from hiddifypanel.models import AdminUser, User
    from hiddifypanel.panel.commercial.restapi.v2.admin import backup_api

    agent = restore(owner=False)[OWNER]
    agent_id = agent.id
    db.session.add(User(uuid="77777777-1111-4111-8111-111111111111", name="made since", added_by=agent_id))
    if deleted:
        agent.soft_delete(commit=False)
    db.session.commit()
    assert backup_api._owner_differs(BACKUP)

    admins = restore(owner=True)
    assert supers(admins) == [OWNER] and admins[OWNER].id == 1
    assert admins[AGENT].parent_admin_id == 1 and admins[SECOND].parent_admin_id == 1
    assert {owner_of(u) for u in (USER, "77777777-1111-4111-8111-111111111111")} == {OWNER} and owner_of(AGENTS_USER) == AGENT
    left = AdminUser.query_with_deleted().filter(AdminUser.id == agent_id).one()
    assert left.deleted and left.uuid not in (OWNER, ME)
    assert not backup_api._owner_differs(BACKUP)  # one account now: nothing to ask


def test_this_panels_own_backup_changes_no_owner(panel):
    from hiddifypanel.panel.commercial.restapi.v2.admin import backup_api

    data = copy.deepcopy(BACKUP)
    data["admin_users"][0].update(uuid=ME, parent_admin_uuid=ME, name="me")
    for row in (*data["admin_users"][1:], *data["users"]):
        for key in ("parent_admin_uuid", "added_by_uuid"):
            if row.get(key) == OWNER:
                row[key] = ME
    assert not backup_api._owner_differs(data)
    admins = restore(owner=False, data=data)
    assert supers(admins) == [ME] and admins[AGENT].parent_admin_id == 1

"""A fresh install: nothing in the migration may need the root child (id 0) before it exists, and the db version is
read without guessing (0 only for a database that has none)."""

from __future__ import annotations

import inspect
from unittest import mock

import pytest
from flask import Flask
from sqlalchemy import text

from hiddifypanel.database import db
from hiddifypanel.hutils.node import shared
from hiddifypanel.models import Child, ChildMode, ConfigEnum, StrConfig
from hiddifypanel.models.config import current_child_id, hconfig
from hiddifypanel.panel import init_db


@pytest.fixture
def app():
    app = Flask("init-db-test")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    with app.app_context():
        yield app
        db.session.remove()
        db.drop_all()


def test_a_database_without_tables_is_version_0(app):
    assert init_db.current_db_version() == 0


def test_the_root_childs_version_is_read(app):
    db.create_all()
    db.session.add_all([StrConfig(key=ConfigEnum.db_version, value="200", child_id=0), StrConfig(key=ConfigEnum.db_version, value="150", child_id=1)])
    db.session.commit()
    assert init_db.current_db_version() == 200


def test_a_version_kept_only_under_another_child_is_not_zero(app):
    db.create_all()
    db.session.add(StrConfig(key=ConfigEnum.db_version, value="180", child_id=1))
    db.session.commit()
    assert init_db.current_db_version() == 180


def test_settings_default_to_the_root_child_without_a_child_row(app):
    # a fresh database: no row in child yet; reading a setting must not need one
    db.create_all()
    assert Child.query.count() == 0
    assert current_child_id() == 0
    db.session.add(StrConfig(key=ConfigEnum.parent_panel, value="https://parent.example/", child_id=0))
    db.session.commit()
    # the settings cache (redis) is not part of this test: the real reader without it
    with mock.patch.object(shared, "hconfig", hconfig.__wrapped__):
        assert shared.is_child() is True
    assert hconfig.__wrapped__(ConfigEnum.parent_panel) == "https://parent.example/"


def test_ensure_root_child_creates_id_0(app):
    db.create_all()
    child = init_db.ensure_root_child()
    assert child.id == 0
    assert init_db.ensure_root_child().id == 0  # once
    assert Child.query.count() == 1


def test_one_super_admin_is_not_run_inside_migrate_or_v214():
    # migrate() runs before the versioned steps (and before the root child, on a fresh database); _v214 is mid-loop
    assert "one_super_admin()" not in inspect.getsource(init_db.migrate)
    assert "one_super_admin()" not in inspect.getsource(init_db._v214)

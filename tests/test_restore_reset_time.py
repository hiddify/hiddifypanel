"""A restore puts back when a user's traffic was last reset: a period that ends today is still reset today."""

from __future__ import annotations

import datetime
import uuid

import pytest
from flask import Flask

from hiddifypanel.database import db
from hiddifypanel.models import AdminMode, AdminUser, User, UserMode

TODAY = datetime.date.today()


@pytest.fixture()
def app(monkeypatch):
    import hiddifypanel.hutils.node as node

    monkeypatch.setattr(node, "is_child", lambda: False)
    # no Redis in the tests: the settings are read as stored
    from hiddifypanel.cache import redis_client

    monkeypatch.setattr(redis_client, "get", lambda *a, **k: None)
    monkeypatch.setattr(redis_client, "execute_command", lambda *a, **k: None)
    app = Flask("restore-reset-time-test")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    with app.app_context():
        db.create_all()
        db.session.add(AdminUser(id=1, uuid=str(uuid.uuid4()), name="owner", mode=AdminMode.super_admin))
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


def _backup_row(last_reset: datetime.date) -> dict:
    user = User(uuid=str(uuid.uuid4()), name="weekly", mode=UserMode.weekly, package_days=30, start_date=TODAY - datetime.timedelta(days=7), last_reset_time=last_reset, added_by=1)
    db.session.add(user)
    db.session.commit()
    row = user.to_dict()
    db.session.delete(user)
    db.session.commit()
    return row


@pytest.mark.parametrize(("days_ago", "due"), [(7, True), (0, False)])
def test_a_restored_user_is_reset_when_its_period_ends_today(app, days_ago, due):
    last = TODAY - datetime.timedelta(days=days_ago)
    row = _backup_row(last)
    User.bulk_register([row])
    user = User.by_uuid(row["uuid"])
    assert user.last_reset_time == last
    assert user.user_should_reset() is due


def test_an_api_call_does_not_change_it(app):
    """A client that sends back what it read before a reset must not undo the reset."""
    row = _backup_row(TODAY)
    User.bulk_register([row])
    User.add_or_update(**{**row, "last_reset_time": str(TODAY - datetime.timedelta(days=7))})
    assert User.by_uuid(row["uuid"]).last_reset_time == TODAY


@pytest.mark.parametrize(
    ("start_ago", "checked_ago", "reset_ago", "package_days", "expected"),
    [
        (10, 5, 10, 30, 0),  # the week ended 3 days ago, after the last check: reset
        (7, 1, 7, 30, 0),  # it ends today
        (10, 2, 3, 30, 5),  # it ended before the last check, which reset it then
        (5, 3, 5, 30, 5),  # the first week still runs
        (10, 5, 10, 8, 5),  # its package is over
    ],
)
def test_a_period_that_ended_between_the_backup_and_the_restore(app, start_ago, checked_ago, reset_ago, package_days, expected):
    from hiddifypanel.panel.usage import reset_periods_ended_since

    day = lambda n: TODAY - datetime.timedelta(days=n)  # noqa: E731
    user = User(uuid=str(uuid.uuid4()), name="u", mode=UserMode.weekly, package_days=package_days, start_date=day(start_ago), last_reset_time=day(reset_ago), current_usage=5 * 1024**3, added_by=1)
    db.session.add(user)
    db.session.commit()
    reset_periods_ended_since(day(checked_ago), [user.uuid])
    assert user.current_usage_GB == expected
    assert user.last_reset_time == (TODAY if expected == 0 else day(reset_ago))
